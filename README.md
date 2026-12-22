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

Projectale is a Claude Code plugin that teaches you from your own work. It looks over your sessions, shows where a prompt could have been better, and asks you short questions about the code the AI just wrote.

I'm building it because with vibe coding the AI writes the code, and you often can't explain what it wrote. So it's not a course from zero. It's for people who already build with an AI agent and want to understand what they ship and ask for it better.

![A Projectale question above the prompt in Claude Code](docs/assets/claude-code.png)

## How it works

1. **Ask.** While Claude works, a short question shows up above the prompt. It's about a concept from a file the AI just edited, but asked in general form, so it's still useful in your next project. Press 1, 2 or 3 in an empty prompt to answer.
2. **Review.** Run `/projectale analyze` after a session and it finds the prompts where a clearer task, a smaller step or a quick check would have helped. Each one comes quoted, with what it cost in that session and a better way to ask.
3. **Plan.** Type `/projectale plan on` and Claude starts each task by telling you how it understood you: the goal, the steps, what it's assuming and how it'll check. On a big task it waits for your yes.
4. **Repeat.** Questions you missed come back after 3, 10 and 20 days. So does a right answer you marked as a guess.

**Grounded in practice.** Every finding is tied to one of 123 practices from the documentation of [Anthropic](https://code.claude.com/docs/en/best-practices) (44), [OpenAI](https://learn.chatgpt.com/codex/prompting) (45) and [Google](https://aistudio.google.com/docs/prompting-strategies) (34), each with a link to its source. If the review can't point to the spot in your session, it doesn't bring it up.

**See what you left out.** The plan's "I'm assuming" line is whatever your message didn't say. That's usually the very thing a review would flag later, and here you catch it while it's still cheap to fix.

## What you know

Every concept you've been asked about goes into a knowledge graph as known well, learning or worth repeating. "Known well" takes right answers at least 3 days apart, so one lucky guess won't get you there. Answers you were sure of and still got wrong get a list of their own.

Type `/projectale` and the dashboard opens with the graph, your progress and every session report.

![The Knowledge page of the dashboard](docs/assets/knowledge-top.png)

## Install

```
/plugin install projectale --marketplace Anime5hka/projectale
```

- **Requirements:** Claude Code 2.1.335 or later and Python 3.10 or later.
- **Start:** restart Claude Code, then type `/projectale on` in a project.
- **Update:** run `claude plugin update projectale@projectale` in a terminal, then restart Claude Code.

**Let your agent install it.** Paste this into Claude Code, or any other agent that can use a terminal. It'll go through the steps and tell you what it did.

```text
Install Projectale, the Claude Code plugin, and turn it on in this project.
Follow SKILL.md and docs/claude-code.md from https://github.com/Anime5hka/projectale
Ask me before you allow this project for Projectale.
Never paste keys, tokens or passwords into commands, issues or this chat.
Then check that it works and tell me what you did.
```

The first question shows up once Claude has edited code in that folder. Keys and commands are in [Inside Claude Code](docs/claude-code.md), and if you'd rather not use the plugin, there are [terminal commands](docs/terminal.md).

## Your data

- **Nothing is sent to us.** There's no server, no account and no analytics, so your sessions never reach us.
- **Local storage.** Reports, questions and answers live in `~/.projectale/`, and only your user account can read them.
- **Your Claude Code.** The AI work runs through your own Claude Code on your limits, and only in projects you've allowed.
- **Open source.** The prompts and the [practices](projectale/techniques.json) are plain files you can read. MIT license.

## Development and support

```bash
python -m unittest discover -s tests
claude plugin test .
```

See the [documentation index](docs/README.md) for all guides and [how the parts fit together](docs/README.md#how-it-fits-together), [development](docs/development.md) for a map of the code, and [your data](docs/privacy.md) for exactly what Claude reads.

Projectale is still early, so if something breaks or you have an idea, please open a [GitHub issue](https://github.com/Anime5hka/projectale/issues). I'd also love to hear what it taught you.
