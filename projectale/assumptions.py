"""What a person's tasks leave unsaid, read from Claude's plan blocks.

With `/projectale plan on` Claude starts its reply to a task with a block whose "I'm assuming:"
line ("Предполагаю:" in Russian) names what the message did not say. Those lines are already in
the session logs, so they are sorted here by simple keyword rules: no model is asked.
"""
import re
from collections import Counter

from projectale.models import Session

# The labels of the block, as hooks/register.tsx asks Claude to write them, in bold.
UNDERSTOOD = ("how i understood it", "понял так")
ASSUMING = ("i'm assuming", "предполагаю", "not said", "не сказано")
OTHER_LABELS = ("i will", "i'll check", "сделаю", "проверю")
_NAMES = "|".join(re.escape(name).replace("'", "['’]")
                  for name in UNDERSTOOD + ASSUMING + OTHER_LABELS)
# "**I'm assuming:**", "**I'm assuming**:", and "**Сделаю** (всё в `habits.py`):"
# with a note before the colon.
LABEL = re.compile(rf"^[ \t]*\*\*({_NAMES})(?::\*\*|\*\*[^\n:]{{0,60}}:)",
                   re.IGNORECASE | re.MULTILINE)

# "nothing, it is all said" and «ничего, всё сказано», with or without the rest.
NOTHING = re.compile(r"^(nothing|none|ничего|нет)\b[\s,.:;!—–-]*"
                     r"((it is|it's|everything is|all is)?\s*(all\s*)?(said|stated|clear)"
                     r"|(все|всё)\s*(сказано|указано|ясно|понятно))?[\s.!]*$")
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")

# Kinds of assumption, in the order they are tried: an item belongs to the first that matches.
# Each points to the practice that would have said it in the task.
BUCKETS = {
    "edge": ("test-edge-cases", (
        r"\bempty\b", r"\bmissing\b", r"\bno (recorded )?(entries|data|check-ins|records|items)\b",
        r"\berror", r"\binvalid\b", r"\bfail", r"\bcrash", r"\braise", r"\bduplicat",
        r"\b(does|do)(n't| not) exist", r"\bnon-?existent", r"\bgaps?\b", r"\boverwrit",
        r"\bexit code", r"\bzero\b", r"\b(show|shows|of) 0\b", r"\bwarn", r"\bbroken\b",
        r"\bпуст", r"\bошибк", r"\bне существ", r"\bнесуществ", r"\bповтор", r"\bнул", r"\bпропуск",
        r"\bнекоррект", r"\bотсутств", r"\bперезапис", r"\bкодом \d", r"\bбез отмет", r"\bсбо[йя]",
        r"\bупад", r"\bпадае", r"\bпредупрежд")),
    "scope": ("limit-the-scope", (
        r"\buntouched\b", r"\bstays?\b", r"\bunchanged\b",
        r"\b(do|does|will)(n't| not) (change|touch)", r"\bwon['’]t (change|touch)",
        r"\bnot (be )?(touched|changed)\b",
        r"\bnothing else\b", r"\bkeeps?\b", r"\bdependenc", r"\brest of\b", r"\bexisting\b",
        r"\bfor now\b", r"\brewrite", r"\bas it is\b", r"\bsame (style|way)\b",
        r"\bне трога", r"\bне меня", r"\bне изменя", r"\bне чищ", r"\bне удаля", r"\bостальн",
        r"\bсуществующ", r"\bоста[её]тся\b", r"\bостаются\b", r"\bзависимост", r"\bпока\b",
        r"\bв том же стиле", r"\bкак есть\b")),
    "check": ("give-a-check", (
        r"\btest", r"\bverif",
        r"\bтест", r"\bпровер")),
    "format": ("describe-the-result", (
        r"\bformat", r"\bjson\b", r"\bcsv\b", r"\bxml\b", r"\bya?ml\b", r"\bmarkdown\b",
        r"\boutput", r"\bnamed\b", r"\bfile ?name", r"\bprints?\b", r"\bshows?\b", r"\bdisplay",
        r"\bcolumns?\b", r"\bencoding", r"\bmessage", r"\bcalled\b", r"\bpath\b",
        r"\bформат", r"\bвывод", r"\bпоказ", r"\bназв", r"\bимя\b", r"\bимени\b", r"\bкодировк",
        r"\bстолб", r"\bсообщени", r"\bпуть\b", r"\bпути\b")),
    "size": ("say-the-scope", (
        r"\ball\b", r"\bevery", r"\bonly\b", r"\bfull\b", r"\bwhole\b", r"\blimit", r"\bhow many\b",
        r"\bnumber of\b", r"\bhistory\b", r"\bjust the\b", r"\bat most\b", r"\bup to \d",
        r"\bminimal", r"\bsmallest\b", r"\bas few\b",
        r"\bвсе\b", r"\bвсю\b", r"\bвсех\b", r"\bвесь\b", r"\bкажд", r"\bтолько\b", r"\bполн",
        r"\bистори", r"\bсколько\b", r"\bлимит", r"\bограничен", r"\bцеликом\b", r"\bне больше\b",
        r"\bминимальн")),
    "other": ("specific-prompt", ()),
}
_RULES = {kind: re.compile("|".join(words)) for kind, (_, words) in BUCKETS.items() if words}


def _plain(text: str) -> str:
    return text.lower().replace("ё", "е").replace("’", "'")


def assumed(text: str) -> str | None:
    """The text after "I'm assuming:" in a plan block, up to the next label or blank line.
    None when the message has no plan block or the block has no such line."""
    labels = list(LABEL.finditer(text))
    if not any(_plain(m.group(1)) in UNDERSTOOD for m in labels):
        return None
    for number, label in enumerate(labels):
        if _plain(label.group(1)) in ASSUMING:
            end = labels[number + 1].start() if number + 1 < len(labels) else len(text)
            return re.split(r"\n[ \t]*\n", text[label.end():end].strip(), maxsplit=1)[0].strip()
    return None


def is_nothing(text: str) -> bool:
    """Claude had nothing to assume: "nothing, it is all said"."""
    return bool(NOTHING.match(_plain(re.sub(r"[*_`«»\"“”]", "", text)).strip()))


def items(text: str) -> list[str]:
    """One assumption per bullet; text without bullets is split into sentences and at semicolons."""
    found = []
    for line in text.replace("**", "").splitlines():
        if BULLET.match(line):
            found.append(BULLET.sub("", line))
        elif line.strip():
            found.extend(re.split(r"(?<=[.!?;])\s+", line.strip()))
    return [item.strip(" ;.") for item in found if item.strip(" ;.")]


def bucket(item: str) -> str:
    plain = _plain(item)
    return next((kind for kind, rule in _RULES.items() if rule.search(plain)), "other")


def kinds(text: str) -> set[str] | None:
    """The kinds of assumption in one assistant message.
    None without a plan block, empty for "nothing"."""
    part = assumed(text)
    if part is None:
        return None
    if not part or is_nothing(part):
        return set()
    return {bucket(item) for item in items(part)}


def unsaid(sessions: list[Session]) -> tuple[int, Counter]:
    """(plan blocks found, kind -> in how many of them Claude assumed something of that kind)."""
    blocks, counts = 0, Counter()
    for session in sessions:
        for message in session.messages:
            if message.role == "assistant" and message.kind == "text":
                found = kinds(message.text)
                if found is not None:
                    blocks += 1
                    counts.update(found)
    return blocks, counts
