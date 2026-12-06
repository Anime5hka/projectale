"""What the person knows: mastery per concept from their answers, and a fixed layout for the graph."""
import math
from dataclasses import dataclass, field

LEVELS = ("weak", "learning", "strong")
RECENT = 5  # mastery is the mean of the latest answers: what you knew a month ago matters less


@dataclass
class Concept:
    name: str
    area: str
    scores: list[float] = field(default_factory=list)  # oldest first, 0..1
    last: str = ""                                     # when it was last answered
    files: dict = field(default_factory=dict)          # (project, file) -> last answered there
    value: float = 0.0
    level: str = "weak"
    x: float = 0.0
    y: float = 0.0


def mastery(scores: list[float]) -> tuple[float, str]:
    """(mean of the latest RECENT scores, level).

    Below 0.5 is weak, below 0.8 learning, else strong. One answer can be luck,
    so a single right answer counts as learning at most: strong needs two or more.
    """
    recent = scores[-RECENT:]
    value = sum(recent) / len(recent)
    level = "weak" if value < 0.5 else "learning" if value < 0.8 or len(scores) < 2 else "strong"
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
        c.last = answered_at
        c.files.pop((project, file), None)
        c.files[(project, file)] = answered_at  # the latest stays last
    for c in found.values():
        c.value, c.level = mastery(c.scores)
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


def layout(groups: dict[str, list[Concept]]) -> dict[str, tuple[float, float]]:
    """Areas on a big circle, each area's concepts on a small circle around it, the first one
    pointing away from the middle. Sets x, y of every concept; returns area -> (x, y)."""
    names = list(groups)
    rings = [ring(len(groups[a])) for a in names]
    if len(names) == 1:
        big = 0.0
    else:  # neighbouring clusters must not overlap
        big = (2 * max(rings) + 60) / (2 * math.sin(math.pi / len(names)))
    hubs = {}
    for number, (area, r) in enumerate(zip(names, rings)):
        angle = -math.pi / 2 + 2 * math.pi * number / len(names)
        hx, hy = big * math.cos(angle), big * math.sin(angle)
        hubs[area] = (hx, hy)
        items = groups[area]
        # Up to five fan out away from the middle; more fill the whole circle.
        step = 2 * math.pi / max(len(items), 5 if big else 1)
        for index, c in enumerate(items):
            a = angle + step * (index - (len(items) - 1) / 2)
            c.x, c.y = hx + r * math.cos(a), hy + r * math.sin(a)
    return hubs
