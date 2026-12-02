// Small additions on top of the server-rendered pages. Without JavaScript the pages still work.
"use strict";

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  if (text) node.textContent = text;
  return node;
}

// A "Copy" button next to every suggested prompt.
for (const quote of document.querySelectorAll(".quote.better")) {
  if (!navigator.clipboard) break;
  const button = element("button", "copy", "Copy prompt");
  button.type = "button";
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(quote.textContent);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Select the text and press Ctrl+C";
    }
    setTimeout(() => (button.textContent = "Copy prompt"), 2000);
  });
  quote.after(button);
}

// Search and skill filter for the technique library.
const groups = document.querySelectorAll("[data-skill]");
if (groups.length) {
  const search = element("input", "search");
  search.type = "search";
  search.placeholder = "Search techniques";
  search.setAttribute("aria-label", "Search techniques");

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
    status.textContent = shown ? "" : "Nothing found. Try another word or choose All.";
  };

  const choices = [["", "All"], ...[...groups].map((g) => [g.dataset.skill, g.dataset.name])];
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
