#One entry point for keyword, semantic, hybrid search and autocomplete

import json
import os

from .autocomplete import Autocomplete
from .ranking import RankingSearch


class SearchEngine:
    def __init__(self, lexicon_path, barrel_dir, forward_index_path,
                 doc_info_path, questions_path, semantic_dir=None,
                 log_path="query_log.txt", delta_dir=None):
        self.keyword = RankingSearch(
            lexicon_path, barrel_dir, forward_index_path, doc_info_path,
            delta_dir=delta_dir
        )
        self.delta = self.keyword.searcher.delta
        self.questions_path = questions_path

        # Semantic search is optional: without its files only keyword works.
        self.semantic = None
        if semantic_dir and os.path.exists(os.path.join(semantic_dir, "doc_vectors.npy")):
            from .semantic_search import SemanticSearch
            self.semantic = SemanticSearch(
                semantic_dir, self.keyword.lexicon, self.delta)

        self.autocomplete = Autocomplete(
            self.keyword.lexicon,
            (info["title"] for info in self.keyword.metadata.values()),
            log_path,
            keep=self.delta.new_words if self.delta else ()
        )

    def add_document(self, doc):
        """Index one normalised document and return its new doc_id."""

        if self.delta is None:
            raise RuntimeError("adding content needs delta_dir")

        def register(entry):
            self.keyword.add_document(entry)
            if self.semantic:
                self.semantic.add_document(entry)
            self.autocomplete.add_document(
                entry["info"]["title"],
                [self.keyword.lexicon.words[w] for w, _ in entry["record"]])

        return self.delta.add(doc, register)["doc_id"]

    def get_document(self, doc_id):
        #Read one full question by jumping to its byte offset from doc_info

        info = self.keyword.metadata.get(doc_id)

        if info is None:
            return None

        path = self.delta.docs_path if info.get("in_delta") else self.questions_path

        with open(path, "rb") as f:
            f.seek(info["offset"])
            return json.loads(f.readline())

    def suggest(self, text):
        return self.autocomplete.suggest(text)

    def search(self, query, mode="hybrid", limit=10, offset=0):
        """mode is "keyword", "semantic" or "hybrid"."""

        return self.search_page(query, mode, limit, offset)[1]

    def search_page(self, query, mode="hybrid", limit=10, offset=0, pool=500):
        """Return (total matches, one page of results)."""

        if mode not in ("keyword", "semantic", "hybrid"):
            raise ValueError(f"unknown mode: {mode}")

        if self.semantic is None:
            if mode == "semantic":
                raise ValueError("semantic search is not available")
            mode = "keyword"

        keyword, semantic_ids = [], []

        if mode != "semantic":
            keyword = self.keyword.search(query, limit=None, allow_partial=True)

        if mode != "keyword":
            depth = pool
            semantic_ids = [d for d, _ in self.semantic.search(query, depth)]

        keyword_ids = [r["doc_id"] for r in keyword]

        if mode == "hybrid":
            keyword_ids_ranked = keyword_ids[:pool]
        else:
            keyword_ids_ranked = keyword_ids

        # Reciprocal Rank Fusion: combine positions, not raw scores.
        scores = {}

        for ranking in (keyword_ids_ranked, semantic_ids):
            for rank, doc_id in enumerate(ranking, 1):
                scores[doc_id] = scores.get(doc_id, 0.0) + 1 / (60 + rank)

        ranked = sorted(scores, key=lambda d: (-scores[d], d))

        if ranked and offset == 0:
            self.autocomplete.record(query)

        keyword_set, semantic_set = set(keyword_ids_ranked), set(semantic_ids)
        match_types = {r["doc_id"]: r["match_type"] for r in keyword}
        results = []

        for doc_id in ranked[offset:offset + limit]:
            info = self.keyword.metadata.get(doc_id, {})
            results.append({
                "doc_id": doc_id,
                "match_type": match_types.get(doc_id),
                "se_id": info.get("se_id"),
                "title": info.get("title", ""),
                "tags": info.get("tags", []),
                "snippet": info.get("snippet", ""),
                "question_score": info.get("score", 0),
                "views": info.get("views", 0),
                "answer_count": info.get("answer_count", 0),
                "date": info.get("date", ""),
                "found_by": [n for n, ids in (("keyword", keyword_set),
                             ("semantic", semantic_set)) if doc_id in ids],
                "score": scores[doc_id],
                "final_score": scores[doc_id],
            })

        return len(ranked), results
