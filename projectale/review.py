"""Ask a missed question again some days later. No model call: the question is already stored.

A missed question comes back after 3 days, then, while it is answered right, after 10 and 20 days.
A miss on any step starts the ladder again.

First tries stay in `exercises`, later tries go to `repeats`, so the two can be compared.
"""
import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from projectale.exercises import ARCHITECTURE, Exercise, find_quote
from projectale.redact import redact
from projectale.storage import Storage

STEPS = (timedelta(days=3), timedelta(days=10), timedelta(days=20))
DELAY = STEPS[0]


def _stamp(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def _read(root: Path, name: str) -> str | None:
    try:
        return redact((root / name).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None


def _digest(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8", errors="replace")).hexdigest()


def _general(card: dict) -> bool:
    """A question on general knowledge stays true when the code changes; one on the project does
    not. Cards saved before concepts were kept have none: they were about the project."""
    return bool(card.get("concept")) and card["concept"] != ARCHITECTURE


def verdict(right: bool, sure: bool | None) -> str:
    """A right guess is kept apart from a known answer: it is not known yet."""
    return "missed" if not right else "guessed" if sure is False else "good"


def record(db: Storage, root: Path, card: dict, picked: int | None, now: datetime | None = None,
           sure: bool | None = None):
    """Save an answer.
    card: file, question, options, correct, explanation, quote, concept, area, review.
    sure: True if the person was sure, False if guessing, None if not asked. A right guess still
    comes back later, like a miss: it was not known. Returns whether the question comes back."""
    now = now or datetime.now(timezone.utc)
    right = picked == card["correct"]
    if sure is not None and picked is not None:
        db.save_confidence(_stamp(now), str(root), card["file"], card["question"], sure, right)
    if card.get("review"):
        db.save_repeat(_stamp(now), str(root), card["question"], right)
    else:
        answer = "don't know" if picked is None else card["options"][picked]
        db.save_exercise(Exercise(_stamp(now), str(root), card["file"], card["question"], answer,
                                  verdict(right, sure), card["explanation"]))
    if card.get("concept"):
        db.save_concept(str(root), card["question"], card["file"], card["concept"],
                        card.get("area") or "")
    known = right and sure is not False
    # The next step of the ladder after a right repeat, the first one after any miss or guess.
    step = card.get("step", 0) + 1 if known else 0
    if known and (not card.get("review") or step >= len(STEPS)):
        db.drop_review(str(root), card["question"])
        return False
    code = _read(root, card["file"])
    if code is not None or _general(card):
        stored = {k: card[k]
                  for k in ("file", "question", "options", "correct", "explanation", "quote")}
        stored.update(concept=card.get("concept") or "", area=card.get("area") or "")
        stored.update(digest="" if code is None else _digest(code), step=step)
        db.save_review(str(root), card["question"], json.dumps(stored, ensure_ascii=False),
                       _stamp(now + STEPS[step]))
        return True
    # The file is gone and the question was about it: there is nothing to ask again.
    db.drop_review(str(root), card["question"])
    return False


def next_due(db: Storage, root: Path, now: datetime | None = None) -> dict | None:
    """The oldest missed question that is due, with its options in a new order."""
    now = now or datetime.now(timezone.utc)
    for data in db.due_reviews(str(root), _stamp(now)):
        card = json.loads(data)
        code = _read(root, card["file"])
        # The code the question was about must still be there, or its answer may now be wrong.
        digest = card.pop("digest")
        if _general(card):  # only the quote must still be there to be shown
            card["quote"] = find_quote(card["quote"], code) if code is not None else ""
        still_true = _general(card) or code is not None and (
            find_quote(card["quote"], code) if card["quote"] else _digest(code) == digest)
        if not still_true:
            db.drop_review(str(root), card["question"])
            continue
        order = random.sample(range(len(card["options"])), len(card["options"]))
        return {**card, "options": [card["options"][i] for i in order],
                "correct": order.index(card["correct"]), "review": True}
    return None
