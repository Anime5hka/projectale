"""Removes the hook that version 0.2 added to a project's .claude/settings.local.json.

Questions now come from the Claude Code plugin (hooks/ at the root of the repository).
"""
import json
from pathlib import Path

# Marks our entry among the person's other hooks.
RUN_ARGS = ["-m", "projectale", "hook", "run"]


def settings_path(project: str) -> Path:
    return Path(project) / ".claude" / "settings.local.json"


def _is_ours(entry: dict) -> bool:
    return any(h.get("args", [])[-len(RUN_ARGS):] == RUN_ARGS for h in entry.get("hooks", []))


def remove(project: str):
    """Remove our hook and keep every other setting.

    Raises ValueError if the file is not valid JSON: better to stop than to overwrite it.
    """
    path = settings_path(project)
    if not path.exists():
        return
    settings = json.loads(path.read_text(encoding="utf-8"))
    hooks = settings.get("hooks", {})
    before = hooks.get("UserPromptSubmit", [])
    entries = [e for e in before if not _is_ours(e)]
    if len(entries) == len(before):
        return  # nothing of ours: leave the person's file as they wrote it
    if entries:
        hooks["UserPromptSubmit"] = entries
    else:
        hooks.pop("UserPromptSubmit", None)
    if not hooks:
        settings.pop("hooks", None)
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
