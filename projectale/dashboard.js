// Small additions on top of the server-rendered pages. Without JavaScript the pages still work.
"use strict";

const TEXT = {
  en: {
    copy: "Copy prompt", copied: "Copied", copyFailed: "Select the text and press Ctrl+C",
    search: "Search techniques", all: "All", nothing: "Nothing found. Try another word or choose All.",
    isRight: "Is this finding right?", yes: "Yes", no: "No",
    better: "Which version is better?", version: "Version", saved: "Saved, thank you",
    failed: "Not saved. Is the dashboard still running in the terminal?",
  },
  ru: {
    copy: "Скопировать запрос", copied: "Скопировано", copyFailed: "Выдели текст и нажми Ctrl+C",
    search: "Поиск техник", all: "Все", nothing: "Ничего не найдено. Попробуй другое слово или выбери «Все».",
    isRight: "Замечание верное?", yes: "Да", no: "Нет",
    better: "Какой вариант лучше?", version: "Вариант", saved: "Сохранено, спасибо",
    failed: "Не сохранилось. Дашборд ещё запущен в терминале?",
  },
};
const text = TEXT[document.documentElement.lang] || TEXT.en;

function element(tag, className, content) {
  const node = document.createElement(tag);
  node.className = className;
  if (content) node.textContent = content;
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
}
