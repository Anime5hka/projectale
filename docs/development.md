# Development

[Русский](development.ru.md) · [Documentation](README.md)

Run the tests:

```
python -m unittest discover -s tests -v
claude plugin test .
```

## Map of the code

```
projectale/
  adapters/        — turn tool logs into sessions (Claude Code)
  models.py        — data model: Session, Message, Report, Finding
  techniques.json  — best practices with sources (Anthropic, OpenAI, Google)
  frameworks.json  — thinking and task-setting frameworks
  redact.py        — hides secrets before sending
  analyzer.py      — builds the prompt, checks the model's answer
  sessions.py      — finds sessions and which ones are new
  exercises.py     — questions about your code and feedback on answers
  quiz.py          — picks the file to ask about, makes the next question ahead
  review.py        — asks missed questions again (3, 10, 20 days)
  consent.py       — asks once per project before anything is sent
  hook.py          — removes the hook of version 0.2
  feedback.py      — builds the text a person may send to the authors
  ui.py            — terminal formatting
  llm.py           — calls `claude -p`
  storage.py       — local SQLite storage
  dashboard.py     — local website (dashboard.css, dashboard.js)
  browser_analysis.py — reviews sessions from the dashboard in the background
  i18n.py          — English and Russian texts
  knowledge.py     — mastery per concept and the layout of the knowledge graph
  __main__.py      — commands
.claude-plugin/    — the plugin manifest and the marketplace that lists it
hooks/             — the plugin's hooks: questions above the prompt, /projectale commands
types/             — types of the plugin's state
tests/             — unit tests
```

Projectale is a standalone Python program (standard library only). The Claude Code plugin is a thin layer over it: `hooks/register.tsx` runs the program from the plugin folder and shows its questions above the prompt.

The license ([PolyForm Strict 1.0.0](../LICENSE)) does not allow changed versions without the author's permission, so please open an [issue](https://github.com/Anime5hka/projectale/issues) instead of a pull request.
