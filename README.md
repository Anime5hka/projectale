<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/banner-light.png">
    <img src="docs/assets/banner-light.png" alt="Projectale" width="560">
  </picture>
</p>

<p align="center"><strong>A coach for building software with AI.</strong></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0b6e6a?style=flat-square" alt="License: MIT"></a>
  <a href="https://github.com/Anime5hka/projectale/releases"><img src="https://img.shields.io/github/v/release/Anime5hka/projectale?include_prereleases&amp;style=flat-square&amp;color=0b6e6a" alt="GitHub release"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10%2B-0b6e6a?style=flat-square" alt="Python 3.10+"></a>
  <a href="docs/claude-code.md"><img src="https://img.shields.io/badge/Claude%20Code-plugin-0b6e6a?style=flat-square" alt="Claude Code plugin"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="https://github.com/Anime5hka/projectale/issues">Issues</a> ·
  <a href="README.ru.md">Русский</a>
</p>

Projectale is a Claude Code plugin that teaches you from your own work. It reviews your sessions, shows where a prompt could have been better, and asks short questions about the code the AI just wrote for you.

It is not a course from zero. It is for people who already build with an AI agent and want to understand what they ship and ask for it better.

![A Projectale question above the prompt in Claude Code](docs/assets/claude-code.png)

## How it works

1. **Ask.** While Claude works, a short question appears above the prompt. It is about a concept from a file the AI just edited, asked in general form, so you learn the idea rather than your project. Press 1, 2 or 3 in an empty prompt to answer.
2. **Review.** `/projectale analyze` finds the prompts where a clearer task, a smaller step or a check would have helped. It quotes them, says what it cost in that session and suggests a better prompt.
3. **Plan.** With `/projectale plan on`, Claude starts each task by saying how it understood you: the goal, the steps, what it assumes and how it will check. On a large task it waits for your yes.
4. **Repeat.** Missed questions come back after 3, 10 and 20 days. A right answer marked as a guess comes back too.

**Grounded in practice.** Every finding is tied to one of 123 practices from the documentation of [Anthropic](https://code.claude.com/docs/en/best-practices) (44), [OpenAI](https://learn.chatgpt.com/codex/prompting) (45) and [Google](https://aistudio.google.com/docs/prompting-strategies) (34), each with a link to its source. The review only names what it can point to in the session.

**See what you left out.** The plan's "I'm assuming" line shows what your message did not say. That is usually the gap a review would point to later, and you see it while it is still cheap to fix.

## What you know

Every concept you were asked about goes into a knowledge graph: known well, learning, or worth repeating. Known well needs right answers at least 3 days apart, so one lucky guess does not count. Answers you were sure of but got wrong are listed separately.

`/projectale` opens the dashboard with the graph, your progress and every session report.

![The Knowledge page of the dashboard](docs/assets/knowledge-top.png)

## Install

```
/plugin install projectale --marketplace Anime5hka/projectale
```

- **Requirements:** Claude Code 2.1.335 or later and Python 3.10 or later.
- **Start:** restart Claude Code, then type `/projectale on` in a project.
- **Update:** `claude plugin update projectale@projectale` in a terminal, then restart Claude Code.

**Let your agent install it.** Paste this into Claude Code, or any other agent that can use a terminal. It'll go through the steps and tell you what it did.

```text
Install Projectale, the Claude Code plugin, and turn it on in this project.
Follow SKILL.md and docs/claude-code.md from https://github.com/Anime5hka/projectale
Ask me before you allow this project for Projectale.
Never paste keys, tokens or passwords into commands, issues or this chat.
Then check that it works and tell me what you did.
```

The first question comes after Claude has edited code in that folder. See [Inside Claude Code](docs/claude-code.md) for keys and commands, and [terminal commands](docs/terminal.md) to use Projectale without the plugin.

## Your data

- **Nothing is sent to us.** No servers, no accounts, no analytics.
- **Local storage.** Reports, questions and answers live in `~/.projectale/`, readable only by you.
- **Your Claude Code.** The AI work runs through your own Claude Code and uses your limits, only in projects you allowed.
- **Open source.** Prompts and practices are plain files you can read. MIT license.

## Development and support

```bash
python -m unittest discover -s tests
claude plugin test .
```

See the [documentation index](docs/README.md) for all guides, [development](docs/development.md) for a map of the code, and [your data](docs/privacy.md) for exactly what Claude reads.

Projectale is an early version. Questions, bug reports and ideas: [GitHub Issues](https://github.com/Anime5hka/projectale/issues).
