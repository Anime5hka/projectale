"""What the person knows: mastery per concept from their answers, and a fixed layout for the graph."""
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

LEVELS = ("weak", "learning", "strong")
RECENT = 5  # mastery is the mean of the latest answers: what you knew a month ago matters less
RECALL = timedelta(days=3)  # known well needs right answers this far apart: remembered, not just seen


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
    x: float = 0.0
    y: float = 0.0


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
    the latest spelling and area win."""
    found: dict[str, Concept] = {}
    for name, area, project, file, answered_at, score in rows:
        name, area = name.strip(), area.strip()
        if not name:
            continue
        c = found.setdefault(name.casefold(), Concept(name, area))
        c.name, c.area = name, area
        c.scores.append(score)
        c.times.append(answered_at)
        c.last = answered_at
        c.files.pop((project, file), None)
        c.files[(project, file)] = answered_at  # the latest stays last
    for c in found.values():
        c.value, c.level = mastery(c.scores, c.times)
    return sorted(found.values(), key=lambda c: (LEVELS.index(c.level), c.value, c.name.casefold()))


def areas(items: list[Concept]) -> dict[str, list[Concept]]:
    """area name -> its concepts, in a fixed order (alphabetical) so the layout does not jump."""
    groups: dict[str, list[Concept]] = {}
    for c in sorted(items, key=lambda c: c.name.casefold()):
        groups.setdefault(c.area.casefold(), []).append(c)
    result = {}
    for _, group in sorted(groups.items()):
        for c in group:  # one spelling per area, so every concept finds its hub
            c.area = group[0].area
        result[group[0].area] = group
    return result


def ring(count: int) -> float:
    """Radius of the circle of concepts around their area: room for about 34 px per node."""
    return max(90.0, count * 34 / (2 * math.pi))


FAN = 5      # up to this many concepts fan out away from the middle; more fill the whole circle
LABEL = 170  # room for a concept's name (about 22 characters) outside a full circle


def reach(count: int) -> float:
    """How far an area's cluster reaches from its hub. A full circle's names point every way,
    neighbours included; a fan's names point away from the middle."""
    return ring(count) + (LABEL if count > FAN else 0)


def layout(groups: dict[str, list[Concept]]) -> dict[str, tuple[float, float]]:
    """Areas on a big circle, each area's concepts on a small circle around it, the first one
    pointing away from the middle. Bigger areas get a bigger share of the big circle.
    Sets x, y of every concept; returns area -> (x, y)."""
    names = list(groups)
    rings = [ring(len(groups[a])) for a in names]
    reaches = [reach(len(groups[a])) for a in names]
    shares = [2 * r + 60 for r in reaches]
    total = sum(shares)
    angles = [-math.pi / 2 + 2 * math.pi * (sum(shares[:n]) + (shares[n] - shares[0]) / 2) / total
              for n in range(len(names))]
    big = 0.0
    for n in range(len(names) if len(names) > 1 else 0):  # neighbouring clusters must not overlap
        m = (n + 1) % len(names)
        apart = 2 * math.pi * (shares[n] + shares[m]) / 2 / total
        big = max(big, (reaches[n] + reaches[m] + 60) / (2 * math.sin(apart / 2)))
    hubs = {}
    for area, r, angle in zip(names, rings, angles):
        hx, hy = big * math.cos(angle), big * math.sin(angle)
        hubs[area] = (hx, hy)
        items = groups[area]
        step = 2 * math.pi / max(len(items), FAN if big else 1)
        for index, c in enumerate(items):
            a = angle + step * (index - (len(items) - 1) / 2)
            c.x, c.y = hx + r * math.cos(a), hy + r * math.sin(a)
    return hubs
