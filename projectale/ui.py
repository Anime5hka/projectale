"""Terminal look: boxes, bullets, color and a spinner. No third-party libraries."""
import itertools
import os
import shutil
import sys
import textwrap
import threading
import time
from contextlib import contextmanager

from projectale import i18n

BOLD, DIM, GREEN, RED, YELLOW = "1", "2", "38;5;78", "38;5;203", "38;5;221"
ACCENT = "38;5;80"  # teal, the same accent as the dashboard

FANCY = {"tl": "╭", "tr": "╮", "bl": "╰", "br": "╯", "h": "─", "v": "│",
         "dot": "●", "sub": "└", "ok": "✓", "no": "✗", "prompt": "›", "spin": "·∙●∙", "enter": "↵"}
PLAIN = {"tl": "+", "tr": "+", "bl": "+", "br": "+", "h": "-", "v": "|",
         "dot": "*", "sub": "\\", "ok": "+", "no": "x", "prompt": ">", "spin": "|/-\\",
         "enter": ">"}


def sym(name: str) -> str:
    """Pretty symbols, or plain ones if the console cannot show them."""
    try:
        "".join(FANCY.values()).encode(sys.stdout.encoding or "ascii")
    except (UnicodeEncodeError, LookupError):
        return PLAIN[name]
    return FANCY[name]


def color(text: str, code: str) -> str:
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return text
    if os.name == "nt":
        os.system("")  # switches on color codes in the Windows console
    return f"\033[{code}m{text}\033[0m"


def width() -> int:
    return max(40, min(shutil.get_terminal_size().columns, 84) - 2)


def short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def wrap(text: str, indent: str = "  ", first: str | None = None) -> str:
    return textwrap.fill(" ".join(text.split()), width(),
                         initial_indent=indent if first is None else first,
                         subsequent_indent=indent)


def box(lines: list[tuple[str, str]], accent: str = ACCENT) -> str:
    """A rounded box. Each line is (text, color code or "")."""
    inner = width() - 4
    out = [color(sym("tl") + sym("h") * (inner + 2) + sym("tr"), accent)]
    for text, code in lines:
        for part in textwrap.wrap(text, inner) or [""]:
            body = part.ljust(inner)
            out.append(color(sym("v"), accent) + " " + (color(body, code) if code else body)
                       + " " + color(sym("v"), accent))
    out.append(color(sym("bl") + sym("h") * (inner + 2) + sym("br"), accent))
    return "\n".join(out)


def bullet(title: str, note: str = "", accent: str = ACCENT) -> str:
    line = "\n" + color(sym("dot"), accent) + " " + color(title, BOLD)
    return line + ("  " + color(note, DIM) if note else "")


def under(text: str, code: str = "") -> str:
    """A block hanging below a bullet."""
    body = wrap(text, indent="    ", first="  " + sym("sub") + " ")
    return color(body, code) if code else body


def quote(text: str) -> str:
    """A suggested prompt, set apart by a bar in the accent color."""
    bar = "    " + color(sym("v"), ACCENT) + " "
    lines = textwrap.wrap(" ".join(text.split()), width() - 6)
    return "\n".join(bar + line for line in lines)


def code(text: str) -> str:
    """Lines of code, kept as written (only cut at the window's edge)."""
    bar = "    " + color(sym("v"), ACCENT) + " "
    return "\n".join(bar + line[:width() - 6] for line in text.splitlines())


def success(text: str) -> str:
    return color(wrap(text, indent="    ", first=f"  {sym('ok')} "), GREEN)


def failure(text: str) -> str:
    return color(f"  {sym('no')} {text}", RED)


def ask(hint: str = "") -> str:
    if hint:
        print("\n  " + color(hint, DIM))
    return input(color(f"  {sym('prompt')} ", ACCENT)).strip()


@contextmanager
def spinner(text: str):
    """Show that something is happening while a model answers."""
    if not sys.stdout.isatty():
        print(f"  {text}…", flush=True)
        yield
        return
    done = threading.Event()
    start = time.monotonic()

    def spin():
        for frame in itertools.cycle(sym("spin")):
            seconds = int(time.monotonic() - start)
            # Seconds after a short while, so a long wait does not look frozen.
            clock = f"  {seconds} {'с' if i18n.LANG == 'ru' else 's'}" if seconds >= 3 else ""
            sys.stdout.write("\r  " + color(frame, ACCENT) + " " + color(text + "…" + clock, DIM))
            sys.stdout.flush()
            if done.wait(0.18):
                break

    thread = threading.Thread(target=spin, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join()
        sys.stdout.write("\r" + " " * (len(text) + 16) + "\r")
