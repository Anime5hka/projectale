# Projectale

[![tests](https://github.com/Anime5hka/projectale/actions/workflows/tests.yml/badge.svg)](https://github.com/Anime5hka/projectale/actions/workflows/tests.yml)

An AI coach for people who already build software with AI and want to get better at it, using their own real projects. [Описание на русском](README.ru.md)

Projectale reads your Claude Code sessions, shows the moments where you could have worked better and what to write next time, and asks short questions on the concepts and technologies your code uses (now and then on how your project is built).

It is not a course. You need the basics: you have used an AI coding agent and know a little programming. Projectale picks up from there and trains you on the work you are already doing.

**Quick start:** in Claude Code, `/plugin install projectale --marketplace Anime5hka/projectale`, restart it, then `/projectale on` in your project. Details under Install.

## What it does

| | |
|---|---|
| **Reviews your sessions** | Finds the prompt where a clearer task, a smaller step or a check would have helped, quotes it, says what it cost in that session and gives a better prompt to use next time. Every finding comes with a practice from the documentation of Anthropic, OpenAI and Google. |
| **Asks about what your code uses** | Short questions on the concepts behind your own code (async/await, SQL JOIN, CORS…), asked in general form so you learn the idea, not the project by heart. About one in five is about how your project is built. Missed questions come back after 3, 10 and 20 days. |
| **Shows what you know** | A knowledge graph of every concept you were asked about: known well, learning, or worth repeating. Known well needs right answers at least 3 days apart, so one lucky guess does not count. |
| **Works inside Claude Code** | It is a Claude Code plugin: a question shows above the prompt while the AI works, and `/projectale` opens the dashboard. |

![A question about the code: why write to a temporary file, then rename it](docs/question.png)

![The Progress page with sample data](docs/dashboard.png)

![The Knowledge page with sample data](docs/knowledge.png)

*Screenshots with sample data.*

## Install

You need [Claude Code](https://code.claude.com) (logged in, version 2.1.335 or later) and [Python 3.10+](https://www.python.org/downloads/). Nothing else: Projectale comes as a Claude Code plugin with its program inside.

In Claude Code, type:

```
/plugin install projectale --marketplace Anime5hka/projectale
```

Then restart Claude Code (close it and open it again), or `/projectale` will not be there yet. `claude --version` shows your version.

In a project where you want questions, type `/projectale on`. To update later: `/plugin marketplace update projectale`.

<details>
<summary>Without the plugin: install with pip, for the terminal</summary>

```
python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip
```

Or paste this into Claude Code and let it install: *Install Projectale. Read https://raw.githubusercontent.com/Anime5hka/projectale/main/INSTALL.md and follow it.*
</details>

## Use

Two places, nothing else to learn:

- **Claude Code, where you work.** With the plugin, a question about your project shows up while the AI writes code. `/projectale` opens the dashboard.
- **The dashboard, where you look.** Type `/projectale` in Claude Code and open the address it gives (with pip: run `python -m projectale` in your project folder). It is reachable only from your computer. Then:

  1. **Progress:** press **Review** for new sessions. Each finding shows what you wrote, what was missing and a better prompt to copy.
  2. **Questions:** three short questions at a time. Press **Not sure, guessing** (or G) if you guess: a right guess still comes back. At the end you see how the round went.
  3. **Knowledge:** what you know well, what you are learning, and the answers you were sure of but got wrong.

<details>
<summary>How repeats and levels work</summary>

- A question you miss comes back after 3 days; answered right, again after 10 and then 20 days. A miss starts over from 3 days. If that code has changed, it is not asked again.
- Known well needs right answers at least 3 days apart, so one lucky guess does not count. An answer marked as a guess counts half, even when right.
- A session already reviewed is not sent again: its saved report is shown.
</details>

<details>
<summary>Terminal commands, if you installed with pip</summary>

```
python -m projectale analyze      # review the latest session (--last 3, --again, --project <folder>)
python -m projectale quiz         # questions in the terminal
python -m projectale rate         # mark findings right or wrong
python -m projectale feedback     # send a comment to the authors (also a link at the bottom of the dashboard)
python -m projectale menu         # all of the above as a menu
python -m projectale projects     # folders that have sessions
```

- The interface is in English or Russian, following your system. Set `PROJECTALE_LANG=en` or `ru` to choose.
- If your Python scripts folder is on PATH, you can type `projectale` instead of `python -m projectale`.
</details>

## Inside Claude Code

- Nothing is sent until you type `/projectale on` in a project. `/projectale off` stops it.
- Answer by pressing `1`, `2` or `3` in an **empty** prompt, without Enter (with Enter it goes to Claude as a message); `4` if you do not know, `5` first if you are guessing, `0` closes. A wrong answer shows how it works, with lines from your code.
- A question shows up when you send Claude a message and it has already edited code in this folder; a new empty folder has none yet. After that, at most one in 20 minutes.
- In a project where you have not chosen yet, "ask questions…?" stays above the prompt. Answer `/projectale on` or `/projectale off` and it goes away; `0` hides it for this session.
- The plugin speaks English or Russian, following the language you write to Claude in.
- `/projectale` starts the dashboard for this project and shows its address. It stops when the Claude Code session ends.
- `/projectale analyze` reviews the current session. It can take a few minutes and uses your limits. The report is in the dashboard too.
- Where questions are on, a new session after one with work offers `/projectale analyze`. It never analyzes by itself.
- Without Python 3.10+, the commands say where to get it.
- Had the older `projectale-quiz` mod? Remove it with `/plugin uninstall projectale-quiz@projectale`, then install as above and type `/projectale on` again in your projects.

## Where your data goes

- Only sessions of the project you choose are analyzed. The first time in each project, Projectale shows what will be sent and asks you to allow it.
- The analysis runs through your own Claude Code (`claude -p`): a shortened transcript of the session is **sent to Anthropic**, and it uses your usage limits.
- `quiz` sends a part of one code file the AI edited, names of concepts asked about before, for one question in five also a list of which of those files use which and function names from up to 3 connected files, a few of your recent prompts (to match your language), earlier questions and your answer.
- Before sending, common kinds of keys, passwords and email addresses are hidden. This is pattern matching and can miss things.
- Reports and a copy of the analyzed sessions, with the same kinds of secrets masked, are stored on your computer in `~/.projectale/`, readable only by your user account. The dashboard is reachable only from your computer, and other sites cannot embed it.
- Questions in Claude Code send the same data as `quiz`, only in projects where you typed `/projectale on`.
- `feedback` shows the whole text first. By default it has ratings, comments, the version and the system, no session text. It is sent only if you submit the GitHub issue yourself, and that issue is public.

## Uninstall

`/plugin uninstall projectale@projectale` in Claude Code (with pip: `python -m pip uninstall projectale`). Then delete the folder `~/.projectale/`.

## Status

Early version, tried on Windows and Linux. How accurate the analysis is has not been measured yet: `rate` is there for that.

Works: Claude Code sessions, 49 practices from the documentation of Anthropic, OpenAI and Google, AI analysis, dashboard, questions on the concepts your code uses, knowledge graph, Claude Code plugin.
Planned: a new offline demo, an Antigravity adapter.

## Development

```
python -m unittest discover -s tests -v
claude plugin test .
```

```
projectale/
  adapters/        — turn tool logs into sessions (Claude Code)
  models.py        — data model: Session, Message, Report, Finding
  techniques.json  — best practices with sources (Anthropic, OpenAI, Google)
  frameworks.json  — thinking and task-setting frameworks
  redact.py        — hides secrets before sending
  analyzer.py      — builds the prompt, checks the model's answer
  sessions.py      — finds sessions and which ones are new
  exercises.py     — questions about your code and feedback on answers
  quiz.py          — picks the file to ask about, makes the next question ahead
  review.py        — asks missed questions again (3, 10, 20 days)
  consent.py       — asks once per project before anything is sent
  hook.py          — removes the hook of version 0.2
  feedback.py      — builds the text a person may send to the authors
  ui.py            — terminal formatting
  llm.py           — calls `claude -p`
  storage.py       — local SQLite storage
  dashboard.py     — local website (dashboard.css, dashboard.js)
  browser_analysis.py — reviews sessions from the dashboard in the background
  i18n.py          — English and Russian texts
  knowledge.py     — mastery per concept and the layout of the knowledge graph
  __main__.py      — commands
.claude-plugin/    — the plugin manifest and the marketplace that lists it
hooks/             — the plugin's hooks: questions above the prompt, /projectale commands
types/             — types of the plugin's state
tests/             — unit tests
```

## License

[PolyForm Strict 1.0.0](LICENSE). You may use Projectale for noncommercial purposes. You may not distribute it, change it or build new works on it without the author's permission. Versions published earlier under MIT stay under MIT.
