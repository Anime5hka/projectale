# Your data

[Русский](privacy.ru.md) · [Documentation](README.md)

Nothing gets sent to us. There's no Projectale server, no account and no analytics. It's a program on your computer, and the AI part goes through your own Claude Code.

## What stays on your computer

- Reports, questions, answers and a copy of the reviewed sessions live in `~/.projectale/`, and only your user account can read them.
- Only your computer can open the dashboard, and other sites can't embed it.
- For "What you usually leave unsaid", the Progress page reads Claude's plan blocks in the Claude Code logs of the projects it shows and counts them right there. None of that is sent.
- A question you closed with 0 before answering is kept in Claude Code's plugin storage until it comes back. To tell whether its code has changed, the plugin reads that file on your computer.

## What Claude reads

The AI work is done by your Claude Code (`claude -p`), just like any request you send it, so it uses your limits. It only happens in projects you've allowed. In Claude Code, typing `/projectale on` is your yes. In the terminal and the dashboard, Projectale shows you what Claude will read and asks first.

- **Session review** (`/projectale analyze`): a shortened copy of the session.
- **Your profile**, once, before the first question: names of the technologies your projects use and up to 30 of your recent prompts, each cut to 300 characters. Out of that comes `~/.projectale/profile.json`, with your level in each technology, how to ask you and what you want to learn. You can open it, change it or delete it.
- **Questions about technologies** (about four in five): that profile, a few of your recent prompts (so the question is in your language), names of concepts you've been asked about and earlier questions. Your code isn't sent. Projectale finds the technologies on your computer, from imports and dependency lists.
- **Questions about how your project is built** (about one in five) and questions you answer in your own words (`quiz --open`): part of one code file the AI edited, which of those files use each other, function names from up to 3 connected files, a few of your recent prompts, earlier questions and your answer if you typed one.
- Before that, common kinds of keys, passwords and email addresses are masked, and files with `secret`, `credential`, `.env` or `id_rsa` in their path are never asked about, nor files over 2 MB. It's pattern matching, though, so it can miss things.

## Feedback

`feedback` and the link at the bottom of the dashboard just open a GitHub issue page with the text filled in (your ratings and comments, the version and your system, never session text). Nothing leaves until you press Submit there yourself, and keep in mind that the issue is public.

## Uninstall

`/plugin uninstall projectale@projectale` in Claude Code (pip: `python -m pip uninstall projectale`, pipx: `pipx uninstall projectale`). Then delete the folder `~/.projectale/`.
