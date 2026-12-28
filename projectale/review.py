"""Ask a question again some days later. No model call of its own: the question is stored.

FSRS, the scheduler built into Anki, picks the day from how the question was answered before:
after a miss it comes back the next day, then, while it is answered right, after about 4 and 17
days. A question answered right at once comes back a single time, after about 4 days: without that
second answer its concept could never be "known well" (knowledge.RECALL). Once the next wait would
be longer than LEARNED, the question is done.

A question that was missed comes back in other words where it can: the same words would only show
that the person remembers the answer. Its other version ("twin") is written in the next request for
new questions; until then the old words are used.

First tries stay in `exercises`, later tries go to `repeats`, so the two can be compared.
"""
import hashlib
import json
import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from projectale import profile, technologies
from projectale._vendor.fsrs import Card, Rating, Scheduler
from projectale.exercises import (
    ARCHITECTURE,
    Exercise,
    check_question,
    find_quote,
    is_safe_code,
    read_code,
)
from projectale.llm import ask_claude
from projectale.models import repository
from projectale.redact import read_text, redact
from projectale.storage import Storage

LEARNED = timedelta(days=21)  # what Anki calls a mature card
REWORDED = 2  # questions put in other words in one request, next to the new ones
# Asked again when the chance to remember falls to 85%. The usual 90% means about one more repeat
# per question, and these questions interrupt somebody's work. No learning steps: they are minutes
# apart. No fuzz: the same answers always give the same day.
SCHEDULER = Scheduler(desired_retention=0.85, learning_steps=(), relearning_steps=(),
                      enable_fuzzing=False)


def _stamp(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def _read(root: Path, name: str) -> str | None:
    try:
        return redact(read_text(root / name))
    except OSError:
        return None


def _digest(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8", errors="replace")).hexdigest()


def _general(card: dict) -> bool:
    """A question on general knowledge stays true when the code changes; one on the project does
    not. Cards saved before concepts were kept have none: they were about the project."""
    return bool(card.get("concept")) and card["concept"] != ARCHITECTURE


def version(root: Path, name: str) -> str:
    """Which code a question is made from: Claude may still be working on that file."""
    code = _read(root, name)
    return "" if code is None else _digest(code)


def changed(root: Path, card: dict) -> bool:
    """Whether the code a question on the project was made from is no longer there."""
    if _general(card) or not card.get("made"):
        return False
    code = _read(root, card["file"])
    return code is None or _digest(code) != card["made"] and not (
        card.get("quote") and find_quote(card["quote"], code))


def verdict(right: bool, sure: bool | None) -> str:
    """A right guess is kept apart from a known answer: it is not known yet."""
    return "missed" if not right else "guessed" if sure is False else "good"


def _schedule(card: dict, right: bool, sure: bool | None, now: datetime) -> tuple[dict, timedelta]:
    """What FSRS remembers about the question after this answer, and how long to wait."""
    # Cards saved before FSRS have no memory: they start as new ones.
    memory = Card.from_dict(card["memory"]) if card.get("memory") else Card()
    rating = Rating.Again if not right else Rating.Hard if sure is False else Rating.Good
    memory, _ = SCHEDULER.review_card(memory, rating, now)
    return memory.to_dict(), memory.due - now


def record(db: Storage, root: Path, card: dict, picked: int | None, now: datetime | None = None,
           sure: bool | None = None):
    """Save an answer.
    card: file, question, options, correct, explanation, quote, concept, area, technology,
    difficulty, hint, simple, review, first (the question it is another version of).
    sure: False if the person opened the hint first, True if not, None if not known. A right answer
    after the hint still comes back later, like a miss: it was not known. Returns whether the
    question comes back."""
    project = repository(root)
    now = now or datetime.now(timezone.utc)
    right = picked == card["correct"]
    if sure is not None and picked is not None:
        db.save_confidence(_stamp(now), project, card["file"], card["question"], sure, right)
    if card.get("review"):
        db.save_repeat(_stamp(now), project, card["question"], right)
        if card.get("first"):  # from now on this version is the one that waits
            db.replace_review(project, card["first"], card["question"])
    else:
        answer = "don't know" if picked is None else card["options"][picked]
        db.save_exercise(Exercise(_stamp(now), project, card["file"], card["question"], answer,
                                  verdict(right, sure), card["explanation"]))
    if card.get("concept"):
        db.save_concept(project, card["question"], card["file"], card["concept"],
                        card.get("area") or "")
    technology, difficulty = card.get("technology") or "", card.get("difficulty") or ""
    if technology:
        verdicts = None
        if not card.get("review") or card.get("first"):
            db.save_technology(project, card["question"], technology, difficulty)
        if not card.get("review"):  # only first tries move the level
            verdicts = [given for name, given in db.technology_answers() if name == technology]
        before = profile.answered(db.path.parent, technology, card.get("concept") or "",
                                  verdict(right, sure), verdicts)
        if verdicts and before:
            db.save_level(project, card["question"], before)
    known = right and sure is not False
    memory, wait = _schedule(card, right, sure, now)
    if known and wait > LEARNED:
        db.drop_review(project, card["question"])
        return False
    code = _read(root, card["file"])
    if _general(card) or code is not None and not changed(root, card):
        stored = {k: card[k]
                  for k in ("file", "question", "options", "correct", "explanation", "quote")}
        stored.update(concept=card.get("concept") or "", area=card.get("area") or "")
        stored.update(technology=technology, difficulty=difficulty)
        stored.update(hint=card.get("hint") or "", simple=card.get("simple") or "")
        stored.update(digest="" if code is None else _digest(code), memory=memory,
                      missed=not known)
        db.save_review(project, card["question"], json.dumps(stored, ensure_ascii=False),
                       _stamp(now + min(wait, LEARNED)))
        return True
    # The question was about code that is gone or was rewritten: there is nothing to ask again.
    db.drop_review(project, card["question"])
    return False


def raised(db: Storage, root: Path, card: dict) -> str:
    """The level this answer, just recorded, took its technology up to; "" if it did not. Going
    down is not announced: the next question is simply easier."""
    technology = card.get("technology") or ""
    before = (not card.get("review")
              and db.level_before(repository(root), card["question"], technology))
    try:
        now = profile.load(db.path.parent)["technologies"][technology]["level"] if before else ""
    except (profile.ProfileError, KeyError, TypeError):  # no profile yet, or it is being edited
        return ""
    order = technologies.DIFFICULTIES
    return now if before and order.index(now) > order.index(before) else ""


def reject(db: Storage, root: Path, card: dict, why: str, now: datetime | None = None):
    """The question was wrong: its answers no longer count anywhere, and it does not come back. If
    it was another version of a missed one, that one waits again."""
    project, technology = repository(root), card.get("technology") or ""
    moved, before = None, db.level_before(project, card["question"], technology)
    if before:
        given = [verdict for name, verdict in db.technology_answers() if name == technology]
        moved = before, technologies.next_level(before, given)
    db.reject(_stamp(now or datetime.now(timezone.utc)), project, card["question"], technology, why)
    if technology:
        left = [(concept, score) for name, concept, score in db.technology_concepts()
                if name == technology]
        profile.forget(db.path.parent, technology, card.get("concept") or "", left, moved)


def check(root: Path, card: dict, picked: int, model: str = "sonnet",
          ask=ask_claude) -> tuple[bool, str]:
    """(is the question wrong, why). One request. The code goes with it only if the question is
    about the project: general knowledge is checked without it."""
    code, path = "", root / card["file"]
    if not _general(card) and is_safe_code(path, root):
        try:
            code = read_code(path, card.get("quote") or "")
        except OSError:
            pass  # gone since: judged by the question alone
    return check_question(card, picked, code, model, ask)


def to_reword(db: Storage, root: Path) -> list[dict]:
    """Missed questions about a technology that would come back in the same words, soonest first."""
    cards = [json.loads(data) for data in db.due_reviews(repository(root))]
    return [card for card in cards
            if card.get("missed") and card.get("technology") and not card.get("twin")][:REWORDED]


def reword(db: Storage, root: Path, question: str, twin: dict):
    """Keep another version of a waiting question, for the day it comes back. Writing it took a
    while: the card is read again, since the question may have been answered meanwhile."""
    data = db.get_review(repository(root), question)
    card = json.loads(data) if data else {}
    if not card.get("missed"):  # it no longer waits, or it was answered right
        return
    card["twin"] = {key: twin[key] for key in
                    ("question", "options", "correct", "explanation", "hint", "simple")}
    db.change_review(repository(root), question, data, json.dumps(card, ensure_ascii=False))


def _is_missed(data: str) -> bool:
    return json.loads(data).get("missed", True)


def _again(db: Storage, root: Path, data: str, early: bool = False) -> dict | None:
    """The stored question as it is asked again, with its options in a new order. None, and no
    longer waiting, if the code it was about has changed: its answer may now be wrong."""
    card = json.loads(data)
    code = _read(root, card["file"])
    digest = card.pop("digest")
    if _general(card):  # only the quote must still be there to be shown
        card["quote"] = find_quote(card["quote"], code) if code is not None else ""
    still_true = _general(card) or code is not None and (
        find_quote(card["quote"], code) if card["quote"] else _digest(code) == digest)
    if not still_true:
        db.drop_review(repository(root), card["question"])
        return None
    card["known"] = not card.pop("missed", True)  # said next to it: why it is asked again
    twin = card.pop("twin", None)
    if early:  # the other words are kept for the day it counts
        card["early"] = True
    elif twin:
        card = {**card, **twin, "quote": "", "first": card["question"]}
    order = random.sample(range(len(card["options"])), len(card["options"]))
    return {**card, "options": [card["options"][i] for i in order],
            "correct": order.index(card["correct"]), "review": True}


def follow(db: Storage, root: Path):
    """The questions of a project go with its folder when it was renamed or moved: the old folder is
    gone, and this one has its name or its place and most of the files that were asked about. A
    folder with another name must also hold one of these files unchanged, or have many of them:
    new projects made in one place often start with the same few names."""
    project = Path(repository(root))
    for name, files in db.asked_files().items():
        old = Path(name)
        if (os.path.exists(old) or old.name != project.name and old.parent != project.parent
                or sum((project / f).is_file() for f in files) * 2 <= len(files)):
            continue
        cards = map(json.loads, db.due_reviews(name))
        if old.name == project.name or len(files) > 3 or any(
                card.get("digest") and card["digest"] == version(project, card["file"])
                for card in cards):
            db.move_questions(name, str(project))


def due(db: Storage, root: Path, now: datetime | None = None) -> list[str]:
    """The cards to ask again now. An easy question that was known is not asked again once the
    person's level in its technology is higher."""
    try:
        known = (profile.load(db.path.parent) or {"technologies": {}})["technologies"]
    except profile.ProfileError:  # the next new question shows what is wrong with it
        known = {}

    def outgrown(card):
        level = known.get(card.get("technology"), {}).get("level", "easy")
        return not card.get("missed", True) and card.get("difficulty") == "easy" != level
    waiting = db.due_reviews(repository(root), _stamp(now or datetime.now(timezone.utc)))
    return [data for data in waiting if not outgrown(json.loads(data))]


def next_due(db: Storage, root: Path, now: datetime | None = None,
             fresh: bool = True) -> dict | None:
    """The question to ask again now: the oldest missed one that is due, then the oldest known one.
    Checks of known answers take turns with new questions: somebody who answers everything right
    would otherwise get nothing new for days. fresh=False: there is no code for a new question, so
    they do not wait."""
    follow(db, root)  # moved to a place where it was allowed before
    waiting = due(db, root, now)
    if fresh and db.repeated_last(repository(root)):
        waiting = [data for data in waiting if _is_missed(data)]
    for data in sorted(waiting, key=_is_missed, reverse=True):
        card = _again(db, root, data)
        if card:
            return card
    return None


def will_repeat(db: Storage, root: Path, current: dict) -> bool:
    """Whether a question asked again comes after this one, so that no new one is made ahead."""
    waiting = due(db, root)
    if not current.get("review"):
        return bool(waiting)
    # The one on the screen still counts as waiting.
    return sum(map(_is_missed, waiting)) > (not current["known"])


def missed(db: Storage, root: Path, now: datetime | None = None) -> list[dict]:
    """The missed questions that wait, the soonest first. days: until each comes back, by the
    calendar; -1 if it is due now."""
    now, found = now or datetime.now(timezone.utc), []
    for data, due_at in db.waiting_reviews(repository(root)):
        card, due = json.loads(data), datetime.fromisoformat(due_at)
        if _is_missed(data):
            days = (due.astimezone().date() - now.astimezone().date()).days
            found.append({"question": card["question"], "technology": card.get("technology") or "",
                          "difficulty": card.get("difficulty") or "", "file": card["file"],
                          "days": -1 if due <= now else days})
    return found


def later(db: Storage, project: str) -> tuple[dict[str, str], dict[str, bool]]:
    """What became of the questions answered in a project, by the words they had first: when each
    comes back, and whether its last repeat was right."""
    versions = db.first_versions(project)

    def first(question: str) -> str:
        seen = set()
        while question in versions and question not in seen:
            seen.add(question)
            question = versions[question]
        return question

    return ({first(json.loads(data)["question"]): due for data, due in db.waiting_reviews(project)},
            {first(question): right for question, right in db.repeats(project)})


def repeat(db: Storage, root: Path, question: str, now: datetime | None = None) -> dict | None:
    """A missed question the person wants again now. Before its day it is practice only ("early"):
    a right answer minutes after reading it does not show that it is remembered, so nothing is
    saved and the day stays. None if it no longer waits."""
    now = now or datetime.now(timezone.utc)
    for data, due_at in db.waiting_reviews(repository(root)):
        if json.loads(data)["question"] == question:
            return _again(db, root, data, early=datetime.fromisoformat(due_at) > now)
    return None
