# Projectale documentation

[Русский](README.ru.md)

- [Inside Claude Code](claude-code.md): the questions above the prompt, keys, `/projectale` commands, how Claude understood you.
- [Questions and levels](questions.md): the four answers, the hint, when a question comes back, what "known well" means.
- [Your data](privacy.md): what stays where, what Claude reads, how secrets are hidden.
- [Terminal commands](terminal.md): installing with pip and using Projectale without the plugin.
- [Development](development.md): tests and a map of the code.
- [Install instructions for AI agents](../INSTALL.md): paste a link into Claude Code and let it install.
- [Agent skill](../SKILL.md): how an AI agent installs Projectale for you, uses it and sorts out problems.
- [Changelog](../CHANGELOG.md): what changed in each version.

## How it fits together

Projectale runs on your computer. What reaches the model goes through your own Claude Code, with secrets masked first and only from projects you allowed.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg">
  <img src="assets/architecture-light.svg" alt="Session logs go to Projectale, which masks secrets and passes on only allowed projects to your Claude Code (claude -p). It reviews sessions against 84 practices and writes questions; the results are stored in ~/.projectale and shown in Claude Code and the dashboard." width="800">
</picture>
