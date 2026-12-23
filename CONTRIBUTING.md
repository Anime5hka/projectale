# Contributing to Projectale

Thanks for wanting to help! Bug reports and small, focused fixes are the most useful thing right now, and so is simply trying Projectale on your own projects and telling me what happened. It's an early version, and I'm the one steering it.

## Project direction

If you want to add a feature, change what the questions or reviews teach, or change what gets stored or read, please talk to me **before you build it**. Open an [idea](https://github.com/Anime5hka/projectale/issues/new?template=idea.yml) with the problem and the behavior you'd like. It saves us both from a PR that can't be merged.

Roughly: a fix brings back what was meant to happen, and anything that changes what's meant to happen is a proposal.

## Pull requests

Keep each PR to one problem, with the tests and docs that change needs. Nobody should have to install anything besides Projectale, so please don't add dependencies. The one library it uses, FSRS, is copied into `projectale/_vendor/`.

In the description, cover:

- The problem, with a link to the issue if there is one.
- What changed and why it fixes the problem.
- How you verified it, and what you did not test.

Plain, short language is great. It's fine if an AI helped you write it (Projectale is built that way too), but you're the one answering for the description, the code and the tests.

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

Use the [bug form](https://github.com/Anime5hka/projectale/issues/new?template=bug.yml). It asks for your Claude Code, Python and plugin versions, the steps, what you expected and what happened instead.

Please don't post session logs, code or keys you wouldn't publish, since issues are public. Security problems go through [private reporting](SECURITY.md).

Projectale is licensed under [MIT](LICENSE).
