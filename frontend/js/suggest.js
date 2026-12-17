/* Autocomplete dropdown for the search box (homepage and results page). */
(function () {
  const input = document.getElementById("searchInput");
  const form = document.getElementById("searchForm");
  const api = window.CraftApi;
  if (!input || !form || !api.supports("autocomplete")) return;

  const list = document.createElement("ul");
  list.id = "suggestList";
  list.className = "suggest-list";
  list.setAttribute("role", "listbox");
  list.hidden = true;
  form.appendChild(list);
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-controls", list.id);
  input.setAttribute("aria-expanded", "false");

  let timer = null, ctl = null, items = [], active = -1;

  function close() {
    clearTimeout(timer);
    if (ctl) ctl.abort();
    list.hidden = true;
    active = -1;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  function highlight(i) {
    active = i;
    [...list.children].forEach((li, n) => li.setAttribute("aria-selected", String(n === i)));
    if (i >= 0) input.setAttribute("aria-activedescendant", "suggest-" + i);
    else input.removeAttribute("aria-activedescendant");
  }

  function choose(text) {
    input.value = text;
    close();
    form.requestSubmit();
  }

  function show() {
    list.textContent = "";
    items.forEach((text, i) => {
      const li = document.createElement("li");
      li.id = "suggest-" + i;
      li.setAttribute("role", "option");
      li.textContent = text;
      // mousedown, so it runs before the input loses focus
      li.addEventListener("mousedown", (e) => { e.preventDefault(); choose(text); });
      list.appendChild(li);
    });
    highlight(-1);
    list.hidden = !items.length;
    input.setAttribute("aria-expanded", String(!list.hidden));
  }

  input.addEventListener("input", () => {
    close();
    const typed = input.value;
    if (!typed.trim()) return;
    timer = setTimeout(async () => {
      ctl = new AbortController();
      try { items = await api.suggest(typed, { signal: ctl.signal }); }
      catch (e) { return; }              // suggestions are optional: stay quiet
      if (input.value === typed) show();
    }, 120);
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") return close();
    if (list.hidden) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const step = e.key === "ArrowDown" ? 1 : -1;
      highlight(active < 0 && step < 0 ? items.length - 1 : (active + step + items.length) % items.length);
    } else if (e.key === "Enter" && active >= 0) {
      e.preventDefault();
      choose(items[active]);
    }
  });

  input.addEventListener("blur", close);
  form.addEventListener("submit", close);
})();
