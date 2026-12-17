/* CRAFTSCOPE results page. Talks to the backend only through window.CraftApi. */
(function () {
  const api = window.CraftApi, cfg = window.CRAFT_CONFIG;
  const $ = (s) => document.querySelector(s);
  const form = $("#searchForm"), input = $("#searchInput"), modeSel = $("#searchMode"), modeNote = $("#modeNote");
  const statusEl = $("#status"), stateEl = $("#state"), listEl = $("#results"), pagerEl = $("#pager"), topEl = $("#resultsTop");
  let ctl = null, cur = { q: "", page: 1, mode: "keyword" };

  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const words = (s) => (String(s).toLowerCase().match(/[a-z0-9]+/g) || []);
  function hl(text, ts) {
    text = String(text == null ? "" : text);
    if (!ts.length) return esc(text);
    const re = new RegExp("(" + ts.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "gi");
    return text.split(re).map((p, i) => (i % 2 ? "<mark>" + esc(p) + "</mark>" : esc(p))).join("");
  }
  const fmtDate = (d) => { const x = d ? new Date(d) : null; return x && !isNaN(x) ? x.toLocaleDateString("en-GB", { month: "short", year: "numeric" }) : ""; };

  /* ---------- cards ---------- */
  function card(r, ts, rank) {
    const link = !r.isMock && r.seId ? api.seUrl(r.seId) : "";
    const snippet = r.snippet.length > 280 ? r.snippet.slice(0, 280) + "…" : r.snippet;
    const meta = [
      "<span>Score<b>" + r.score + "</b></span>",
      "<span>Answers<b>" + r.answerCount + "</b></span>",
      "<span>Views<b>" + r.views.toLocaleString() + "</b></span>",
      fmtDate(r.date) ? "<span>Asked<b>" + fmtDate(r.date) + "</b></span>" : "",
      r.relevance != null ? "<span>Relevance<b>" + r.relevance.toFixed(2) + "</b></span>" : "",
      link ? '<a class="source-link" href="' + esc(link) + '" target="_blank" rel="noopener">View on Stack Exchange ↗</a>' : ""
    ].join("");
    return '<li class="result-card">' +
      '<span class="result-rank" aria-hidden="true">' + String(rank).padStart(2, "0") + "</span>" +
      (r.isMock ? '<span class="sample-stamp">SAMPLE DATA</span>' : "") +
      '<h3 class="result-title">' + hl(r.title, ts) + "</h3>" +
      (snippet ? '<p class="result-snippet">' + hl(snippet, ts) + "</p>" : '<p class="result-snippet none">No preview available for this result.</p>') +
      (!r.isMock && api.supports("documentDetails") ? '<button type="button" class="read-button" data-doc="' + esc(r.id) + '" aria-expanded="false">Read here</button><div class="doc-view" hidden></div>' : "") +
      (r.tags.length ? '<div class="result-tags">' + r.tags.map((t) => '<span class="result-tag">' + esc(t) + "</span>").join("") + "</div>" : "") +
      '<div class="result-meta">' + meta + "</div></li>";
  }

  /* ---------- full document ---------- */
  async function toggleDoc(button) {
    const view = button.nextElementSibling;
    const open = view.hidden;
    view.hidden = !open;
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? "Hide" : "Read here";
    if (!open || view.dataset.loaded) return;
    view.textContent = "Loading…";
    try {
      const d = await api.getDocument(button.dataset.doc);
      view.innerHTML = "<p>" + esc(d.body) + "</p>" + d.answers.map((a) => "<h4>Answer (score " + a.score + ")</h4><p>" + esc(a.text) + "</p>").join("");
      view.dataset.loaded = "1";
    } catch (e) { view.textContent = e.message; }
  }
  listEl.addEventListener("click", (e) => { const b = e.target.closest("[data-doc]"); if (b) toggleDoc(b); });

  /* ---------- states ---------- */
  const examples = '<div class="state-actions">' + ["faucet", "water heater", "stucco"].map((q) => '<button type="button" class="suggestion" data-query="' + q + '">' + q + "</button>").join("") + "</div>";
  function panel(cls, title, text, extra) {
    stateEl.innerHTML = '<div class="state-panel ' + cls + '"><h2>' + esc(title) + "</h2><p>" + esc(text) + "</p>" + (extra || "") + "</div>";
  }
  function clearResults() { listEl.innerHTML = ""; pagerEl.innerHTML = ""; }
  function showIdle() {
    clearResults(); statusEl.textContent = "";
    panel("", "What are you building?", "Type a few words about your project or problem, or start with one of these.", examples);
  }
  function showLoading() {
    clearResults(); stateEl.innerHTML = ""; statusEl.textContent = "Searching…";
    listEl.setAttribute("aria-busy", "true");
    listEl.innerHTML = '<li class="skeleton" aria-hidden="true"></li>'.repeat(3);
  }
  const errorText = {
    network: ["Cannot reach the backend", "The search server did not answer. Check that it is running and that API_BASE in js/config.js is correct."],
    timeout: ["The backend is too slow", "It did not answer in time. Try again in a moment."],
    http: ["The backend had a problem", null],
    parse: ["Unexpected response", null],
    config: ["Sample data is not loaded", null],
    unsupported: ["Not available yet", null]
  };
  function showError(e) {
    clearResults(); statusEl.textContent = "";
    const t = errorText[e.kind] || ["Something went wrong", null];
    panel("error", t[0], t[1] || e.message, '<div class="state-actions"><button type="button" class="search-button" data-retry="1">TRY AGAIN</button></div>');
  }

  /* ---------- pagination ---------- */
  function renderPager(total, page, size) {
    const n = Math.ceil(total / size);
    if (n <= 1) { pagerEl.innerHTML = ""; return; }
    const keep = [...new Set([1, n, page - 1, page, page + 1])].filter((x) => x >= 1 && x <= n).sort((a, b) => a - b);
    let h = '<button type="button" data-p="' + (page - 1) + '"' + (page <= 1 ? " disabled" : "") + ' aria-label="Previous page">PREV</button>';
    keep.forEach((p, i) => {
      if (i && p - keep[i - 1] > 1) h += '<span class="gap" aria-hidden="true">…</span>';
      h += '<button type="button" data-p="' + p + '"' + (p === page ? ' aria-current="page"' : "") + ' aria-label="Page ' + p + '">' + p + "</button>";
    });
    pagerEl.innerHTML = h + '<button type="button" data-p="' + (page + 1) + '"' + (page >= n ? " disabled" : "") + ' aria-label="Next page">NEXT</button>';
  }

  /* ---------- search flow ---------- */
  function render(data) {
    $("#sampleBanner").hidden = !data.isMock;
    $("#sourceNote").textContent = data.isMock ? "Sample data. Not Stack Exchange content." : "Posts come from Stack Exchange (DIY) under CC BY-SA.";
    listEl.removeAttribute("aria-busy"); stateEl.innerHTML = "";
    if (!data.results.length && data.total > 0 && cur.page > 1) return run(cur.q, 1, cur.mode, false); // page out of range
    if (!data.total) {
      clearResults(); statusEl.textContent = "0 results";
      return panel("", "Nothing on the bench", "No results for “" + cur.q + "”. Try fewer words, or a simpler term such as “faucet” instead of “faucet washer”.", examples);
    }
    const ts = words(cur.q), first = (data.page - 1) * data.pageSize;
    statusEl.textContent = data.total.toLocaleString() + (data.total === 1 ? " result" : " results") + " for “" + cur.q + "”" + (data.tookMs != null && !data.isMock ? " in " + data.tookMs + " ms" : "") + (data.results[0] && data.results[0].partial ? ". No post has every word, so these match some of them" : "");
    listEl.innerHTML = data.results.map((r, i) => card(r, ts, first + i + 1)).join("");
    renderPager(data.total, data.page, data.pageSize);
  }

  async function run(q, page, mode, push) {
    q = (q || "").trim(); cur = { q, page, mode };
    input.value = q; modeSel.value = mode;
    if (push) {
      const url = "search.html" + (q ? "?q=" + encodeURIComponent(q) + "&mode=" + mode + "&page=" + page : "");
      try { history.pushState(null, "", url); }          // keeps the back button working
      catch (err) { location.assign(url); return; }      // some browsers refuse pushState on file:// pages
    }
    document.title = (q ? q + " — " : "") + "CRAFTSCOPE";
    if (!q) return showIdle();
    if (ctl) ctl.abort(); ctl = new AbortController();
    showLoading();
    try { render(await api.search({ q, page, pageSize: cfg.PAGE_SIZE, mode, signal: ctl.signal })); }
    catch (e) { if (e.name === "AbortError") return; listEl.removeAttribute("aria-busy"); showError(e); }
  }

  function fromUrl(push) {
    const p = new URLSearchParams(location.search);
    let mode = ["semantic", "hybrid"].includes(p.get("mode")) ? p.get("mode") : "keyword";
    modeNote.textContent = "";
    if (mode !== "keyword" && !api.supports("semantic")) { mode = "keyword"; modeNote.textContent = "Semantic search is not available yet. Showing keyword results."; }
    run(p.get("q") || "", Math.max(1, parseInt(p.get("page"), 10) || 1), mode, push);
  }

  /* ---------- wiring ---------- */
  const sem = modeSel.querySelector('option[value="semantic"]');
  sem.disabled = !api.supports("semantic"); sem.textContent = sem.disabled ? "Semantic (soon)" : "Semantic";
  modeSel.querySelector('option[value="hybrid"]').disabled = sem.disabled;
  form.addEventListener("submit", (e) => { e.preventDefault(); modeNote.textContent = ""; run(input.value, 1, modeSel.value, true); });
  pagerEl.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-p]");
    if (!b || b.disabled) return;
    run(cur.q, +b.dataset.p, cur.mode, true);
    topEl.focus(); window.scrollTo({ top: 0, behavior: "smooth" });
  });
  stateEl.addEventListener("click", (e) => {
    const s = e.target.closest("[data-query]"), r = e.target.closest("[data-retry]");
    if (s) run(s.dataset.query, 1, "keyword", true);
    else if (r) run(cur.q, cur.page, cur.mode, false);
  });
  window.addEventListener("popstate", () => fromUrl(false));
  fromUrl(false);
})();