---
name: projectale-setup
description: Install, set up, use and troubleshoot Projectale, a Claude Code plugin that reviews the user's AI coding sessions and asks short questions about the code the AI wrote. Use when the user wants to install or update Projectale, turn it on in a project, answer its questions, open its dashboard, review a session, or fix a problem with it.
---

# Projectale

Projectale is a Claude Code plugin, now in beta, that teaches software development and how to give tasks to an AI, on the user's own project. It reviews their sessions, points to prompts that could have been better, and asks short questions about concepts in the code the AI just edited. The program is Python (standard library only) and runs inside the plugin.

The docs are the source of truth. If a command here disagrees with them, follow the docs.

[README.md](README.md), [docs/claude-code.md](docs/claude-code.md), [docs/terminal.md](docs/terminal.md), [docs/privacy.md](docs/privacy.md).

## When to use

- The user asks to install, update or remove Projectale.
- The user wants questions about their code, a review of a session, or the dashboard.
- Something in Projectale does not work: no questions, a command fails, Python is not found.

## Rules

- Ask before installing anything, and before any command that makes Claude read the user's sessions or code (`analyze`, `quiz`). These use the user's limits.
- Projectale works only in projects the user allowed. Never allow a project for them: `/projectale on` and `--allow` are the user's yes, given after they saw what is sent.
- Never paste keys, passwords, `.env` contents or session text with secrets into an issue, a prompt or a reply. Issues on GitHub are public.
- `feedback` opens a public GitHub issue page. Run it only when the user asks.
- Do not call Projectale finished or production-ready. It is in beta.

## Install

1. Check the requirements: Claude Code 2.1.335 or later (`claude --version`) and Python 3.10 or later (`python --version`, or `python3 --version` on macOS and Linux). If one is missing, say which and stop.
2. With the user's yes, install the plugin:

   ```
   claude plugin install projectale --marketplace Anime5hka/projectale
   ```

   Inside Claude Code the user can type `/plugin install projectale --marketplace Anime5hka/projectale` instead.
3. Tell the user to restart Claude Code, then type `/projectale on` in a project.

If the user wants the terminal commands, or can't use the plugin, install with pip instead.

```
python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip
```

If pip answers `externally-managed-environment`, use `pipx install --force` with the same link.

To update, run `claude plugin update projectale@projectale` in a terminal and restart Claude Code.

## Verify

- Plugin: in Claude Code, `/projectale` starts the dashboard for the project and shows its address. Open it; it is reachable only from this computer.
- pip: `python -m projectale --help` (with pipx: `projectale --help`) prints the commands.
- Questions: after `/projectale on`, the first question comes right away if Claude has already edited code in that folder. A new empty folder has none yet; there it comes with a message to Claude after the first edits. After that, at most one question in 10 minutes.

## Commands

In Claude Code:

| Command | What it does |
|---|---|
| `/projectale` | Starts the dashboard for this project and shows its address. It stops when the session ends. |
| `/projectale on` / `off` | Turns questions on or off for this project. |
| `/projectale plan on` / `off` | Claude first writes how it understood the task: the goal, the steps, what it assumes, how it will check. If something important is not said, it names the gap and lets the person add it. On a big task it waits for a yes. |
| `/projectale analyze` | Reviews the latest session here that has the user's own messages. Takes a few minutes and uses the user's limits. |
| `/plugin disable projectale@projectale` | Turns Projectale off everywhere. |

A question has four answers, one of them right. The user presses `1` to `4` in an **empty** prompt, without Enter. `5` opens a hint, only before the answer, and `0` closes. Once the answer is shown, `1` explains it more simply, `2` puts the question into the prompt to ask further, and `3`, after a miss or a hint, checks a question that seems wrong. With Enter, the key goes to Claude as a message.

In a terminal (pip install), from the project folder:

```
python -m projectale              # open the dashboard (Ctrl+C stops it)
python -m projectale analyze      # review the latest session (--last 3, --again, --project <folder>)
python -m projectale quiz         # questions in the terminal
python -m projectale rate         # mark findings right or wrong
python -m projectale feedback     # open a filled-in GitHub issue; the user presses Submit
python -m projectale menu         # all of the above as a menu
python -m projectale projects     # folders that have sessions
```

The first `analyze` or `quiz` in a project shows what is sent and asks. Without a terminal it stops there. Add `--allow` only after the user has seen that text and said yes.

Projectale speaks English or Russian. The plugin follows the language the user writes in, the terminal follows the system, and `PROJECTALE_LANG=en` or `ru` overrides both.

## Troubleshooting

| Problem | What to do |
|---|---|
| "Projectale needs Python 3.10 or newer" | Install Python from https://www.python.org/downloads/ (on Windows, tick "Add python.exe to PATH"), then restart Claude Code. On Windows, `python` may be only the Microsoft Store alias. |
| `/projectale` is not a known command | The plugin is not loaded yet. Restart Claude Code. Check that it is installed and not disabled. |
| No questions appear | Questions are on only after `/projectale on` in this project. They need code Claude already edited here, and come at most once in 10 minutes. Files in paths with `secret`, `credential`, `.env` or `id_rsa`, and files over 2 MB, are never asked about. |
| "Ask questions...?" stays above the prompt | The project has no choice yet. The user answers `/projectale on` or `/projectale off`; `0` hides it for this session. |
| The user had the old `projectale-quiz` mod | `/plugin uninstall projectale-quiz@projectale`, install Projectale, then `/projectale on` again in each project. |
| A key went to Claude as a message | The prompt was not empty, or Enter was pressed. Keys work alone, in an empty prompt. |
| pip: `externally-managed-environment` | Use `pipx install --force https://github.com/Anime5hka/projectale/archive/main.zip`. |
| `analyze` or `quiz` stops without a terminal | It needs the user's consent for this project. Show them what is sent, and add `--allow` only after their yes. |

For anything else, read the docs above, then point the user to [GitHub Issues](https://github.com/Anime5hka/projectale/issues). Security problems go through [private reporting](SECURITY.md).

## Data and uninstall

Nothing is sent to the authors. Reports, questions and answers stay in `~/.projectale/`, readable only by the user. The AI work runs through the user's own Claude Code (`claude -p`), only in allowed projects. Common kinds of secrets are masked first; this is pattern matching and can miss things. See [docs/privacy.md](docs/privacy.md).

To remove: `/plugin uninstall projectale@projectale` in Claude Code (pip: `python -m pip uninstall projectale`, pipx: `pipx uninstall projectale`), then delete `~/.projectale/`.
