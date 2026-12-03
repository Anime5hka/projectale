"""Offer a question by itself while the AI is working, through a Claude Code hook.

`hook on` adds a UserPromptSubmit hook to one project's .claude/settings.local.json.
Claude Code then runs `hook run` each time the person sends a prompt there.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from projectale import config, exercises
from projectale.adapters import claude_code

PAUSE = 20 * 60  # seconds between two questions in one project
# Marks our entry among the person's other hooks.
RUN_ARGS = ["-m", "projectale", "hook", "run"]


def python_args(*args: str) -> list[str]:
    """-P (3.11+) keeps files of the project folder from shadowing our imports."""
    return (["-P"] if sys.version_info >= (3, 11) else []) + list(args)


def settings_path(project: str) -> Path:
    return Path(project) / ".claude" / "settings.local.json"


def _is_ours(entry: dict) -> bool:
    return any(h.get("args", [])[-len(RUN_ARGS):] == RUN_ARGS for h in entry.get("hooks", []))


def set_hook(project: str, on: bool):
    """Add or remove our hook and keep every other setting.

    Raises ValueError if the file is not valid JSON: better to stop than to overwrite it.
    """
    path = settings_path(project)
    settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    hooks = settings.setdefault("hooks", {})
    entries = [e for e in hooks.get("UserPromptSubmit", []) if not _is_ours(e)]
    if on:
        entries.append({"hooks": [{"type": "command", "command": sys.executable,
                                   "args": python_args(*RUN_ARGS), "timeout": 15}]})
    if entries:
        hooks["UserPromptSubmit"] = entries
    else:
        hooks.pop("UserPromptSubmit", None)
    if not hooks:
        del settings["hooks"]
    if settings or path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def open_quiz(project: str) -> bool:
    """Start a question in a new console window. Only Windows can do this simply."""
    if os.name != "nt":
        return False
    subprocess.Popen([sys.executable, *python_args("-m", "projectale", "quiz", "--count", "1",
                                                   "--pause", "--project", project)],
                     creationflags=subprocess.CREATE_NEW_CONSOLE)
    return True


def run(event: dict, open_window=open_quiz, now=time.time) -> str:
    """Handle one prompt. Returns what to print: "" or a JSON message for the person.

    Plain text must never be printed: Claude Code would add it to the AI's context.
    """
    project, log = event.get("cwd"), event.get("transcript_path")
    prompt = str(event.get("prompt", "")).strip()
    if not project or not log or not prompt or prompt.startswith("/"):
        return ""
    stamps_path = config.DATA_DIR / "hook.json"
    try:
        stamps = json.loads(stamps_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stamps = {}
    key = os.path.normcase(os.path.normpath(project))
    if now() - stamps.get(key, 0) < PAUSE:
        return ""
    # Only this project's logs: the hook must be fast.
    logs = Path(log).parent.glob("*.jsonl")
    sessions = filter(None, (claude_code.parse_session(p) for p in logs))
    if not exercises.edited_files(list(sessions), project):
        return ""  # nothing to ask about yet
    stamps[key] = now()
    stamps_path.parent.mkdir(parents=True, exist_ok=True)
    stamps_path.write_text(json.dumps(stamps), encoding="utf-8")
    if open_window(project):
        return ""
    return json.dumps({"systemMessage": "While the AI works, try: python -m projectale quiz --count 1"})
