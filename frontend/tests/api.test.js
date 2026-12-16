/* Run: node tests/api.test.js   (from the frontend folder). Needs Node 18+. */
const assert = require("assert");
global.window = globalThis;
require("../js/config.js");
const C = window.CRAFT_CONFIG;
require("../js/mock/mock-data.js");
require("../js/api.js");
const A = window.CraftApi;
const realMode = () => { C.USE_MOCK = false; C.TIMEOUT_MS = 50; };
const json = (body, status = 200) => ({ ok: status < 400, status, json: async () => body });
const kind = async (p) => { try { await p; return "no error"; } catch (e) { return e.kind || e.name; } };
const tests = [];
const t = (name, fn) => tests.push([name, fn]);

t("mock search returns UI-model results flagged as mock", async () => {
  C.USE_MOCK = true;
  const r = await A.search({ q: "leaking faucet" });
  assert.equal(r.isMock, true); assert.equal(r.total, 1);
  assert.equal(r.results[0].isMock, true); assert.equal(r.results[0].score, 14); assert.ok(r.results[0].snippet);
});
t("mock paging works", async () => {
  const r = await A.search({ q: "sample", page: 2, pageSize: 5 });
  assert.equal(r.results.length, 5); assert.equal(r.total, 14);
});
t("empty query rejected", async () => assert.equal(await kind(A.search({ q: "  " })), "empty"));
t("semantic stays unsupported", async () => (C.FEATURES.semantic = false) || assert.equal(await kind(A.search({ q: "x", mode: "semantic" })), "unsupported"));
t("mock suggest + details work", async () => {
  assert.ok((await A.suggest("fau")).includes("faucet"));
  const d = await A.getDocument(0);
  assert.equal(d.answers.length, 2); assert.equal(d.isMock, true);
  assert.equal(await kind(A.getDocument(999)), "notfound");
});
t("real mode: bare array (today's backend) is paged in the browser", async () => {
  realMode(); const rows = Array.from({ length: 25 }, (_, i) => ({ doc_id: i, title: "t" + i, final_score: 1 }));
  global.fetch = async () => json(rows);
  const r = await A.search({ q: "x", page: 3, pageSize: 10 });
  assert.equal(r.total, 25); assert.equal(r.results.length, 5); assert.equal(r.isMock, false); assert.equal(r.results[0].snippet, "");
});
t("real mode: envelope + request url", async () => {
  let url; global.fetch = async (u) => { url = u; return json({ total: 7, took_ms: 12, results: [{ doc_id: 1, title: "a" }] }); };
  const r = await A.search({ q: "water heater", page: 2 });
  assert.equal(r.total, 7); assert.equal(r.tookMs, 12);
  assert.ok(url.startsWith("/api/search?q=water+heater&page=2&page_size=10"));
});
t("real mode: error kinds", async () => {
  global.fetch = async () => json({}, 500); assert.equal(await kind(A.search({ q: "x" })), "http");
  global.fetch = async () => { throw new TypeError("fail"); }; assert.equal(await kind(A.search({ q: "x" })), "network");
  global.fetch = async () => ({ ok: true, status: 200, json: async () => { throw new SyntaxError("bad"); } }); assert.equal(await kind(A.search({ q: "x" })), "parse");
  global.fetch = async () => json({ nope: 1 }); assert.equal(await kind(A.search({ q: "x" })), "parse");
  global.fetch = (u, o) => new Promise((_, rej) => o.signal.addEventListener("abort", () => rej(Object.assign(new Error("a"), { name: "AbortError" }))));
  assert.equal(await kind(A.search({ q: "x" })), "timeout");
});
t("real mode: features off means no calls", async () => {
  C.FEATURES.autocomplete = false; C.FEATURES.documentDetails = false;
  let called = 0; global.fetch = async () => { called++; return json([]); };
  assert.deepEqual(await A.suggest("wat"), []); assert.equal(await kind(A.getDocument(1)), "unsupported"); assert.equal(called, 0);
  C.FEATURES.autocomplete = true; global.fetch = async () => json({ suggestions: ["a", "b", "c", "d", "e", "f"] });
  assert.equal((await A.suggest("wat")).length, 5);
});

(async () => {
  let fail = 0;
  for (const [name, fn] of tests) { try { await fn(); console.log("ok   " + name); } catch (e) { fail++; console.log("FAIL " + name + "\n     " + e.message); } }
  console.log(fail ? fail + " failed" : "all " + tests.length + " passed"); process.exit(fail ? 1 : 0);
})();