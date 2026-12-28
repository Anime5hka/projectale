// Small additions on top of the server-rendered pages. Without JavaScript the pages still work.
"use strict";

const TEXT = {
  en: {
    copy: "Copy prompt", copied: "Copied", copyFailed: "Select the text and press Ctrl+C",
    search: "Search techniques", all: "All", nothing: "Nothing found.",
    isRight: "Is this finding right?", yes: "Yes", no: "No",
    better: "Which version is better?", version: "Version", saved: "Saved, thank you",
    failed: "Not saved. Is the dashboard still running in the terminal?",
    questionOf: (n, total) => `Question ${n} of ${total}`, again: "again: not known last time", againKnown: "again: to check you still remember",
    difficulty: { easy: "easy", medium: "medium", hard: "hard" },
    making: "Making a question, usually under a minute",
    right: "Right", notQuite: (n) => `Not quite. It is ${n}.`, from: "From",
    seeAgain: "This one comes back soon.", newLevel: (technology, level) => `New level: ${technology}, ${level}.`, next: "Next question",
    score: (r, total) => `Right: ${r} of ${total}`, more: "3 more questions", retry: "Try again",
    lost: "No answer from the dashboard. Is it still running in the terminal?",
    keys: (last, hint) => `Keys: 1-${last} to answer${hint ? ", 5 for a hint" : ""}.`,
    hint: "Hint", read: "Read", simpler: "Explain it more simply",
    doubt: "The question is wrong", doubtWait: "Checking the question", doubtGood: "The question is right.",
    doubtBad: "The question is wrong. Your answer does not count.",
    rightHint: "Right, with the hint. It comes back soon.",
    finish: "See how it went", summaryTitle: "This round",
    marks: { good: "Right", hinted: "Right, with a hint", missed: "Missed", wrong: "Wrong question" },
    comeBack: (n) => (n === 1 ? "1 question comes back soon." : `${n} questions come back soon.`),
    allKnown: "Nothing to repeat.",
    usedIn: "used in ", missedTitle: "Coming back", repeat: "Repeat now",
    missedNone: "Nothing yet. A question answered wrong or with a hint appears here and is asked again later.",
    missedNote: "Missed questions and ones answered with a hint. Repeating one before its day is practice: the day stays.",
    comesIn: (days) => (days < 0 ? "now" : days === 0 ? "today" : days === 1 ? "tomorrow" : `in ${days} days`),
    technology: {},
    others: (n) => `${n} more`,
    newTitle: "Not reviewed yet", review: "Review",
    newCount: (n) => (n === 1 ? "1 new session" : `${n} new sessions`),
    allow: "Allow and continue", cancel: "Not now",
    reviewNote: "Your Claude Code reads a shortened copy of each session, which uses your limits. "
      + "Usually 1-2 minutes per session.",
    reviewing: (k, n, title) => `Session ${k} of ${n}: ${title}`, reviewed: "Done. Opening the reports…",
    busy: "Another review is running. Wait for it to finish.",
    toLight: "Light theme", toDark: "Dark theme",
  },
  ru: {
    copy: "Скопировать запрос", copied: "Скопировано", copyFailed: "Выдели текст и нажми Ctrl+C",
    search: "Поиск техник", all: "Все", nothing: "Ничего не найдено.",
    isRight: "Замечание верное?", yes: "Да", no: "Нет",
    better: "Какой вариант лучше?", version: "Вариант", saved: "Сохранено, спасибо",
    failed: "Не сохранилось. Дашборд ещё запущен в терминале?",
    questionOf: (n, total) => `Вопрос ${n} из ${total}`, again: "повтор: в прошлый раз не вышло", againKnown: "повтор: проверка, что помнишь",
    difficulty: { easy: "лёгкий", medium: "средний", hard: "сложный" },
    making: "Готовлю вопрос, обычно меньше минуты",
    right: "Верно", notQuite: (n) => `Не совсем. Правильно: ${n}.`, from: "Из",
    seeAgain: "Этот вопрос скоро вернётся.", newLevel: (technology, level) => `Новый уровень: ${technology}, ${level}.`, next: "Следующий вопрос",
    score: (r, total) => `Верно: ${r} из ${total}`, more: "Ещё 3 вопроса", retry: "Попробовать снова",
    lost: "Дашборд не отвечает. Он ещё запущен в терминале?",
    keys: (last, hint) => `Клавиши: 1–${last} — ответ${hint ? ", 5 — подсказка" : ""}.`,
    hint: "Подсказка", read: "Почитать", simpler: "Объясни проще",
    doubt: "Вопрос неверный", doubtWait: "Проверяю вопрос", doubtGood: "Вопрос верный.",
    doubtBad: "Вопрос неверный. Ответ не считается.",
    rightHint: "Верно, с подсказкой. Вопрос скоро вернётся.",
    finish: "Посмотреть итог", summaryTitle: "Итог занятия",
    marks: { good: "Верно", hinted: "Верно, с подсказкой", missed: "Ошибка", wrong: "Вопрос неверный" },
    comeBack: (n) => `${n} ${["вопрос скоро вернётся", "вопроса скоро вернутся", "вопросов скоро вернутся"][ruForm(n)]}.`,
    allKnown: "Повторять нечего.",
    usedIn: "используется в ", missedTitle: "Вернутся", repeat: "Повторить сейчас",
    missedNone: "Пока ничего. Вопрос с ошибкой или подсказкой появится здесь, и позже его зададут снова.",
    missedNote: "Вопросы с ошибкой и те, где понадобилась подсказка. Повтор раньше срока только для тренировки: день не меняется.",
    comesIn: (days) => (days < 0 ? "сейчас" : days === 0 ? "сегодня" : days === 1 ? "завтра"
      : `через ${days} ${["день", "дня", "дней"][ruForm(days)]}`),
    technology: { // as in i18n.py
      "System design": "Системный дизайн", "Web security": "Веб-безопасность",
      "Vector databases": "Векторные базы", "Chrome extensions": "Расширения Chrome",
    },
    others: (n) => `Ещё ${n}`,
    newTitle: "Ещё не разобраны", review: "Разобрать",
    newCount: (n) => `${n} ${["новая сессия", "новые сессии", "новых сессий"][ruForm(n)]}`,
    allow: "Разрешить и продолжить", cancel: "Не сейчас",
    reviewNote: "Твой Claude Code читает сокращённую копию каждой сессии, это тратит лимиты. "
      + "Обычно 1–2 минуты на сессию.",
    reviewing: (k, n, title) => `Сессия ${k} из ${n}: ${title}`, reviewed: "Готово. Открываю отчёты…",
    busy: "Уже идёт другой разбор. Дождись, пока он закончится.",
    toLight: "Светлая тема", toDark: "Тёмная тема",
  },
};
// Russian plural form of n: 1 сессия, 2 сессии, 5 сессий.
function ruForm(n) {
  const ones = n % 10, tens = n % 100;
  return tens >= 11 && tens <= 14 ? 2 : ones === 1 ? 0 : ones >= 2 && ones <= 4 ? 1 : 2;
}

const text = TEXT[document.documentElement.lang] || TEXT.en;

// Dark by default; the server reads the cookie, so the next page opens in the chosen theme at once.
const theme = document.createElement("button");
theme.type = "button";
const isLight = () => document.documentElement.dataset.theme === "light";
const nameTheme = () => { theme.textContent = isLight() ? text.toDark : text.toLight; };
theme.addEventListener("click", () => {
  document.documentElement.dataset.theme = isLight() ? "dark" : "light";
  document.cookie = `projectale_theme=${isLight() ? "light" : "dark"}; path=/; max-age=31536000; samesite=strict`;
  nameTheme();
});
nameTheme();
document.querySelector("footer").append(theme);

function element(tag, className, content) {
  const node = document.createElement(tag);
  node.className = className;
  if (content) node.textContent = content;
  return node;
}

// "Reviewing 1 of 3… 12 s". A screen reader hears the words when they change, not every second.
function showWait(status, words, since) {
  if (!status.firstChild || status.firstChild.textContent !== `${words}… `) {
    const count = element("span", "", null);
    count.setAttribute("aria-hidden", "true");
    status.replaceChildren(`${words}… `, count);
  }
  const unit = document.documentElement.lang === "ru" ? "с" : "s";
  status.lastChild.textContent = `${Math.round((Date.now() - since) / 1000)} ${unit}`;
}

// Enter held a moment too long would answer a question and at once leave its explanation.
document.addEventListener("keydown", (event) => {
  if (event.repeat && event.key === "Enter" && event.target.closest("button")) event.preventDefault();
});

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
        key.className = keys[index];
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
    const boxes = profileForm.querySelectorAll("[data-program]:checked");
    const programs = [...boxes].map((box) => box.dataset.program);
    await post("/profile", { levels, programs });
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
  const NEW = 3; // questions in a round
  const SHOWN = 5; // missed ones listed, and repeated in one go
  const select = document.getElementById("project");
  const start = element("button", "primary", area.dataset.start);
  // During a round the page is only the question: its number stands where the subtitle was.
  const setup = document.querySelector(".quiz-start");
  const subtitle = document.querySelector(".subtitle");
  const intro = subtitle.textContent;
  subtitle.setAttribute("role", "status");
  const missed = document.getElementById("missed");
  let total = NEW;
  let queue = null; // the missed questions of this round; null while new ones are asked
  let number = 0;
  let onKey = null;
  let results = []; // this round: { question, explanation, mark }
  let hinted = false; // the hint of this question was opened

  document.querySelector(".needs-js")?.remove();
  start.type = "button";
  document.addEventListener("keydown", (event) => {
    if (onKey && !event.repeat && !event.ctrlKey && !event.metaKey && !event.altKey) onKey(event.key);
  });

  const show = (...nodes) => {
    onKey = null;
    setup.hidden = missed.hidden = true;
    subtitle.textContent = text.questionOf(number, total);
    area.replaceChildren(...nodes);
  };
  const showWithSetup = (...nodes) => {
    show(...nodes);
    setup.hidden = false;
    subtitle.textContent = intro;
    listMissed();
  };

  const failure = (message) => {
    const again = element("button", "primary", text.retry);
    again.type = "button";
    again.addEventListener("click", ask);
    const panel = element("section", "panel", null);
    panel.append(element("p", "error-text", message), again);
    showWithSetup(panel);
    again.focus();
  };

  async function ask() {
    const waiting = element("section", "panel quiz-card", null);
    const status = element("p", "muted", null);
    waiting.append(status);
    show(waiting);
    const begun = Date.now();
    showWait(status, text.making, begun);
    const clock = setInterval(() => showWait(status, text.making, begun), 1000);
    const left = queue ? 0 : total - number;
    try {
      let reply = queue ? await post("/quiz/repeat", { project: select.value, question: queue[number - 1] })
        : await post("/quiz/next", { project: select.value, left });
      if (reply.status === "gone") { // its code has changed since: there is nothing to ask
        queue.splice(number - 1, 1);
        total = queue.length;
        return number <= total ? ask() : results.length ? summary() : showWithSetup(start);
      }
      if (reply.status === "consent") {
        clearInterval(clock);
        const yes = await askConsent(select.value, reply, (panel) => show(panel));
        if (yes === null) return failure(text.lost);
        if (yes) return ask();
        showWithSetup(start);
        return start.focus();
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

  // What the question is about, under its words.
  function about(card) {
    const line = element("p", "about", null);
    // A question on a technology is not about the lines of the file, which only uses it.
    const file = card.technology ? text.usedIn + card.file : card.file;
    const name = text.technology[card.technology] ?? card.technology;
    const more = name ? [name, text.difficulty[card.difficulty]] : [];
    if (card.review) more.push(card.known ? text.againKnown : text.again);
    if (more.length) line.append(element("span", "", more.join(", ")));
    if (card.file) line.append(element("span", "file", file));
    return line;
  }

  function showCard(id, card) {
    hinted = false;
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
    list.append(...buttons);
    // Only before the answer: a right answer after the hint is not counted as known.
    const more = element("button", "pill", null);
    more.type = "button";
    more.append(element("b", "", "5"), ` ${text.hint}`);
    const openHint = () => {
      hinted = true;
      const words = withCode("p", "hint", `${text.hint}: ${card.hint}`);
      words.dir = "auto";
      words.setAttribute("role", "status");
      list.before(words);
      panel.querySelector(".keys").textContent = text.keys(buttons.length, false);
      const focused = document.activeElement === more;
      more.remove();
      if (focused) buttons[0].focus();
    };
    more.addEventListener("click", openHint);
    panel.append(question, about(card), list, ...(card.hint ? [more] : []),
      element("p", "muted keys", text.keys(buttons.length, card.hint)));
    show(panel);
    onKey = (key) => {
      if (key === "5" && card.hint && !hinted) return openHint();
      buttons[["1", "2", "3", "4"].indexOf(key)]?.click();
    };
    buttons[0].focus();
  }

  async function answer(id, card, picked, buttons, panel) {
    onKey = null;
    for (const button of panel.querySelectorAll("button")) button.disabled = true;
    let result;
    try {
      result = await post("/quiz/answer", { id, picked, sure: !hinted });
    } catch {
      return failure(text.lost);
    }
    panel.querySelector(".pill")?.remove();
    panel.querySelector(".keys").remove();
    const outcome = { question: card.question, explanation: result.explanation, back: result.back,
      mark: !result.right ? "missed" : hinted ? "hinted" : "good" };
    results.push(outcome);
    buttons[result.correct].classList.add("correct");
    if (!result.right) buttons[picked].classList.add("wrong");

    const verdict = element("p", result.right ? "verdict good" : "verdict", result.right
      ? (hinted && result.back ? text.rightHint : text.right) : text.notQuite(result.correct + 1));
    const explanation = withCode("p", "", result.explanation);
    explanation.dir = "auto";
    panel.append(verdict, explanation);
    if (result.read.url) {
      const read = element("a", "", result.read.name);
      Object.assign(read, { href: result.read.url, target: "_blank", rel: "noreferrer" });
      const line = element("p", "muted", `${text.read}: `);
      line.append(read);
      panel.append(line);
    }
    if (result.simple) {
      const simpler = element("button", "pill", text.simpler);
      simpler.type = "button";
      simpler.addEventListener("click", () => {
        const words = withCode("p", "", result.simple);
        words.dir = "auto";
        simpler.replaceWith(words);
        go.focus();
      });
      panel.append(simpler);
    }
    if (!result.right) {
      if (result.quote) {
        panel.append(element("p", "label", `${text.from} ${result.file}`), element("pre", "quote code", result.quote));
      }
      if (result.back) panel.append(element("p", "muted", text.seeAgain));
    }
    if (result.level) panel.append(element("p", "muted", text.newLevel(card.technology, text.difficulty[result.level])));
    if (outcome.mark !== "good") panel.append(doubtButton(id, result, outcome, panel));
    const last = number >= total;
    const go = element("button", "primary", last ? text.finish : text.next);
    go.type = "button";
    go.addEventListener("click", () => {
      if (last) return summary();
      number += 1;
      ask();
    });
    panel.append(go);
    // Enter goes on from anywhere, except on a control that has its own use for it.
    onKey = (key) => key === "Enter" && !document.activeElement.closest("button, a, select") && go.click();
    go.focus();
  }

  // Claude checks the question once more. A wrong one is taken out of everything it changed.
  function doubtButton(id, result, outcome, panel) {
    const button = element("button", "pill", text.doubt);
    button.type = "button";
    button.addEventListener("click", async () => {
      const status = element("p", "muted", `${text.doubtWait}…`);
      status.setAttribute("role", "status");
      button.replaceWith(status);
      let checked;
      try {
        checked = await post("/quiz/dispute", { id });
      } catch {
        checked = { status: "error", message: text.lost };
      }
      if (checked.status === "error") {
        status.textContent = checked.message;
        return status.after(doubtButton(id, result, outcome, panel));
      }
      if (checked.bad) {
        Object.assign(outcome, { mark: "wrong", explanation: checked.why, back: false });
        // The check outlasted the round: its summary is already on the screen.
        if (area.querySelector(".summary") && results.includes(outcome)) return summary();
        // The marks and the explanation were wrong too.
        for (const option of panel.querySelectorAll(".option")) option.classList.remove("correct", "wrong");
        while (!status.previousElementSibling.querySelector(".option")) status.previousElementSibling.remove();
      }
      const why = withCode("p", "", checked.why);
      why.dir = "auto";
      status.className = "verdict";
      status.textContent = checked.bad ? text.doubtBad : text.doubtGood;
      status.after(why);
    });
    return button;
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
    // Only misses and answers after a hint come back soon; a right repeat waits longer.
    const back = results.filter((item) => item.back && item.mark !== "good").length;
    const allGood = results.every((item) => item.mark === "good");
    const more = element("button", "primary", text.more);
    more.type = "button";
    more.addEventListener("click", () => begin());
    panel.append(title, list,
      element("p", "muted", back ? text.comeBack(back) : allGood ? text.allKnown : ""), more);
    show(panel);
    const counted = results.filter((item) => item.mark !== "wrong");
    subtitle.textContent = text.score(counted.filter((item) => item.mark !== "missed").length, counted.length);
    more.focus();
  }

  // The missed questions of the chosen project, with the day each comes back.
  async function listMissed() {
    const project = select.value;
    let found;
    try {
      found = (await post("/quiz/missed", { project })).missed;
    } catch {
      return; // the list is an extra: the round itself says when the dashboard is gone
    }
    if (setup.hidden || project !== select.value) return; // a round began, or another project
    missed.hidden = false;
    const title = element("h2", "", text.missedTitle);
    if (!found.length) return missed.replaceChildren(title, element("p", "muted", text.missedNone));
    const near = found.slice(0, SHOWN);
    const listed = (cards) => {
      const list = element("ul", "rows", null);
      for (const card of cards) {
        const row = element("li", "missed-row", null);
        const question = withCode("p", "", card.question);
        question.dir = "auto";
        row.append(question, element("span", "when", text.comesIn(card.days)), about(card));
        list.append(row);
      }
      return list;
    };
    const parts = [listed(near)];
    if (found.length > SHOWN) {
      const rest = element("details", "rest", null);
      rest.append(element("summary", "", text.others(found.length - SHOWN)), listed(found.slice(SHOWN)));
      parts.push(rest);
    }
    const again = element("button", "", text.repeat);
    again.type = "button";
    again.addEventListener("click", () => begin(near.map((card) => card.question)));
    missed.replaceChildren(title, element("p", "muted", text.missedNote), ...parts, again);
  }

  function begin(repeated = null) {
    queue = repeated;
    total = queue ? queue.length : NEW;
    number = 1;
    results = [];
    ask();
  }

  start.addEventListener("click", () => begin());
  select.addEventListener("change", listMissed);
  area.replaceChildren(start);
  listMissed();
}

// New sessions on the progress page: review them without going back to the terminal.
const newArea = document.getElementById("new-sessions");

async function review(project, row) {
  for (const old of row.querySelectorAll(".review-status, .consent")) old.remove(); // of the last try
  for (const button of newArea.querySelectorAll("button")) button.disabled = true;
  const status = element("p", "review-status", null);
  status.setAttribute("role", "status");
  row.append(status);
  const begun = Date.now();
  let progress = { done: 0, total: 0, current: "" };
  const draw = () => {
    showWait(status, progress.total
      ? text.reviewing(Math.min(progress.done + 1, progress.total), progress.total, progress.current)
      : "", begun);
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
      return row.querySelector("button").focus();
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
      const titles = element("p", "muted", item.titles.join(", "));
      titles.dir = "auto";
      about.append(name, element("span", "count", text.newCount(item.count)), titles);
      const button = element("button", "", text.review);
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

// Opened at the lower edge of the window, a block showed nothing but its turned arrow.
document.addEventListener("click", (event) => {
  const box = event.target.closest("summary")?.parentElement;
  if (!box || box.open) return; // it is being closed
  setTimeout(() => {
    if (box.querySelector("summary").getBoundingClientRect().bottom > innerHeight * 0.75) {
      box.scrollIntoView({ block: "start" });
    }
  });
});
