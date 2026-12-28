"""Asking once per project before its sessions or code are sent to the model."""
from datetime import datetime, timezone
from pathlib import Path

from projectale import review
from projectale.i18n import t
from projectale.storage import Storage


def needed(db: Storage, project: str) -> bool:
    return not db.is_allowed(project)


def give(db: Storage, project: str):
    db.allow(project, datetime.now(timezone.utc).isoformat(timespec="seconds"))
    review.follow(db, Path(project).resolve())


def title(project: str) -> str:
    return t("consent_title", name=Path(project).name or project)
