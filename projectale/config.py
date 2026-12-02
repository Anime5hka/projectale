"""Where Projectale reads logs from and stores its data.

Every path can be overridden with an environment variable,
which also lets tests use a temporary folder.
"""
import os
from pathlib import Path

HOME = Path.home()

# Projectale's own data: the database lives here.
DATA_DIR = Path(os.environ.get("PROJECTALE_DATA_DIR", HOME / ".projectale"))
DB_PATH = DATA_DIR / "projectale.db"

# Where Claude Code keeps session logs (one .jsonl file per session).
CLAUDE_LOGS_DIR = Path(os.environ.get("PROJECTALE_CLAUDE_LOGS", HOME / ".claude" / "projects"))
