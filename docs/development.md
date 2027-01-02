# Development

[Русский](development.ru.md) · [Documentation](README.md)

For the big picture, see the diagram of [how the parts fit together](README.md#how-it-fits-together). [AGENTS.md](../AGENTS.md) has the data flow and a table of the key files.

Run the tests:

```
python -m unittest discover -s tests -v
claude plugin test .
```

Ruff and pre-commit are development tools; the program never imports them. This installs them and turns on the checks for every commit:

```
pip install -e ".[dev]"
pre-commit install
pre-commit run --all-files   # or just: ruff check .
```

The hooks run `ruff check --fix`, the usual file checks (whitespace, JSON/YAML/TOML, large files) and detect-secrets. Do not run `ruff format`: the code keeps its own style.

There is no CI on GitHub; the checks run on your machine. Before pushing, run `sh scripts/check.sh`: it takes the last commit and runs ruff, the plugin tests, a type check of the plugin and, if you have Docker, the unit tests on Python 3.10 and 3.13. To have it run on every push:

```bash
ln -s ../../scripts/check.sh .git/hooks/pre-push
```

## Map of the code

```
projectale/
  adapters/        — turn tool logs into sessions (Claude Code)
  models.py        — data model: Session, Message, Report, Finding
  techniques.json  — best practices with sources (Anthropic, OpenAI, Google); techniques.ru.json has the Russian texts
  techniques.py    — loads the practices and frameworks; MERGED maps folded practices to their twins
  config.py        — where data lives (~/.projectale, or PROJECTALE_DATA_DIR)
  frameworks.json  — thinking and task-setting frameworks
  redact.py        — hides secrets before sending
  analyzer.py      — builds the prompt, checks the model's answer
  sessions.py      — finds sessions and which ones are new
  assumptions.py   — sorts what plan blocks assume ("I'm assuming:") into kinds, for the progress page
  exercises.py     — questions about your code and feedback on answers
  profile.py       — profile.json: your levels, what you know and your gaps, which questions are made from
  technologies.py  — what a file is built with and how hard the next question is
  sources.json     — topics of each technology, what they build on and where to read about them
  sources.py       — picks the topics of the next questions from it
  quiz.py          — picks the file to ask about, makes the next question ahead
  review.py        — asks missed questions again; FSRS picks the day
  _vendor/fsrs/    — copy of py-fsrs (MIT), not edited by hand
  consent.py       — asks once per project before anything is sent
  hook.py          — removes the hook of version 0.2
  feedback.py      — builds the text a person may send to the authors
  ui.py            — terminal formatting
  llm.py           — calls `claude -p`
  storage.py       — local SQLite storage
  dashboard.py     — local website (dashboard.css, dashboard.js, logo.svg)
  graph.js         — draws the knowledge map on a canvas, from the rows of the table under it
  fonts/           — Geologica and JetBrains Mono (OFL), for the local website
  browser_analysis.py — reviews sessions from the dashboard in the background
  i18n.py          — English and Russian texts
  knowledge.py     — mastery per concept, from the answers
  __main__.py      — commands
.claude-plugin/    — the plugin manifest and the marketplace that lists it
hooks/             — the plugin's hooks: questions above the prompt, /projectale commands, plan mode
types/             — types of the plugin's state
tests/             — unit tests
```

Projectale is a standalone Python program (the standard library plus a copy of FSRS). The Claude Code plugin is a thin layer over it: `hooks/register.tsx` runs the program from the plugin folder and shows its questions above the prompt.

Projectale is under the [MIT license](../LICENSE). Pull requests are welcome: see [contributing](../CONTRIBUTING.md).

## The list of topics

`projectale/sources.json` has four parts. `sources` are the repositories with the address of their pages. `directions` say which technologies belong to DevOps, Pentesting and so on. `near` are pairs of topics from different technologies that the map connects. `subjects` are the topics:

```json
{"name": "Foreign keys", "ru": "Внешние ключи", "level": "easy", "source": "pg", "at": "tutorial-fk", "after": ["Primary key"], "also": ["foreign key"]}
```

`at` is the page, and the part of it after `#`. `after` names the topics it builds on. `also` lists other names the AI gives it, so that old answers count for the topic. A subject says in `for` which technologies it belongs to. Three subjects have `with` instead: a file with one of these technologies gets the subject as well. Put a new subject in at least one direction.

Take a repository that explains things rather than collects links, and that is still updated. Write the topic names yourself and do not copy text. Then check the links:

```
python scripts/check_sources.py react.dev   # only the links with this in them
```
