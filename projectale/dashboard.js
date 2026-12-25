// Small additions on top of the server-rendered pages. Without JavaScript the pages still work.
"use strict";

const TEXT = {
  en: {
    copy: "Copy prompt", copied: "Copied", copyFailed: "Select the text and press Ctrl+C",
    search: "Search techniques", all: "All", nothing: "Nothing found.",
    isRight: "Is this finding right?", yes: "Yes", no: "No",
    better: "Which version is better?", version: "Version", saved: "Saved, thank you",
    failed: "Not saved. Is the dashboard still running in the terminal?",
    questionOf: (n, total) => `Question ${n} of ${total}`, again: "asked again",
    difficulty: { easy: "easy", medium: "medium", hard: "hard" },
    making: "Making a question, usually under a minute", unknown: "Don't know",
    right: "Right", notQuite: (n) => `Not quite. It is ${n}.`, from: "From",
    seeAgain: "This one comes back soon.", next: "Next question",
    score: (r, total) => `Right: ${r} of ${total}`, more: "3 more questions", retry: "Try again",
    lost: "No answer from the dashboard. Is it still running in the terminal?",
    keys: "Keys: 1-4 to answer, G to mark a guess.",
    guessing: "Not sure, guessing", luckyGuess: "Right, though a guess. It comes back soon.",
    hint: "Hint", hintWrong: "Not quite. Hint", show: "Show the answer", simpler: "Explain it more simply",
    second: "Right, on the second try",
    finish: "See how it went", summaryTitle: "This round",
    marks: { good: "Right", guessed: "Right, a guess", second: "Second try", missed: "Missed", unknown: "Didn't know" },
    comeBack: (n) => (n === 1 ? "1 question comes back soon." : `${n} questions come back soon.`),
    allKnown: "Nothing to repeat.",
    newTitle: "Not reviewed yet", review: "Review",
    newCount: (n) => (n === 1 ? "1 new session" : `${n} new sessions`),
    allow: "Allow and continue", cancel: "Not now",
    reviewNote: "Your Claude Code reads a shortened copy of each session, which uses your limits. "
      + "Usually 1-2 minutes per session.",
    reviewing: (k, n, title) => `Session ${k} of ${n}: ${title}`, reviewed: "Done. Opening the reports…",
    busy: "Another review is running. Wait for it to finish.",
  },
  ru: {
    copy: "Скопировать запрос", copied: "Скопировано", copyFailed: "Выдели текст и нажми Ctrl+C",
    search: "Поиск техник", all: "Все", nothing: "Ничего не найдено.",
    isRight: "Замечание верное?", yes: "Да", no: "Нет",
    better: "Какой вариант лучше?", version: "Вариант", saved: "Сохранено, спасибо",
    failed: "Не сохранилось. Дашборд ещё запущен в терминале?",
    questionOf: (n, total) => `Вопрос ${n} из ${total}`, again: "повтор",
    difficulty: { easy: "лёгкий", medium: "средний", hard: "сложный" },
    making: "Готовлю вопрос, обычно меньше минуты", unknown: "Не знаю",
    right: "Верно", notQuite: (n) => `Не совсем. Правильно: ${n}.`, from: "Из",
    seeAgain: "Этот вопрос скоро вернётся.", next: "Следующий вопрос",
    score: (r, total) => `Верно: ${r} из ${total}`, more: "Ещё 3 вопроса", retry: "Попробовать снова",
    lost: "Дашборд не отвечает. Он ещё запущен в терминале?",
    keys: "Клавиши: 1–4 — ответ, G или П — «угадываю».",
    guessing: "Не уверен, угадываю", luckyGuess: "Верно, хоть и наугад. Вопрос скоро вернётся.",
    hint: "Подсказка", hintWrong: "Не совсем. Подсказка", show: "Показать ответ", simpler: "Объясни проще",
    second: "Верно, со второй попытки",
    finish: "Посмотреть итог", summaryTitle: "Итог занятия",
    marks: { good: "Верно", guessed: "Верно, наугад", second: "Со второй попытки", missed: "Ошибка", unknown: "Не знаю" },
    comeBack: (n) => `${n} ${["вопрос скоро вернётся", "вопроса скоро вернутся", "вопросов скоро вернутся"][ruForm(n)]}.`,
    allKnown: "Повторять нечего.",
    newTitle: "Ещё не разобраны", review: "Разобрать",
    newCount: (n) => `${n} ${["новая сессия", "новые сессии", "новых сессий"][ruForm(n)]}`,
    allow: "Разрешить и продолжить", cancel: "Не сейчас",
    reviewNote: "Твой Claude Code читает сокращённую копию каждой сессии, это тратит лимиты. "
      + "Обычно 1–2 минуты на сессию.",
    reviewing: (k, n, title) => `Сессия ${k} из ${n}: ${title}`, reviewed: "Готово. Открываю отчёты…",
    busy: "Уже идёт другой разбор. Дождись, пока он закончится.",
  },
};
// Russian plural form of n: 1 сессия, 2 сессии, 5 сессий.
function ruForm(n) {
  const ones = n % 10, tens = n % 100;
  return tens >= 11 && tens <= 14 ? 2 : ones === 1 ? 0 : ones >= 2 && ones <= 4 ? 1 : 2;
}

const text = TEXT[document.documentElement.lang] || TEXT.en;

function element(tag, className, content) {
  const node = document.createElement(tag);
  node.className = className;
  if (content) node.textContent = content;
  return node;
}

// The model marks names from the code with `backticks`: show them as code, as text nodes, never as HTML.
function withCode(tag, className, content) {
  const node = element(tag, className, null);
  String(content || "").split(/`([^`\n]+)`/).forEach((part, index) => {
    if (part) node.append(index % 2 ? element("code", "", part) : document.createTextNode(part));
  });
  return node;
}

// A "Copy" button next to every suggested prompt.
for (const quote of document.querySelectorAll(".quote.better")) {
  if (!navigator.clipboard) break;
  const button = element("button", "copy", text.copy);
  button.type = "button";
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(quote.textContent);
      button.textContent = text.copied;
    } catch {
      button.textContent = text.copyFailed;
    }
    setTimeout(() => (button.textContent = text.copy), 2000);
  });
  quote.after(button);
}

// A tooltip for the chart of findings per session: every skill at that session, values first.
for (const chart of document.querySelectorAll(".chart[data-skills]")) {
  const names = chart.dataset.skills.split("|");
  const keys = chart.dataset.skillKeys.split("|");
  const tip = element("div", "chart-tip", null);
  tip.hidden = true;
  tip.setAttribute("role", "tooltip");
  document.body.append(tip);
  const place = (x, y) => {
    const box = tip.getBoundingClientRect();
    tip.style.left = `${Math.min(x + 14, innerWidth - box.width - 8)}px`;
    tip.style.top = `${Math.max(8, y - box.height - 10)}px`;
  };
  for (const bar of chart.querySelectorAll(".bar")) {
    bar.querySelector("title")?.remove(); // the tooltip replaces the browser's own
    const fill = () => {
      const title = element("p", "", null);
      title.append(element("strong", "", bar.dataset.title));
      title.dir = "auto";
      const rows = bar.dataset.counts.split(",").map((value, index) => {
        const row = element("p", "row", null);
        const key = element("i", "", null);
        key.style.setProperty("--key", `var(--${keys[index]})`);
        row.append(key, element("b", "", value), names[index]);
        return row;
      });
      tip.replaceChildren(title, element("p", "muted", bar.dataset.date), ...rows);
      tip.hidden = false;
    };
    bar.addEventListener("pointerenter", fill);
    bar.addEventListener("pointermove", (event) => place(event.clientX, event.clientY));
    bar.addEventListener("pointerleave", () => (tip.hidden = true));
    bar.addEventListener("focus", () => {
      fill();
      const box = bar.getBoundingClientRect();
      place(box.right, box.top);
    });
    bar.addEventListener("blur", () => (tip.hidden = true));
  }
}

// Rating buttons on findings: is it right, and which version is better.
// On a phone the knowledge graph is wider than the screen: start in its middle, not at an empty edge.
for (const graph of document.querySelectorAll(".graph")) {
  graph.scrollLeft = (graph.scrollWidth - graph.clientWidth) / 2;
}

const token = document.querySelector("meta[name='projectale-token']")?.content;

function choiceRow(label, options, current, send) {
  const row = element("div", "rate");
  row.append(element("span", "label", label));
  for (const [value, name] of options) {
    const button = element("button", "filter", name);
    button.type = "button";
    button.setAttribute("aria-pressed", String(value === current));
    button.addEventListener("click", async () => {
      if (await send(value)) {
        for (const other of row.querySelectorAll("button")) {
          other.setAttribute("aria-pressed", String(other === button));
        }
      }
    });
    row.append(button);
  }
  return row;
}

for (const card of document.querySelectorAll(".finding[data-session]")) {
  if (!token) break;
  const status = element("p", "muted rate-status");
  status.setAttribute("role", "status");
  const send = async (fields) => {
    try {
      const reply = await fetch("/rate", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Projectale-Token": token },
        body: JSON.stringify({
          session: card.dataset.session, index: Number(card.dataset.index),
          technique: card.dataset.technique, ...fields,
        }),
      });
      status.textContent = reply.ok ? text.saved : text.failed;
      return reply.ok;
    } catch {
      status.textContent = text.failed;
      return false;
    }
  };
  const correct = { yes: true, no: false }[card.dataset.correct];
  card.append(choiceRow(text.isRight, [[true, text.yes], [false, text.no]], correct,
    (value) => send({ correct: value })));
  if (card.dataset.versions === "2") {
    const choice = Number(card.dataset.choice) || undefined;
    card.append(choiceRow(text.better, [[1, `${text.version} 1`], [2, `${text.version} 2`]], choice,
      (value) => send({ choice: value })));
  }
  card.append(status);
}

// Questions about the person's code. The server keeps the right answers until one is given.
async function post(path, body) {
  const reply = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Projectale-Token": token },
    body: JSON.stringify(body),
  });
  if (!reply.ok) throw new Error(String(reply.status));
  return reply.json();
}

const profileForm = document.getElementById("profile");
profileForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = profileForm.querySelector("[role='status']");
  const levels = {};
  for (const select of profileForm.querySelectorAll("select")) {
    levels[select.dataset.technology] = select.value;
  }
  try {
    await post("/profile", { levels });
    status.textContent = text.saved;
  } catch {
    status.textContent = text.failed;
  }
});

// Asked once per project before its sessions or code are sent.
// Resolves true once allowed, false if declined, null if the dashboard did not answer.
function askConsent(project, reply, place) {
  return new Promise((done) => {
    const panel = element("section", "panel consent", null);
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", reply.title);
    const allow = element("button", "primary", text.allow);
    const cancel = element("button", "", text.cancel);
    allow.type = cancel.type = "button";
    const buttons = element("div", "consent-buttons", null);
    buttons.append(allow, cancel);
    // "- " lines become a list, the others stay paragraphs.
    const list = element("ul", "consent-text", null);
    const parts = [element("h2", "", reply.title), list];
    for (const line of reply.text.split("\n")) {
      if (line.startsWith("- ")) list.append(element("li", "", line.slice(2)));
      else if (line.trim()) parts.push(element("p", "muted", line));
    }
    panel.append(...parts, buttons);
    allow.addEventListener("click", async () => {
      allow.disabled = cancel.disabled = true;
      try {
        await post("/consent", { project });
        panel.remove();
        done(true);
      } catch {
        panel.replaceChildren(element("p", "error-text", text.lost));
        done(null);
      }
    });
    cancel.addEventListener("click", () => {
      panel.remove();
      done(false);
    });
    place(panel);
    allow.focus();
  });
}

const area = document.getElementById("quiz");
if (area && token) {
  const TOTAL = 3;
  const select = document.getElementById("project");
  const start = element("button", "primary", area.dataset.start);
  let number = 0;
  let right = 0;
  let onKey = null;
  let results = []; // this round: { question, explanation, mark }
  let sure = true;
  let missed; // the first try of this question, once its hint is on show

  document.querySelector(".needs-js")?.remove();
  start.type = "button";
  document.addEventListener("keydown", (event) => {
    if (onKey && !event.ctrlKey && !event.metaKey && !event.altKey) onKey(event.key);
  });

  const show = (...nodes) => {
    onKey = null;
    area.replaceChildren(...nodes);
  };

  const failure = (message) => {
    const again = element("button", "primary", text.retry);
    again.type = "button";
    again.addEventListener("click", ask);
    const panel = element("section", "panel", null);
    panel.append(element("p", "error-text", message), again);
    show(panel);
    again.focus();
  };

  async function ask() {
    const waiting = element("section", "panel quiz-card", null);
    const status = element("p", "muted", text.making + "…");
    waiting.append(header(null), status);
    show(waiting);
    const begun = Date.now();
    const clock = setInterval(() => {
      const seconds = Math.round((Date.now() - begun) / 1000);
      status.textContent = `${text.making}… ${seconds} ${document.documentElement.lang === "ru" ? "с" : "s"}`;
    }, 1000);
    const left = TOTAL - number;
    try {
      let reply = await post("/quiz/next", { project: select.value, left });
      if (reply.status === "consent") {
        clearInterval(clock);
        const yes = await askConsent(select.value, reply, (panel) => show(panel));
        if (yes === null) return failure(text.lost);
        return yes ? ask() : area.replaceChildren(start);
      }
      while (reply.status === "working") {
        await new Promise((done) => setTimeout(done, 1500));
        reply = await post("/quiz/poll", { job: reply.job, left });
      }
      if (reply.status === "error") return failure(reply.message);
      showCard(reply.id, reply.card);
    } catch {
      failure(text.lost);
    } finally {
      clearInterval(clock);
    }
  }

  // The round's place on top: QUESTION 2 OF 3, a bar of steps, the file asked about.
  function header(card) {
    const head = element("div", "quiz-head", null);
    head.append(element("span", "step", text.questionOf(number, TOTAL)));
    const bar = element("div", "steps", null);
    bar.setAttribute("aria-hidden", "true");
    for (let n = 1; n <= TOTAL; n += 1) bar.append(element("i", n <= number ? "done" : "", null));
    head.append(bar);
    if (card) {
      head.append(element("span", "file", card.file));
      if (card.technology) {
        head.append(element("span", "chip", `${card.technology} · ${text.difficulty[card.difficulty]}`));
      }
      if (card.review) head.append(element("span", "chip", text.again));
    }
    return head;
  }

  function showCard(id, card) {
    sure = true;
    missed = undefined;
    const panel = element("section", "panel quiz-card", null);
    const question = withCode("h2", "", card.question);
    question.dir = "auto";
    const list = element("div", "options", null);
    const buttons = card.options.map((option, index) => {
      const button = element("button", "option", null);
      button.type = "button";
      button.dir = "auto";
      button.append(element("b", "", `${index + 1}`), withCode("span", "", option));
      button.addEventListener("click", () => answer(id, card, index, buttons, panel));
      return button;
    });
    const unknown = element("button", "option quiet", null);
    unknown.type = "button";
    unknown.append(element("b", "", "4"), element("span", "", text.unknown));
    unknown.addEventListener("click", () => answer(id, card, null, buttons, panel));
    list.append(...buttons, unknown);
    // Pressed before answering: a right guess is not counted as known.
    const guess = element("button", "guess", text.guessing);
    guess.type = "button";
    guess.setAttribute("aria-pressed", "false");
    const toggle = () => {
      sure = !sure;
      guess.setAttribute("aria-pressed", String(!sure));
    };
    guess.addEventListener("click", toggle);
    panel.append(header(card), question, list, guess, element("p", "muted keys", text.keys));
    show(panel);
    onKey = (key) => {
      const picked = ["1", "2", "3"].indexOf(key);
      if (picked >= 0 && !buttons[picked].disabled) answer(id, card, picked, buttons, panel);
      if (key === "4") answer(id, card, null, buttons, panel);
      if (["g", "G", "п", "П"].includes(key)) toggle();
    };
    buttons[0].focus();
  }

  async function answer(id, card, picked, buttons, panel) {
    const keys = onKey;
    onKey = null;
    for (const button of panel.querySelectorAll("button")) button.disabled = true;
    let result;
    try {
      result = await post("/quiz/answer", { id, picked, sure: picked === null ? null : sure });
    } catch {
      return failure(text.lost);
    }
    panel.querySelector(".guess")?.remove();
    panel.querySelector(".keys")?.remove();
    if (result.hint) { // a second try: the same options without this one, and the hint
      missed = picked;
      const hint = withCode("p", "hint", `${picked === null ? text.hint : text.hintWrong}: ${result.hint}`);
      hint.dir = "auto";
      hint.setAttribute("role", "status");
      panel.querySelector("h2").after(hint);
      for (const button of panel.querySelectorAll("button")) button.disabled = false;
      if (picked !== null) {
        buttons[picked].disabled = true;
        buttons[picked].classList.add("wrong");
      }
      panel.querySelector(".option.quiet span").textContent = text.show;
      onKey = keys;
      buttons[picked === 0 ? 1 : 0].focus();
      return undefined;
    }
    const second = missed !== undefined;
    const guessed = result.right && !sure && !second;
    if (result.right && !second) right += 1;
    results.push({ question: card.question, explanation: result.explanation, back: result.back,
      mark: result.right ? (second ? "second" : guessed ? "guessed" : "good")
        : (second ? missed : picked) === null ? "unknown" : "missed" });
    buttons[result.correct].classList.add("correct");
    if (picked !== null && !result.right) buttons[picked].classList.add("wrong");

    const verdict = element("p", result.right ? "verdict good" : "verdict", result.right
      ? (second ? text.second : guessed && result.back ? text.luckyGuess : text.right)
      : text.notQuite(result.correct + 1));
    const explanation = withCode("p", "", result.explanation);
    explanation.dir = "auto";
    panel.append(verdict, explanation);
    if (result.simple) {
      const simpler = element("button", "guess", text.simpler);
      simpler.type = "button";
      simpler.addEventListener("click", () => {
        const words = withCode("p", "", result.simple);
        words.dir = "auto";
        simpler.replaceWith(words);
        go.focus();
      });
      panel.append(simpler);
    }
    if (!result.right || second) {
      if (result.quote && !result.right) {
        panel.append(element("p", "label", `${text.from} ${result.file}`), element("pre", "quote code", result.quote));
      }
      if (result.back) panel.append(element("p", "muted", text.seeAgain));
    }
    const last = number >= TOTAL;
    const go = element("button", "primary", last ? text.finish : text.next);
    go.type = "button";
    go.addEventListener("click", () => {
      if (last) return summary();
      number += 1;
      ask();
    });
    panel.append(go);
    onKey = (key) => key === "Enter" && document.activeElement !== go && go.click();
    go.focus();
  }

  // What this round showed, like the end of a lesson: each question, and what comes back.
  function summary() {
    const panel = element("section", "panel quiz-card summary", null);
    const title = element("h2", "", text.summaryTitle);
    const list = element("ul", "", null);
    for (const item of results) {
      const row = element("li", item.mark, null);
      const question = withCode("p", "", item.question);
      question.dir = "auto";
      row.append(element("span", "mark", text.marks[item.mark]), question);
      if (item.mark !== "good") {
        const why = withCode("p", "muted", item.explanation);
        why.dir = "auto";
        row.append(why);
      }
      list.append(row);
    }
    // Only misses and guesses come back soon; a right, sure repeat waits longer.
    const back = results.filter((item) => item.back && item.mark !== "good").length;
    const allGood = results.every((item) => item.mark === "good");
    const more = element("button", "primary", text.more);
    more.type = "button";
    more.addEventListener("click", begin);
    panel.append(title, element("p", "score", text.score(right, TOTAL)), list,
      element("p", "muted", back ? text.comeBack(back) : allGood ? text.allKnown : ""), more);
    show(panel);
    more.focus();
  }

  function begin() {
    number = 1;
    right = 0;
    results = [];
    ask();
  }

  start.addEventListener("click", begin);
  area.replaceChildren(start);
}

// New sessions on the progress page: review them without going back to the terminal.
const newArea = document.getElementById("new-sessions");
const seconds = (since) => `${Math.round((Date.now() - since) / 1000)} ${document.documentElement.lang === "ru" ? "с" : "s"}`;

async function review(project, row) {
  for (const button of newArea.querySelectorAll("button")) button.disabled = true;
  const status = element("p", "review-status", null);
  status.setAttribute("role", "status");
  row.append(status);
  const begun = Date.now();
  let progress = { done: 0, total: 0, current: "" };
  const draw = () => {
    status.textContent = progress.total
      ? `${text.reviewing(Math.min(progress.done + 1, progress.total), progress.total, progress.current)}… ${seconds(begun)}`
      : `… ${seconds(begun)}`;
  };
  const clock = setInterval(draw, 1000);
  const stop = (message) => {
    clearInterval(clock);
    status.textContent = message;
    for (const button of newArea.querySelectorAll("button")) button.disabled = false;
  };
  try {
    const started = await post("/analyze/start", { project });
    if (started.status === "consent") {
      clearInterval(clock);
      status.remove();
      // The buttons stay off while the question is open, so only one panel is ever shown.
      const yes = await askConsent(project, started, (panel) => row.append(panel));
      if (yes) return review(project, row);
      for (const button of newArea.querySelectorAll("button")) button.disabled = false;
      return undefined;
    }
    if (started.status === "busy") return stop(text.busy);
    if (!started.job) return location.reload();
    for (;;) {
      progress = await post("/analyze/poll", { job: started.job });
      draw();
      if (progress.status === "error") return stop(progress.message);
      if (progress.status === "done") break;
      await new Promise((done) => setTimeout(done, 2000));
    }
    clearInterval(clock);
    status.textContent = text.reviewed;
    location.reload();
  } catch {
    stop(text.lost);
  }
}

if (newArea && token) {
  post("/analyze/new", {}).then(({ projects }) => {
    if (!projects.length) return;
    const panel = element("section", "panel new-sessions", null);
    panel.append(element("h2", "", text.newTitle));
    for (const item of projects) {
      const row = element("div", "new-row", null);
      const about = element("div", "", null);
      const name = element("strong", "", item.name);
      name.dir = "auto";
      const titles = element("p", "muted", item.titles.join(" · "));
      titles.dir = "auto";
      about.append(name, " · ", text.newCount(item.count), titles);
      const button = element("button", "primary", text.review);
      button.type = "button";
      button.addEventListener("click", () => review(item.project, row));
      row.append(about, button);
      panel.append(row);
    }
    panel.append(element("p", "muted note", text.reviewNote));
    newArea.replaceChildren(panel);
  }).catch(() => {});
}

// Search and skill filter for the technique library.
const groups = document.querySelectorAll("[data-skill]");
if (groups.length) {
  const search = element("input", "search");
  search.type = "search";
  search.placeholder = text.search;
  search.setAttribute("aria-label", text.search);

  const filters = element("div", "filters");
  const status = element("p", "muted");
  status.setAttribute("role", "status");
  let chosen = "";

  const apply = () => {
    const words = search.value.trim().toLowerCase();
    let shown = 0;
    for (const group of groups) {
      let visible = 0;
      for (const item of group.querySelectorAll("details")) {
        const match = (!chosen || group.dataset.skill === chosen) &&
          item.textContent.toLowerCase().includes(words);
        item.hidden = !match;
        if (match) visible += 1;
      }
      group.hidden = visible === 0;
      shown += visible;
    }
    status.textContent = shown ? "" : text.nothing;
  };

  const choices = [["", text.all], ...[...groups].map((g) => [g.dataset.skill, g.dataset.name])];
  for (const [skill, name] of choices) {
    const button = element("button", "filter", name);
    button.type = "button";
    button.setAttribute("aria-pressed", String(skill === ""));
    button.addEventListener("click", () => {
      chosen = skill;
      for (const other of filters.children) other.setAttribute("aria-pressed", String(other === button));
      apply();
    });
    filters.append(button);
  }
  search.addEventListener("input", apply);
  groups[0].before(search, filters, status);

  // A link from the progress page names one practice: open it.
  const openTarget = () => {
    const target = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (target && target.tagName === "DETAILS") target.open = true;
  };
  openTarget();
  window.addEventListener("hashchange", openTarget);
}
