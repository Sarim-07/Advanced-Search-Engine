/* CRAFTSCOPE API service. The UI talks only to window.CraftApi. Never call fetch() elsewhere. */
(function () {
  const C = window.CRAFT_CONFIG;

  class ApiError extends Error {
    /* kind: empty | unsupported | network | timeout | http | parse | notfound | config */
    constructor(kind, message, status) { super(message); this.kind = kind; this.status = status || null; }
  }

  const num = (v, d = 0) => { const n = Number(v); return Number.isFinite(n) ? n : d; };
  const seUrl = (seId) => seId ? "https://diy.stackexchange.com/questions/" + seId : "";

  /* Backend result (RankingSearch output) -> UI model. */
  function normalizeResult(r, isMock) {
    return {
      id: r.doc_id, seId: r.se_id == null ? null : r.se_id,
      title: r.title || "(untitled)", snippet: r.snippet || "",
      tags: Array.isArray(r.tags) ? r.tags : [],
      score: num(r.question_score != null ? r.question_score : r.score),
      views: num(r.views), answerCount: num(r.answer_count), date: r.date || "",
      relevance: r.final_score == null ? null : num(r.final_score),
      partial: r.match_type === "partial", isMock: !!isMock, raw: r
    };
  }

  /* Accepts a bare array (what RankingSearch.search returns today) or {total, took_ms, results}. */
  function normalizeSearch(data, page, pageSize, isMock) {
    let list, total, tookMs = null;
    if (Array.isArray(data)) {              // bare array: page it here in the browser
      total = data.length;
      list = data.slice((page - 1) * pageSize, page * pageSize);
    } else if (data && Array.isArray(data.results)) {
      list = data.results; total = num(data.total, list.length);
      tookMs = data.took_ms == null ? null : num(data.took_ms);
    } else {
      throw new ApiError("parse", "The backend sent a search response in an unexpected format.");
    }
    return { results: list.map(r => normalizeResult(r, isMock)), total, page, pageSize, tookMs, isMock: !!isMock };
  }

  /* Shape follows one line of questions.jsonl. */
  function normalizeDocument(d, isMock) {
    return {
      id: d.doc_id, seId: d.se_id == null ? null : d.se_id, title: d.title || "(untitled)",
      body: d.body || "", tags: Array.isArray(d.tags) ? d.tags : [],
      score: num(d.score), views: num(d.views), answerCount: num(d.answer_count), date: d.date || "",
      answers: (d.answers || []).map(a => ({ text: a.text || "", score: num(a.score) })),
      isMock: !!isMock
    };
  }

  async function request(path, params, signal) {
    const url = C.API_BASE + path + (params ? "?" + new URLSearchParams(params) : "");
    const ctl = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => { timedOut = true; ctl.abort(); }, C.TIMEOUT_MS);
    if (signal) signal.addEventListener("abort", () => ctl.abort(), { once: true });
    try {
      const res = await fetch(url, { signal: ctl.signal, headers: { Accept: "application/json" } });
      if (res.status === 404) throw new ApiError("notfound", "Not found.", 404);
      if (!res.ok) throw new ApiError("http", "The backend returned error " + res.status + ".", res.status);
      return await res.json();
    } catch (e) {
      if (e instanceof ApiError) throw e;
      if (e.name === "AbortError") { if (timedOut) throw new ApiError("timeout", "The backend took too long to answer."); throw e; }
      if (e instanceof SyntaxError) throw new ApiError("parse", "The backend did not send valid JSON.");
      throw new ApiError("network", "Could not reach the backend.");
    } finally { clearTimeout(timer); }
  }

  function mock() {
    if (!window.CRAFT_MOCK) throw new ApiError("config", "USE_MOCK is on, but js/mock/mock-data.js is not loaded.");
    return window.CRAFT_MOCK;
  }
  const pause = (ms) => new Promise(r => setTimeout(r, ms));   // lets the UI show its loading state

  function supports(feature) {
    if (feature === "semantic") return !!C.FEATURES.semantic;   // mock never fakes semantic search
    return C.USE_MOCK ? true : !!C.FEATURES[feature];
  }

  async function search({ q, page = 1, pageSize = C.PAGE_SIZE, mode = "keyword", signal } = {}) {
    q = (q || "").trim();
    if (!q) throw new ApiError("empty", "Type something to search.");
    if (mode !== "keyword" && !supports("semantic")) throw new ApiError("unsupported", "Semantic search is not available yet.");
    let data;
    if (C.USE_MOCK) { const m = mock(); await pause(350); data = m.search(q, page, pageSize); }
    else {
      const params = { q, page, page_size: pageSize };
      if (mode !== "keyword") params.mode = mode;
      data = await request(C.ENDPOINTS.search, params, signal);
    }
    return normalizeSearch(data, page, pageSize, C.USE_MOCK);
  }

  /* Returns up to 5 strings. Returns [] when autocomplete is off, so the UI can call it safely. */
  async function suggest(q, { signal } = {}) {
    q = (q || "").trim();
    if (!q || !supports("autocomplete")) return [];
    const data = C.USE_MOCK ? mock().suggest(q) : await request(C.ENDPOINTS.suggest, { q }, signal);
    const list = Array.isArray(data) ? data : (data && data.suggestions) || [];
    return list.map(String).slice(0, 5);
  }

  async function getDocument(id, { signal } = {}) {
    if (!supports("documentDetails")) throw new ApiError("unsupported", "Document details are not available yet.");
    let data;
    if (C.USE_MOCK) { const m = mock(); await pause(250); data = m.getDocument(id); }
    else data = await request(C.ENDPOINTS.document.replace("{id}", encodeURIComponent(id)), null, signal);
    if (!data) throw new ApiError("notfound", "That document was not found.", 404);
    return normalizeDocument(data, C.USE_MOCK);
  }

  /* kind: "json" | "text" (body is a string) or "manual" (body is {title, body, tags}). */
  async function addContent(kind, body) {
    let res, data;
    try {
      res = await fetch(C.API_BASE + "/add/" + kind, {
        method: "POST",
        headers: { "Content-Type": kind === "manual" ? "application/json" : "text/plain" },
        body: kind === "manual" ? JSON.stringify(body) : body
      });
      data = await res.json();
    } catch (e) { throw new ApiError("network", "Could not reach the backend."); }
    if (!res.ok) {
      const why = typeof data.detail === "string" ? data.detail : "Please check what you entered.";
      throw new ApiError("http", why, res.status);
    }
    return data;
  }

  window.CraftApi = { addContent, search, suggest, getDocument, supports, seUrl, isMock: () => !!C.USE_MOCK, ApiError };
})();