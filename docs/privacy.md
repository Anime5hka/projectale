# Your data

[Русский](privacy.ru.md) · [Documentation](README.md)

Nothing is sent to us. Projectale has no server, no accounts and no analytics. It is a program on your computer, but that does not mean it works offline: the AI part goes through your own Claude Code.

## What stays on your computer

- Reports, questions, answers and a copy of the reviewed sessions live in `~/.projectale/`, and only your user account can read them.
- Only your computer can open the dashboard, and other sites can't embed it.
- For "What you usually leave unsaid", the Progress page reads Claude's plan blocks in the Claude Code logs of the projects it shows and counts them right there. None of that is sent.
- Before your first answer, the Knowledge page looks up the technologies of the project the dashboard was started in, from imports, dependency lists, the programs a script starts and the names of files and folders such as `Dockerfile` or `.github/workflows`, so that you can choose their level. This is done on your computer. `/projectale` counts answers and sessions the same way, on your computer.
- A question you closed with 0 before answering is kept in Claude Code's plugin storage until it comes back. To tell whether its code has changed, the plugin reads that file on your computer.
- The plugin checks whether your prompt line holds only digits, because the keys of a question do not work then, and tells you so. It does not save or send what you type.
- The plugin looks at which tool Claude is about to use and whether Claude Code will ask you about it, so that a question on the screen can warn you that a permission window is coming. It does not read the command, and it saves and sends none of this.

## What Claude reads

The AI work is done by your Claude Code (`claude -p`), like any request you send it, so it uses your limits: about 5,000 tokens for five questions, [measured here](questions.md#your-profile). It happens only in projects you have allowed; the Git worktrees of a project count as that project. In Claude Code, typing `/projectale on` is your yes. In the terminal and the dashboard, Projectale shows you what Claude will read and asks first.

- **Session review** (`/projectale analyze`): a shortened copy of the session.
- **Your profile**, `~/.projectale/profile.json`: your level in each technology, the concepts you know and your gaps. Projectale writes it on your computer from your answers, without a model. You can open it, change it or delete it.
- **Questions about technologies** (about four in five): the profile's part about those technologies, a few of your recent prompts (so that the question is in your language and its example is close to your project), names of concepts you have been asked about, topics from the list inside the plugin and earlier questions. **Your code is not sent.** Projectale finds the technologies on your computer, from imports, dependency lists and the programs a script starts. To put a question you missed in other words, that question and its right answer are sent too. To tell whether you use Git, Docker, nginx or Terraform, Projectale checks that a `.git` folder or their files are there. What is in them is never sent.
- **Questions about how your project is built** (about one in five) and questions you answer in your own words (`quiz --open`): part of one code file the AI edited (of a Jupyter notebook, only its code cells) with its path inside the project, which of those files use each other, the lines that declare functions and classes in up to 3 connected files, a few of your recent prompts, earlier questions and your answer if you typed one. What is in a Dockerfile, a compose file or a Terraform file is never sent.
- **A question you call wrong**: the question, its options, the explanation and the option you picked. If it is about how your project is built, the code file it was made from goes with it. The text of a wrong question stays on your computer and is sent with the earlier questions, so that it is not made again.
- **Ask in chat** writes the question and its explanation into your Claude Code prompt, after what you have already typed there. It is sent when you press Enter, like any message.
- Before that, common kinds of keys, passwords, email addresses and phone numbers are masked, and files with `secret`, `credential`, `.env` or `id_rsa` in their path are never asked about, nor files over 2 MB. This is pattern matching, so it can miss an unusual key.

The [list of topics](questions.md#topics) is part of the plugin, and nothing is downloaded for it. A **Read** link opens someone else's site in your browser, only when you click it.

## Feedback

`feedback` and the link at the bottom of the dashboard open a GitHub issue page with the text filled in (your ratings and comments, the version and your system). The texts of the findings you rated can quote your prompts, so they are added only if you ask for it. You see the whole text first. The text is part of the link, so GitHub receives it when the page opens. The issue is created, and becomes public, only when you press Submit there.

## Uninstall

`/plugin uninstall projectale@projectale` in Claude Code (pip: `python -m pip uninstall projectale`, pipx: `pipx uninstall projectale`). Then delete the folder `~/.projectale/`.
