"""Ask a model one question through the Claude Code CLI (`claude -p`).

It uses the person's existing Claude Code login, so no API key is needed.
"""
import json
import os
import subprocess
import tempfile


class LLMError(Exception):
    pass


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


def ask_claude(prompt: str, model: str = "sonnet", timeout: int = 300) -> str:
    claude = find_program("claude")
    if not claude:
        raise LLMError("The 'claude' command was not found. Install Claude Code and log in first.")
    command = [
        claude, "-p",
        "--model", model,
        "--output-format", "json",
        "--tools", "",               # text only: the transcript cannot make the model act
        "--strict-mcp-config",       # no connected servers
        "--safe-mode",               # no user hooks, plugins or CLAUDE.md
        "--no-session-persistence",  # keep our own calls out of the session logs
    ]
    # An empty folder, so no project files are picked up.
    with tempfile.TemporaryDirectory() as folder:
        try:
            done = subprocess.run(command, input=prompt, capture_output=True, encoding="utf-8",
                                  errors="replace", cwd=folder, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise LLMError(f"The model did not answer within {timeout} seconds.")
    try:
        reply = json.loads(done.stdout)
    except json.JSONDecodeError:
        raise LLMError(f"claude failed: {(done.stderr or done.stdout).strip()[:500]}")
    if done.returncode != 0 or reply.get("is_error"):
        raise LLMError(f"claude failed: {str(reply.get('result') or done.stderr)[:500]}")
    return reply.get("result", "")
