# Questions and levels

[Русский](questions.ru.md) · [Documentation](README.md)

Questions are about the concepts and technologies your code uses (async/await, SQL JOIN, CORS and so on). Each one is taken from a real file the AI edited but asked in general form, because the point is to learn the idea, not to memorise your project. About one in five is about how your project itself is built.

![A question about the code: why write to a temporary file, then rename it](assets/question.png)

## Repeats

Miss a question and it comes back after 3 days. Get it right then, and it comes back after 10 days, then after 20. Another miss along the way starts it over from 3 days.

Questions about how your project is built are dropped once that code changes, since the answer may not be true anymore. Questions about a general concept still come back.

## Levels

**Known well** needs right answers at least 3 days apart, so one lucky guess won't get you there. An answer you marked as a guess counts half, even when it's right.

Answers you didn't mark as a guess and still got wrong are listed on the Knowledge page as **Sure, but wrong**. Those are usually the gaps worth your time.

![The Knowledge page with sample data](assets/knowledge.png)

## Session reviews

A session that's already been reviewed isn't sent again. You just get its saved report.

Short messages are judged in context. A quick "fix it" right after the AI showed the error is fine, since everything it needs is already there. A gap only becomes a finding when it actually cost something in that session, like a redo or a wrong guess.

Every finding comes with a practice from the documentation of Anthropic, OpenAI or Google. There are 92 of them in `projectale/techniques.json`, each with a link to its source.
