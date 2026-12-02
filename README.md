# Projectale

An AI coach for people who write code with AI.

Projectale reads your Claude Code sessions, shows the moments where you could have worked better, and suggests a technique for next time. When it really fits a prompt, it also offers an idea: a way of thinking or of setting a task (vertical slice, pre-mortem and others). It trains task setting, decomposition, verification and understanding a project's architecture.

## Install

You need [Claude Code](https://code.claude.com) (logged in) and Python 3.10+.

```
pip install https://github.com/Anime5hka/projectale/archive/main.zip
```

Or let your AI agent do it. Paste this into Claude Code:

> Install Projectale: run `pip install https://github.com/Anime5hka/projectale/archive/main.zip`, then check that `python -m projectale --help` works.

## Use

In your project folder:

```
python -m projectale              # menu
python -m projectale analyze      # review the latest session
python -m projectale dashboard    # open reports and progress in the browser
python -m projectale rate         # mark findings right or wrong, to measure accuracy
python -m projectale quiz         # short questions about your code, e.g. while the AI is generating
```

Other options: `analyze --last 3`, `analyze --project <folder>`, `projects` (lists folders that have sessions). If your Python scripts folder is on PATH, you can type `projectale` instead of `python -m projectale`.

## Where your data goes

- Only sessions of the project you choose are analyzed.
- The analysis runs through your own Claude Code (`claude -p`): a shortened transcript of the session is **sent to Anthropic**, and it uses your usage limits.
- `quiz` sends a part of one code file the AI edited, and your answer.
- Before sending, common kinds of keys, passwords and email addresses are hidden. This is pattern matching and can miss things.
- Reports and a copy of the analyzed sessions are stored on your computer in `~/.projectale/`. The dashboard is reachable only from your computer.

## Status

Early version. Works: Claude Code adapter, technique base (43 practices from Anthropic's documentation), AI analysis, dashboard, micro-exercises (run by hand in a second terminal).
Planned: exercises that appear automatically, an Antigravity adapter, techniques from OpenAI and Google.

## Development

```
python -m unittest discover -s tests -v
```

```
projectale/
  adapters/        — turn tool logs into sessions (Claude Code)
  models.py        — data model: Session, Message, Report, Finding
  techniques.json  — best practices with sources
  frameworks.json  — thinking and task-setting frameworks
  redact.py        — hides secrets before sending
  analyzer.py      — builds the prompt, checks the model's answer
  exercises.py     — questions about your code and feedback on answers
  ui.py            — terminal formatting
  llm.py           — calls `claude -p`
  storage.py       — local SQLite storage
  dashboard.py     — local website (dashboard.css, dashboard.js)
  __main__.py      — commands
tests/             — unit tests
```

## License

MIT
