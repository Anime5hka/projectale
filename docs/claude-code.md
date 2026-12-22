# Inside Claude Code

[Русский](claude-code.ru.md) · [Documentation](README.md)

![A Projectale question above the prompt in Claude Code](assets/claude-code.png)

- Nothing is sent until you type `/projectale on` in a project. `/projectale off` stops the questions there; `/plugin disable projectale@projectale` turns Projectale off everywhere.
- Answer by pressing `1`, `2` or `3` in an **empty** prompt, without Enter (with Enter it goes to Claude as a message); `4` if you do not know, `5` first if you are guessing, `0` closes. A wrong answer shows how it works, with lines from your code. A question closed with `0` before you answer comes back once in place of the next one, unless a change in your code made it wrong, so no limits are spent on a new one.
- A question shows up when you send Claude a message and it has already edited code in this folder; a new empty folder has none yet. After that, at most one in 20 minutes.
- In a project where you have not chosen yet, "ask questions…?" stays above the prompt. Answer `/projectale on` or `/projectale off` and it goes away; `0` hides it for this session.
- The plugin and the dashboard speak English or Russian, following the language you write to Claude in. Set `PROJECTALE_LANG=en` or `ru` to choose.

## Commands

| Command | What it does |
|---|---|
| `/projectale` | Starts the dashboard for this project and shows its address. It stops when the Claude Code session ends. |
| `/projectale on` / `off` | Turns questions on or off for this project. |
| `/projectale plan on` / `off` | Claude first writes how it understood you: the goal, what it will do, what it assumes, how it will check. For a big task it waits for your yes. See below. |
| `/projectale analyze` | Reviews the latest session here that has your own messages. It can take a few minutes and uses your limits. The report is in the dashboard too. |

- Where questions are on, a new session after one with work offers `/projectale analyze`. It never analyzes by itself.
- Without Python 3.10+, the commands say where to get it.
- Had the older `projectale-quiz` mod? Remove it with `/plugin uninstall projectale-quiz@projectale`, then install Projectale and type `/projectale on` again in your projects.

## How Claude understood you

With `/projectale plan on`, a message with a task gets a short block before the work:

![Claude says how it understood a task before starting it](assets/plan.png)

- A large task (several files or steps), or one where an assumption could change the result: Claude stops after the block and asks. Answer yes or correct it, as with a plan.
- A small, clear task: Claude goes on right after the block.
- Short replies ("yes", "go on") and questions get no block.
- "I'm assuming" shows what your message left out. Usually that is what the session review points to later, so you see it while it is cheap to fix.
- No extra model call is made: Claude writes the block in its own reply, from a short note Projectale adds to your message. It needs no `/projectale on`.
- The **Progress** page counts these lines: what your tasks most often leave out (what must stay untouched, the format, how much to do, how to check, empty or wrong data), each with a link to the practice that covers it. Answers like "nothing, it is all said" are skipped. It is word matching on your computer, with no model call.

## The dashboard

Type `/projectale` and open the address it gives. It is reachable only from your computer.

1. **Progress:** press **Review** for new sessions. Each finding shows what you wrote, what was missing and a better prompt to copy. With plan mode on, it also shows what you usually leave unsaid.
2. **Questions:** three short questions at a time. Press **Not sure, guessing** (or G) if you guess: a right guess still comes back. At the end you see how the round went.
3. **Knowledge:** what you know well, what you are learning, and the answers you were sure of but got wrong.

![The Progress page with sample data](assets/dashboard.png)
