"""Command line entry point: python -m projectale import"""
import sys

from projectale import config
from projectale.adapters import claude_code
from projectale.storage import Storage


def import_sessions() -> int:
    """Read every Claude Code log into the local database. Returns how many."""
    db = Storage(config.DB_PATH)
    count = 0
    for path in claude_code.find_logs(config.CLAUDE_LOGS_DIR):
        session = claude_code.parse_session(path)
        if session:
            db.save_session(session)
            count += 1
    db.close()
    return count


def main():
    if sys.argv[1:] != ["import"]:
        sys.exit("Usage: python -m projectale import")
    print(f"Imported {import_sessions()} sessions into {config.DB_PATH}")


if __name__ == "__main__":
    main()
