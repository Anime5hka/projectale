# Questions and levels

[Русский](questions.ru.md) · [Documentation](README.md)

Questions are about the technologies your project uses (React, FastAPI, SQLite and so on) and the ideas behind them. The technology comes from a file the AI just edited, but the question is asked in general form, because the point is to learn the idea, not to memorise your project. About one in five is about how your project itself is built.

![A question about the code: why write to a temporary file, then rename it](assets/question.png)

## Easy, medium, hard

Projectale reads the imports in the file, plus `package.json`, `requirements.txt` and `pyproject.toml`, to see what your project is built with. Above the question you see what it's about, like **React · medium**.

A question starts from a situation or a line of code. About one in four medium and hard ones is asked the way an interviewer would, like "What's the difference between `useMemo` and `useCallback`, and when do you need each?" There are three answers and only one is right, but the other two are meant to sound just as good.

- **Easy**: the main job of a thing, in the simplest case. "What does `[x * 2 for x in [1, 2, 3]]` return?"
- **Medium**: what happens, or which way to use. "`count` is 0 and one click runs `setCount(count + 1)` twice. What's on the screen?"
- **Hard**: trade-offs and typical bugs. "An effect with `setInterval` always sees the old `count`. Why?"

Every technology starts at easy and moves on its own, so you can be on hard Python and easy React. Two sure right answers in a row take you one step up. A miss or "don't know" takes you one step down, and a guess changes nothing. 

## Your profile

Projectale keeps a small file about you, `~/.projectale/profile.json`. It's about what you understand, not about how good the code is, since the AI wrote that:

```json
{
  "technologies": {
    "React": {"level": "medium", "knows": ["state updates"], "gaps": ["useEffect dependencies"]},
    "FastAPI": {"level": "easy", "knows": [], "gaps": []}
  }
}
```

Only your answers fill it. A sure right answer puts the concept in `knows`, a miss or "don't know" puts it in `gaps`, and a guess changes nothing. Answer a gap right later and it moves to `knows`.

Questions are made from this file, about five in one request, so most of them show up right away and your code isn't sent for them. New ones go back to your gaps and skip what you already know.

If a level is off, change it on the Knowledge page. The rest you can edit right in the file. When the file has a typo, Projectale tells you the line and leaves the file alone.

## Repeats

Miss a question and it comes back the next day. Get it right and the next one is about 4 days later, then about 17, and after that it's done. Miss it again and the waits get shorter, so the questions you find hard come up more often. A right answer you marked as a guess comes back sooner than one you were sure about.

The days are picked by [FSRS](https://github.com/open-spaced-repetition), the open algorithm built into Anki. It ships inside Projectale, so there's nothing to install.

Questions about how your project is built are dropped once that code changes, since the answer may not be true anymore. Questions about a general concept still come back.

## Levels

**Known well** needs right answers at least 3 days apart, so one lucky guess won't get you there. An answer you marked as a guess counts half, even when it's right.

Answers you didn't mark as a guess and still got wrong are listed on the Knowledge page as **Sure, but wrong**. Those are usually the gaps worth your time.

![The Knowledge page with sample data](assets/knowledge.png)

## Session reviews

A session that's already been reviewed isn't sent again. You just get its saved report.

Short messages are judged in context. A quick "fix it" right after the AI showed the error is fine, since everything it needs is already there. A gap only becomes a finding when it actually cost something in that session, like a redo or a wrong guess.

Every finding comes with a practice from the documentation of Anthropic, OpenAI or Google. There are 84 of them in `projectale/techniques.json`, each with a link to its source.
