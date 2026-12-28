"""What a project is built with, and how hard the next question about each technology should be.

Technologies come from the imports of a file and the project's lists of dependencies. No model
call. Every technology has its own difficulty: somebody can be on hard questions about Python and
on easy ones about React.
"""
import json
import random
import re
from pathlib import Path

from projectale.redact import MAX_NOTEBOOK, NOTEBOOK, read_text

DIFFICULTIES = ("easy", "medium", "hard")
RAISE_AFTER = 2  # sure right answers in a row
START_AFTER = 3  # answers that show whether new technologies can start on medium
MAX_MANIFEST = 500_000  # bytes of a dependency list worth reading
FRAMEWORK_WEIGHT = 3  # a library comes up this much more often than the language itself

LANGUAGES = {
    ".py": "Python", NOTEBOOK: "Python", ".js": "JavaScript", ".jsx": "JavaScript",
    ".mjs": "JavaScript", ".cjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".mts": "TypeScript", ".cts": "TypeScript", ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin",
    ".go": "Go", ".rs": "Rust", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".cxx": "C++",
    ".hpp": "C++", ".cs": "C#", ".php": "PHP", ".rb": "Ruby", ".swift": "Swift", ".dart": "Dart",
    ".html": "HTML", ".css": "CSS", ".scss": "CSS", ".sass": "CSS", ".less": "CSS", ".sql": "SQL",
    ".sh": "Shell", ".bash": "Shell", ".ps1": "PowerShell", ".vue": "Vue", ".svelte": "Svelte",
    ".lua": "Lua", ".gd": "GDScript", ".r": "R"}
SCRIPTS = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte"}

# Import name -> what people call it. Other imports count when the project lists them as a
# dependency, under their own name.
PYTHON = {
    "fastapi": "FastAPI", "flask": "Flask", "django": "Django", "rest_framework": "Django",
    "sqlalchemy": "SQLAlchemy", "pydantic": "Pydantic", "sqlite3": "SQLite", "numpy": "NumPy",
    "pandas": "pandas", "matplotlib": "Matplotlib", "sklearn": "scikit-learn", "torch": "PyTorch",
    "tensorflow": "TensorFlow", "transformers": "Transformers", "streamlit": "Streamlit",
    "requests": "Requests", "httpx": "HTTPX", "aiohttp": "aiohttp", "aiogram": "aiogram",
    "telegram": "python-telegram-bot", "telebot": "pyTelegramBotAPI", "discord": "discord.py",
    "pygame": "pygame", "pytest": "pytest", "unittest": "unittest", "asyncio": "asyncio",
    "tkinter": "Tkinter", "bs4": "Beautiful Soup", "selenium": "Selenium", "redis": "Redis",
    "celery": "Celery", "psycopg2": "PostgreSQL", "psycopg": "PostgreSQL", "asyncpg": "PostgreSQL",
    "pymongo": "MongoDB", "cv2": "OpenCV", "PIL": "Pillow"}
NPM = {
    "react": "React", "react-dom": "React", "next": "Next.js", "vue": "Vue", "svelte": "Svelte",
    "@angular/core": "Angular", "express": "Express", "@nestjs/common": "NestJS",
    "react-native": "React Native", "expo": "Expo", "react-router-dom": "React Router",
    "react-router": "React Router", "redux": "Redux", "@reduxjs/toolkit": "Redux",
    "zustand": "Zustand", "@tanstack/react-query": "TanStack Query", "axios": "Axios",
    "zod": "Zod", "three": "Three.js", "d3": "D3", "socket.io": "Socket.IO",
    "socket.io-client": "Socket.IO", "mongoose": "MongoDB", "mongodb": "MongoDB",
    "pg": "PostgreSQL", "@prisma/client": "Prisma", "drizzle-orm": "Drizzle",
    "@supabase/supabase-js": "Supabase", "firebase": "Firebase", "vite": "Vite",
    "vitest": "Vitest", "jest": "Jest", "@jest/globals": "Jest", "electron": "Electron",
    "phaser": "Phaser", "telegraf": "Telegraf", "discord.js": "discord.js",
    "tailwindcss": "Tailwind CSS", "typescript": "TypeScript"}
# One function each: there is nothing to understand in them.
TRIFLES = {
    "clsx", "classnames", "tailwind-merge", "class-variance-authority", "dotenv", "uuid", "nanoid",
    "chalk", "ms", "slugify", "cross-env", "rimraf", "concurrently", "nodemon", "prettier",
    "lucide-react", "react-icons", "@heroicons/react", "tqdm", "colorama", "termcolor", "tabulate",
    "certifi", "six"}
NODE = {"fs", "path", "http", "https", "crypto", "os", "events", "stream", "child_process", "url"}
# Other languages name a library in the import itself.
OTHERS = {
    (".java", ".kt", ".kts"): {r"org\.springframework": "Spring", r"android[x]?\.": "Android",
                               r"androidx\.compose": "Jetpack Compose"},
    (".go",): {r"gin-gonic/gin": "Gin", r"labstack/echo": "Echo", r"gorm\.io": "GORM",
               r'"net/http"': "net/http"},
    (".rs",): {r"use tokio": "Tokio", r"use axum": "Axum", r"use actix_web": "Actix Web",
               r"use serde": "Serde"},
    (".cs",): {r"using UnityEngine": "Unity", r"using Microsoft\.AspNetCore": "ASP.NET Core",
               r"using Microsoft\.EntityFrameworkCore": "Entity Framework"},
    (".php",): {r"use Illuminate\\": "Laravel", r"use Symfony\\": "Symfony"},
    (".rb",): {r"ActiveRecord|ApplicationRecord|ApplicationController": "Rails"},
    (".swift",): {r"import SwiftUI": "SwiftUI", r"import UIKit": "UIKit"},
    (".dart",): {r"package:flutter/": "Flutter"},
    (".html",): {r"cdn\.tailwindcss\.com": "Tailwind CSS", r"bootstrap[\w.@/-]*\.css": "Bootstrap",
                 r"\bhx-(get|post|target)=": "htmx"},
    # Loaded with a <script> tag, a library is never imported: its global name says it is used.
    (".html", ".js"): {
        r"\bTHREE\.\w": "Three.js", r"\bnew Chart\(": "Chart.js", r"\bd3\.\w+\(": "D3",
        r"\bPhaser\.\w": "Phaser", r"\bL\.(map|tileLayer|marker)\(": "Leaflet",
        r"\bgsap\.\w+\(": "GSAP",
        # Not any $("..."): people name their own short querySelector so.
        r"\$\(document\)|\bjQuery\(|\$\.ajax\(|"
        r"\$\([^()\n]{1,200}\)\.(on|html|text|val|css|addClass|hide|show)\(": "jQuery",
        r"\bReactDOM\.\w": "React", r"\bVue\.createApp\b": "Vue",
        r"\bfunction setup\(\)\s?\{[^}]{0,300}\bcreateCanvas\(": "p5.js"},
    (".css",): {r"@tailwind |@import ['\"]tailwindcss": "Tailwind CSS"}}

PY_IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+(\w[\w.]*)[ \t]+import\b|import[ \t]+(\w[^\n#;]*))",
                       re.M)
# Written right in a page. A <script src="..."> has nothing inside; JSON in a script is data.
INLINE = {"JavaScript": re.compile(r"<script\b(?![^>]{0,300}json)[^>]{0,300}>\s{0,99}[^\s<]", re.I),
          "CSS": re.compile(r"<style\b[^>]{0,300}>\s{0,99}[^\s<]", re.I)}
JSX = re.compile(r"(?:\breturn\b|=>|\()\s{0,99}<[A-Za-z>]")
NEXT_FILES = {"page", "layout", "route", "loading", "error", "not-found", "template"}
JS_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\(\s*)['"]([^'"\n]+)['"]""")

DOCKER_FILES = ("Dockerfile", "compose.yaml", "compose.yml", "docker-compose.yml",
                "docker-compose.yaml")

def _read(path: Path) -> str:
    try:
        limit = MAX_NOTEBOOK if path.suffix.lower() == NOTEBOOK else MAX_MANIFEST
        if path.is_file() and path.stat().st_size <= limit:
            return read_text(path)
    except OSError:
        pass
    return ""


def _folders(path: Path, root: Path) -> list[Path]:
    """The file's folder and those above it, up to the project: a repo can hold several apps."""
    return [folder for folder in path.parents if folder.is_relative_to(root)]


def _npm_listed(path: Path, root: Path) -> set[str]:
    names = set()
    for folder in _folders(path, root):
        try:
            data = json.loads(_read(folder / "package.json") or "{}")
        except ValueError:
            continue
        for key in ("dependencies", "devDependencies"):
            listed = data.get(key) if isinstance(data, dict) else None
            names |= set(listed) if isinstance(listed, dict) else set()
    return names


def _python_listed(path: Path, root: Path) -> set[str]:
    names = set()
    for folder in _folders(path, root):
        names |= set(re.findall(r"^([A-Za-z][\w.-]*)", _read(folder / "requirements.txt"), re.M))
        # "fastapi>=0.100" in a list, or poetry's fastapi = "^0.100"
        names |= set(re.findall(r"""^\s*['"]?([A-Za-z][\w.-]*)""",
                                _read(folder / "pyproject.toml"), re.M))
        names |= set(re.findall(r"""[\[,]\s*['"]([A-Za-z][\w.-]*)""",
                                _read(folder / "pyproject.toml")))
    return {name.lower().replace("-", "_") for name in names}


def _python(path: Path, root: Path, code: str) -> list[str]:
    modules = []
    for source, plain in PY_IMPORT.findall(code):
        modules += [source] if source else [part.split()[0] for part in plain.split(",")
                                            if part.strip()]
    listed, found = _python_listed(path, root), []
    for module in dict.fromkeys(m.split(".")[0] for m in modules):
        own = any((folder / module).is_dir() or (folder / f"{module}.py").is_file()
                  for folder in _folders(path, root))
        if own:  # the project's own code, whatever it is called
            continue
        if module in PYTHON:
            found.append(PYTHON[module])
        elif module.lower() in listed and module not in TRIFLES:
            found.append(module)
    return found


def _scripts(path: Path, root: Path, code: str) -> list[str]:
    listed, found = _npm_listed(path, root), []
    for source in dict.fromkeys(JS_IMPORT.findall(code)):
        parts = source.split("/")
        package = "/".join(parts[:2]) if source.startswith("@") else parts[0]
        if package in NPM:
            found.append(NPM[package])
        elif source.startswith("node:") or package in NODE:
            found.append("Node.js")
        elif package in listed and package not in TRIFLES:
            found.append(package)
    # Never imported in the code that uses it. React needs no import for its tags since version 17,
    # and Next.js knows its files by name and folder.
    if "react" in listed and path.suffix.lower() in (".jsx", ".tsx", ".js") and (
            JSX.search(code) and re.search("</|/>", code)):
        found.append("React")
    if "next" in listed and (path.stem in NEXT_FILES and "app" in path.relative_to(root).parts
                             or "pages" in path.relative_to(root).parts[:-1]):
        found.append("Next.js")
    if "tailwindcss" in listed and re.search(r"\bclass(Name)?=", code):
        found.append("Tailwind CSS")
    return found


def _around(path: Path, root: Path) -> list[str]:
    """What the project is kept and started with. Only whether the files are there is looked at."""
    found = ["Git"] if (root / ".git").exists() else []
    if any((folder / name).is_file() for folder in _folders(path, root) for name in DOCKER_FILES):
        found.append("Docker")
    return found


# A header may belong to either language. C has none of this.
CPP_HEADER = re.compile(
    r"\bstd::|#include <\w+>|^\s*(?:class\s+(?:\w+\s+)?\w+\s*(?:[;{]|:[^;{]*\{)"
    r"|namespace\b[^;{]*\{|template\s*<|using\s+\w+\s*=|(?:public|private|protected)\s*:)", re.M)


def used_in(path: Path, root: Path) -> list[str]:
    """Technologies a file uses: its libraries first, then what the whole project uses, its language
    last."""
    code, suffix = _read(path), path.suffix.lower()
    found = []
    if suffix in (".py", NOTEBOOK):
        found = _python(path, root, code)
    elif suffix in SCRIPTS or suffix == ".html":
        found = _scripts(path, root, code)
    for suffixes, patterns in OTHERS.items():
        if suffix in suffixes:
            found += [name for pattern, name in patterns.items() if re.search(pattern, code)]
    if suffix == ".html":  # a whole app is often one page
        found += [name for name, pattern in INLINE.items() if pattern.search(code)]
    language = [LANGUAGES[suffix]] if suffix in LANGUAGES else []
    if suffix == ".h" and CPP_HEADER.search(code):
        language = ["C++"]
    if found or language or path.name in DOCKER_FILES:
        found += _around(path, root)
    return list(dict.fromkeys([*found, *language]))


# No line of the file shows them: sources.json adds the first two, _around the others.
SUBJECTS = ("System design", "Web security", "Git", "Docker")
BROAD = {*LANGUAGES.values(), *SUBJECTS}  # comes up less often than a library
# The others are named as in the project's list of dependencies: anything from a big framework to a
# tiny helper.
FRAMEWORKS = {*PYTHON.values(), *NPM.values(), "Node.js",
              *(name for names in OTHERS.values() for name in names.values())}
SUBJECT_GAP = 6  # questions after one on a subject before the next on the same
SUBJECTS_AFTER = 3  # the first questions are on the libraries and languages, if one is ready


def rested(names: list[str], last: list[str]) -> list[str]:
    """Without the subjects asked about lately. In a project with one or two technologies they
    would take every third question. The very first one is about the person's own code too.
    last: technologies of the questions so far, oldest first."""
    return [n for n in names if n not in SUBJECTS or last and n not in last[-SUBJECT_GAP:]]


def pick(names: list[str]) -> str:
    """One technology to ask about, "" if there is none."""
    if not names:
        return ""
    return random.choices(names, [0.5 if n in SUBJECTS else
                                  FRAMEWORK_WEIGHT if n in FRAMEWORKS - BROAD else 1
                                  for n in names])[0]


def climbing(verdicts: list[str]) -> bool:
    """Nothing but sure right answers so far: where the person's knowledge ends is still ahead."""
    return all(verdict == "good" for verdict in verdicts)


def next_level(level: str, verdicts: list[str]) -> str:
    """The level after the last of these answers. While all of them are right, each one goes a step
    up, so somebody who knows the technology is not kept on easy questions. After that two sure
    right answers in a row go one step up, a miss one step down. A guess or a partly right answer
    keeps it, but breaks the row."""
    step, row = DIFFICULTIES.index(level), 0
    for verdict in reversed(verdicts):
        if verdict != "good":
            break
        row += 1
    if row and (climbing(verdicts) or row % RAISE_AFTER == 0):
        step += 1
    elif verdicts and verdicts[-1] == "missed":
        step -= 1
    return DIFFICULTIES[min(max(step, 0), len(DIFFICULTIES) - 1)]


def start_level(verdicts: list[str]) -> str:
    """The level of a technology nobody was asked about yet. Somebody who knew nearly everything so
    far does not go through the first questions of each new one.
    verdicts: all first answers, in every technology."""
    known = sum(verdict == "good" for verdict in verdicts)
    return "medium" if len(verdicts) >= START_AFTER and known >= 0.8 * len(verdicts) else "easy"


def difficulties(answers: list[tuple[str, str]]) -> dict[str, str]:
    """The level these answers lead to from "easy", for every technology in them.
    answers: (technology, verdict), oldest first."""
    levels, given = {}, {}
    for name, verdict in answers:
        given.setdefault(name, []).append(verdict)
        levels[name] = next_level(levels.get(name, "easy"), given[name])
    return levels
