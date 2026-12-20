# Where your data goes

[Русский](privacy.ru.md) · [Documentation](README.md)

- Only sessions of the project you choose are analyzed. The first time in each project, Projectale shows what will be sent and asks you to allow it.
- The analysis runs through your own Claude Code (`claude -p`): a shortened transcript of the session is **sent to Anthropic**, and it uses your usage limits.
- `quiz` sends a part of one code file the AI edited, names of concepts asked about before, for one question in five also which of the AI-edited files use each other and function names from up to 3 connected files, a few of your recent prompts (to match your language), earlier questions and your answer.
- Questions in Claude Code send the same data as `quiz`, only in projects where you typed `/projectale on`.
- Before sending, common kinds of keys, passwords and email addresses are hidden, and files with `secret`, `credential`, `.env` or `id_rsa` in their path are never asked about. This is pattern matching and can miss things.
- Reports and a copy of the analyzed sessions, with the same kinds of secrets masked, are stored on your computer in `~/.projectale/`, readable only by your user account.
- The dashboard is reachable only from your computer, and other sites cannot embed it.
- `feedback` shows the whole text first. By default it has ratings, comments, the version and the system, no session text. It is sent only if you submit the GitHub issue yourself, and that issue is public.

## Uninstall

`/plugin uninstall projectale@projectale` in Claude Code (with pip: `python -m pip uninstall projectale`). Then delete the folder `~/.projectale/`.
