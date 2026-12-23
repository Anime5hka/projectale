"""Questions about the person's code: what they are made from, made in the background,
and the browser version, which keeps every card on the server so the page never holds the answer."""
import secrets
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from projectale import exercises, review, technologies
from projectale.i18n import t
from projectale.llm import ask_claude, friendly
from projectale.models import Session
from projectale.sessions import pick_sessions
from projectale.storage import Storage

RECENT = 5  # sessions of the project whose edited files questions come from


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


def prepare(sessions: list[Session], project: str) -> Material:
    recent = pick_sessions(sessions, project, RECENT)
    files = exercises.edited_files(recent, project)
    if not files:
        raise NoMaterial(t("no_ai_code"))
    samples = "\n".join([m.text[:150] for m in recent[0].messages
                         if m.role == "user" and m.kind == "text"
                         and not m.text.startswith(("/", "<"))][-4:])
    return Material(Path(project).resolve(), files, exercises.find_links(files), samples)


def next_material(db: Storage, material: Material):
    """The file to ask about: (its name, its code, the rest of what the question is made from)."""
    root = material.root
    # Deleted or renamed since
    if not material.files or not all(f.is_file() for f in material.files):
        material.files = [f for f in material.files if f.is_file()]
        if not material.files:
            raise NoMaterial(t("no_ai_code"))
        material.links = exercises.find_links(material.files)
    done = [e for e in db.list_exercises() if e.project == str(root)]  # newest first
    path = exercises.pick_file(material.files, {e.file for e in done} | set(material.used), root,
                               material.links)
    name = path.relative_to(root).as_posix()
    material.used.append(name)
    earlier = list(dict.fromkeys([*reversed(material.asked), *(e.question for e in done)]))
    technology = technologies.pick(technologies.used_in(path, root))
    difficulty = technologies.difficulties(db.technology_answers()).get(technology, "easy")
    return name, exercises.read_code(path), {
        "context": exercises.project_context(path, material.links, root), "asked": earlier,
        "known": db.concept_names(), "technology": technology, "difficulty": difficulty}


def now_stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def due_count(db: Storage, root: Path) -> int:
    return len(db.due_reviews(str(root), now_stamp()))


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


def start_choice(db: Storage, material: Material, model: str, ask=ask_claude) -> Background:
    """Begin making a 3-option question; its result is a card."""
    name, code, details = next_material(db, material)
    return Background(name, lambda: {"file": name, **vars(exercises.ask_choice(
        name, code, material.samples, model=model, ask=ask, **details))})


PUBLIC = ("file", "question", "options", "review", "technology", "difficulty")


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

    def _hand_out(self, root: Path, card: dict) -> dict:
        card_id = secrets.token_urlsafe(12)
        self.cards[card_id] = (root, card)
        return {"status": "done", "id": card_id, "card": {k: card.get(k) for k in PUBLIC}}

    def _prefetch(self, db: Storage, project: str, left: int, reviewing: bool):
        """Make the next question now, unless none is wanted or it will be a missed one asked
        again."""
        material = self.materials[project][1]
        if (left > 0 and project not in self.ahead
                and due_count(db, material.root) <= int(reviewing)):
            try:
                self.ahead[project] = start_choice(db, material, self.model, self.ask)
            except NoMaterial:
                pass  # the files are gone: the next request says so

    def next(self, project: str, left: int) -> dict:
        """A card at once (a missed question asked again), or a job to poll."""
        with self.lock, Storage(self.db_path) as db:
            # Made again when the sessions were read again, so files the AI wrote since come in.
            sessions = self.sessions()
            kept = self.materials.get(project)
            if kept is None or kept[0] is not sessions:
                fresh = prepare(sessions, project)
                if kept:  # this round's questions are not asked twice
                    fresh.used, fresh.asked = kept[1].used, kept[1].asked
                self.materials[project] = (sessions, fresh)
            material = self.materials[project][1]
            again = review.next_due(db, material.root)
            if again:
                reply = self._hand_out(material.root, again)
                self._prefetch(db, project, left, reviewing=True)
                return reply
            job = self.ahead.pop(project, None) or start_choice(db, material, self.model, self.ask)
            job_id = secrets.token_urlsafe(12)
            self.jobs[job_id] = (project, job)
            return {"status": "working", "job": job_id}

    def poll(self, job_id: str, left: int) -> dict | None:
        with self.lock:
            project, job = self.jobs.get(job_id, (None, None))
            if job is None:
                return None
            if not job.done.is_set():
                return {"status": "working", "job": job_id}
            del self.jobs[job_id]
            if job.error:
                return {"status": "error", "message": friendly(job.error)}
            material = self.materials[project][1]
            material.asked.append(job.result["question"])
            with Storage(self.db_path) as db:
                reply = self._hand_out(material.root, job.result)
                self._prefetch(db, project, left, reviewing=False)
            return reply

    def answer(self, card_id: str, picked: int | None, sure: bool | None = None) -> dict | None:
        with self.lock:
            root, card = self.cards.pop(card_id, (None, None))
            if card is None:
                return None
            with Storage(self.db_path) as db:
                back = review.record(db, root, card, picked, sure=sure)
        return {"right": picked == card["correct"], "correct": card["correct"], "back": back,
                "explanation": card["explanation"], "quote": card["quote"], "file": card["file"]}
