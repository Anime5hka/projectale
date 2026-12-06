"""Asking once per project before its sessions or code are sent to the model."""
from pathlib import Path

from projectale.i18n import t
from projectale.storage import Storage


def needed(db: Storage, project: str) -> bool:
    return not db.is_allowed(project)


def title(project: str) -> str:
    return t("consent_title", name=Path(project).name or project)


def notice(project: str) -> str:
    return title(project) + "\n" + t("consent_text")
