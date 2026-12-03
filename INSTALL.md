# Install Projectale (instructions for AI agents)

You are installing Projectale for the person you work with. Follow the steps in order.

1. Check the requirements: Python 3.10 or newer (`python --version`, on macOS and Linux possibly
   `python3 --version`) and Claude Code (`claude --version`). If one is missing, say which and stop.
2. Install:

       python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip

   If pip answers `externally-managed-environment`, use pipx instead and write `projectale`
   wherever these instructions say `python -m projectale`:

       pipx install --force https://github.com/Anime5hka/projectale/archive/main.zip

3. Check it: `python -m projectale --help` must list the commands.
4. Tell the person how to start: run `python -m projectale` in their project folder, in their own terminal.

Do not do these without the person's clear yes:

- `analyze` or `quiz`: they send parts of the person's sessions or code to Anthropic and use their limits.
  The first time in a project they show what is sent and ask; run without a terminal they stop there.
  Add `--allow` only after you have shown the person that text and they said yes.
- To show how it works without sending anything, `python -m projectale demo` is always safe.
- Installing the optional mod (`/plugin install projectale-quiz --marketplace Anime5hka/projectale`, or `claude plugin install projectale-quiz --marketplace Anime5hka/projectale`).
- `feedback`: it can lead to a public GitHub issue.
