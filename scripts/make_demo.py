"""Turn real Claude Code logs of a sample project into the sessions bundled for the offline demo.

    python scripts/make_demo.py ru ~/.claude/projects/-home-me-demo-habits ~/demo-habits "Title 1|Title 2|..."

Only what the Claude Code adapter reads is kept: no account ids, emails, versions or thinking.
The project folder becomes the placeholder {PROJECT}, filled in when the demo starts.
Then record the model's answers: python scripts/record_demo.py
"""
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from projectale.adapters.claude_code import _typed_text  # noqa: E402
from projectale.demo import DEMO_DIR, PLACEHOLDER  # noqa: E402

KEEP_TOOL_ARGUMENTS = ("file_path", "command", "pattern", "description")
HOME = str(Path.home())


def hide(text: str, project: str) -> str:
    """The project folder becomes the placeholder, the home folder "~"."""
    return text.replace(project, PLACEHOLDER).replace(HOME, "~")


def clean_block(block: dict, role: str, project: str) -> dict | None:
    kind = block.get("type")
    if kind == "text":
        text = block.get("text", "")
        if role == "user" and not _typed_text(text).strip():
            return None
        return {"type": "text", "text": hide(text, project)}
    if kind == "tool_use":
        arguments = {k: hide(str(v), project)[:500]
                     for k, v in block.get("input", {}).items() if k in KEEP_TOOL_ARGUMENTS}
        return {"type": "tool_use", "name": block.get("name", ""), "input": arguments}
    if kind == "tool_result":
        content = block.get("content", "")
        if isinstance(content, list):
            content = "\n".join(part.get("text", "") for part in content)
        return {"type": "tool_result", "is_error": bool(block.get("is_error")),
                "content": hide(str(content)[:500], project)}
    return None  # thinking, images


def shift(timestamp: str, days: int) -> str:
    """Move a session back in time, so the demo shows progress over several days."""
    if not timestamp:
        return timestamp
    moved = datetime.fromisoformat(timestamp.replace("Z", "+00:00")) - timedelta(days=days)
    return moved.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def clean_log(path: Path, project: str, title: str, days_back: int) -> list[dict]:
    records = [{"type": "ai-title", "aiTitle": title}] if title else []
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record.get("type") == "ai-title":
            if not title:
                records.append({"type": "ai-title", "aiTitle": record.get("aiTitle", "")})
            continue
        if record.get("type") not in ("user", "assistant") or record.get("isSidechain") \
                or record.get("isMeta") or record.get("isCompactSummary"):
            continue
        content = record.get("message", {}).get("content", "")
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        blocks = list(filter(None, (clean_block(b, record["type"], project) for b in content)))
        if blocks:
            records.append({"type": record["type"], "timestamp": shift(record.get("timestamp", ""), days_back),
                            "cwd": PLACEHOLDER, "message": {"content": blocks}})
    return records


def main(lang: str, logs: Path, project: Path, titles: list[str]):
    logs = sorted(logs.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not logs:
        sys.exit("No .jsonl session logs there: nothing was changed.")
    sessions = DEMO_DIR / lang / "sessions"
    shutil.rmtree(sessions, ignore_errors=True)
    sessions.mkdir(parents=True)
    titles += [""] * len(logs)
    for number, path in enumerate(logs, 1):
        # Two days between sessions, the last one today.
        records = clean_log(path, str(project), titles[number - 1], 2 * (len(logs) - number))
        lines = "\n".join(json.dumps(r, ensure_ascii=False) for r in records)
        (sessions / f"demo-{number}.jsonl").write_text(lines + "\n", encoding="utf-8")
    target = DEMO_DIR / lang / "project"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(project, target, ignore=shutil.ignore_patterns("*.json", "*.csv", "__pycache__", ".git"))
    print(f"{len(logs)} sessions and the project written to {DEMO_DIR / lang}")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]).expanduser(), Path(sys.argv[3]).expanduser().resolve(),
         sys.argv[4].split("|") if len(sys.argv) > 4 else [])
