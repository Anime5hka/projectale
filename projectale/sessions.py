"""Finding Claude Code sessions and the project folders they belong to."""
import os

from projectale import config
from projectale.adapters import claude_code
from projectale.models import Session
from projectale.storage import Storage

MAX_NEW = 5  # sessions reviewed in one go from the menu or the dashboard: each one uses the person's limits


def read_sessions() -> list[Session]:
    """All Claude Code sessions, newest first."""
    logs = claude_code.find_logs(config.CLAUDE_LOGS_DIR)
    sessions = filter(None, (claude_code.parse_session(path) for path in logs))
    return sorted(sessions, key=lambda s: s.ended_at, reverse=True)


def same_folder(a: str, b: str) -> bool:
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def has_real_prompts(session: Session) -> bool:
    """False for sessions that contain only slash commands."""
    return any(m.role == "user" and m.kind == "text" and not m.text.startswith("/")
               for m in session.messages)


def pick_sessions(sessions: list[Session], project: str, last: int) -> list[Session]:
    found = [s for s in sessions
             if s.project and same_folder(s.project, project) and has_real_prompts(s)]
    return found[:last]


def project_list(sessions: list[Session]) -> dict[str, int]:
    """Folder -> number of sessions, the most recently used folder first."""
    counts = {}
    for s in sessions:
        if s.project and has_real_prompts(s):
            counts[s.project] = counts.get(s.project, 0) + 1
    return counts


def is_new(db: Storage, session: Session) -> bool:
    """Never analyzed, or the session went on after its analysis."""
    until = db.analyzed_until(session.id)
    return until is None or until < session.ended_at


def new_sessions(db: Storage, sessions: list[Session], project: str) -> list[Session]:
    """Sessions worth reviewing, among the latest few of the project."""
    return [s for s in pick_sessions(sessions, project, MAX_NEW) if is_new(db, s)]
