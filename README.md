<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/banner-light.png">
    <img src="docs/assets/banner-light.png" alt="Projectale" width="560">
  </picture>
</p>

<p align="center"><strong>An AI coach for people who build software with AI, on their own real projects.</strong></p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="docs/privacy.md">Your data</a> ·
  <a href="https://github.com/Anime5hka/projectale/issues">Issues</a> ·
  <a href="README.ru.md">Русский</a>
</p>

<p align="center">
  <img alt="Claude Code plugin" src="https://img.shields.io/badge/Claude_Code-plugin-0b6e6a">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-0b6e6a">
  <img alt="No dependencies" src="https://img.shields.io/badge/dependencies-none-0b6e6a">
  <img alt="English and Russian" src="https://img.shields.io/badge/lang-EN%20%7C%20RU-0b6e6a">
  <img alt="Status: early version" src="https://img.shields.io/badge/status-early_version-e0a100">
</p>

Projectale reads your Claude Code sessions, shows the moments where you could have worked better and what to write next time, and asks short questions on the concepts your code uses, right while Claude works.

It is not a course. You need the basics: you have used an AI coding agent and know a little programming. Projectale picks up from there and trains you on the work you are already doing.

![A Projectale question above the prompt in Claude Code, while Claude answers](docs/assets/claude-code.png)

## How it works

1. **Watch.** You work in Claude Code as usual. Projectale reads only the sessions of projects where you typed `/projectale on`.
2. **Ask.** While Claude works, a short question shows above the prompt: about a concept from a file the AI just edited, asked in general form so you learn the idea, not your project by heart. Press `1`–`3` in the empty prompt (no Enter), `4` if you do not know, `5` first if you are guessing.
3. **Review.** `/projectale analyze` finds the prompt where a clearer task, a smaller step or a check would have helped, quotes it, says what it cost in that session and gives a better prompt to use next time. Every finding is backed by a practice from the documentation of Anthropic, OpenAI and Google.
4. **Show how it understood you.** With `/projectale plan on`, Claude starts each task with what it understood, what it will do, what it assumes and how it will check, and waits for your yes on a big one. [More](docs/claude-code.md#how-claude-understood-you).
5. **Remember.** Missed questions come back after 3, 10 and 20 days. A knowledge graph shows what you know well, what you are learning, and the answers you were sure of but got wrong.

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/assets/dashboard-top.png" alt="The Progress page: the next practice to try, with a better prompt to copy"></td>
    <td width="50%" valign="top"><img src="docs/assets/knowledge-top.png" alt="The Knowledge page: a graph of concepts, known well or worth repeating"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Progress:</b> what to try next, with a prompt to copy</sub></td>
    <td align="center"><sub><b>Knowledge:</b> every concept you were asked about</sub></td>
  </tr>
</table>

<sub>Dashboard screenshots with sample data.</sub>

## Install

You need [Claude Code](https://code.claude.com) (logged in, version 2.1.335 or later) and [Python 3.10+](https://www.python.org/downloads/). Nothing else: the plugin carries the program inside.

```
/plugin install projectale --marketplace Anime5hka/projectale
```

1. Restart Claude Code (close it and open it again), or `/projectale` will not be there yet.
2. In a project where you want questions, type `/projectale on`.
3. Keep working. The first question comes after Claude has edited code in that folder. `/projectale` opens the dashboard.

To update later: `/plugin marketplace update projectale`. Prefer the terminal? See [Terminal commands](docs/terminal.md).

## Your data

- Nothing is sent until you type `/projectale on` in a project, and the first time Projectale shows what will be sent.
- It runs through your own Claude Code (`claude -p`): parts of your sessions and code are **sent to Anthropic** and use your limits. No other servers, no accounts.
- Common kinds of keys and passwords are hidden before sending. Everything is stored on your computer in `~/.projectale/`, readable only by you.

Details: [Where your data goes](docs/privacy.md).

## Documentation

| | |
|---|---|
| [Inside Claude Code](docs/claude-code.md) | Keys, `/projectale` commands, the dashboard |
| [Questions and levels](docs/questions.md) | What is asked, repeats, what "known well" means |
| [Where your data goes](docs/privacy.md) | What is sent and stored; uninstall |
| [Terminal commands](docs/terminal.md) | Install with pip, use without the plugin |
| [Development](docs/development.md) | Tests and a map of the code |

## Status

Early version, tried on Windows and Linux. How accurate the analysis is has not been measured yet: the dashboard and [`rate`](docs/terminal.md) let you mark findings right or wrong.

Works: Claude Code sessions, 49 practices with sources, AI session review, dashboard, questions on the concepts your code uses, knowledge graph, Claude Code plugin.

Planned: a new offline demo, an Antigravity adapter.

Found a bug or have an idea? [Open an issue](https://github.com/Anime5hka/projectale/issues/new/choose), or use the feedback link at the bottom of the dashboard.

## License

[PolyForm Strict 1.0.0](LICENSE). You may use Projectale for noncommercial purposes. You may not distribute it, change it or build new works on it without the author's permission. Versions published earlier under MIT stay under MIT.
