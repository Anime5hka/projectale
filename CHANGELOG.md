# Changelog

What changed in each version of Projectale, newest first, in the shape of [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Projectale is an early version.

Only v0.4.0 was published as a GitHub release. The other versions are dated by their commits.

## [0.7.0] - 2026-12-22

### Added

- `/projectale plan on`: Claude starts each task with how it understood you: the goal, the steps, what it assumes and how it will check. On a large task it waits for your yes.
- The Progress page shows what you usually leave unsaid, counted from the "I'm assuming" lines of plan blocks, with a link to the practice that covers each kind. No model call.
- 123 practices in the technique base: 74 new ones from the OpenAI and Google documentation, and one on facts and a check instead of magic phrases. A duplicate was merged.
- The plugin, the dashboard and `/projectale analyze` speak the language you write in (English or Russian). `PROJECTALE_LANG` chooses.
- For contributors: CONTRIBUTING.md, AGENTS.md, a code of conduct, issue and pull request forms, CITATION.cff, this changelog, and SKILL.md for coding agents.

### Changed

- A question closed with 0 before you answer comes back once, in place of the next one. A right answer marked as a guess (key 5 in Claude Code) comes back too.
- Files the AI changed with a script in a shell command count as edited, so questions come in auto mode too.
- Faster on big projects: a 55 MB session is prepared in under a second, and dashboard pages stay fast with hundreds of sessions.
- The license is MIT again.

### Fixed

- The terminal quiz crashed on a plain answer and saved a guess as a sure answer.
- The "ask questions?" line came back after every message with no way to close it. 0 now hides it for the session.
- A message that could be read two ways was guessed at. Now the review calls it unclear.

### Security

- More kinds of secrets are hidden, PGP keys too, and terminal control codes are dropped from model answers and logs. Files in folders named like secrets are never asked about, the dashboard cannot be shown in another site's frame, and stored data is readable only by you.

## [0.6.0] - 2026-12-18

### Changed

- Projectale is one Claude Code plugin with its program inside. It needs only Python 3.10 or later; pip stays for the terminal commands.
- The old `projectale-quiz` mod is replaced. Remove it and type `/projectale on` again in your projects.

## [0.5.0] - 2026-12-18

### Added

- Missed questions come back after 3, 10 and 20 days.
- Each answer asks whether it was a guess. A round shows one question per card and ends with a summary of what comes back.
- `/projectale` alone opens the dashboard. Feedback lives there too, and the terminal menu moved to `projectale menu`.

### Changed

- A concept counts as known well only after right answers 3 days apart.

### Fixed

- In the mod, the Microsoft Store alias for `python` on Windows was taken for a working Python, and a program that ran out of time was reported as not installed.
- A missed concept question was dropped once the AI changed its file, so most were never asked again.
- A review could come back in a third language: an English session got its review in Spanish.

## [0.4.0] - 2026-12-06

Pre-release on GitHub: questions on concepts, knowledge graph.

### Added

- Questions ask about the concepts and technologies your code uses, in general form, so you learn the idea and not the project by heart. One in five is still about how your project is built.
- A Knowledge page in the dashboard: a graph of every concept you were asked about, marked known well, learning or worth repeating.
- The Claude Code mod adds `/projectale analyze` and `/projectale dashboard`, and offers to analyze the last session. It never runs by itself.
- `dashboard --project <folder>`.

### Removed

- The offline demo (`projectale demo`). A new one will come later.

## [0.3.0] - 2026-12-03

### Added

- Questions move into Claude Code as a mod, off until `/projectale on`. Missed questions are asked again.
- An interface in English and Russian, with Russian details for every technique.
- The first review or question in a project shows what is sent and asks once before anything leaves your computer.
- The dashboard reviews new sessions, answers questions about your code and shows a project's progress.
- Six practices from the OpenAI and Google documentation.

### Fixed

- Project folders from Windows were not matched on other systems, and Claude Code's real limit message was not recognised.

### Security

- A program from the current folder is never run: a planted `claude.cmd` was executed on Windows. Secrets are masked in the stored copy of sessions too.

## [0.2.0] - 2026-12-03

### Added

- A question while the AI works, based on how the project's files use each other.
- Comments on findings, a choice between two advice versions, and optional feedback as a GitHub issue.
- Install instructions for AI agents and a Russian README.

### Changed

- The dashboard is redesigned.
- The license changed from MIT to PolyForm Strict 1.0.0.

## [0.1.0] - 2026-12-02

### Added

- Import of Claude Code sessions into local SQLite storage.
- An AI review of sessions through Claude Code, tied to 43 practices from the Anthropic documentation.
- A local dashboard, a terminal menu, short exercises and ratings for findings.
- Secrets are masked before anything is sent.

[0.7.0]: https://github.com/Anime5hka/projectale/compare/v0.4.0...v0.7.0
[0.4.0]: https://github.com/Anime5hka/projectale/releases/tag/v0.4.0
