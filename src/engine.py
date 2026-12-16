#One entry point for keyword, semantic, hybrid search and autocomplete

import json

from .autocomplete import Autocomplete
from .ranking import RankingSearch
from .semantic_search import SemanticSearch


class SearchEngine:
    def __init__(self, lexicon_path, barrel_dir, forward_index_path,
                 doc_info_path, questions_path, semantic_dir,
                 log_path="query_log.txt"):
        self.keyword = RankingSearch(
            lexicon_path, barrel_dir, forward_index_path, doc_info_path
        )
        self.questions_path = questions_path
        self.semantic = SemanticSearch(semantic_dir, self.keyword.lexicon)
        self.autocomplete = Autocomplete(
            self.keyword.lexicon,
            (info["title"] for info in self.keyword.metadata.values()),
            log_path
        )

    def get_document(self, doc_id):
        #Read one full question by jumping to its byte offset from doc_info

        info = self.keyword.metadata.get(doc_id)

        if info is None:
            return None

        with open(self.questions_path, "rb") as f:
            f.seek(info["offset"])
            return json.loads(f.readline())

    def suggest(self, text):
        return self.autocomplete.suggest(text)

    def search(self, query, mode="hybrid", limit=10, pool=100):
        """mode is "keyword", "semantic" or "hybrid"."""

        if mode not in ("keyword", "semantic", "hybrid"):
            raise ValueError(f"unknown mode: {mode}")

        keyword_ids, semantic_ids = [], []

        if mode != "semantic":
            depth = limit if mode == "keyword" else pool
            keyword_ids = [
                r["doc_id"] for r in self.keyword.search(query, limit=depth)
            ]

        if mode != "keyword":
            depth = limit if mode == "semantic" else pool
            semantic_ids = [d for d, _ in self.semantic.search(query, depth)]

        # Reciprocal Rank Fusion: combine positions, not raw scores,
        # because BM25F and cosine similarity use different scales.
        scores = {}

        for ranking in (keyword_ids, semantic_ids):
            for rank, doc_id in enumerate(ranking, 1):
                scores[doc_id] = scores.get(doc_id, 0.0) + 1 / (60 + rank)

        best = sorted(scores, key=lambda d: (-scores[d], d))[:limit]

        if best:
            self.autocomplete.record(query)

        keyword_set, semantic_set = set(keyword_ids), set(semantic_ids)
        results = []

        for doc_id in best:
            info = self.keyword.metadata.get(doc_id, {})
            found_by = [
                name for name, ids in
                (("keyword", keyword_set), ("semantic", semantic_set))
                if doc_id in ids
            ]
            results.append({
                "doc_id": doc_id,
                "title": info.get("title", ""),
                "tags": info.get("tags", []),
                "snippet": info.get("snippet", ""),
                "found_by": found_by,
                "score": scores[doc_id],
            })

        return results
