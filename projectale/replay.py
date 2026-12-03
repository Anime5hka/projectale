"""Recorded model answers, for showing Projectale without internet.

PROJECTALE_RECORD=<file> saves every answer the model gives, next to what it was about.
PROJECTALE_REPLAY=<file> answers from that file instead of calling the model.

Prompts change from run to run (random files, earlier questions), so an answer is found
by what it is about: the kind of request and the file or the first prompt of the session.
"""
import json
import re
import time
from pathlib import Path

REPLAY_DELAY = 1.5  # seconds: long enough to see that something is being made


def about(prompt: str) -> tuple[str, str]:
    """(kind, subject) of a prompt made by Projectale."""
    if "<session>" in prompt:
        first = re.search(r"^\[\d+\] USER: (.*)$", prompt, re.MULTILINE)
        return "analyze", first.group(1)[:200] if first else ""
    if "<answer>" in prompt and "<question>" in prompt:
        question = re.search(r"<question>\n(.*?)\n</question>", prompt, re.DOTALL)
        return "check", question.group(1).strip() if question else ""
    code = re.search(r"<code file=(\"(?:[^\"\\]|\\.)*\")>", prompt)
    subject = json.loads(code.group(1)) if code else ""
    return ("choice" if '"options"' in prompt else "question"), subject


def asked_before(prompt: str) -> set[str]:
    block = re.search(r"<already_asked>\n(.*?)\n?</already_asked>", prompt, re.DOTALL)
    return {line.strip() for line in block.group(1).splitlines() if line.strip()} if block else set()


def _load(path: Path) -> list[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def record(path: Path, prompt: str, answer: str):
    kind, subject = about(prompt)
    saved = _load(path)
    saved.append({"kind": kind, "about": subject, "answer": answer})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")


def _question(answer: str) -> str:
    try:
        return str(json.loads(answer[answer.find("{"):answer.rfind("}") + 1]).get("question", ""))
    except (json.JSONDecodeError, AttributeError):
        return ""


def find(path: Path, prompt: str) -> str | None:
    """A recorded answer for this prompt, or None. Questions not asked yet come first."""
    kind, subject = about(prompt)
    found = [r["answer"] for r in _load(path) if r.get("kind") == kind and r.get("about") == subject]
    if kind in ("choice", "question"):
        if not found:  # any file of the demo project will do
            found = [r["answer"] for r in _load(path) if r.get("kind") == kind]
        asked = asked_before(prompt)
        found.sort(key=lambda answer: _question(answer) in asked)
    return found[0] if found else None


def replay(path: Path, prompt: str, delay: float = REPLAY_DELAY) -> str | None:
    answer = find(path, prompt)
    if answer is not None:
        time.sleep(delay)
    return answer
