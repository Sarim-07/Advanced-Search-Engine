
import json
import os
import tempfile
import unittest

from src.ranking import RankingSearch


class TestRanking(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()

        self.base = self.temp.name
        self.barrel_dir = os.path.join(self.base, "barrels")

        os.makedirs(self.barrel_dir)

        self.lexicon_path = os.path.join(self.base, "lexicon.txt")
        self.forward_path = os.path.join(self.base, "forward_index.txt")
        self.metadata_path = os.path.join(self.base, "questions.jsonl")

        with open(self.lexicon_path, "w", encoding="utf-8") as f:
            f.write("#docs\t3\n")
            f.write("water\t0\t2\n")
            f.write("pipe\t1\t3\n")

        manifest = {
            "num_barrels": 1,
            "vocab_size": 2,
            "total_postings": 5,
            "barrels": [
                {
                    "file": "barrel_0.txt",
                    "start_id": 0,
                    "end_id": 1,
                    "posting_count": 5
                }
            ]
        }

        with open(
            os.path.join(self.barrel_dir, "manifest.json"),
            "w",
            encoding="utf-8"
        ) as f:
            json.dump(manifest, f)

        with open(
            os.path.join(self.barrel_dir, "barrel_0.txt"),
            "w",
            encoding="utf-8"
        ) as f:
            f.write("0\t0:1:0:0:0:-1 1:0:0:2:0:0\n")
            f.write("1\t0:0:0:2:0:0 1:0:0:1:0:3\n")

        with open(self.forward_path, "w", encoding="utf-8") as f:
            f.write("0\t0:1:0:0:0:-1 1:0:0:1:0:0\n")
            f.write("1\t0:0:0:2:0:0 1:0:0:1:0:3\n")
            f.write("2\t1:1:0:0:0:-1\n")

        questions = [
            {
                "doc_id": 0,
                "se_id": 100,
                "title": "Water pipe problem",
                "tags": ["water"],
                "score": 5,
                "views": 1000,
                "answer_count": 2,
                "date": "2020-01-01"
            },
            {
                "doc_id": 1,
                "se_id": 101,
                "title": "Another question",
                "tags": ["pipe"],
                "score": 2,
                "views": 500,
                "answer_count": 1,
                "date": "2021-01-01"
            },
            {
                "doc_id": 2,
                "se_id": 102,
                "title": "Water question",
                "tags": ["water"],
                "score": 1,
                "views": 100,
                "answer_count": 1,
                "date": "2022-01-01"
            }
        ]

        with open(self.metadata_path, "w", encoding="utf-8") as f:
            for question in questions:
                f.write(json.dumps(question) + "\n")

        self.ranker = RankingSearch(
            self.lexicon_path,
            self.barrel_dir,
            self.forward_path,
            self.metadata_path
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_document_lengths(self):
        self.assertEqual(self.ranker.doc_lengths[0], 2)
        self.assertEqual(self.ranker.doc_lengths[1], 3)
        self.assertEqual(self.ranker.doc_lengths[2], 1)

    def test_search_returns_results(self):
        results = self.ranker.search("water pipe")

        self.assertGreater(len(results), 0)

    def test_results_are_ranked(self):
        results = self.ranker.search("water pipe")

        scores = [item["final_score"] for item in results]

        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_result_contains_metadata(self):
        results = self.ranker.search("water")

        self.assertGreater(len(results), 0)

        first = results[0]

        self.assertIn("title", first)
        self.assertIn("views", first)
        self.assertIn("answer_count", first)
        self.assertIn("final_score", first)

    def test_unknown_query(self):
        results = self.ranker.search("unknownword")

        self.assertEqual(results, [])

    def test_result_limit(self):
        results = self.ranker.search("water pipe", limit=1)

        self.assertEqual(len(results), 1)


if __name__ == "__main__":
    unittest.main()

