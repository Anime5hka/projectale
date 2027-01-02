"""The topics worth knowing in each technology, and where to read about them (`sources.json`).

The model knows these technologies, but left alone it forgets whole parts of them. So the topics
come from the contents of good open repositories, put together by hand: only their names, how they
build on each other and links. No text of the repositories is copied, and nothing is downloaded.
"""
import json
import random
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from projectale import i18n
from projectale.technologies import DIFFICULTIES

# Where one name means different things.
LANGUAGE_AREAS = ("Python", "JavaScript", "Go", "Rust", "Java", "C#", "C++", "C")


@dataclass(frozen=True)
class Topic:
    name: str   # the concept its questions are saved under
    ru: str
    level: str  # the first level it is asked on
    area: str
    subject: str
    source: str     # name of the repository or its site
    links: tuple[str, str]  # English, Russian (the English one if it is not translated)
    after: tuple[str, ...] = ()  # names of the topics it builds on
    also: tuple[str, ...] = ()   # other names the model gave it

    @property
    def link(self) -> str:
        return self.links[i18n.LANG == "ru"]


@cache
def near() -> dict[str, tuple[str, ...]]:
    """Topics of two technologies that meet in practice, such as closures and the state of React.
    Only the map shows them: what to ask next goes by what a topic builds on."""
    found: dict[str, tuple[str, ...]] = {}
    for a, b in _data()["near"]:
        found[a] = (*found.get(a, ()), b)
        found[b] = (*found.get(b, ()), a)
    return found


def _link(template: str, at: str) -> str:
    page, mark, part = at.partition("#")
    return template.format(page) + mark + part


@cache
def _data() -> dict:
    return json.loads(Path(__file__).with_name("sources.json").read_text(encoding="utf-8"))


@cache
def topics() -> dict[str, Topic]:
    """Every topic by its name, in the order of learning within a subject."""
    found = {}
    for subject, entry in _data()["subjects"].items():
        for t in entry["topics"]:
            source = _data()["sources"][t["source"]]
            english = _link(source["url"], t["at"])
            russian = "" if t.get("only_en") else source.get("ru", "")
            found[t["name"]] = Topic(
                t["name"], t["ru"], t["level"], entry["area"], subject, source["name"],
                (english, _link(russian, t["at"]) if russian else english),
                tuple(t.get("after", ())), tuple(t.get("also", ())))
    return found


def directions() -> dict[str, tuple[str, ...]]:
    """What people learn the technologies for, such as DevOps, and which ones each of them takes.
    One technology can be in several. Only the pages that show the whole list use them."""
    return {name: tuple(entry["subjects"]) for name, entry in _data()["directions"].items()}


def direction(name: str) -> str:
    """A direction's name in the interface language."""
    return _data()["directions"][name]["ru"] if i18n.LANG == "ru" else name


@cache
def own(subject: str) -> tuple[Topic, ...]:
    """The topics of one subject, without those it shares with others."""
    return tuple(t for t in topics().values() if t.subject == subject)


@cache
def _names() -> dict[str, tuple[Topic, ...]]:
    found: dict[str, tuple[Topic, ...]] = {}
    for topic in topics().values():
        for name in {n.casefold() for n in (topic.name, *topic.also)}:
            found[name] = (*found.get(name, ()), topic)
    return found


def find(concept: str, area: str = "") -> Topic | None:
    """The topic of a concept, by any of its names. The same word in two languages ("closures") is
    told apart by the area; if that does not help, there is no topic rather than a wrong one."""
    same = _names().get(concept.strip().casefold(), ())
    here = [t for t in same if t.area == area]
    if here:
        return here[0]
    # A word of JavaScript is never a topic of Python, whatever its name.
    fits = [t for t in same if not {area, t.area} <= {*LANGUAGE_AREAS}]
    return fits[0] if len(fits) == 1 else None


@cache
def of(technology: str) -> tuple[Topic, ...]:
    """The topics of a technology, with the ones it shares with others: SQL for PostgreSQL."""
    fits = {name for name, entry in _data()["subjects"].items()
            if technology == name or technology in entry.get("for", ())}
    return tuple(t for t in topics().values() if t.subject in fits)


def with_subjects(technologies: list[str]) -> list[str]:
    """The technologies of a file with the subjects they bring, which no import shows: a server or
    a database brings system design. A subject goes after the libraries, before the language."""
    brought = [name for name, entry in _data()["subjects"].items()
               if name not in technologies and set(entry.get("with", ())) & set(technologies)]
    return [*technologies[:-1], *brought, *technologies[-1:]]


def next_topics(technology: str, level: str, touched: set[str], count: int) -> list[Topic]:
    """What to ask next, up to count topics nobody asked about yet. Topics of this level come first,
    then easier ones, then harder ones; among them, those that build on nothing still ahead. What is
    easier than this level counts as known. Two subjects of one technology take turns.
    touched: names of topics, exactly as in sources.json."""
    here = DIFFICULTIES.index(level)
    left = [t for t in of(technology) if t.name not in touched]
    turn = {t.name: sum(x.subject == t.subject for x in left[:n]) for n, t in enumerate(left)}

    def order(topic: Topic):
        step = DIFFICULTIES.index(topic.level) - here
        ready = all(name in touched or DIFFICULTIES.index(topics()[name].level) < here
                    for name in topic.after)
        return step > 0, abs(step), not ready, turn[topic.name]

    return sorted(left, key=order)[:count]


def touched(asked) -> set[str]:
    """Names of the topics among these (concept, area) pairs."""
    return {topic.name for concept, area in asked if (topic := find(concept, area))}


def assign(wanted: list[tuple[str, str]], gaps: dict[str, list[str]],
           done: set[str]) -> list[Topic | None]:
    """The topic of every question of a request. None leaves the choice to the model: where the list
    has no topics left or none at all, and for one question of a technology with gaps, so that
    a gap comes up again. With one question for such a technology, it is one or the other."""
    done, result = set(done), []
    names = [technology for technology, _ in wanted]
    for number, (technology, level) in enumerate(wanted):
        first = technology not in names[:number]
        repeat = first and gaps.get(technology) and (
            names.count(technology) > 1 or random.random() < 0.5)
        found = [] if repeat else next_topics(technology, level, done, 1)
        result.append(found[0] if found else None)
        done.update(topic.name for topic in found)
    return result


def ahead(levels: dict[str, str], done: set[str]) -> list[Topic]:
    """What stands on the map before it was asked about: the topics of these technologies up to one
    level above the person's, so that the map shows the way and not everything there is."""
    found = {}
    for technology in with_subjects(list(levels)):
        reach = DIFFICULTIES.index(levels.get(technology, "easy")) + 1
        found.update((t.name, t) for t in of(technology)
                     if t.name not in done and DIFFICULTIES.index(t.level) <= reach)
    return [t for t in topics().values() if t.name in found]


def title(concept: str, area: str = "") -> str:
    """The concept's name in the interface language."""
    topic = find(concept, area) if i18n.LANG == "ru" else None
    return topic.ru if topic else i18n.concept(concept)


def read(card: dict) -> dict:
    """Where to read about a question's concept: {"name", "url"}, or {} if no source has it."""
    topic = find(card.get("concept") or "", card.get("area") or "")
    return {"name": topic.source, "url": topic.link} if topic else {}
