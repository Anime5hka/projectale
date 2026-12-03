"""The offline demo: a sample project with real Claude Code sessions and recorded model answers.

It works without internet and without Claude Code, and touches none of the person's own data:
everything lives in its own folder, made anew on each start.
"""
import json
import os
import shutil
from pathlib import Path

from projectale import config, i18n

DEMO_DIR = Path(__file__).with_name("demo_data")
PLACEHOLDER = "{PROJECT}"
MARK = ".projectale-demo"  # only a folder carrying it is ever deleted


def source() -> Path:
    """The demo in the interface language: its sessions are in that language too."""
    folder = DEMO_DIR / i18n.LANG
    return folder if folder.is_dir() else DEMO_DIR / "en"


def answers_file() -> Path:
    return source() / "answers.json"


def prepare(base: Path) -> Path:
    """Lay the demo out in base and point Projectale at it. Returns the project folder."""
    if base.exists():
        if not (base / MARK).exists():
            raise SystemExit(f"{base} exists and is not a Projectale demo folder: choose another.")
        shutil.rmtree(base)
    base.mkdir(parents=True)
    (base / MARK).write_text("Made by `projectale demo`, deleted on its next start.\n", encoding="utf-8")
    project = base / "habits"
    shutil.copytree(source() / "project", project, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    logs = base / "logs" / "demo-habits"
    logs.mkdir(parents=True)
    # JSON escapes the folder like any other string, so a Windows path stays valid.
    where = json.dumps(str(project))[1:-1]
    for session in sorted((source() / "sessions").glob("*.jsonl")):
        text = session.read_text(encoding="utf-8").replace(PLACEHOLDER, where)
        (logs / session.name).write_text(text, encoding="utf-8")

    config.DATA_DIR = base
    config.DB_PATH = base / "projectale.db"
    config.CLAUDE_LOGS_DIR = base / "logs"
    return project


def start(base: Path, record: bool = False) -> Path:
    """prepare(), then answer from the recordings, or with record=True ask the model and save."""
    project = prepare(base)
    if record:
        os.environ.pop("PROJECTALE_REPLAY", None)
        os.environ["PROJECTALE_RECORD"] = str(answers_file())
    else:
        os.environ["PROJECTALE_REPLAY"] = str(answers_file())
    return project
