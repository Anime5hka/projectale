# Changelog

Notable changes to Projectale, newest first. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Projectale is in beta.

v0.4.0, v0.7.0, v0.8.0, v0.9.0, v0.10.0, v0.11.0, v0.12.0, v0.12.1, v0.13.0, v0.14.0, v0.14.1, v0.14.2, v0.15.0, v0.15.1, v0.16.0, v0.17.0 and v0.18.0 went out as GitHub releases. The other versions are dated by their commits.

## [Unreleased]

## [0.18.0] - 2027-01-02

### Added

- Topics are sorted into 11 directions: Frontend, Backend, Databases, DevOps, Pentesting, AI and data and others. Each has its technologies, and one technology can be in several.
- **All topics** in the dashboard, opened from the Knowledge page: choose a direction and a technology to see its topics, what each builds on and how well you know it. Before, the page sent you to the site.
- Linux, GitHub Actions and Ansible, 20 topics each, 1,839 in all. GitHub Actions is noticed by the folder `.github/workflows`, Ansible by its files and commands, and Linux comes with shell scripts, nginx and Ansible.

## [0.17.0] - 2027-01-02

### Added

- 827 more topics, 1,779 in all: every technology now has at least 12, and the common ones 30 to 75. Before, many had four or five, and then the model picked the topic itself.
- The Knowledge page says how many topics the whole list has and links to it. The map still shows only your technologies.

### Changed

- The next question can come after 10 minutes, not 20. `/projectale on` during the pause says how long is left.
- Basics come first in every technology: "Selecting rows" is asked before "Primary key".
- After an answer the question and your pick stay above the right answer, so there is something to compare. In a low window they make room, as before.
- The question, its answers and the other keys stand apart, the first line says that it is Projectale asking, and `code` has its own color instead of backticks.
- `/projectale analyze` answers in the chat as plain text, without the box and the indents of the terminal.
- On the Progress page the list of answered questions is called **Your answers**, and a wrong one is marked "Missed", not "Not yet".

### Fixed

- In a new folder the first question did not come when Claude wrote the files with a shell command or a small script, though `/projectale on` had promised it. The same when that command wrote the file and then failed in its own check.
- On a phone the map cut the names of areas at its sides, and a small area could get its name next to another one.
- **Read** under 13 Java topics opened old addresses of dev.java.
- After a short task the question came without a warning. The line "Projectale is preparing a question…" now stays until it is there.
- With no reviews yet, the Progress page said "if there are none" right under a list of sessions ready to review.

## [0.16.0] - 2026-12-28

### Added

- 331 more topics, 952 in all, on what open projects really use: 4,465 repositories in 23 fields were counted. New are Vite, Express, MySQL, GraphQL, gRPC, nginx, pytest, Vitest, Playwright, NumPy, Jupyter, scikit-learn, PyTorch, Hugging Face, MCP, the APIs of AI models, vector search, Kubernetes, Terraform, Prometheus, AWS, Electron, Tauri, Chrome extensions, Godot, GLSL, FFmpeg, Arduino, ROS, OpenCV, Solidity, CMake and Tokio.
- Topics for eight security programs: nmap, Wireshark, Burp Suite, sqlmap, Metasploit, Ghidra, YARA and Frida. Code rarely shows them, so you tick the ones you use on the Knowledge page.
- Projectale notices programs that a script starts, such as `ffmpeg`, and what a project is built with by its files, such as `nginx.conf`. What is in Docker and Terraform files is still never sent.

## [0.15.1] - 2026-12-28

### Fixed

- A person who writes in English could get questions in Russian: one Russian word was left in the rules for the model. It is now sent only to those who write in Russian, and a question in Russian is not shown to somebody who never wrote a Russian letter. The other way round, a person who writes in Russian no longer gets a question in English.
- `/projectale analyze` showed only Claude Code's spinner for a minute or two, so it looked stuck and people typed it again. The line above the prompt now says that the review is running.

## [0.15.0] - 2026-12-28

### Added

- The **Questions** page lists the questions that are coming back, with the day, and **Repeat now** asks them at once. Before the day it is practice, and the day stays.
- `/projectale` also says whether questions and the plan are on here, when the next question comes, how your answers go, today's topics, how many questions are coming back and how many sessions are not reviewed.
- Topics for Svelte, Angular, Three.js, Tailwind CSS, PHP, Laravel, Kotlin, Swift, Flutter, Dart, Spring, ASP.NET Core, Rails, Shell, Unity and C: 193 more, 621 in all, from twenty more open repositories and docs. Questions about these technologies now go through a list, and **Read** opens the page of the docs.
- The docs say how many tokens a request takes: five questions about technologies are about 5,000 on Sonnet.
- You can choose the level of each technology on the Knowledge page before the first question. `/projectale on` says so.

### Changed

- A name in the table on the Knowledge page opens that topic on the map, and so does a link under "Worth repeating" on the Progress page.
- The dashboard opened from the terminal menu works next to it. Before, the menu stayed on the screen and ignored
  every number until Ctrl+C.
- A question still open at `/clear`, `/exit` or a resume was lost. Now it comes with your next message in the project.
- Missed questions were lost when a project folder was renamed or moved. They now follow it once you allow Projectale in the new place.
- Projects made only of Jupyter notebooks or Docker files got no questions. From a notebook only the code cells are read, without the notes and the results. What is in a Dockerfile or a compose file is never sent.
- A review without findings now says what you did well, with your own words quoted.
- If you know nearly everything you are asked, technologies you have not been asked about start at medium.
- Easy questions explain the other technical terms they use, in brackets.
- Files with other endings of the same languages counted as no code: `.mjs`, `.cjs`, `.mts`, `.cc`, `.hpp`, `.kts`, `.scss`, `.less`, `.ps1`. Lua, GDScript and R are new.
- Tiny helpers such as `clsx`, `dotenv` and `tqdm` are not asked about, and unknown libraries come up less often than frameworks.
- An easy question you knew is not asked again once your level in that technology is higher.
- Phone numbers are hidden before anything reaches the model.
- The sessions chart says that it shows the 20 latest sessions while the numbers count all.
- A `.h` header written in C++ counts as C++, not C.
- Projects on Laravel, Spring, ASP.NET Core and Rails get questions on system design and web security, like other servers.
- In a project with nothing but Docker or Git, questions stopped after the second one.
- A limit such as `max_tokens: 200000` is no longer hidden as if it were a secret.
- When the model answers in an unexpected form, the message no longer ends with a piece of raw JSON.
- Four topics have the Russian names developers use, such as «Пропсы Vue».
- While they are empty, the Knowledge and Questions pages say what will be there.
- The full-screen button of the map turns into "Exit full screen" when the map is open.
- "and 12 more" under **Coming back** opens the rest of the list.
- The table on the Knowledge page shows the 30 weakest topics, and the rest open with one press. After a year of answers the page was forty screens long.
- An empty line now separates a question from Claude's last line above it, where there is room.
- In a low window the answers now stand under the last sentence of the question, so you see what is asked.
- In Russian, "System design" and "Web security" above a question and on the Knowledge page are now in Russian too.
- `5` now also hides the hint, and `1` under an answer hides the simple words. A second press used to put the digit into the prompt line, where the keys stopped working and Enter sent it to Claude.
- If a digit gets into the prompt line, the keys of a question stop working. The question now says so and how to get out of it.
- A review with no findings now says what it looked at: how you set tasks, split them into steps, checked the result and chose the architecture. An idea under it stands under its own heading, **Ideas for next time**.
- A question you closed without an answer comes back once, as before, and the line above it now says so.
- Until your first answer, the question says how to answer: press the digit, without Enter.
- `/projectale on` names the folder it was turned on for and says how many tokens the questions take. `/projectale` links to the page on what is sent to Claude.
- When a right answer takes you to a harder level, the line under it says so.
- The search on the map finds topics by technology and by their name in the other language, says how many it found, and Enter goes through them. The legend explains the lines.
- The line above a question says **used in App.tsx** instead of the file name alone: the example in the question is made up.
- The Questions page says what will appear under **Coming back** while it is empty.
- Questions you already knew are checked in turn with new ones. Before, somebody who answered everything right got only old questions for days. Missed questions still come first. When a new question cannot be made, for example because the limits are used up, a known one is asked instead.
- A question that comes back says why: it was not known last time, or it checks that you still remember.
- The Progress page says when an answered question comes back, and whether it was right later. A session with ideas but no findings shows the ideas, and there is no empty chart when nothing was found.
- `/projectale` also shows how the review of your past sessions goes and what it found. Its line above the prompt was easy to miss.
- Git, Docker, system design and security come up at most once in seven questions each. In a one-file Python project almost half of the questions were about Git. These questions no longer name a file they have nothing to do with, and they rarely come among the first three.
- Questions with a made-up example no longer call it "your app" or "your code", and one about a made-up site or page starts with "Imagine". The example is close to what you build: a café's page when you make a site for a bakery. In a test "your app" came up in 13 questions of 60 before and in 1 after.

### Fixed

- After five sessions in a row with only talk and no edits, questions stopped and Projectale said that no code by the AI was found. It now looks further back, at up to 40 sessions.
- A digit pressed for a question could approve a command: Claude Code asks for permission with the same digits, and its window takes one the moment it opens. Now, while a question is fresh, Projectale says that the window is coming and it opens a second later. In automatic modes nothing waits.
- Every new Git worktree, such as one from `claude --worktree`, asked for permission again, and its missed questions were lost with its folder. A worktree now shares the permission, the plan setting and the answers of its repository. On the Progress page they are one project. If you turned Projectale on only inside a worktree, type `/projectale on` once more.
- After the computer's clock was set back, no question came until the old time was reached again.
- In a new project the first task brought no question, because there was no code yet when you sent it. Now the question comes after the first file Claude writes.
- Explanations of how your project is built sometimes ended with a guess about what a change would do, and the guess was wrong. In a test on 48 questions there were 6 such mistakes before and 1 after.
- The Progress and Knowledge pages showed backticks in questions instead of code.
- After the review of past sessions the plugin said there was nothing to fix even when it had ideas for next time. Now it counts them too.
- A question about how your project is built could go out of date while Claude was still working on the file, and it came back later all the same. Now it does not come back, and the answer says that the code has changed.
- Answers to repeated questions were missing from the numbers in `/projectale`.
- Two more ways of writing a secret are hidden from the model: a value after a space (`ENV API_TOKEN ...`, `storePassword "..."`) and inside a call (`token = create("...")`).
- Code that only names a secret stays as it is: `secret = os.environ["KEY"]`, `password: string` and the line after `if not token:` reached the model as `[HIDDEN]`, as if a key were written there.
- After Claude Code has deleted a project's old sessions, the Questions page still offers its missed questions, and a question that is due comes first.
- A Russian message with file names or a pasted error counted as English, so questions and reviews could lose the «ты» form. Code and lines of a log no longer count.
- A block opened at the lower edge of the window, such as **Not asked yet** on the Knowledge page, seemed not to open. Now the page moves up to show what is in it.
- When the database could not be read, the dashboard closed the connection and the browser showed its own empty error. Now the page says what is wrong and what to do.
- When the `~/.projectale` folder could not be created, the program stopped with a traceback. Now it says what is wrong in one line.
- A library file that the AI edited inside `node_modules` or `site-packages` is no longer asked about.

## [0.14.2] - 2026-12-27

### Changed

- Related areas lie side by side on the knowledge map: the frontend next to JavaScript, the web between JavaScript, Python and databases. Their places went by size alone before.
- A concept on the map also shows the topics of other technologies it meets in practice, such as closures in JavaScript for state in React. This changes only the map, not what you are asked.
- pandas and machine learning are in the area **Data & ML** instead of **Machine learning**.

### Fixed

- Lines on the map that meant nothing: a concept outside the list of topics was tied to the one asked before it, and **Connected** listed neighbours by alphabet from the same file.
- A topic that builds on two others had a line to only one of them.
- Five topics built on something unrelated, such as goroutines on structs and interfaces. The order of questions in Go, Java, Python, Node.js and system design changes a little.
- An area whose name found no room on the map was left without one, most often on a phone.

## [0.14.1] - 2026-12-27

### Fixed

- A session whose log held half an emoji, left where a long output was cut, could not be reviewed, and the review had already used your limits.
- A message of control characters only, such as Ctrl+V sent by accident, or an edit with a file name too long to exist stopped questions and reviews in the project.
- A repeat answered while its question was being put in other words forgot that answer and came back too early.
- A missed question that you later answered right in other words stayed in **Wrong without a hint**.
- When the other words of a missed question turned out to be wrong, the question itself was lost too. Now it waits again.
- A doubted question about your code is checked against the lines it quotes. In a long file Claude often got another part.
- On the dashboard, a check that ended after the round spoiled the score of the next one. Now it corrects the summary it belongs to.
- A question could name a file that does not use its technology, and the terminal offered simpler words for a question just found wrong.
- The same word in two languages, such as closures in JavaScript and in Go, was one point on the map, and an answer about one changed the other.

## [0.14.0] - 2026-12-27

### Added

- **Wrong question**: after a miss or a hint, Claude can check a question that seems wrong to you. A wrong one is removed with your answer, from your level, the map and the repeats, and is not asked again. If the question was right, you see why. Works in Claude Code, on the dashboard and in the terminal.
- **Ask in chat**: puts the question and its explanation into the Claude Code prompt, so you can ask further. Nothing is sent until you press Enter.
- The table of technologies shows how many topics of each one you have been asked about and how many you know well, such as "7 of 26, 3 known well".

## [0.13.0] - 2026-12-27

### Added

- A list of 428 topics from 33 open repositories and docs, such as System Design Primer, the React and PostgreSQL docs and the OWASP cheat sheets. Questions follow it, so whole parts of a technology are no longer forgotten.
- Questions about system design for code with a server or a database, and about web security for websites.
- Questions about Git and Docker in projects that use them.
- A question you missed comes back in other words, so that remembering the old answer is not enough. This costs no extra request.
- The knowledge map shows topics nobody asked you about yet, and its lines lead to what a topic builds on.
- After an answer, a link to the part of the source that explains the topic.

### Changed

- Your level is found faster: until the first miss or hint, every right answer takes you one level up.
- The right option stands out less: wrong ones are made from it, and no option explains itself.
- A session review sends about 44% less text of its own. The model gets the signs of each practice and when it is fine; the summary and the example are for you. In 84 made-up sessions with one mistake each, and in real ones, it found as much as before.
- With `/projectale plan on`, the full instructions go to Claude once per session and again after a compaction. Later tasks get a short reminder, so they fill less of the conversation.

### Fixed

- A question about how the project is built could include up to 900 characters of code from a connected file without functions, such as a stylesheet. Now only the lines that declare functions and classes are sent from connected files.
- The privacy page said nothing leaves before you press Submit on a feedback issue. GitHub receives the text when the page opens, and the docs now say so.

## [0.12.1] - 2026-12-26

### Added

- `/projectale plan on` stops at a vague task such as "make the site faster". Claude names what is not said and lets you add it, or you tell it to go on.

### Changed

- A question you answered right at once comes back a single time, after about 4 days. Without that second answer its concept could never become "known well".

### Fixed

- After Claude ran `cd` into a subfolder, questions stopped and the plugin asked for permission again, as in a new project.
- Pressing an answer twice saved two answers, and holding Enter on the Questions page skipped the explanation.
- Typing `/projectale on` again erased the open question.
- Notifications and other messages nobody typed no longer start a question, clear an unread answer or change the language. Commands typed with `!` are not taken for prompts in a review.
- More kinds of keys and passwords are hidden before anything reaches the model, among them GitLab, Atlassian, Sentry, Vault, Yandex and VK keys, cookies, and passwords in commands and in plain words. The search for them is about 4 times faster.
- The map: on a phone an opened concept stays near its area, and lines no longer cross names where there is room. Very long names no longer stretch the pages.
- Files saved by PowerShell or Notepad (UTF-16, BOM) are read, so their libraries are found.
- Levels can be saved with many technologies, and two folders of one name can be told apart on the Progress page.
- A damaged database, or a folder that can't be written to, gives a message that says what to do.
- Passwords and keys in code files saved as UTF-16 (Windows PowerShell) were not hidden from the model.
- More ways of setting a password in code are hidden from the model: `password := "..."`, `os.environ["TOKEN"] = "..."`, a default after `||` or in `get("KEY", "...")`, `<password>` tags.
- In a low terminal window, 80x24 among them, the last answers were out of sight and their keys did nothing. The question and its answers now take turns there: `9` switches.
- Two quick `/projectale` commands started two dashboards.
- While a question or a review is being made, a screen reader no longer reads the text again every second.
- `analyze --last -1` reviewed almost every session of the project; numbers below 1 are refused now.
- With every file asked about once, the next question could be about a nearly empty one.
- A page with its scripts and styles inside was seen as HTML alone, so an app of one `.html` file got no questions about its JavaScript, CSS or libraries. Libraries loaded with a `<script>` tag (Three.js, Chart.js, jQuery and others) are found too.
- A React component or a Next.js page that doesn't import React or Next.js, as most don't now, was seen as JavaScript or TypeScript alone.
- Dates were those of UTC, so a session at night could be shown a day early or late.
- Closing a dashboard page while it waited printed a Python error in the terminal.
- `--project .`, `--project ../app` and a linked folder found no sessions.
- `dashboard --port 99999` ended with a Python error.
- Questions and reviews came in Russian to people who write in Kazakh or Ukrainian. They come in the language of the messages now, as for every other language.
- `/projectale plan on` did nothing for messages in Chinese or Japanese.
- The knowledge map was empty when about 30 concepts or more came from one file, as in a one-page site.
- A review or a question stopped from outside left its request to the model running, on your limits.
- Addresses of practices whose pages moved.

## [0.12.0] - 2026-12-25

### Added

- A new map on the Knowledge page. What you know well lights up the space around it, a gap is an empty ring, and a line leads to what you were asked about next in the same area. You can zoom, drag, search, keep only one level, open it on the full screen and click a concept to see its answers.

### Changed

- The dashboard has a new look: a deep teal ground, a lighter type, the menu on the left of a wide screen, and sand color for gaps. The light theme follows it.
- Reviews and questions use less of your limits. The base of practices is sent once and read from the cache for the next reviews in a row, the steps Claude took between your messages are shortened, and your own effort level no longer applies to Projectale's requests. In our measurements one review costs about half as much, five short ones in a row about six times less, and a question about a quarter less.
- The README, the plugin description and the terminal menu now say plainly what Projectale does: it teaches software development and how to give tasks to an AI. The word "coach" is gone.
- The docs say exactly when a question comes back: about 2 days after a right answer with the hint, and never after a right first answer without it.

### Fixed

- When Claude's answer didn't have four different options, the error was called unknown. It now says the answer came in an unexpected form and that trying again usually helps.

## [0.11.0] - 2026-12-25

### Added

- Questions have four answers now, and there's no "Don't know". Not sure? Open the hint with key 5 before you answer. It replaces the "guessing" mark: a right answer after a hint isn't counted as known, so the question comes back.
- "Explain it more simply" under an answer: the same thing compared with something from everyday life, and where the comparison stops working. It's written along with the question, so it costs no extra request.
- Ten practices on finding bugs, tests, data and safety: log what goes in and out of each part, see the new test fail without the fix, take expected answers from outside the code, check that functions and packages exist, ask why a removed check was there, commit each working step, ask which rows were dropped, try to open someone else's data, treat text in files as data, find out what puts a change live. The ideas come from open skill collections, each checked against a public Anthropic or Google guide.
- One more practice: write the key part yourself when you want to learn. Two older entries now mention `/goal` and letting the AI quiz you before a pull request.

### Changed

- The dashboard looks like the [site](https://anime5hka.github.io/projectale/) now: the same type and three colors, space instead of cards. Long lists show five rows and open on a click, and during a round the page holds only the question. The fonts come with the program, so the pages still work offline.
- The dashboard is dark by default and no longer follows the system. The button at the bottom switches to light, and it's remembered.
- Ten similar practices were folded into others, like "trace one flow" into "understand unfamiliar code before changing it", so the base holds 84 as before. What they looked for moved along, and so do your old findings. Ten entries got a line more, for example on asking for several possible causes of a bug.
- Far fewer words in the README and on the dashboard pages. The docs are rewritten to say what happens and where the limits are, and they now list every key.
- Questions about technologies now start from a concrete situation or a line of code, often one where you answer for the result, like a customer who paid twice. Explanations also say what the thing affects. About one in four medium and hard ones is asked the way an interviewer would. Wrong answers are written to sound as good as the right one.
- `profile.json` now holds what you know and your gaps in each technology, filled only by your answers. New questions go back to the gaps. The style, the goal and the first guess at your levels are gone, so your prompts are no longer read for the profile. Your levels are kept, and the lists are filled from earlier answers.

### Removed

- INSTALL.md, which repeated SKILL.md. Agents install Projectale by following SKILL.md.
- CITATION.cff, the code of conduct and the project's internal plan.

### Fixed

- Code inside a question and its answers looks like code on the Questions page.
- Keys of about 25 more services (Kaggle, Groq, Vercel, Supabase, Notion and others) are now hidden before anything reaches the model.
- On a phone, the knowledge graph opens in its middle and shows that it scrolls sideways.
- Techniques are easier to tap on a phone.
- Enter on "Explain it more simply" opens the explanation. It used to skip to the next question.
- When a review fails, trying again clears the old error.
- A long file or function name no longer makes the page wider than the screen.
- On the knowledge graph, dots no longer cover the name of an area with many concepts.
- `projectale projects` says when there are no sessions yet, and `projectale --version` works.

## [0.10.0] - 2026-12-23

### Added

- Questions come in three levels: easy, medium and hard. They're about the frameworks and other technologies your project uses, and each technology has its own level that follows your answers. You see it above the question.
- A profile, `~/.projectale/profile.json`: your level in each technology, how to ask you and what you want to learn. Claude writes it once and you can change it on the Knowledge page.

### Changed

- Questions about technologies are made from the profile, about five in one request. They use fewer of your limits, most show up right away, and your code isn't sent for them.

## [0.9.0] - 2026-12-23

### Changed

- Repeats adapt to your answers. A missed question comes back the next day, then after about 4 and 17 days while you get it right, and more often if you keep missing it. It used to be 3, 10 and 20 days for everyone. The timing comes from FSRS, the open algorithm built into Anki, and it ships inside the plugin, so there's still nothing to install.
- The practice base goes from 92 to 82. Ten practices said nearly the same thing as another one, like "save progress" next to "log decisions". What they looked for moved into the one that stayed, and so do your old findings.
- The README badges are files in the repo now, so they load even where shields.io doesn't.

## [0.8.0] - 2026-12-23

### Added

- Right after `/projectale on` in a project you've already worked in, Projectale offers to review your last few sessions there (up to five), so the dashboard has findings on the first day. Nothing starts until you press `1`, and it uses your limits.
- The plugin has an icon.

### Changed

- The practice base is down from 123 to 92. Duplicates between the OpenAI and Google sets were folded together, and practices you can't really spot in a coding session were dropped. In seven live reviews a new practice showed up only once, while the review prompt got about twice as long. Old findings move to the practice that took over, so your reports keep them.
- Reviews go easier on short messages. If the session already has what a quick "fix it" leaves out, like the error that was just shown, it isn't flagged. A gap only counts when it actually cost a redo or a wrong guess.
- In Russian, reviews and answer checks don't guess your gender anymore (no more «ты написал»).

### Fixed

- With a recent Claude Code, `/projectale` didn't work at all: the agent skill added in 0.7.0 was loaded under the same name and took the command. The skill is now called `projectale-setup`.
- Reviews sometimes mentioned message numbers like "[254]" that you can't see anywhere. They're taken out now.
- The Russian Knowledge page showed area names in English. They're in Russian now.

## [0.7.0] - 2026-12-22

### Added

- `/projectale plan on`. Before starting a task, Claude writes down how it understood you, what it's going to do, what it assumes and how it'll check the result. On bigger tasks it stops and waits for your yes.
- The Progress page now shows what you usually leave unsaid. It counts the "I'm assuming" lines from those plan blocks and links each kind to the practice that covers it. There's no model call behind it, just word matching on your machine.
- The technique base grew from 49 to 123 practices. Most of the new ones come from the OpenAI and Google docs, plus one about giving facts and a way to check instead of magic phrases. Two practices that said the same thing were merged.
- The plugin, the dashboard and `/projectale analyze` answer in the language you write in, English or Russian. Set `PROJECTALE_LANG` if you'd rather pick it yourself.
- Files for people who want to help out. There's a CONTRIBUTING.md, an AGENTS.md for coding agents, a code of conduct, issue and pull request templates, CITATION.cff, this changelog, and a SKILL.md that tells an AI agent how to install and use Projectale.

### Changed

- If you close a question with 0 before answering, it comes back once instead of a new one. That way it doesn't cost you another request.
- You can mark an answer as a guess with key 5 in Claude Code. A right guess comes back later, like a miss.
- Questions now show up in auto mode too. Files the AI changed by running a script in the shell used to be invisible to Projectale.
- Big projects are a lot faster. A 55 MB session used to take minutes to prepare and now takes under a second, and the dashboard stays quick with hundreds of sessions.
- The license is MIT again.

### Fixed

- The terminal quiz crashed when you typed a plain answer, and it saved guesses as if you were sure.
- The "ask questions in this project?" line came back after every message and you couldn't get rid of it. Pressing 0 now hides it until the next session.
- When a message could be read two ways, the review quietly picked one. It now says the message was unclear.

### Security

- Projectale hides more kinds of secrets, PGP keys included, and strips terminal control codes from model answers and logs. It never asks about files inside folders named like secrets. The dashboard can't be embedded in another site, and stored data is readable only by your user.

## [0.6.0] - 2026-12-18

### Changed

- Projectale is now a single Claude Code plugin with the Python program bundled inside. You only need Python 3.10 or later; pip is still there if you want the terminal commands.
- It replaces the old `projectale-quiz` mod. If you had it, uninstall it and type `/projectale on` again in your projects.

## [0.5.0] - 2026-12-18

### Added

- Missed questions come back after 3, 10 and 20 days.
- Each answer can be marked as a guess. The dashboard shows one question per card and ends a round with a short summary of what's coming back.
- Typing `/projectale` on its own opens the dashboard. Feedback moved there too, and the old terminal menu is now `projectale menu`.

### Changed

- A concept only counts as known well after right answers at least 3 days apart, so one lucky day isn't enough.

### Fixed

- On Windows, the mod mistook the Microsoft Store `python` alias for a real Python. It also reported Projectale as missing when the program was just slow to answer.
- Missed questions about general concepts were dropped as soon as the AI touched the file again, so most of them never came back.
- A review could arrive in a language nobody asked for. One English session got its review in Spanish.

## [0.4.0] - 2026-12-06

Released on GitHub as a pre-release.

### Added

- Questions are about the concepts your code uses, like async/await, SQL joins or CORS, and they're asked in general form. You learn the idea instead of memorising your own project. About one in five still asks how your project fits together.
- A new Knowledge page in the dashboard with a graph of every concept you've been asked about, split into known well, learning and worth repeating.
- The Claude Code mod got `/projectale analyze` and `/projectale dashboard`. It offers to review your last session but never starts a review on its own.
- `dashboard --project <folder>`.

### Removed

- The offline demo (`projectale demo`). A new one will come later.

## [0.3.0] - 2026-12-03

### Added

- Questions moved into Claude Code as a mod. It stays off until you type `/projectale on`, and missed questions get asked again.
- A Russian interface, with Russian descriptions for every technique.
- The first review or question in a project now shows exactly what will be sent and asks before anything leaves your computer.
- From the dashboard you can review new sessions, ask about your code and see how a project is going.
- Six practices from the OpenAI and Google docs.

### Fixed

- Projects created on Windows weren't recognised on other systems, and Claude Code's real usage-limit message wasn't caught.

### Security

- Projectale never runs a program from the current folder anymore. On Windows, a `claude.cmd` planted in the project could be executed. Secrets are also masked in the stored copy of your sessions now.

## [0.2.0] - 2026-12-03

### Added

- A question pops up while the AI works, based on how your project's files use each other.
- You can comment on findings, choose between two versions of advice and send feedback as a GitHub issue if you want to.
- Install instructions for AI agents, and a Russian README.

### Changed

- A redesigned dashboard.
- The license changed from MIT to PolyForm Strict 1.0.0.

## [0.1.0] - 2026-12-02

### Added

- First version. Projectale imports your Claude Code sessions into a local database and has Claude review them against 43 practices from the Anthropic docs.
- A local dashboard, a terminal menu, short exercises and a way to rate each finding.
- Secrets are masked before anything goes to the model.

[0.18.0]: https://github.com/Anime5hka/projectale/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/Anime5hka/projectale/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/Anime5hka/projectale/compare/v0.15.1...v0.16.0
[0.15.1]: https://github.com/Anime5hka/projectale/compare/v0.15.0...v0.15.1
[0.15.0]: https://github.com/Anime5hka/projectale/compare/v0.14.2...v0.15.0
[0.14.2]: https://github.com/Anime5hka/projectale/compare/v0.14.1...v0.14.2
[0.14.1]: https://github.com/Anime5hka/projectale/compare/v0.14.0...v0.14.1
[0.14.0]: https://github.com/Anime5hka/projectale/compare/v0.13.0...v0.14.0
[0.13.0]: https://github.com/Anime5hka/projectale/compare/v0.12.1...v0.13.0
[0.12.1]: https://github.com/Anime5hka/projectale/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/Anime5hka/projectale/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/Anime5hka/projectale/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/Anime5hka/projectale/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/Anime5hka/projectale/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/Anime5hka/projectale/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/Anime5hka/projectale/compare/v0.4.0...v0.7.0
[0.4.0]: https://github.com/Anime5hka/projectale/releases/tag/v0.4.0
