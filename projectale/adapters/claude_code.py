"""Adapter for Claude Code session logs.

A log is a .jsonl file: one JSON record per line. We only need the "user" and
"assistant" records (plus "ai-title"). Many "user" records are not typed by the
person (tool results, system notices, command output), so they are filtered.
"""
import json
import re
from pathlib import Path

from projectale.models import Message, Session, printable
from projectale.redact import redact

SOURCE = "claude_code"
# Long file contents and command output are cut: the analyzer needs the gist.
TOOL_LIMIT = 500
TITLE_LIMIT = 60
# The tool argument that best describes the action, in order of preference.
MAIN_ARGUMENTS = ("file_path", "command", "pattern", "query", "url", "description")
# The tool name given to a file changed by a shell command.
BASH_EDIT = "Bash edit"


def find_logs(logs_dir: Path) -> list[Path]:
    """All session logs. Subagent logs sit one level deeper and are skipped."""
    return sorted(logs_dir.glob("*/*.jsonl"))


def folder_logs(logs_dir: Path, project: str) -> list[Path]:
    """The logs of one project folder: Claude Code names the folder of its logs after the project's
    path with every other character than a letter or digit made "-". [] when there is no such folder
    (or the name was shortened), so the caller reads them all."""
    try:
        # As typed, then resolved
        for path in dict.fromkeys((str(project), str(Path(project).resolve()))):
            found = sorted((logs_dir / re.sub(r"[^A-Za-z0-9]", "-", path)).glob("*.jsonl"))
            if found:
                return found
    except (OSError, ValueError):  # not a path at all, or one too long: a link typed by hand
        pass
    return []


def parse_session(path: Path) -> Session | None:
    """Read one log file. Returns None if the person never typed anything."""
    session = Session(id=path.stem, source=SOURCE, project="")
    with open(path, encoding="utf-8", errors="replace") as log:
        for line in log:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue  # e.g. a half-written last line of a running session
            if not isinstance(record, dict):
                continue
            if record.get("type") == "ai-title":
                if isinstance(record.get("aiTitle"), str):
                    session.title = printable(record["aiTitle"])
                continue
            if record.get("type") not in ("user", "assistant"):
                continue
            # Sidechain = subagent, meta = injected text, compact = auto summary.
            if record.get("isSidechain") or record.get("isMeta") or record.get("isCompactSummary"):
                continue

            timestamp = _text(record.get("timestamp"))
            # A record of another shape, from a newer Claude Code or a damaged file, is skipped
            try:
                messages = _messages(record, timestamp)
            except (AttributeError, TypeError, KeyError):
                continue
            session.project = session.project or _text(record.get("cwd"))
            session.started_at = session.started_at or timestamp
            session.ended_at = timestamp or session.ended_at
            session.messages.extend(messages)

    prompts = [m.text for m in session.messages if m.role == "user" and m.kind == "text"]
    if not prompts:
        return None
    # Sessions run with claude -p get no title: the first request says what it was about.
    requests = [p for p in prompts if not p.startswith("/")]
    if not session.title and requests:
        first = redact(requests[0].splitlines()[0].strip())
        session.title = (first if len(first) <= TITLE_LIMIT
                         else first[:TITLE_LIMIT - 1].rstrip() + "…")
    return session


def _text(value) -> str:
    return value if isinstance(value, str) else ""


def _messages(record: dict, timestamp: str) -> list[Message]:
    role = record["type"]
    content = record.get("message", {}).get("content", "")
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    # "origin" says who produced a user record; notifications are not the person.
    origin = (record.get("origin") or {}).get("kind")

    result = []
    for block in content:
        kind = block.get("type")
        if kind == "text":
            text = block.get("text", "")
            if role == "user":
                if origin not in (None, "human"):
                    continue
                text = _typed_text(text)
            if text := printable(text).strip():
                result.append(Message(role, "text", text, timestamp))
        elif kind == "tool_use":
            result.append(Message(role, "tool_use", _describe_tool(block.get("input", {})),
                                  timestamp, _text(block.get("name")), _text(block.get("id"))))
        elif kind == "tool_result":
            result.append(Message(role, "tool_result", _describe_result(block), timestamp,
                                  tool_id=_text(block.get("tool_use_id"))))
        # "thinking" and images are ignored.
    # A file the AI changed with a shell command (sed, a script) instead of the Edit tool:
    # Claude Code notes it under the command's result.
    # "files" holds only the first few, with their diffs; "changedFiles" names them all.
    diff = record.get("toolUseResult")
    edits = diff.get("bashEditDiff") if isinstance(diff, dict) else None
    edits = edits if isinstance(edits, dict) else {}
    paths = edits.get("changedFiles") or [f.get("filePath") for f in edits.get("files") or []
                                          if isinstance(f, dict)]
    for path in paths if isinstance(paths, list) else []:
        if isinstance(path, str) and path:
            result.append(Message("assistant", "tool_use", path[:TOOL_LIMIT], timestamp, BASH_EDIT))
    for message in result:  # pasted terminal output can carry escape codes; they are printed later
        message.text = printable(message.text)
    return result


def _typed_text(text: str) -> str:
    """Return what the person typed, or "" for text Claude Code generated itself."""
    command = text.lstrip().startswith("<command-") and re.search(
        r"<command-name>(.*?)</command-name>", text, re.DOTALL)
    if command:
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.DOTALL)
        return f"{command.group(1)} {args.group(1) if args else ''}"
    if text.lstrip().startswith(("<local-command", "<task-notification", "<system-reminder",
                                 "<artifact-content", "<bash-input", "<bash-stdout",
                                 "<bash-stderr", "[Request interrupted by user")):
        return ""  # with "!" the person runs a command themselves: it is no task for the AI
    return text


def _describe_tool(arguments: dict) -> str:
    for name in MAIN_ARGUMENTS:
        if arguments.get(name):
            return str(arguments[name])[:TOOL_LIMIT]
    return json.dumps(arguments, ensure_ascii=False)[:TOOL_LIMIT]


def _describe_result(block: dict) -> str:
    content = block.get("content", "")
    if isinstance(content, list):
        content = "\n".join(part.get("text", "") for part in content)
    prefix = "ERROR: " if block.get("is_error") else ""
    return (prefix + str(content))[:TOOL_LIMIT]
