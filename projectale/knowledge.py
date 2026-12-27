"""What the person knows: mastery per concept from their answers, and what belongs together."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from projectale import sources

LEVELS = ("weak", "learning", "strong")
RECENT = 5  # mastery is the mean of the latest answers: what you knew a month ago matters less
# Known well needs right answers this far apart: remembered, not just seen
RECALL = timedelta(days=3)


@dataclass
class Concept:
    name: str
    area: str
    scores: list[float] = field(default_factory=list)  # oldest first, 0..1
    times: list[str] = field(default_factory=list)     # when each score was given
    last: str = ""                                     # when it was last answered
    files: dict = field(default_factory=dict)          # (project, file) -> last answered there
    value: float = 0.0
    level: str = "weak"


def _moment(stamp: str) -> datetime:
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def mastery(scores: list[float], times: list[str]) -> tuple[float, str]:
    """(mean of the latest RECENT scores, level). times: when each score was given, ISO.

    Below 0.5 is weak, below 0.8 learning, else strong. Right answers right after each other
    can be luck or short memory, so strong also needs two right answers at least RECALL apart:
    the idea was remembered days later.
    """
    recent = scores[-RECENT:]
    value = sum(recent) / len(recent)
    right = [_moment(at) for score, at in zip(scores, times) if score == 1]
    recalled = len(right) >= 2 and right[-1] - right[0] >= RECALL
    level = "weak" if value < 0.5 else "learning" if value < 0.8 or not recalled else "strong"
    return value, level


def concepts(rows) -> list[Concept]:
    """From Storage.knowledge() rows, weakest first. Names that differ only in case are one concept;
    the latest spelling and area win. All names of a topic in sources.json are one concept too, and
    the same word in another language, such as closures in Go, is a concept of its own."""
    found: dict[tuple[bool, str], Concept] = {}
    for name, area, project, file, answered_at, score in rows:
        name, area = name.strip(), area.strip()
        if not name:
            continue
        topic = sources.find(name, area)
        if topic:
            name, area = topic.name, topic.area
        c = found.setdefault((topic is not None, name.casefold()), Concept(name, area))
        c.name, c.area = name, area
        c.scores.append(score)
        c.times.append(answered_at)
        c.last = answered_at
        c.files.pop((project, file), None)
        c.files[(project, file)] = answered_at  # the latest stays last
    for c in found.values():
        c.value, c.level = mastery(c.scores, c.times)
    return sorted(found.values(), key=lambda c: (LEVELS.index(c.level), c.value, c.name.casefold()))


def progress(items: list[Concept], technology: str) -> tuple[int, int, int] | None:
    """(topics known well, topics asked about, all topics) of a technology; None without a list."""
    names = [topic.name for topic in sources.of(technology)]
    levels = {c.name: c.level for c in items if sources.find(c.name, c.area)}
    asked = [levels[name] for name in names if name in levels]
    return (asked.count("strong"), len(asked), len(names)) if names else None


def links(items: list[Concept]) -> list[tuple[int, int]]:
    """Pairs of positions in items: concepts asked about in the same file, one after another with
    those of one area side by side. Every pair would make a gray disc of a big file."""
    by_file: dict = {}
    for number in sorted(range(len(items)), key=lambda n: (items[n].area.casefold(),
                                                           items[n].name.casefold())):
        for place in items[number].files:
            by_file.setdefault(place, []).append(number)
    return sorted({tuple(sorted(pair)) for together in by_file.values()
                   for pair in zip(together, together[1:])})


def path(items: list[Concept]) -> dict[int, int]:
    """Position -> position of the concept of the same area it follows on the map: the first one
    asked about in the same file, else the one asked about just before it. For concepts that are no
    topic of sources.json: a topic follows what it builds on."""
    result = {}
    met: dict[str, list[int]] = {}
    for number in sorted(range(len(items)), key=lambda n: (items[n].times[0], n)):
        earlier = met.setdefault(items[number].area.casefold(), [])
        if earlier:
            result[number] = next((n for n in earlier if items[n].files.keys()
                                   & items[number].files.keys()), earlier[-1])
        earlier.append(number)
    return result
