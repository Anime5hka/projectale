# Projectale documentation

[Русский](README.ru.md)

- [Inside Claude Code](claude-code.md): the questions above the prompt, keys, `/projectale` commands, how Claude understood you.
- [Questions and levels](questions.md): what is asked, when a question comes back, what "known well" means.
- [Your data](privacy.md): what stays where, what Claude reads, how secrets are hidden.
- [Terminal commands](terminal.md): installing with pip and using Projectale without the plugin.
- [Development](development.md): tests and a map of the code.
- [Install instructions for AI agents](../INSTALL.md): paste a link into Claude Code and let it install.

## How it fits together

Projectale itself runs on your computer. Whatever reaches the model goes through your own Claude Code, masked first and only from projects you allowed.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg">
  <img src="assets/architecture-light.svg" alt="Session logs go to Projectale, which masks secrets and passes on only allowed projects to your Claude Code (claude -p). It reviews sessions against 123 practices and writes questions; the results are stored in ~/.projectale and shown in Claude Code and the dashboard." width="800">
</picture>
