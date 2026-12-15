/* ===================================================================
   SAMPLE DATA. NOT REAL SEARCH RESULTS.
   To remove the mock: delete this file, delete its <script> tag, set USE_MOCK:false in js/config.js.
   Field names copy the real backend output (RankingSearch) and one line of questions.jsonl.
   Assumption: queries match documents that contain ALL query words.
   =================================================================== */
(function () {
  const S = [
    ["Sample: how to stop a kitchen faucet leaking at the base", "Sample text. Water collects around the base of the faucet. Turn off the supply, remove the handle and replace the O-rings or the cartridge.", ["plumbing", "faucet", "kitchens"], 14, 5210, "2013-04-02", ["Sample answer. Replace the cartridge first and use plumber's grease on the new seals.", "Sample answer. If the base still leaks, the faucet body may be cracked."]],
    ["Sample: electric water heater keeps tripping the breaker", "Sample text. The breaker trips a few hours after reset. The elements and thermostat test fine with a multimeter.", ["water-heater", "electrical"], 9, 3120, "2012-11-19", ["Sample answer. A failing heating element can leak current to ground even when it reads fine."]],
    ["Sample: patching hairline cracks in stucco", "Sample text. Clean out loose material, fill the cracks with elastomeric patch, then paint over it.", ["stucco", "wall-repair"], 5, 1890, "2010-08-02", ["Sample answer. Seal the cracks before winter so water cannot freeze inside them."]],
    ["Sample: banging pipes when a tap is shut off", "Sample text. A loud bang comes from the pipes when the water is turned off quickly. This is water hammer.", ["plumbing", "pipes", "water"], 22, 9800, "2011-03-12", ["Sample answer. Fit a hammer arrestor near the fixture and strap loose pipes."]],
    ["Sample: swapping halogen cabinet lights for LEDs", "Sample text. Which driver do I need, and will my old dimmer still work?", ["lighting", "led"], 7, 2400, "2011-02-07", ["Sample answer. Match the driver wattage to the total load and use an LED rated dimmer."]],
    ["Sample: choosing a cordless drill for woodworking", "Sample text. Brushless or brushed, and how many volts are enough for hardwood?", ["power-tools", "woodworking"], 11, 4100, "2014-06-20", ["Sample answer. An 18 volt brushless drill covers most home woodworking."]]
  ];
  const TOPICS = ["water heater thermostats", "sink drains", "deck stain", "drywall screws", "garage door springs", "tile grout", "paint primer", "circuit breakers"];
  const DOCS = S.map((r, i) => ({ doc_id: i, se_id: null, title: r[0], body: r[1], tags: r[2], score: r[3], views: r[4], answer_count: r[6].length, date: r[5], answers: r[6].map((t, k) => ({ text: t, score: 3 - k })) }));
  TOPICS.forEach((t, i) => DOCS.push({ doc_id: 100 + i, se_id: null, title: "Sample: filler post " + (i + 1) + " about " + t, body: "Sample text about " + t + ". This post only exists to test paging.", tags: ["sample", t.split(" ")[0]], score: i, views: 100 + i * 37, answer_count: 1, date: "2015-0" + (i % 9 + 1) + "-15", answers: [{ text: "Sample answer about " + t + ".", score: 1 }] }));

  const words = s => s.toLowerCase().match(/[a-z0-9]+/g) || [];
  const count = (text, w) => words(text).filter(x => x === w).length;

  function ranked(q) {
    const ts = words(q);
    return DOCS.map(d => {
      let s = 0;
      for (const t of ts) {
        const c = count(d.title, t) * 3 + count(d.tags.join(" "), t) * 2 + count(d.body, t) + d.answers.reduce((a, x) => a + count(x.text, t), 0);
        if (!c) return null;                 // AND: every word must match
        s += c;
      }
      return ts.length ? { d, s } : null;
    }).filter(Boolean).sort((a, b) => b.s - a.s || b.d.score - a.d.score);
  }

  window.CRAFT_MOCK = {
    search(q, page, pageSize) {
      const hits = ranked(q);
      return {
        total: hits.length, took_ms: 4,
        results: hits.slice((page - 1) * pageSize, page * pageSize).map(({ d, s }) => ({
          doc_id: d.doc_id, se_id: d.se_id, title: d.title, tags: d.tags, question_score: d.score, views: d.views,
          answer_count: d.answer_count, date: d.date, bm25_score: s, position_boost: 0, coverage_boost: 0, metadata_boost: 0,
          final_score: s, snippet: d.body
        }))
      };
    },
    suggest(q) {
      const pre = words(q).pop() || "", freq = {};
      DOCS.forEach(d => words(d.title + " " + d.tags.join(" ") + " " + d.body).forEach(w => { if (w.length > 2 && w !== "sample") freq[w] = (freq[w] || 0) + 1; }));
      return { suggestions: Object.keys(freq).filter(w => w.startsWith(pre) && w !== pre).sort((a, b) => freq[b] - freq[a]).slice(0, 5) };
    },
    getDocument(id) { return DOCS.find(d => String(d.doc_id) === String(id)) || null; }
  };
})();