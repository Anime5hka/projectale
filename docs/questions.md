# Questions and levels

[Русский](questions.ru.md) · [Documentation](README.md)

Questions are about the technologies your project uses (React, FastAPI, SQLite and others) and the ideas behind them. The technology comes from a file the AI just edited, but the question is asked in general form, so you learn the idea rather than memorise your project. About one question in five is about how the project itself is built.

![A question about the code: why write to a temporary file, then rename it](assets/question.png)

## Four answers

Every question has four answers, and one is right. The other three are common misconceptions, written to sound just as good. Their order is random, also when a question comes back.

A question starts from a situation or a line of code, often one where you answer for the result: the server returned 500, but the customer sees "Order saved". The example is made up but close to what you build: a café's page when you make a site for a bakery. About one in four medium and hard questions is asked the way an interviewer would, like "What is the difference between `useMemo` and `useCallback`, and when do you need each?"

Questions saved by an older version keep their three answers.

## The hint

If you are not sure, open the hint. It is a question about the one thing that decides the answer, and it does not name the right one. **The hint is there only before you answer.** Once you pick, you see the right answer and why.

A right answer after the hint is not counted as known, so the question comes back soon. A lucky pick without the hint does count, because Projectale cannot tell it from knowledge. Use the hint when you would otherwise guess.

Under the answer, **Explain it more simply** compares the idea with something from everyday life and says where the comparison stops being true.

The hint and the simpler explanation are written together with the question, so these buttons do not use your limits.

## When a question is wrong

Claude writes the questions, and now and then one of them has two right answers or a false explanation. After a miss or a hint you can press **Wrong question**. Claude goes through the options once more, which takes one short request.

- **The question is wrong.** It is removed together with your answer, so your level, the map and the repeats are as they were before. It is not asked again.
- **The question is right.** You see why, and where the option you picked fails. Your answer still counts.

The check is done by a model too, so it can also be mistaken. In a test with 12 questions it found all 6 planted mistakes and defended all 6 right questions.

## Asking further

In Claude Code, **Ask in chat** puts the question, the right answer and the explanation into your prompt. Add what you want to know and press Enter; nothing is sent before that. The text asks Claude to explain and to leave the code alone. Such a message does not bring up the next question, and session reviews do not judge it.

## Easy, medium, hard

Projectale reads the imports in the file, plus `package.json`, `requirements.txt` and `pyproject.toml`, to see what your project is built with. In an `.html` page it also looks for scripts, styles and libraries used right there. In a Jupyter notebook it reads only the code cells: the notes and the results are left out. It notices programs that a script starts, such as `ffmpeg` or `nmap`. Git counts if the project has a `.git` folder. Docker, Vite, CMake, nginx, Kubernetes, Terraform, Ansible, GitHub Actions and Prometheus count if their files, such as a Dockerfile or `.github/workflows`, are next to the code or above it. A project where Claude has edited only Docker or Terraform files gets questions on those. The line above the question names the technology, the level and a file that uses it, like **React · medium · used in App.tsx**. The example in the question is made up, so do not look for it in that file.

- **Easy**: the main job of a thing, in the simplest case, with other terms explained in brackets. "What does `[x * 2 for x in [1, 2, 3]]` return?"
- **Medium**: what happens, or which way to use. "`count` is 0 and one click runs `setCount(count + 1)` twice. What is on the screen?"
- **Hard**: trade-offs and typical bugs. "An effect with `setInterval` always sees the old `count`. Why?"

Every technology starts at easy and moves on its own, so you can be on hard Python and easy React. Until your first miss or hint, every right answer takes you one level up, so you do not sit through easy questions about what you know. After that it takes two right answers in a row without the hint. When at least three answers are in and four out of five of them are right, technologies you have not been asked about start at medium. When the level goes up, the line under your answer says so. A miss takes you one level down, and a right answer after the hint changes nothing. Only the first answer to a question counts here; when it comes back later, the level stays as it is.

If easy questions are not for you, pick the level yourself on the Knowledge page. You can do it before the first question: once the AI has edited code in the project, the page lists its technologies.

Code rarely shows security programs such as Burp Suite or Wireshark. Under the same list you can tick the ones you use: nmap, Wireshark, Burp Suite, sqlmap, Metasploit, Ghidra, YARA and Frida. Questions about them then come up in every project. They are about reading results and closing what was found, on systems you are allowed to test.

Git, Docker, system design and security are about the whole project, so the line above such a question names no file. Each of them comes up at most once in seven questions, so Git does not crowd out the technologies of your code. The first three questions in a project are about its libraries and languages when such questions are ready. If the project has nothing else to ask about, they come more often.

## Topics

The AI knows React or PostgreSQL well, but when it picks the topics itself it forgets whole parts, such as transactions. So Projectale keeps a list: 1,839 topics, chosen by an AI, each with a page that explains it in a good open repository or docs, such as [System Design Primer](https://github.com/donnemartin/system-design-primer), the React and PostgreSQL docs and the OWASP cheat sheets. The list says which topic builds on which, and new questions follow it.

The list is sorted into 11 directions, such as DevOps, Pentesting and Backend, and each of them has its technologies. Open a direction on the Knowledge page to see the topics of a technology and how well you know each one. A technology can be in several directions: Linux is in DevOps and in Pentesting.

If your code has a server or a database, some questions are about system design: caching, queues, replication. If it has a website, some are about security. Shell scripts, nginx and Ansible bring questions about Linux. No import shows these subjects, so Projectale adds them itself.

After the answer, **Read** opens the part of the source that explains the topic. In Russian it opens the Russian translation, if there is one.

Not every technology has a list yet. For the others, such as Redux or pygame, the AI picks the topics. To add a repository, edit [`sources.json`](../projectale/sources.json); the [development guide](development.md#the-list-of-topics) says how.

## Your profile

Projectale keeps a small file about you, `~/.projectale/profile.json`. It stores what you understand, not how good the code is, because the AI wrote the code:

```json
{
  "technologies": {
    "React": {"level": "medium", "knows": ["state updates"], "gaps": ["useEffect dependencies"]},
    "FastAPI": {"level": "easy", "knows": [], "gaps": []}
  }
}
```

Only your answers fill it. A right answer without the hint puts the concept in `knows`, and a miss puts it in `gaps`. Answer a gap right later and it moves to `knows`.

Questions about technologies are made from this file, about five in one request. Most of them therefore appear at once, and your code is not sent for them. New questions go back to your gaps and skip what you already know.

How much it takes, measured with Sonnet in December 2026:

| Request | Tokens read | Tokens written |
| --- | --- | --- |
| Five questions about technologies | about 2,500 | 2,000 to 3,000 |
| One question about how your project is built | about 4,500 | about 1,500 |
| The review of a short session | about 10,000 | about 1,000 |

A long session takes more. A question that comes back, the hint and the simpler explanation need no request of their own.

If a level is off, change it on the Knowledge page. The rest you can edit in the file. If the file has a typo, Projectale names the line and does not change the file.

## Repeats

A missed question comes back the next day, usually in other words: the same idea with another example, so that remembering the old answer is not enough. The new version is made together with new questions and costs no request of its own. Until it is ready, you see the old one. If you get it right, it returns after about 4 days, then after about 17, and then it is done. Another miss makes the waits shorter, so hard questions come up more often. A right answer after the hint comes back in about 2 days. A question you get right the first time without the hint comes back once, after about 4 days. A second right answer shows that you remembered it, and the question is done. An easy one does not come back if your level in that technology is higher by then. These checks take turns with new questions, while missed questions always come first. The line above a repeated question says which of the two it is: **not known last time** or **to check you still remember**.

The days are picked by [FSRS](https://github.com/open-spaced-repetition), the open algorithm built into Anki. A copy ships inside Projectale.

Questions about how your project is built are dropped when that code changes, because the answer may no longer be true. Questions about a general concept still come back.

The Questions page lists what is coming back and when, for the project you pick. **Repeat now** asks up to five of these questions at once and does not use your limits. An answer given before the day is practice: it is not saved, and the question still comes back on its day.

## Levels of knowledge

**Known well** needs right answers at least 3 days apart, so one lucky pick is not enough. A right answer after the hint counts half.

The table of your technologies shows how far you are in each one. "7 of 26, 3 known well" means that you have been asked about 7 of its 26 topics and know 3 of them well. A technology without a [list of topics](#topics) has no number.

Wrong answers given without opening the hint are listed on the Knowledge page as **Wrong without a hint**. Start with these gaps: often the answer seemed clear.

The map on this page shows every concept as a point. What you know well lights up the space around it, and a gap is an empty ring. Small dim dots are topics nobody asked you about yet, up to one level above yours. A line connects a topic to what it builds on. A concept that is not in the list of topics has no lines. Areas that are often used together lie side by side: the frontend next to JavaScript, the web between JavaScript, Python and databases. Click a point, or a name in the table below, to see your answers, where to read about it and what it is connected to, including topics of other technologies: closures in JavaScript lead to state in React. The search finds a topic by its name or its technology, and Enter opens the next match.

![The Knowledge page with sample data](assets/knowledge.png)

## Session reviews

A session is reviewed once. After that you see its saved report, and nothing is sent again.

Short messages are judged in context. A quick "fix it" right after the AI showed the error is fine, because everything it needs is already in the session. A gap becomes a finding only when it cost something there, like a redo or a wrong guess.

Every finding comes with a practice from the documentation of Anthropic, OpenAI or Google. There are 84 of them in `projectale/techniques.json`, each with a link to its source. They cover four topics: setting the task, splitting it into steps, architecture and checking the result.
