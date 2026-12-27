# Questions and levels

[Русский](questions.ru.md) · [Documentation](README.md)

Questions are about the technologies your project uses (React, FastAPI, SQLite and others) and the ideas behind them. The technology comes from a file the AI just edited, but the question is asked in general form, so you learn the idea rather than memorise your project. About one question in five is about how the project itself is built.

![A question about the code: why write to a temporary file, then rename it](assets/question.png)

## Four answers

Every question has four answers, and one is right. The other three are common misconceptions, written to sound just as good. Their order is random, also when a question comes back.

A question starts from a situation or a line of code, often one where you answer for the result: the server returned 500, but the customer sees "Order saved". About one in four medium and hard questions is asked the way an interviewer would, like "What is the difference between `useMemo` and `useCallback`, and when do you need each?"

Questions saved by an older version keep their three answers.

## The hint

If you are not sure, open the hint. It is a question about the one thing that decides the answer, and it does not name the right one. **The hint is there only before you answer.** Once you pick, you see the right answer and why.

A right answer after the hint is not counted as known, so the question comes back soon. A lucky pick without the hint does count, because Projectale cannot tell it from knowledge. Use the hint when you would otherwise guess.

Under the answer, **Explain it more simply** compares the idea with something from everyday life and says where the comparison stops being true.

The hint and the simpler explanation are written together with the question, so these buttons do not use your limits.

## Easy, medium, hard

Projectale reads the imports in the file, plus `package.json`, `requirements.txt` and `pyproject.toml`, to see what your project is built with. In an `.html` page it also looks for scripts, styles and libraries used right there. The line above the question names the technology and the level, like **React · medium**.

- **Easy**: the main job of a thing, in the simplest case. "What does `[x * 2 for x in [1, 2, 3]]` return?"
- **Medium**: what happens, or which way to use. "`count` is 0 and one click runs `setCount(count + 1)` twice. What is on the screen?"
- **Hard**: trade-offs and typical bugs. "An effect with `setInterval` always sees the old `count`. Why?"

Every technology starts at easy and moves on its own, so you can be on hard Python and easy React. Two right answers in a row without the hint take you one level up. A miss takes you one level down, and a right answer after the hint changes nothing. Only the first answer to a question counts here; when it comes back later, the level stays as it is.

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

If a level is off, change it on the Knowledge page. The rest you can edit in the file. If the file has a typo, Projectale names the line and does not change the file.

## Repeats

A missed question comes back the next day. If you get it right, it returns after about 4 days, then after about 17, and then it is done. Another miss makes the waits shorter, so hard questions come up more often. A right answer after the hint comes back in about 2 days. A question you get right the first time without the hint comes back once, after about 4 days. A second right answer shows that you remembered it, and the question is done.

The days are picked by [FSRS](https://github.com/open-spaced-repetition), the open algorithm built into Anki. A copy ships inside Projectale.

Questions about how your project is built are dropped when that code changes, because the answer may no longer be true. Questions about a general concept still come back.

## Levels of knowledge

**Known well** needs right answers at least 3 days apart, so one lucky pick is not enough. A right answer after the hint counts half.

Wrong answers given without opening the hint are listed on the Knowledge page as **Wrong without a hint**. Start with these gaps: often the answer seemed clear.

The map on this page shows every concept as a point. What you know well lights up the space around it, and a gap is an empty ring. A line connects a concept to one you were asked about later in the same area; it does not mean that one follows from the other. Click a concept to see your answers and what else was asked about in the same file.

![The Knowledge page with sample data](assets/knowledge.png)

## Session reviews

A session is reviewed once. After that you see its saved report, and nothing is sent again.

Short messages are judged in context. A quick "fix it" right after the AI showed the error is fine, because everything it needs is already in the session. A gap becomes a finding only when it cost something there, like a redo or a wrong guess.

Every finding comes with a practice from the documentation of Anthropic, OpenAI or Google. There are 84 of them in `projectale/techniques.json`, each with a link to its source. They cover four topics: setting the task, splitting it into steps, architecture and checking the result.
