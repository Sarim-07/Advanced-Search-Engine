# CRAFTSCOPE frontend: API contract

This file separates what is confirmed from what is assumed. The frontend only reads this through `js/api.js`.

## Confirmed (read from the repo's Python code)

`RankingSearch.search()` returns a list of objects. Each object has: `doc_id`, `se_id`, `title`, `tags` (list),
`question_score`, `views`, `answer_count`, `date` (YYYY-MM-DD), `bm25_score`, `position_boost`,
`coverage_boost`, `metadata_boost`, `final_score`.
The result has no `snippet` field. `doc_info.json` does hold one, so the backend should add it.

`questions.jsonl` lines (used for the document view) have: `doc_id`, `se_id`, `title`, `body`, `tags`, `score`,
`views`, `answer_count`, `date`, `year`, `answers[]` with `text` and `score`.

## Assumed (no backend code exists yet)

| Call | Proposed request | Proposed response |
|---|---|---|
| Keyword search | `GET /api/search?q=&page=&page_size=` | a bare list as above, or `{ "total", "took_ms", "results": [...] }` |
| Semantic search | `GET /api/search?q=...&mode=semantic` | same as keyword. Disabled until `FEATURES.semantic` is true. |
| Autocomplete | `GET /api/suggest?q=` | `{ "suggestions": ["water", "wattage"] }` or a bare list of strings |
| Document details | `GET /api/documents/{doc_id}` | one `questions.jsonl` line (fields above) |

Dynamic document addition has no frontend yet. Ask before it is built.

## Connecting the real backend

1. In `js/config.js`: set `USE_MOCK: false` and set `API_BASE` if the API is on another origin.
2. Fix any path in `ENDPOINTS` that differs from the backend.
3. Turn on `FEATURES.autocomplete` and `FEATURES.documentDetails` only after those endpoints work.
4. Leave `FEATURES.semantic` false until semantic search exists.
5. Delete `js/mock/mock-data.js` and its `<script>` tag.