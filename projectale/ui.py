"""Readable terminal output: wrapped text, separators and a little color."""
import os
import shutil
import sys
import textwrap

BOLD, DIM, GREEN, RED, CYAN = "1", "2", "32", "31", "36"


def color(text: str, code: str) -> str:
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return text
    if os.name == "nt":
        os.system("")  # switches on color codes in the Windows console
    return f"\033[{code}m{text}\033[0m"


def width() -> int:
    return min(shutil.get_terminal_size().columns, 80) - 2


def wrap(text: str, indent: str = "  ") -> str:
    return textwrap.fill(" ".join(text.split()), width(), initial_indent=indent, subsequent_indent=indent)


def short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def header(title: str, note: str = "") -> str:
    return "\n" + color("─" * width(), DIM) + "\n  " + color(title, BOLD) + "  " + color(note, DIM)
