# Working on Projectale

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [development guide](docs/development.md) first.

- **No dependencies.** The program uses only the Python standard library (3.10+). The plugin is `hooks/register.tsx`.
- **Two languages.** Every text a person sees has English and Russian: `projectale/i18n.py`, the `text` object in `projectale/dashboard.js`, `TEXTS` in `hooks/register.tsx`. Russian speaks to the person as «ты». No emoji.
- **Docs in pairs.** `README.md` and `docs/*.md` each have a `.ru.md` twin that says the same thing. Keep the README short, in the shape it has.
- **Data.** Nothing is sent to the authors. Anything that reaches the model is redacted first (`projectale/redact.py`), and only in projects the person allowed. Do not widen what is read without saying so in `docs/privacy.md`.
- **Checks.** `python -m unittest discover -s tests` and `claude plugin test .` must pass. Add a test for each fix.
- **Ask first** about new features and about changes to what the questions or reviews teach.
