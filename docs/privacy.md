# Your data

[Русский](privacy.ru.md) · [Documentation](README.md)

**Nothing is sent to us.** Projectale has no servers, no accounts and no analytics. It is a program on your computer that uses your own Claude Code.

## What stays on your computer

- Reports, questions, answers and a copy of the analyzed sessions are stored in `~/.projectale/`, readable only by your user account.
- The dashboard is reachable only from your computer, and other sites cannot embed it.
- For "What you usually leave unsaid", the Progress page reads Claude's plan blocks in the Claude Code logs of the projects it shows and counts them here. Nothing of it is sent.
- A question you closed with 0 before answering is kept in Claude Code's plugin storage until it comes back. To tell whether its code has changed, the plugin reads that file on your computer.

## What Claude reads

The AI work is done by your Claude Code (`claude -p`), like any request you send it, and uses your limits. It happens only in projects you allowed. In Claude Code, `/projectale on` is your yes; in the terminal and the dashboard, Projectale first shows what Claude will read and asks.

- **Session review** (`/projectale analyze`): a shortened copy of the session.
- **Questions**: part of one code file the AI edited, names of concepts asked about before, a few of your recent prompts (so the question is in your language), earlier questions and your answer. For one question in five also which of the AI-edited files use each other and function names from up to 3 connected files.
- Before that, common kinds of keys, passwords and email addresses are masked, and files with `secret`, `credential`, `.env` or `id_rsa` in their path are never asked about, nor files over 2 MB. This is pattern matching and can miss things.

## Feedback

`feedback` and the link at the bottom of the dashboard only open a GitHub issue page with the text filled in: ratings, comments, the version and the system, no session text. Nothing leaves until you press Submit there yourself, and that issue is public.

## Uninstall

`/plugin uninstall projectale@projectale` in Claude Code (pip: `python -m pip uninstall projectale`, pipx: `pipx uninstall projectale`). Then delete the folder `~/.projectale/`.
