"""The person's profile: for each technology, a level, what they know and what they mix up.

It measures the person, never the code the AI wrote: everything in it comes from their answers. The
person can change it, in the file (`profile.json` next to the database) or on the Knowledge page.
Questions about technologies are made from this file, without any code of the project.
"""
import json
import os
import random
import tempfile
from pathlib import Path

from projectale import sources
from projectale.i18n import t
from projectale.redact import redact
from projectale.technologies import (
    BROAD,
    DIFFICULTIES,
    PROGRAMS,
    SUBJECTS,
    difficulties,
    next_level,
    start_level,
)

KEPT = 20     # concepts in each list of a technology; the oldest go first
BATCH = 5     # questions made in one request
PER_LEVEL = 2  # of them, about one technology on one level: two right answers change the level
SCORES = {"good": 1, "missed": 0}  # a guess or a partly right answer shows neither


class ProfileError(Exception):
    """The file cannot be read. The person may have edited it, so it is never overwritten."""


def path(folder: Path) -> Path:
    return folder / "profile.json"


def load(folder: Path) -> dict | None:
    """The profile, or None if there is none yet."""
    file = path(folder)
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig"))  # Notepad may add a BOM
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as error:
        raise ProfileError(t("profile_broken", file=file, line=error.lineno))
    except (OSError, UnicodeDecodeError) as error:
        raise ProfileError(t("profile_unreadable", file=file, error=error))
    known = data.get("technologies") if isinstance(data, dict) else None
    if not isinstance(known, dict):
        raise ProfileError(t("profile_no_technologies", file=file))
    for name, entry in known.items():
        if not isinstance(entry, dict) or entry.get("level") not in DIFFICULTIES:
            raise ProfileError(t("profile_bad_level", file=file, name=name))
        for key in ("knows", "gaps"):
            concepts = entry.get(key, [])
            if not isinstance(concepts, list) or not all(isinstance(c, str) for c in concepts):
                raise ProfileError(t("profile_bad_list", file=file, name=name, field=key))
        entry.pop("note", None)  # the model wrote these three in older versions
    chosen = data.get("programs", [])
    if not isinstance(chosen, list) or not all(isinstance(p, str) for p in chosen):
        raise ProfileError(t("profile_bad_programs", file=file))
    data.pop("style", None)
    data.pop("goal", None)
    return data


def save(folder: Path, profile: dict):
    """Written aside and moved over, so a crash never leaves half a file."""
    handle, name = tempfile.mkstemp(dir=folder, prefix="profile", suffix=".tmp")  # mode 600
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump(profile, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(name, path(folder))
    except BaseException:
        os.unlink(name)
        raise


def _same(name: str) -> str:
    """One name for a concept: a topic may stand in the lists under two of its names."""
    topic = sources.find(name)
    return topic.name if topic else name.casefold()


def _learn(entry: dict, concept: str, score: float):
    """Put a concept where its latest sure answer says."""
    if not concept or score not in (0, 1):
        return
    for key in ("knows", "gaps"):
        entry[key] = [c for c in entry.get(key, []) if _same(c) != _same(concept)]
    key = "knows" if score else "gaps"
    entry[key] = [*entry[key], concept][-KEPT:]


def update(folder: Path, names: list[str], answers: list[tuple[str, str]],
           concepts: list[tuple[str, str, float]]) -> dict:
    """The profile with these technologies in it, made if there is none. A technology without lists
    (a new one, or from an older version) gets them from the answers given so far.
    answers: (technology, verdict); concepts: (technology, concept, score); oldest first."""
    profile = load(folder) or {"technologies": {}}
    known, levels = profile["technologies"], difficulties(answers)
    changed = not path(folder).exists()
    start = start_level([verdict for _, verdict in answers])
    for name, entry in known.items():
        # "start": the first guess, until the person answers or sets the level by hand
        if entry.get("start") and (name in levels or start != "easy"):
            del entry["start"]
            entry["level"] = entry["level"] if name in levels else start
            changed = True
    for name in names:
        new = {"level": levels.get(name, start)}
        if name not in levels and start == "easy":
            new["start"] = True
        entry = known.setdefault(name, new)
        if "knows" not in entry:
            entry.update({"knows": [], "gaps": entry.get("gaps", [])})
            for technology, concept, score in concepts:
                if technology == name:
                    _learn(entry, concept, score)
            changed = True
    if changed:
        try:
            save(folder, profile)
        except OSError:
            pass  # e.g. open in an editor on Windows: used as it is now, saved the next time
    return profile


def answered(folder: Path, technology: str, concept: str, verdict: str,
             verdicts: list[str] | None = None) -> str | None:
    """Note what an answer shows. verdicts: all first answers about the technology, oldest first;
    without them the level stays. Returns the level before the answer."""
    try:
        profile = load(folder)
    except ProfileError:
        return None  # the answer itself is saved; the next question shows the error
    entry = profile["technologies"].get(technology) if profile else None
    if not entry:
        return None
    before, level = json.dumps(entry), entry["level"]
    if verdicts:
        entry["level"] = next_level(entry["level"], verdicts)
    if "knows" in entry:  # else update() reads this answer from the database too
        _learn(entry, concept, SCORES.get(verdict, 0.5))
    if json.dumps(entry) != before:
        try:
            save(folder, profile)
        except OSError:
            pass  # e.g. open in an editor on Windows; the answer still has to be saved
    return level


def forget(folder: Path, technology: str, concept: str, left: list[tuple[str, float]],
           moved: tuple[str, str] | None = None):
    """Take back what an answer to a wrong question showed.
    left: (concept, score) of the technology's other answers, oldest first. moved: the level before
    the answer and after it. A level that was changed since stays."""
    try:
        profile = load(folder)
    except ProfileError:
        return
    entry = profile["technologies"].get(technology) if profile else None
    if not entry:
        return
    if moved and entry["level"] == moved[1]:
        entry["level"] = moved[0]
    if concept and "knows" in entry:
        for key in ("knows", "gaps"):
            entry[key] = [c for c in entry.get(key, []) if _same(c) != _same(concept)]
        for name, score in left:
            if _same(name) == _same(concept):
                _learn(entry, name, score)
    try:
        save(folder, profile)
    except OSError:
        pass  # e.g. open in an editor on Windows: the next answers put it right


def programs(folder: Path) -> list[str]:
    """Programs the person said they use, such as Wireshark: no code of a project shows them."""
    profile = load(folder) or {}
    return [name for name in PROGRAMS if name in profile.get("programs", [])]


def change(folder: Path, data: dict) -> bool:
    """Save the levels and the programs the person set on the Knowledge page. False if they make no
    sense."""
    profile, levels, chosen = load(folder), data.get("levels"), data.get("programs", [])
    if (not profile or not isinstance(levels, dict)
            or not isinstance(chosen, list) or not all(name in PROGRAMS for name in chosen)
            or not all(name in profile["technologies"] and level in DIFFICULTIES
                       for name, level in levels.items())):
        return False
    for name, level in levels.items():
        entry = profile["technologies"][name]
        if entry["level"] != level:
            entry.pop("start", None)
        entry["level"] = level
    if "programs" in data:
        profile["programs"] = [name for name in PROGRAMS if name in chosen]
        for name in chosen:  # its level can be set from now on
            profile["technologies"].setdefault(name, {"level": "easy", "start": True})
    save(folder, profile)
    return True


def plan(profile: dict, here: list[str], others: list[str],
         ready: dict[tuple[str, str], int], climbing: set[str] = frozenset(),
         room: int = BATCH) -> list[tuple[str, str]]:
    """What the next request asks for: (technology, level) of each question. The file at hand goes
    first. Room left over goes to the next level, which is where right answers lead.
    ready: how many questions are waiting already. climbing: technologies where one right answer
    is enough for the next level."""
    def mixed(names):  # libraries first
        return sorted(random.sample(names, len(names)), key=lambda name: name in BROAD)

    order = [*mixed(here), *mixed([name for name in others if name not in here])]
    wanted = []
    for up in (0, 1):
        for name in order:
            step = DIFFICULTIES.index(profile["technologies"][name]["level"]) + up
            if step < len(DIFFICULTIES):
                slot = (name, DIFFICULTIES[step])
                enough = 1 if name in SUBJECTS or name in climbing else PER_LEVEL
                wanted += [slot] * max(0, enough - ready.get(slot, 0))
    # With one or two technologies there is room left: a request with fewer questions costs nearly
    # as much, and the next one would come sooner.
    for name in order:
        slot = (name, profile["technologies"][name]["level"])
        if name not in SUBJECTS:
            have = ready.get(slot, 0) + wanted.count(slot)
            wanted += [slot] * max(0, PER_LEVEL - have)
    first, rest = wanted[:room], wanted[room:]
    # Three libraries take every place, and system design would never come up.
    left_out = [slot for slot in rest if slot[0] in SUBJECTS]
    if left_out and not any(name in SUBJECTS for name, _ in first):
        first[-1] = left_out[0]
    return first


def for_model(profile: dict, names: list[str]) -> str:
    """The part of the profile a request needs."""
    return redact(json.dumps({
        name: {"level": entry["level"], **{key: [c[:60] for c in entry.get(key, [])[-KEPT:]]
                                           for key in ("knows", "gaps")}}
        for name, entry in profile["technologies"].items() if name in names},
        ensure_ascii=False, indent=1))
