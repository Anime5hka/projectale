# Contributing to Projectale

Bug reports, focused fixes, documentation and testing are welcome. Projectale is an early version led by its author.

## Project direction

Discuss new features, changes to what the questions or reviews teach, and changes to what is stored or read **before implementation**. Open an [idea](https://github.com/Anime5hka/projectale/issues/new?template=idea.yml) and explain the problem and the behavior you propose.

A fix restores intended behavior; changing what the intended behavior should be is a proposal.

## Pull requests

**Keep each PR focused on one problem.** Include the tests and documentation that change needs. Projectale uses only the Python standard library: do not add dependencies.

Explain:

- The problem, with a link to the issue if there is one.
- What changed and why it fixes the problem.
- How you verified it, and what you did not test.

Use clear, short language. AI-assisted and hand-written contributions follow the same standards. You are responsible for the description, the code and the tests.

### Verification

```
python -m unittest discover -s tests
claude plugin test .
```

Lint and the other checks run through pre-commit. Set it up once:

```
pip install -e ".[dev]"
pre-commit install
pre-commit run --all-files
```

After that every commit runs `ruff check`, and also looks for trailing whitespace, broken JSON, YAML or TOML, files over 500 KB and anything that looks like a key or password. Ruff and pre-commit are only for working on Projectale; the program itself still needs nothing but Python. Please don't run `ruff format`, since it'd rewrite the style of the whole codebase.

If a change touches what Claude reads, say whether you tried it with the real model or with mocked answers. See the [development guide](docs/development.md) for a map of the code.

## Bug reports

Use the [bug form](https://github.com/Anime5hka/projectale/issues/new?template=bug.yml). Include the Claude Code, Python and plugin versions, what you did, what you expected and what happened.

Do not post session logs, code or keys you would not publish. Security problems go through [private reporting](SECURITY.md).

Projectale is licensed under [MIT](LICENSE).
