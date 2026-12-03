
"""Rank search results using BM25F, word positions, and question metadata."""

import json
import math

from .search import BarrelSearch
from .tokenizer import tokenize


class RankingSearch:

    def __init__(
        self,
        lexicon_path,
        barrel_dir,
        forward_index_path,
        metadata_path,
        k1=1.2,
        b=0.75,
        title_weight=3.0,
        tag_weight=4.0,
        body_weight=1.0,
        answer_weight=0.5,
        position_weight=0.15,
        metadata_weight=0.15,
        coverage_weight=0.15
    ):
        self.searcher = BarrelSearch(lexicon_path, barrel_dir)
        self.lexicon = self.searcher.lexicon

        self.k1 = k1
        self.b = b

        self.field_weights = {
            "title": title_weight,
            "tags": tag_weight,
            "body": body_weight,
            "answers": answer_weight
        }

        # Different fields have different length characteristics.
        self.field_b = {
            "title": 0.3,
            "tags": 0.2,
            "body": b,
            "answers": b
        }

        self.position_weight = position_weight
        self.metadata_weight = metadata_weight
        self.coverage_weight = coverage_weight

        self.field_lengths = {}
        self.doc_lengths = self.load_document_lengths(
            forward_index_path
        )

        self.metadata = self.load_metadata(metadata_path)

        self.num_docs = self.lexicon.num_docs

        total_length = sum(self.doc_lengths.values())

        if self.doc_lengths:
            self.avg_doc_length = total_length / len(self.doc_lengths)
        else:
            self.avg_doc_length = 0

        self.avg_field_lengths = {}

        for field in self.field_weights:
            total = sum(
                lengths[field]
                for lengths in self.field_lengths.values()
            )

            if self.field_lengths:
                self.avg_field_lengths[field] = (
                    total / len(self.field_lengths)
                )
            else:
                self.avg_field_lengths[field] = 0

        self.metadata_max = {
            "score": 0,
            "views": 0,
            "answer_count": 0
        }

        for info in self.metadata.values():
            for field in self.metadata_max:
                value = max(0, info.get(field, 0))

                self.metadata_max[field] = max(
                    self.metadata_max[field],
                    math.log1p(value)
                )

    def load_document_lengths(self, path):
        """Calculate total and individual field lengths."""

        lengths = {}

        with open(path, encoding="utf-8") as f:
            for line in f:
                doc_text, separator, posting_text = (
                    line.rstrip("\n").partition("\t")
                )

                if not separator:
                    continue

                doc_id = int(doc_text)

                field_totals = {
                    "title": 0,
                    "tags": 0,
                    "body": 0,
                    "answers": 0
                }

                for posting in posting_text.split():
                    parts = posting.split(":")

                    if len(parts) < 5:
                        continue

                    field_totals["title"] += int(parts[1])
                    field_totals["tags"] += int(parts[2])
                    field_totals["body"] += int(parts[3])
                    field_totals["answers"] += int(parts[4])

                self.field_lengths[doc_id] = field_totals

                lengths[doc_id] = sum(field_totals.values())

        return lengths

    def load_metadata(self, path):
        """Load question details using the dataset's doc_id."""

        metadata = {}

        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue

                question = json.loads(line)
                doc_id = int(question["doc_id"])

                metadata[doc_id] = {
                    "se_id": question.get("se_id"),
                    "title": question.get("title", ""),
                    "tags": question.get("tags", []),
                    "score": int(question.get("score", 0) or 0),
                    "views": int(question.get("views", 0) or 0),
                    "answer_count": int(
                        question.get("answer_count", 0) or 0
                    ),
                    "date": question.get("date", "")
                }

        return metadata

    def bm25_score(self, tf, df, doc_length):
        """Calculate standard BM25 for one query word."""

        if tf <= 0 or self.num_docs <= 0:
            return 0.0

        idf = math.log(
            1 + (self.num_docs - df + 0.5) / (df + 0.5)
        )

        if self.avg_doc_length > 0:
            length_ratio = doc_length / self.avg_doc_length
        else:
            length_ratio = 0

        denominator = tf + self.k1 * (
            1 - self.b + self.b * length_ratio
        )

        return idf * (
            tf * (self.k1 + 1) / denominator
        )

    def bm25f_score(self, field_tfs, df, doc_id):
        """Calculate BM25F using separate field length normalisation."""

        if self.num_docs <= 0:
            return 0.0

        idf = math.log(
            1 + (self.num_docs - df + 0.5) / (df + 0.5)
        )

        lengths = self.field_lengths.get(doc_id, {})

        combined_tf = 0.0

        for field, weight in self.field_weights.items():

            tf = field_tfs[field]

            if tf <= 0:
                continue

            avg_length = self.avg_field_lengths[field]
            doc_length = lengths.get(field, 0)
            field_b = self.field_b[field]

            if avg_length > 0:
                length_ratio = doc_length / avg_length
            else:
                length_ratio = 0

            normalisation = (
                1 - field_b + field_b * length_ratio
            )

            combined_tf += weight * tf / normalisation

        if combined_tf <= 0:
            return 0.0

        denominator = combined_tf + self.k1

        return idf * (
            combined_tf * (self.k1 + 1) / denominator
        )

    def metadata_score(self, doc_id):
        """Give a small boost based on question quality and popularity."""

        info = self.metadata.get(doc_id, {})

        score = max(0, info.get("score", 0))
        views = max(0, info.get("views", 0))
        answers = max(0, info.get("answer_count", 0))

        score_norm = self.normalise(
            score, self.metadata_max["score"]
        )

        views_norm = self.normalise(
            views, self.metadata_max["views"]
        )

        answers_norm = self.normalise(
            answers, self.metadata_max["answer_count"]
        )

        combined = (
            0.50 * score_norm
            + 0.25 * views_norm
            + 0.25 * answers_norm
        )

        return self.metadata_weight * combined

    @staticmethod
    def normalise(value, maximum):
        """Scale a value between zero and one using logarithms."""

        if maximum <= 0:
            return 0.0

        return math.log1p(max(0, value)) / maximum

    def search(self, query, limit=10):
        """Search using OR matching and return ranked documents."""

        words = list(dict.fromkeys(tokenize(query)))

        if not words:
            return []

        query_terms = []

        for word in words:
            word_id = self.lexicon.get(word)

            if word_id is None:
                continue

            postings = self.searcher.get_postings(word_id)

            if postings:
                query_terms.append((word, word_id, postings))

        if not query_terms:
            return []

        results = {}

        for word, word_id, postings in query_terms:

            df = self.lexicon.df[word_id]

            for posting in postings:
                parts = posting.split(":")

                doc_id = int(parts[0])

                field_tfs = {
                    "title": int(parts[1]),
                    "tags": int(parts[2]),
                    "body": int(parts[3]),
                    "answers": int(parts[4])
                }

                first_body_pos = int(parts[5])

                bm25f = self.bm25f_score(
                    field_tfs,
                    df,
                    doc_id
                )

                if doc_id not in results:
                    results[doc_id] = {
                        "bm25_score": 0.0,
                        "positions": [],
                        "matched_terms": set()
                    }

                results[doc_id]["bm25_score"] += bm25f
                results[doc_id]["matched_terms"].add(word)

                if (
                    field_tfs["body"] > 0
                    and first_body_pos >= 0
                ):
                    position_value = 1 / (
                        1 + math.log1p(first_body_pos)
                    )

                    results[doc_id]["positions"].append(
                        position_value
                    )

        ranked_results = []

        for doc_id, result in results.items():

            positions = result["positions"]

            if positions:
                position_boost = (
                    self.position_weight
                    * sum(positions)
                    / len(query_terms)
                )
            else:
                position_boost = 0.0

            matched_count = len(result["matched_terms"])

            coverage_ratio = matched_count / len(query_terms)

            coverage_boost = (
                self.coverage_weight * coverage_ratio
            )

            metadata_boost = self.metadata_score(doc_id)

            final_score = (
                result["bm25_score"]
                + position_boost
                + coverage_boost
                + metadata_boost
            )

            info = self.metadata.get(doc_id, {})

            ranked_results.append({
                "doc_id": doc_id,
                "se_id": info.get("se_id"),
                "title": info.get("title", ""),
                "tags": info.get("tags", []),
                "question_score": info.get("score", 0),
                "views": info.get("views", 0),
                "answer_count": info.get("answer_count", 0),
                "date": info.get("date", ""),
                "bm25_score": result["bm25_score"],
                "position_boost": position_boost,
                "coverage_boost": coverage_boost,
                "metadata_boost": metadata_boost,
                "final_score": final_score
            })

        ranked_results.sort(
            key=lambda item: (
                -item["final_score"],
                item["doc_id"]
            )
        )

        if limit is not None:
            ranked_results = ranked_results[:max(0, limit)]

        return ranked_results
