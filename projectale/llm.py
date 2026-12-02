"""Ask a model one question through the Claude Code CLI (`claude -p`).

It uses the person's existing Claude Code login, so no API key is needed.
"""
import json
import shutil
import subprocess
import tempfile


class LLMError(Exception):
    pass


def ask_claude(prompt: str, model: str = "sonnet", timeout: int = 300) -> str:
    claude = shutil.which("claude")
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
