# Working on Projectale

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [development guide](docs/development.md) first.

- **Nothing to install.** The program uses the Python standard library (3.10+) and FSRS, copied into `projectale/_vendor/`. A new library has to be pure Python, small, and copied there with its license. The plugin is `hooks/register.tsx`. Dev tools (ruff, pre-commit) live in the `dev` extra and are never imported by the program.
- **Two languages.** Every text a person sees has English and Russian: `projectale/i18n.py`, the `text` object in `projectale/dashboard.js`, `TEXTS` in `hooks/register.tsx`. Russian speaks to the person as «ты». No emoji.
- **Docs in pairs.** `README.md` and `docs/*.md` each have a `.ru.md` twin that says the same thing. Keep the README short, in the shape it has.
- **Data.** Nothing is sent to the authors. Anything that reaches the model is redacted first (`projectale/redact.py`), and only in projects the person allowed. Do not widen what is read without saying so in `docs/privacy.md`.
- **Checks.** `python -m unittest discover -s tests`, `claude plugin test .` and `ruff check .` must pass; `pre-commit run --all-files` runs ruff with the file and secret checks. Add a test for each fix. Don't run `ruff format`: the code keeps its own style.
- **Ask first** about new features and about changes to what the questions or reviews teach.

## Architecture

```
Claude Code logs (~/.claude/projects/*.jsonl)
  -> adapters/claude_code.py   one log -> Session (models.py)
  -> sessions.py               the project's sessions, which ones are new
  -> consent.py                asked once per project before anything is sent
  -> redact.py                 keys, passwords and emails hidden
  -> analyzer.py               review of a session against techniques.json
     exercises.py, quiz.py     questions about the code the AI wrote; review.py repeats missed ones
       via llm.py -> `claude -p` (the person's own Claude Code, no tools, in an empty folder)
  -> storage.py                SQLite in ~/.projectale (config.py)
  -> dashboard.py              local website
     __main__.py               commands and the terminal menu
     hooks/register.tsx        the plugin: runs the program's `ask` and `analyze` commands
```

The plugin is a thin layer. It starts the program from the plugin folder and shows its question above the prompt; everything else happens in Python.

## Key files

| Path | Purpose |
| --- | --- |
| `projectale/__main__.py` | Commands (`analyze`, `quiz`, `ask`, `dashboard`, `menu`, ...); `ask` is what the plugin calls |
| `projectale/adapters/claude_code.py` | Parses Claude Code's JSONL logs into sessions, including files edited by shell commands |
| `projectale/models.py` | Data model: `Session`, `Message`, `Report`, `Finding`, `Tip` |
| `projectale/sessions.py` | Finds a project's sessions and the ones not reviewed yet |
| `projectale/consent.py` | Asks once per project before sessions or code go to the model |
| `projectale/redact.py` | Hides secrets in everything sent to the model |
| `projectale/analyzer.py` | Review prompt and the checks on the model's answer |
| `projectale/techniques.py` | Loads `techniques.json` / `frameworks.json` (Russian texts in `techniques.ru.json`) |
| `projectale/exercises.py` | Picks code the AI edited, asks questions, judges open answers |
| `projectale/quiz.py` | Picks the file to ask about and makes the next question ahead |
| `projectale/profile.py` | `profile.json`: the person's level, known concepts and gaps in each technology; questions are made from it |
| `projectale/technologies.py` | Finds the technologies a file uses and how hard the next question is |
| `projectale/sources.py` | Topics of each technology from `sources.json` (English and Russian): what the next question is about, where to read about it |
| `projectale/knowledge.py` | Level of every concept from the answers, and which concepts are connected on the map |
| `projectale/review.py` | Missed questions come back on the day FSRS picks |
| `projectale/_vendor/` | Copied libraries (FSRS). Don't edit them |
| `projectale/llm.py` | Runs `claude -p` and turns its failures into plain messages |
| `projectale/storage.py` | SQLite storage; `config.py` says where it lives |
| `projectale/dashboard.py` | Local website (`dashboard.css`, `dashboard.js`, `logo.svg`, `fonts/`; `graph.js` draws the knowledge map), in the look of the promo site; `browser_analysis.py` reviews from it |
| `projectale/i18n.py` | English and Russian texts of the program |
| `hooks/register.tsx` | The Claude Code plugin: questions above the prompt, `/projectale` commands |
| `.claude-plugin/plugin.json` | Plugin manifest; `marketplace.json` next to it lists the plugin |
