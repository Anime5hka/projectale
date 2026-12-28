"""Data model shared by every part of Projectale.

Adapters turn tool-specific logs into a Session.
The analyzer turns a Session into a Report with Findings.
"""
import ntpath
import os
import re
from dataclasses import dataclass, field
from datetime import datetime

# The skills Projectale trains. Every finding belongs to one of them.
SKILLS = ("task_setting", "decomposition", "verification", "architecture")


def local_day(stamp: str) -> str:
    """The date of a moment where the person is. Logs keep UTC, which is another day at night."""
    try:  # Python 3.10 does not read a final "Z"
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        return (moment.astimezone() if moment.tzinfo else moment).date().isoformat()
    except (ValueError, OverflowError, OSError):
        return stamp[:10]


def folder_key(path: str) -> str:
    """A project folder in a form that compares equal however it was written.

    Windows paths (C:\\x, c:/x) are compared the Windows way on every system,
    so sessions recorded on Windows still match when read elsewhere."""
    if re.match(r"^[A-Za-z]:[\\/]", path):
        return ntpath.normcase(ntpath.normpath(path))
    return os.path.normcase(os.path.normpath(path))


WORKTREE = re.compile(r"gitdir: (.+)[\\/]\.git[\\/]worktrees[\\/][^\\/]+\s*$")

CLAUDE_WORKTREE = re.compile(r"(.+)[\\/]\.claude[\\/]worktrees[\\/][^\\/]+$")


def repository(project) -> str:
    """The repository a Git worktree was made from; any other folder is itself.

    Claude Code opens a worktree as a folder of its own, often a new one for each task. The code is
    the same project, so its answers and permission are kept under the repository."""
    try:
        with open(os.path.join(project, ".git"), encoding="utf-8") as file:
            found = WORKTREE.match(file.read(4096))
    except (OSError, ValueError):  # an ordinary repository, where .git is a folder, or none
        # Claude Code removes its worktrees, and their sessions stay.
        found = None if os.path.isdir(project) else CLAUDE_WORKTREE.match(str(project))
    return os.path.normpath(os.path.join(project, found[1])) if found else str(project)


# Control characters nobody types or needs to read: printed in a terminal, ESC and the like could
# change its title or clipboard. Line breaks and tabs stay. Half an emoji, left where a log cut a
# text, goes too: it can be neither saved nor sent.
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\ud800-\udfff]")


def printable(text: str) -> str:
    return CONTROL.sub("", text)


@dataclass
class Message:
    """One step of a session: a prompt, an answer, or a tool action."""
    role: str          # "user" or "assistant"
    kind: str          # "text", "tool_use" or "tool_result"
    text: str          # prompt/answer text, or a short summary of the tool action
    timestamp: str = ""
    tool_name: str = ""  # only for tool_use, e.g. "Edit", "Bash"
    tool_id: str = ""    # links a tool_use to its tool_result; read from the log, not stored


@dataclass
class Session:
    """One conversation between the user and an AI coding tool."""
    id: str
    source: str        # which tool it came from, e.g. "claude_code"
    project: str       # the folder the user was working in
    started_at: str = ""
    ended_at: str = ""
    title: str = ""
    messages: list[Message] = field(default_factory=list)


@dataclass
class Finding:
    """One moment where the user could have worked better."""
    skill: str         # one of SKILLS
    message_index: int  # where in session.messages it happened
    problem: str       # what went wrong
    technique_id: str  # which technique from the base would help
    advice: str        # how to apply it next time
    alternative: str = ""  # a second version, when the model is unsure which is better


@dataclass
class Tip:
    """An idea for next time. Not a mistake, so it does not count against progress."""
    message_index: int  # the prompt it applies to
    framework_id: str   # which framework from frameworks.json
    why: str            # why it fits this prompt
    example: str        # how the person could have used it


@dataclass
class Report:
    """The result of analyzing one session."""
    session_id: str
    created_at: str
    model: str         # which AI model wrote the report
    findings: list[Finding] = field(default_factory=list)
    tips: list[Tip] = field(default_factory=list)
    good: str = ""     # what the person did well, said when there are no findings
