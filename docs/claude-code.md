# Inside Claude Code

[Русский](claude-code.ru.md) · [Documentation](README.md)

![A Projectale question above the prompt in Claude Code](assets/claude-code.png)

Type `/projectale on` in a project to start. Until then nothing is sent anywhere. `/projectale off` stops the questions in that project, and `/plugin disable projectale@projectale` turns Projectale off everywhere.

Every question has four answers, and one is right. Press the key in an **empty** prompt, **without Enter**: with Enter the digit goes to Claude as a message. In Vim mode the keys work in INSERT.

| Key | Before you answer | When the answer is shown |
|---|---|---|
| `1` `2` `3` `4` | Pick an answer | `1`: **Explain it more simply**, again to hide it, `2`: **Ask in chat**, `3`: **Wrong question** |
| `5` | Open or hide the hint | |
| `9` | In a low window: switch between the question and its answers | |
| `0` | Close | Close |

The hint is there only before you answer. After your pick the question and your answer stay in sight, with the right answer and how the thing works under them, sometimes with lines from your own code. In a low window the question makes room. `3` is there after a miss or a hint. [Questions and levels](questions.md) has the details.

![The right answer, how it works, a link to read more, and the keys 1, 2, 3 and 0](assets/answer.png)

A question closed with `0` before any answer comes back once, in place of the next one, so no limits go on a new question. One that was open at `/clear` or when you left comes with your next message in the project. It does not come back if you have changed the code it was about and the question no longer holds.

Claude Code asks for permission with the same digits. If it is about to ask while you may still be answering, in the first minute of a question, Projectale says so and the window opens a second later. This keeps a digit meant for the question from approving a command. Projectale does not change the decision itself.

A question appears when you send Claude a message and it has already edited code in this folder. In a new, empty folder it comes after the first file Claude writes, also when it writes it with a shell command. If there is such code when you run `/projectale on`, the first question comes right away. After that there is at most one every 10 minutes. If you expected a question and there is none, type `/projectale`: it says whether questions are on here and when the next one comes.

In a project where you have not chosen yet, "ask questions…?" sits above the prompt. `/projectale on` or `/projectale off` removes it for good, and `0` hides it for this session. The choice also holds in every Git worktree of the project.

The plugin and the dashboard speak English or Russian, whichever you write to Claude in. Set `PROJECTALE_LANG=en` or `ru` to choose yourself.

Projectale is developed on Linux and has been tested on Windows. Nobody has checked macOS yet.

## Commands

| Command | What it does |
|---|---|
| `/projectale` | Starts the dashboard for this project and shows its address. Below it: whether questions and the plan are on here, when the next question comes, how many answers were right, which topics came up today, how many questions are coming back and how many sessions are not reviewed. This uses no limits. The dashboard stops when the Claude Code session ends. |
| `/projectale on` / `off` | Turns questions on or off for this project. |
| `/projectale plan on` / `off` | Claude first writes how it understood you: the goal, what it will do, what it assumes and how it will check. For a big task it waits for your yes. More below. |
| `/projectale analyze` | Reviews the latest session here that has your own messages in it. It takes a few minutes and uses your limits. It can also suggest up to two ideas for next time, even when it finds no mistakes. The report also appears in the dashboard. |

Where questions are on, a new session that follows one with real work offers `/projectale analyze`. A review never starts on its own.

In a project that already has sessions, `/projectale on` offers to review the last few of them (up to five), so the dashboard has findings on the first day. Press `1` in an empty prompt to start, or `0` to decline; it does not ask again in that project. The review runs in the background, takes a few minutes and uses your limits. A line above the prompt then says how many findings and ideas for next time there are, and `/projectale` shows the same. Sessions that were already reviewed are not sent again, and the current session is left out.

Without Python 3.10 or later, the commands tell you where to get it.

The old `projectale-quiz` mod has to go first: remove it with `/plugin uninstall projectale-quiz@projectale`, install Projectale, and type `/projectale on` again in your projects.

## How Claude understood you

With `/projectale plan on`, any message with a task gets a short block before the work starts:

![Claude says how it understood a task before starting it](assets/plan.png)

On a large task (several files or steps), or one where a wrong assumption would change the result, Claude stops after the block and asks. Say yes or correct it, as you would with a plan. A small, clear task continues right after the block. Short replies like "yes" or "go on", and plain questions, get no block.

If your message leaves out something the result depends on, as "make the site faster" does, Claude changes nothing yet. It names one or two gaps under "Not said", without suggesting answers, so you work out the clearer task yourself. Add what is missing, or write "go on", and it works on its own assumptions, which it shows first. It should stop like this once for a task, and not for small choices such as a colour. Claude decides what counts as a gap, so it can misjudge one.

The "I'm assuming" line is the useful one. It shows what your message left out, which is usually what a session review would point at later. Here you see it while it is still cheap to fix.

This takes no extra model call. Projectale adds a short note to your message, and Claude writes the block in its own reply. It works without `/projectale on`.

The **Progress** page counts the "I'm assuming" and "Not said" lines and shows what your tasks most often leave out: what must stay untouched, the format, how much to do, how to check, or what to do with empty or wrong data. Each one links to the practice that covers it. Answers like "nothing, it's all said" are skipped. The counting is plain word matching on your computer, without a model, so it can miss an unusual wording.

## The dashboard

Type `/projectale` and open the address it shows. Only your computer can reach it. The pages are dark; the button at the bottom switches to a light theme, and the browser remembers it.

1. **Progress.** Press **Review** for new sessions. Each finding shows what you wrote, what was missing and a better prompt to copy. If there are none, the review says what you did well. With plan mode on, the page also shows what you usually leave unsaid.
2. **Questions.** Three questions at a time, with the same four answers. Keys `1` to `4` answer, and `5` opens the hint. The round ends with a short summary. Below is the list of questions that are coming back, and you can repeat them right away.
3. **Knowledge.** What you know well, what you are still learning, what you got wrong without a hint, and how many topics of each technology you have been through. All topics are here too, by direction: DevOps, Pentesting, Backend and others. Here you also choose the level of questions.

![The Progress page with sample data](assets/dashboard.png)
