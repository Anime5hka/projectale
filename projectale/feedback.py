"""What a person may send to the authors: built here, shown in full, sent only by them.

There is no server: the text goes into a GitHub issue that the person submits.
"""
import json
import platform
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from urllib.parse import urlencode

from projectale.redact import redact
from projectale.storage import Storage

ISSUES_URL = "https://github.com/Anime5hka/projectale/issues/new"
MAX_URL = 7000  # longer links are refused by GitHub


def release_version() -> str:
    """The plugin's version when run from the plugin, as most people do; else the installed
    package's."""
    manifest = Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json"
    try:
        return json.loads(manifest.read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        return version("projectale")
    except PackageNotFoundError:
        return "from source"


def build(db: Storage, comment: str, with_texts: bool) -> str:
    """Never contains session text, project names or paths, unless the person asks for finding
    texts."""
    release = release_version()
    ratings, notes = db.get_ratings(), db.get_notes()
    exercises = db.list_exercises()
    lines = ["## Projectale feedback",
             f"Version: {release}, system: {platform.system()}",
             f"Findings rated right: {sum(ratings.values())} of {len(ratings)}",
             f"Quiz answers understood: "
             f"{sum(e.verdict == 'good' for e in exercises)} of {len(exercises)}",
             "Asked again later, right: {} of {}".format(*db.repeat_score())]
    if comment:
        lines += ["", "### Comment", redact(comment)]
    if ratings:
        lines += ["", "### Rated findings"]
    reports = {}
    for key, right in ratings.items():
        session_id, index, technique = key
        note, choice = notes.get(key, ("", 0))
        line = f"- {technique}: {'right' if right else 'wrong'}"
        if choice:
            line += f", preferred version {choice}"
        if note:
            line += f". Comment: {redact(note)}"
        lines.append(line)
        if with_texts:
            if session_id not in reports:
                reports[session_id] = db.get_latest_report(session_id)
            for f in reports[session_id].findings if reports[session_id] else []:
                if (f.message_index, f.technique_id) == (index, technique):
                    lines += [f"  - {label}: {redact(' '.join(text.split()))}"
                              for label, text in (("Problem", f.problem), ("Version 1", f.advice),
                                                  ("Version 2", f.alternative)) if text]
    return "\n".join(lines) + "\n"


def issue_url(report: str) -> tuple[str, bool]:
    """(link, whether the text is already filled in)."""
    url = f"{ISSUES_URL}?{urlencode({'title': 'Feedback', 'body': report})}"
    if len(url) <= MAX_URL:
        return url, True
    return f"{ISSUES_URL}?{urlencode({'title': 'Feedback'})}", False
