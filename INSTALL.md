# Install Projectale (instructions for AI agents)

You are installing Projectale for the person you work with. Follow the steps in order.

1. Check the requirements: Python 3.10 or newer (`python --version`, on macOS and Linux possibly
   `python3 --version`) and Claude Code 2.1.335 or newer (`claude --version`). If one is missing, say which and stop.
2. Projectale is a Claude Code plugin with its program inside. Ask the person whether you may install it,
   and with their yes run:

       claude plugin install projectale --marketplace Anime5hka/projectale

   (They can also type `/plugin install projectale --marketplace Anime5hka/projectale` in Claude Code themselves.)
3. Tell the person how to start, in Claude Code: `/projectale on` in a project turns on questions while the AI
   works, and `/projectale` opens the dashboard, where everything else is. A running Claude Code session may
   need a restart to load the plugin.

Only if the person wants the terminal commands, or cannot use the plugin, install with pip instead:

       python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip

If pip answers `externally-managed-environment`, use `pipx install --force` with the same link. Check it with
`python -m projectale --help` (with pipx: `projectale --help`); `python -m projectale` in the project folder opens the dashboard (Ctrl+C stops it).

Do not do these without the person's clear yes:

- `analyze` or `quiz`: Claude reads parts of the person's sessions or code, which uses their limits.
  The first time in a project they show what is sent and ask; run without a terminal they stop there.
  Add `--allow` only after you have shown the person that text and they said yes.
- `feedback`: it can lead to a public GitHub issue.
