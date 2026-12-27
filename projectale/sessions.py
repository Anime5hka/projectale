"""Finding Claude Code sessions and the project folders they belong to."""

from projectale import config
from projectale.adapters import claude_code
from projectale.models import Session, folder_key
from projectale.storage import Storage

# Sessions reviewed in one go from the menu or the dashboard: each one uses the person's limits
MAX_NEW = 5


# path -> (modification time, size, parsed session): logs can be gigabytes, and the dashboard
# reads them again on every visit, so only new or grown logs are parsed again.
_parsed: dict = {}


def _parse(path) -> Session | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    mark = (stat.st_mtime_ns, stat.st_size)
    cached = _parsed.get(path)
    if cached is None or cached[0] != mark:
        try:
            session = claude_code.parse_session(path)
        except OSError:  # removed or unreadable since it was listed
            return None
        cached = _parsed[path] = (mark, session)
    return cached[1]


def read_sessions(project: str | None = None, enough: int | None = None) -> list[Session]:
    """All Claude Code sessions, newest first. With a project, only the logs Claude Code keeps for
    that folder when it can tell which they are: the plugin runs this on every prompt.
    With enough, the newest logs are read only until that many sessions of the project are found:
    a question needs the last few, and the plugin starts a new process, with an empty cache, each
    time."""
    logs = claude_code.find_logs(config.CLAUDE_LOGS_DIR)
    if project:
        own = claude_code.folder_logs(config.CLAUDE_LOGS_DIR, project)
        logs = own if own else logs
    early = bool(project and enough)
    sessions, found = [], 0
    for path in sorted(logs, key=_modified, reverse=True) if early else logs:
        session = _parse(path)
        if session:
            sessions.append(session)
            found += early and of_project(session, project)
            if early and found >= enough:
                break
    return sorted(sessions, key=lambda s: s.ended_at, reverse=True)


def folder_sessions(project: str) -> list[Session]:
    """The sessions of one folder from the logs Claude Code keeps for it, and none when it cannot
    tell which those are: a page that shows this must not read every log on each visit."""
    found = (_parse(path) for path in claude_code.folder_logs(config.CLAUDE_LOGS_DIR, project))
    return sorted((s for s in found if s and of_project(s, project)),
                  key=lambda s: s.ended_at, reverse=True)


def _modified(path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0


def same_folder(a: str, b: str) -> bool:
    return folder_key(a) == folder_key(b)


def has_real_prompts(session: Session) -> bool:
    """False for sessions that contain only slash commands."""
    return any(m.role == "user" and m.kind == "text" and not m.text.startswith("/")
               for m in session.messages)


def of_project(session: Session, project: str) -> bool:
    """A session of this folder in which the person typed more than commands."""
    return (bool(session.project) and same_folder(session.project, project)
            and has_real_prompts(session))


def pick_sessions(sessions: list[Session], project: str, last: int) -> list[Session]:
    return [s for s in sessions if of_project(s, project)][:last]


def project_list(sessions: list[Session]) -> dict[str, int]:
    """Folder -> number of sessions, the most recently used folder first."""
    names, counts = {}, {}  # one folder may be written in two ways: C:\x and c:/x
    for s in sessions:
        if s.project and has_real_prompts(s):
            name = names.setdefault(folder_key(s.project), s.project)
            counts[name] = counts.get(name, 0) + 1
    return counts


def is_new(db: Storage, session: Session) -> bool:
    """Never analyzed, or the session went on after its analysis."""
    until = db.analyzed_until(session.id)
    return until is None or until < session.ended_at


def new_sessions(db: Storage, sessions: list[Session], project: str) -> list[Session]:
    """Sessions worth reviewing, among the latest few of the project."""
    return [s for s in pick_sessions(sessions, project, MAX_NEW) if is_new(db, s)]
