"""Questions about the person's code: what they are made from, made in the background,
and the browser version, which keeps every card on the server so the page never holds the answer."""
import secrets
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from projectale import exercises, i18n, profile, review, sources, technologies
from projectale.i18n import t, writes_russian
from projectale.llm import LLMError, ask_claude, friendly
from projectale.models import Session, repository
from projectale.sessions import pick_sessions
from projectale.storage import Storage

NEWEST = 10  # files whose technologies are asked about
RECENT = 5  # sessions of the project whose edited files questions come from
OLDER = 40  # as many are looked through when nothing was edited in the recent ones: only talk


class NoMaterial(Exception):
    """The folder has no code written by the AI to ask about."""


@dataclass
class Material:
    root: Path
    files: list
    links: dict
    samples: str  # a few of the person's own messages, so the question comes in their language
    used: list = field(default_factory=list)   # files asked about in this run
    asked: list = field(default_factory=list)  # questions of this run, which may not be saved yet
    given: list = field(default_factory=list)  # their technologies


def prepare(sessions: list[Session], project: str, wanted=exercises.is_code) -> Material:
    recent = pick_sessions(sessions, project, RECENT)
    files = (exercises.edited_files(recent, project, wanted)
             or exercises.edited_files(pick_sessions(sessions, project, OLDER), project, wanted))
    if not files:
        raise NoMaterial(t("no_ai_code"))
    samples = "\n".join([m.text[:150] for m in recent[0].messages
                         if m.role == "user" and m.kind == "text"
                         and not m.text.startswith(("/", "<"))][-4:])
    return Material(Path(project).resolve(), files, exercises.find_links(files), samples)


def place(card: dict) -> str:
    """The file shown next to a question: none where no line of it is about the question."""
    return "" if card.get("technology") in technologies.NO_FILE else card["file"]


def _last(db: Storage, material: Material) -> list[str]:
    """Technologies of the questions so far, oldest first. The one on the screen counts too."""
    return [name for name, _ in db.technology_answers()] + material.given


def next_material(db: Storage, material: Material):
    """The file to ask about: (its name, its code, the rest of what the question is made from)."""
    root = material.root
    # Deleted or renamed since
    if not material.files or not all(f.is_file() for f in material.files):
        material.files = [f for f in material.files if f.is_file()]
        if not material.files:
            raise NoMaterial(t("no_ai_code"))
        material.links = exercises.find_links(material.files)
    done = [e for e in db.list_exercises() if e.project == repository(root)]  # newest first
    try:
        path = exercises.pick_file(material.files, {e.file for e in done} | set(material.used),
                                   root, material.links)
        code = "" if exercises.is_setup(path) else exercises.read_code(path)
    except OSError:  # gone or locked at this very moment
        raise NoMaterial(t("no_ai_code"))
    name = path.relative_to(root).as_posix()
    material.used.append(name)
    earlier = list(dict.fromkeys([*reversed(material.asked), *db.rejected_questions(str(root)),
                                  *(e.question for e in done)]))
    used = technologies.used_in(path, root)
    technology = technologies.pick(technologies.rested(used, _last(db, material)) or used)
    mine = profile.load(db.path.parent)
    difficulty = (mine["technologies"].get(technology, {}).get("level", "easy") if mine else
                  technologies.difficulties(db.technology_answers()).get(technology, "easy"))
    return name, code, {
        "context": exercises.project_context(path, material.links, root), "asked": earlier,
        "known": db.concept_names(), "technology": technology, "difficulty": difficulty}


def explain(error: Exception) -> str:
    """What to show the person. A broken profile already says what to do."""
    return str(error) if isinstance(error, profile.ProfileError) else friendly(error)


def now_stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Background:
    """Work that runs while the person reads, such as making the next question."""

    def __init__(self, name: str, work):
        self.name, self.result, self.error = name, None, None
        self.done = threading.Event()
        # A daemon thread: quitting does not wait for an answer nobody will read.
        threading.Thread(target=self._run, args=(work,), daemon=True).start()

    def _run(self, work):
        try:
            self.result = work()
        except BaseException as error:
            self.error = error
        finally:
            self.done.set()


def _profile(db: Storage, names: list[str]) -> dict:
    return profile.update(db.path.parent, names, db.technology_answers(), db.technology_concepts())


def _technologies(material: Material, first: Path | None = None,
                  programs: list[str] | None = None) -> dict[str, list[str]]:
    """file -> its technologies, for the files questions come from, the first one first. Programs
    the person uses come with every file: no code shows them."""
    files = [*([first] if first else []), *(f for f in material.files[:NEWEST] if f != first)]
    return {f.relative_to(material.root).as_posix():
            list(dict.fromkeys([*(programs or []), *sources.with_subjects(
                technologies.used_in(f, material.root))])) for f in files}


def meet(db: Storage, sessions: list[Session], project: str):
    """Put the technologies of a project into the profile before the first question, so that the
    person can choose the level first."""
    try:
        used = _technologies(prepare(sessions, project))
        _profile(db, list(dict.fromkeys(tech for found in used.values() for tech in found)))
    except (NoMaterial, profile.ProfileError, OSError):
        pass  # nothing to choose a level for yet, or the page says what is wrong


def _ready(db: Storage, mine: dict, names: list[str], russian: bool,
           last: list[str] | None = None) -> dict | None:
    """A waiting question on one of these technologies, on the person's level in it. With last,
    not on a subject that came up lately."""
    if last is not None:
        names = technologies.rested(names, last)
    waiting = db.count_ready(russian)
    levels = {name: mine["technologies"][name]["level"] for name in names
              if name in mine["technologies"]}
    name = technologies.pick([n for n, level in levels.items() if (n, level) in waiting])
    return db.take_ready(name, levels[name], russian) if name else None


def make_choice(db: Storage, material: Material, model: str, ask=ask_claude):
    """(file, work): work() returns a new 4-option question as a card. Most are about a technology
    of a file the AI edited lately. They are made from the profile, several in one request, so work
    is often done at once. The others are about how the project is built, from its code."""
    name, code, details = next_material(db, material)
    if code and exercises.pick_architecture():
        details.update(technology="", architecture=True)
        made = review.version(material.root, name)
        return name, lambda: {"file": name, "made": made, **vars(exercises.ask_choice(
            name, code, material.samples, model=model, ask=ask, **details))}

    root, russian = material.root, writes_russian(material.samples)
    used = _technologies(material, root / name, profile.programs(db.path.parent))
    here = used[name]
    names = list(dict.fromkeys(tech for found in used.values() for tech in found))
    mine, last = _profile(db, names), _last(db, material)
    # A question on Git among the first ones looks unrelated to the project. It is still better
    # than one more request, so it is taken when nothing else is ready.
    if all(tech in technologies.SUBJECTS for tech in names):
        last = None  # only Docker or Git here: nothing to ask about in between
    for before in ([], last) if last and len(last) < technologies.SUBJECTS_AFTER else (last,):
        for file, found in used.items():
            card = _ready(db, mine, found, russian, before)
            if card:
                return file, lambda: {**card, "file": file}

    def work():
        with Storage(db.path) as own:  # another thread: SQLite wants its own connection
            person = _profile(own, names)  # answers given since may have changed it
            verdicts = {tech: [] for tech in names}
            for tech, verdict in own.technology_answers():
                verdicts.setdefault(tech, []).append(verdict)
            old = review.to_reword(own, root)
            wanted = profile.plan(
                person, here, names, own.count_ready(russian),
                {tech for tech, given in verdicts.items() if technologies.climbing(given)},
                profile.BATCH - len(old))
            about = list(dict.fromkeys(tech for tech, _ in wanted))
            gaps = {tech: person["technologies"][tech].get("gaps", []) for tech in about}
            topics = sources.assign(wanted, gaps, sources.touched(own.asked_concepts()))
            asked = own.technology_questions(about)
            for choice in exercises.ask_batch(
                    wanted, profile.for_model(person, about), material.samples, model=model,
                    ask=ask, asked=asked, known=own.concept_names(), topics=topics,
                    again=old):
                if choice.again:
                    review.reword(own, root, choice.again, vars(choice))
                elif choice.question not in asked:
                    own.add_ready(vars(choice), russian)
            # The one for this file may be the one the model got wrong.
            card = (_ready(own, person, here, russian, last)
                    or _ready(own, person, names, russian, last)
                    or _ready(own, person, names, russian))
        if card is None:
            raise LLMError("The model did not return a question on the level asked for.")
        # One made for another file is shown with that file
        file = next((f for f, found in used.items() if card["technology"] in found), name)
        return {**card, "file": file}

    return name, work


def start_choice(db: Storage, material: Material, model: str, ask=ask_claude) -> Background:
    return Background(*make_choice(db, material, model, ask))


PUBLIC = ("file", "question", "options", "hint", "review", "known", "technology", "difficulty")


class BrowserQuiz:
    """The dashboard's questions. Cards and jobs live here, under random ids."""

    def __init__(self, db_path: Path, sessions, model: str = "sonnet", ask=ask_claude):
        self.db_path, self.sessions, self.model, self.ask = db_path, sessions, model, ask
        self.lock = threading.Lock()
        # project -> (the sessions it came from, it)
        self.materials: dict[str, tuple[list, Material]] = {}
        self.ahead: dict[str, Background] = {}  # project -> the next question, being made
        self.jobs: dict[str, tuple[str, Background]] = {}
        self.cards: dict[str, tuple[Path, dict]] = {}
        self.answered: dict[str, tuple[Path, dict, int]] = {}  # for a doubt about the question

    def _hand_out(self, root: Path, card: dict) -> dict:
        card_id = secrets.token_urlsafe(12)
        self.cards[card_id] = (root, card)
        return {"status": "done", "id": card_id, "card": {
            **{k: card.get(k) for k in PUBLIC}, "file": place(card),
            "technology": i18n.technology(card.get("technology") or "")}}

    def _prefetch(self, db: Storage, project: str, left: int, card: dict):
        """Make the next question now, unless none is wanted or it will be a missed one asked
        again."""
        material = self.materials[project][1]
        if (left > 0 and project not in self.ahead
                and not review.will_repeat(db, material.root, card)):
            try:
                self.ahead[project] = start_choice(db, material, self.model, self.ask)
            except NoMaterial:
                pass  # the files are gone: the next request says so
            except profile.ProfileError:
                pass  # the same

    def _material(self, project: str) -> Material:
        # Made again when the sessions were read again, so files the AI wrote since come in.
        sessions = self.sessions()
        kept = self.materials.get(project)
        if kept is None or kept[0] is not sessions:
            fresh = prepare(sessions, project)
            if kept:  # this round's questions are not asked twice
                fresh.used, fresh.asked = kept[1].used, kept[1].asked
            self.materials[project] = (sessions, fresh)
        return self.materials[project][1]

    def next(self, project: str, left: int) -> dict:
        """A card at once (a missed question asked again), or a job to poll."""
        with self.lock, Storage(self.db_path) as db:
            try:
                material = self._material(project)
            except NoMaterial:  # the logs are gone, the questions to repeat are not
                root = Path(project).resolve()
                if old := review.next_due(db, root, fresh=False):
                    return self._hand_out(root, old)
                raise
            again = review.next_due(db, material.root)
            if again:
                reply = self._hand_out(material.root, again)
                self._prefetch(db, project, left, again)
                return reply
            job = self.ahead.pop(project, None)
            if job is None or job.error:  # what failed back then may work now
                try:
                    job = start_choice(db, material, self.model, self.ask)
                except NoMaterial:
                    if old := review.next_due(db, material.root, fresh=False):
                        return self._hand_out(material.root, old)
                    raise
            job_id = secrets.token_urlsafe(12)
            self.jobs[job_id] = (project, job)
            return {"status": "working", "job": job_id}

    def missed(self, project: str) -> dict:
        with Storage(self.db_path) as db:
            return {"missed": [{**card, "file": place(card)}
                               for card in review.missed(db, Path(project).resolve())]}

    def repeat(self, project: str, question: str) -> dict:
        """A missed question again, without waiting for its day. No model call."""
        root = Path(project).resolve()
        with self.lock, Storage(self.db_path) as db:
            card = review.repeat(db, root, question)
            return self._hand_out(root, card) if card else {"status": "gone"}

    def poll(self, job_id: str, left: int) -> dict | None:
        with self.lock:
            project, job = self.jobs.get(job_id, (None, None))
            if job is None:
                return None
            if not job.done.is_set():
                return {"status": "working", "job": job_id}
            del self.jobs[job_id]
            material = self.materials[project][1]
            if job.error:  # no new question: a known one can do
                with Storage(self.db_path) as db:
                    old = review.next_due(db, material.root, fresh=False)
                return (self._hand_out(material.root, old) if old else
                        {"status": "error", "message": explain(job.error)})
            material.asked.append(job.result["question"])
            material.given.append(job.result.get("technology", ""))
            with Storage(self.db_path) as db:
                reply = self._hand_out(material.root, job.result)
                self._prefetch(db, project, left, job.result)
            return reply

    def answer(self, card_id: str, picked: int, sure: bool | None = None) -> dict | None:
        """The right option and why. Each card takes one answer."""
        with self.lock:
            root, card = self.cards.get(card_id, (None, None))
            if card is None or picked >= len(card["options"]):  # saved questions may have three
                return None
            del self.cards[card_id]
            self.answered[card_id] = root, card, picked
            back, level = True, ""
            if not card.get("early"):
                with Storage(self.db_path) as db:
                    back = review.record(db, root, card, picked, sure=sure)
                    level = review.raised(db, root, card)
        return {"right": picked == card["correct"], "back": back, "level": level,
                "simple": card.get("simple") or "", "read": sources.read(card),
                **{k: card[k] for k in ("correct", "explanation", "quote", "file")}}

    def dispute(self, card_id: str) -> dict | None:
        """Check a question the person doubts. A wrong one is removed with its answer."""
        with self.lock:
            root, card, picked = self.answered.get(card_id, (None, None, None))
        if card is None:
            return None
        try:
            bad, why = review.check(root, card, picked, self.model, self.ask)
        except LLMError as error:  # the person can press the button again
            return {"status": "error", "message": explain(error)}
        with self.lock:
            if self.answered.pop(card_id, None) and bad:
                with Storage(self.db_path) as db:
                    review.reject(db, root, card, why)
        return {"status": "done", "bad": bad, "why": why}
