# Inside Claude Code

[Русский](claude-code.ru.md) · [Documentation](README.md)

![A Projectale question above the prompt in Claude Code](assets/claude-code.png)

Nothing's sent anywhere until you type `/projectale on` in a project. `/projectale off` stops the questions in that project, and `/plugin disable projectale@projectale` turns Projectale off everywhere.

To answer, press `1`, `2` or `3` in an **empty** prompt, without Enter. (With Enter the digit goes to Claude as a message, which isn't what you want.) Press `4` if you don't know, `5` first if you're guessing, and `0` to close. If you get it wrong, you'll see how it actually works, with lines from your own code.

Closed a question with `0` before answering? It comes back once, in place of the next one, so no limits go on a new question. The exception is when you've since changed the code it was about and the question no longer holds.

A question shows up when you send Claude a message and it has already edited code in this folder, so a brand-new empty folder won't get one yet. After that it's at most one every 20 minutes.

In a project where you haven't picked yet, "ask questions…?" sits above the prompt. Answer `/projectale on` or `/projectale off` and it's gone for good, or press `0` to hide it for this session.

The plugin and the dashboard speak English or Russian, whichever you write to Claude in. Set `PROJECTALE_LANG=en` or `ru` if you'd rather choose yourself.

## Commands

| Command | What it does |
|---|---|
| `/projectale` | Starts the dashboard for this project and shows its address. It stops when the Claude Code session ends. |
| `/projectale on` / `off` | Turns questions on or off for this project. |
| `/projectale plan on` / `off` | Claude first writes how it understood you: the goal, what it'll do, what it's assuming and how it'll check. For a big task it waits for your yes. More below. |
| `/projectale analyze` | Reviews the latest session here that has your own messages in it. It can take a few minutes and uses your limits, and the report shows up in the dashboard too. |

Where questions are on, a new session that follows one with real work offers `/projectale analyze`. It never runs a review on its own.

Turning Projectale on in a project you've already worked in? Right after `/projectale on` it offers to review your last few sessions there (up to five), so the dashboard has something to show on day one. Press `1` in an empty prompt to start, or `0` and it won't ask again in that project. The review runs in the background, takes a few minutes and uses your limits, and when it's done a line above the prompt says how many findings there are. Sessions that were already reviewed aren't sent again, and the session you're in right now isn't part of it.

If you don't have Python 3.10 or later, the commands tell you where to get it.

Still have the old `projectale-quiz` mod? Remove it with `/plugin uninstall projectale-quiz@projectale`, install Projectale, and type `/projectale on` again in your projects.

## How Claude understood you

With `/projectale plan on`, any message with a task gets a short block before the work starts:

![Claude says how it understood a task before starting it](assets/plan.png)

On a large task (several files or steps), or one where a wrong assumption would change the result, Claude stops after the block and asks. Say yes or correct it, the same way you'd answer a plan. A small, clear task just goes ahead right after the block. Short replies like "yes" or "go on", and plain questions, don't get a block at all.

The "I'm assuming" line is the useful one. It shows what your message left out, and that's usually what the session review would point at later. Here you see it while it's still cheap to fix.

There's no extra model call behind this. Projectale adds a short note to your message and Claude writes the block in its own reply, and it works without `/projectale on`.

The **Progress** page counts those "I'm assuming" lines and shows what your tasks most often leave out: what must stay untouched, the format, how much to do, how to check, or what to do with empty or wrong data. Each one links to the practice that covers it. Answers like "nothing, it's all said" are skipped. It's plain word matching on your computer, again with no model call.

## The dashboard

Type `/projectale` and open the address it gives you. Only your computer can reach it.

1. **Progress.** Press **Review** for new sessions. Each finding shows what you wrote, what was missing and a better prompt you can copy. With plan mode on, you'll also see what you usually leave unsaid.
2. **Questions.** Three short questions at a time. If you're guessing, press **Not sure, guessing** (or G), because a right guess still comes back later. At the end you get a short summary of the round.
3. **Knowledge.** What you know well, what you're still learning, and the answers you were sure of but got wrong.

![The Progress page with sample data](assets/dashboard.png)
