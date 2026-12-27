<p align="center">
  <img src="docs/assets/banner.png" alt="Projectale" width="560">
</p>

<p align="center"><strong>Claude writes the code.<br>The decisions are still yours.</strong></p>

<p align="center">
  <a href="LICENSE"><img src="docs/assets/badge-license.svg" alt="License: MIT"></a>
  <a href="https://github.com/Anime5hka/projectale/releases"><img src="docs/assets/badge-release.svg" alt="GitHub release"></a>
  <a href="https://www.python.org/downloads/"><img src="docs/assets/badge-python.svg" alt="Python 3.10+"></a>
  <a href="docs/claude-code.md"><img src="docs/assets/badge-claude-code.svg" alt="Claude Code plugin"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="https://github.com/Anime5hka/projectale/issues">Issues</a> ·
  <a href="README.ru.md">Русский</a>
</p>

If the task is vague, Claude guesses. If you don't understand the code, you can't tell that it guessed wrong.

Projectale is a Claude Code plugin that teaches software development and how to give tasks to an AI, on your own project.

![A Projectale question above the prompt in Claude Code](docs/assets/claude-code.png)

## Install

```
/plugin install projectale --marketplace Anime5hka/projectale
```

Restart Claude Code and type `/projectale on` in a project. It needs Claude Code 2.1.335+ and Python 3.10+. Your agent can also install it by following [SKILL.md](SKILL.md).

To update, run `claude plugin update projectale@projectale` and restart. Without the plugin, use the [terminal commands](docs/terminal.md).

## How it works

Type `/projectale on` and work as usual. While Claude is busy, a short question about the technologies in your code appears above the prompt, with four answers and a hint. Its topic comes from [a list of 283](projectale/sources.json), collected from System Design Primer, the React and PostgreSQL docs and other open repositories, each with a link to read more. If you get it wrong, it comes back the next day.

After a session, run `/projectale analyze`. Projectale shows what was missing and how to get better at setting tasks, splitting them into steps, planning the architecture and checking the result. Its advice comes from [84 practices](projectale/techniques.json) in the Anthropic, OpenAI and Google docs, each with a link to its source.

The more you know about technologies, the more specific the tasks you give an AI, and the better your project turns out.

If you want to catch a wrong guess before the work starts, turn on `/projectale plan on`: Claude first writes how it understood the task.

`/projectale` opens the dashboard with your progress and what you know:

![The Knowledge page of the dashboard](docs/assets/knowledge-top.png)

## Your data

Nothing is sent to us. Your own Claude Code does the AI part, on your limits and only in projects you have allowed. Everything is stored in `~/.projectale/`. [What Claude reads](docs/privacy.md)

## More

[Documentation](docs/README.md) · [Development](docs/development.md) · [Changelog](CHANGELOG.md) · [Report a problem](https://github.com/Anime5hka/projectale/issues)

[MIT license](LICENSE)
