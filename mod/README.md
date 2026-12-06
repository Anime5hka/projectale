# projectale-quiz

A thin entry into the Projectale program from Claude Code. Projectale itself is a Python program and works without this mod.

- While Claude Code works, a short question about your own project appears above the prompt. Press 1, 2 or 3 in an empty prompt to answer, without Enter. Nothing is sent until you type /projectale on in a project, because parts of your code go to Anthropic. /projectale off stops it.
- /projectale analyze analyzes the latest session of this project (it uses your limits).
- /projectale dashboard starts the dashboard for this project and shows its address, until the session ends.
- Where questions are on, a new session after one with work offers /projectale analyze. Nothing is analyzed by itself.

It needs the Projectale program: see the README at the root of the repository. Without it, the commands show how to install it.

Install: /plugin install projectale-quiz --marketplace Anime5hka/projectale
Tests: claude plugin test mod
