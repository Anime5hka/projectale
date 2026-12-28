"""Ask a model one question through the Claude Code CLI (`claude -p`).

It uses the person's existing Claude Code login, so no API key is needed.
"""
import json
import os
import re
import socket
import subprocess
import tempfile
import threading
import urllib.request
from pathlib import Path

from projectale.i18n import t
from projectale.models import printable


class LLMError(Exception):
    pass


# What a failure usually means, from words in the message. Checked in this order.
CAUSES = [
    ("err_missing", r"command was not found"),
    ("err_timeout", r"did not answer within"),
    ("err_login", r"not logged in|please log ?in|/login|authenticat|invalid api key|\b401\b|oauth"),
    ("err_limit", r"hit your [\w -]*limit|usage limit|limit reached|rate.?limit|\b429\b"
                  r"|credit balance|quota"),
    ("err_busy", r"overloaded|\b529\b|\b50[234]\b|try again later"),
    ("err_network", r"network|connection|ENOTFOUND|ECONN|getaddrinfo"),
    ("err_format", r"did not return|empty answer|Unknown verdict"),
]


def _printable(value):
    """The model has no reason to write control characters (see models.printable)."""
    if isinstance(value, str):
        return printable(value)
    if isinstance(value, list):
        return [_printable(item) for item in value]
    if isinstance(value, dict):
        return {key: _printable(item) for key, item in value.items()}
    return value


def json_object(answer: str) -> dict:
    """The JSON object in a model's answer, also when words or a code fence come before or after it
    (cutting from the first "{" to the last "}" failed on a "}" in a closing remark)."""
    decoder, start = json.JSONDecoder(), answer.find("{")
    while start != -1:
        try:
            data = decoder.raw_decode(answer, start)[0]
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            return _printable(data)
        start = answer.find("{", start + 1)
    raise LLMError(f"The model did not return the expected JSON: {answer[:300]}")


def cause(error: Exception) -> str:
    """The kind of failure, as a key of CAUSES, or "err_other"."""
    return next((key for key, pattern in CAUSES if re.search(pattern, str(error), re.IGNORECASE)),
                "err_other")


# Failures the person has to fix; waiting or trying again does not help.
NEEDS_ACTION = ("err_missing", "err_login", "err_limit")


def friendly(error: Exception) -> str:
    """What went wrong and what to do, then the original message for the curious."""
    text, why = str(error), cause(error)
    if why == "err_format":  # half an answer in JSON says nothing; words ("I cannot...") do
        text = re.sub(r":?\s*(```\w*\s*)?[{\[].*", "", text, flags=re.DOTALL)
    return f"{t(why)}\n({text[:300]})"


def find_program(name: str) -> str | None:
    """Look in PATH only. On Windows shutil.which looks in the current folder first, so a project
    holding its own claude.cmd would get run instead of the real one."""
    extensions = os.environ.get("PATHEXT", ".EXE;.CMD;.BAT").split(";") if os.name == "nt" else [""]
    for folder in os.get_exec_path():
        if not os.path.isabs(folder):
            continue  # "." and other relative entries mean the current folder
        for extension in extensions:
            path = os.path.join(folder, name + extension)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


def ask_claude(prompt: str, model: str = "sonnet", timeout: int = 300, system: str = "") -> str:
    """system: the part that is the same in several requests in a row. It is kept in the prompt
    cache for five minutes, so the next request reads it at a tenth of the price."""
    return _call_claude(prompt, model, timeout, system)


# Claude Code may reach the model some other way; then a direct check would be wrong.
OTHER_ROUTE = re.compile(r"PROXY|^ANTHROPIC_.*(URL|BASE)|^CLAUDE_CODE_USE_", re.IGNORECASE)
_reachable = False  # once the server was found, there is no need to look again


def other_route() -> bool:
    """A proxy or another API address, in the environment, in Claude Code's settings or in the
    system."""
    names = list(os.environ)
    try:
        settings = json.loads((Path.home() / ".claude" / "settings.json")
                              .read_text(encoding="utf-8"))
        names += list(settings.get("env") or {})
    except (OSError, ValueError, AttributeError):
        pass
    return any(OTHER_ROUTE.search(name) for name in names) or bool(urllib.request.getproxies())


def offline(host: str = "api.anthropic.com", wait: float = 3) -> bool:
    """True only when the model's server surely cannot be found: its name does not resolve.
    Without a connection Claude Code retries silently for minutes, so asking first saves that
    wait. A slow answer or any doubt counts as online: then Claude Code decides."""
    global _reachable
    if _reachable or other_route():
        return False
    found = {}

    def look_up():
        try:
            socket.getaddrinfo(host, 443)
            found["ok"] = True
        except socket.gaierror:
            found["ok"] = False
        except OSError:
            pass  # unknown

    # getaddrinfo has no timeout of its own, so it runs aside and is not waited for long.
    worker = threading.Thread(target=look_up, daemon=True)
    worker.start()
    worker.join(wait)
    _reachable = found.get("ok") is True
    return found.get("ok") is False


# In place of Claude Code's own instructions, which are about working in a project.
SYSTEM = "You answer one request with JSON only."


def _environment(cached: bool) -> dict:
    """What Claude Code gets from ours. Its cache is written at a higher price, so it is on only
    when something will read it, and for five minutes, not for an hour at twice the price. The
    person's own effort level, which may be the highest, is for their work, not for our requests."""
    env = {k: v for k, v in os.environ.items() if k.upper() != "CLAUDE_CODE_EFFORT_LEVEL"}
    return {**env, "FORCE_PROMPT_CACHING_5M" if cached else "DISABLE_PROMPT_CACHING": "1"}


def _call_claude(prompt: str, model: str, timeout: int, system: str = "") -> str:
    claude = find_program("claude")
    if not claude:
        raise LLMError("The 'claude' command was not found. Install Claude Code and log in first.")
    if offline():
        raise LLMError("No network connection: api.anthropic.com cannot be reached.")
    command = [
        claude, "-p",
        "--model", model,
        "--output-format", "json",
        "--tools", "",               # text only: the transcript cannot make the model act
        "--strict-mcp-config",       # no connected servers
        "--safe-mode",               # no user hooks, plugins or CLAUDE.md
        "--no-session-persistence",  # keep our own calls out of the session logs
        "--effort", "medium",
    ]
    # A folder with nothing of the project, so none of its files are picked up.
    # On Windows a claude that ran out of time may still hold the folder: it stays then.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        # In a file: Windows allows only 32 000 characters in a command, and 8 000 for claude.cmd.
        rules = Path(folder, "system.txt")
        rules.write_text(system or SYSTEM, encoding="utf-8")
        command += ["--system-prompt-file", str(rules)]
        try:
            done = subprocess.run(command, input=prompt, capture_output=True, encoding="utf-8",
                                  errors="replace", cwd=folder, timeout=timeout,
                                  env=_environment(cached=bool(system)))
        except subprocess.TimeoutExpired:
            raise LLMError(f"The model did not answer within {timeout} seconds.")
    try:
        reply = json.loads(done.stdout)
    except json.JSONDecodeError:
        raise LLMError(f"claude failed: {(done.stderr or done.stdout).strip()[:500]}")
    if isinstance(reply, list):  # every message, when the person's settings say "verbose"
        reply = next((r for r in reversed(reply)
                      if isinstance(r, dict) and r.get("type") == "result"), None)
    if not isinstance(reply, dict):
        raise LLMError(f"claude failed: {done.stdout.strip()[:500]}")
    if done.returncode != 0 or reply.get("is_error"):
        raise LLMError(f"claude failed: {str(reply.get('result') or done.stderr)[:500]}")
    return str(reply.get("result") or "")
