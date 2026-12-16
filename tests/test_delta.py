"""Tests for dynamic content addition (delta index, parsers, merge, API)."""

import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from datetime import date

from src import (add_content, barrels, build_semantic_index, forward_index,
                 inverted_index, merge_delta)
from src.engine import SearchEngine
from src.lexicon import Lexicon
from src.tokenizer import tokenize

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample",
                      "questions_sample.jsonl")

# Tiny fake GloVe file (3 numbers per word) so the tests need no download.
GLOVE = """door 1 0 0
doors 0.9 0.1 0
window 0.5 0.5 0
hood 0 0 1
mixer 0 0.5 0.5
gazebo 0 1 0
pergola 0 0.9 0.1
"""

GAZEBO = {
    "title": "Building a gazebo roof",
    "body": "Which pergola kit fits a gazebo roof? I also need a door hinge repair.",
    "tags": "outdoor roof",
}


def gazebo_doc(**changes):
    return add_content.normalise({**GAZEBO, **changes})


class DeltaTestCase(unittest.TestCase):
    """Builds a real 3-document index in a temp folder."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = self.temp.name

        self.index_dir = base
        self.questions = os.path.join(base, "questions.jsonl")
        self.doc_info = os.path.join(base, "doc_info.json")
        self.semantic_dir = os.path.join(base, "semantic")
        self.delta_dir = os.path.join(base, "delta")
        self.lexicon_path = os.path.join(base, "lexicon.txt")
        self.forward_path = os.path.join(base, "forward_index.txt")
        self.inverted_path = os.path.join(base, "inverted_index.txt")
        self.barrel_dir = os.path.join(base, "barrels")

        shutil.copyfile(SAMPLE, self.questions)

        lexicon = Lexicon()
        forward_index.build(forward_index.read_questions(self.questions),
                            lexicon, self.forward_path)
        lexicon.save(self.lexicon_path)
        inverted_index.build(self.forward_path, self.inverted_path, len(lexicon))
        barrels.split(self.inverted_path, self.barrel_dir, len(lexicon))

        doc_info, offset = {}, 0

        with open(self.questions, "rb") as f:
            for raw in f:
                doc = json.loads(raw)
                doc_info[str(doc["doc_id"])] = {
                    "se_id": doc["se_id"], "title": doc["title"],
                    "tags": doc["tags"], "score": doc["score"],
                    "views": doc["views"], "answer_count": doc["answer_count"],
                    "date": doc["date"], "year": doc["year"],
                    "snippet": doc["body"][:200], "offset": offset,
                }
                offset += len(raw)

        with open(self.doc_info, "w", encoding="utf-8") as f:
            json.dump(doc_info, f)

        glove_path = os.path.join(base, "glove.txt")

        with open(glove_path, "w", encoding="utf-8") as f:
            f.write(GLOVE)

        build_semantic_index.build(glove_path, self.lexicon_path,
                                   self.forward_path, self.semantic_dir)

    def tearDown(self):
        self.temp.cleanup()

    def make_engine(self):
        return SearchEngine(
            self.lexicon_path, self.barrel_dir, self.forward_path,
            self.doc_info, self.questions, self.semantic_dir,
            log_path=os.path.join(self.temp.name, "query_log.txt"),
            delta_dir=self.delta_dir,
        )

    @staticmethod
    def ids(results):
        return [r["doc_id"] for r in results]


class TestAddAndSearch(DeltaTestCase):

    def test_new_id_continues_after_last(self):
        engine = self.make_engine()
        self.assertEqual(engine.add_document(gazebo_doc()), 3)
        self.assertEqual(engine.add_document(gazebo_doc(title="Second")), 4)

    def test_keyword_search_finds_new_doc(self):
        engine = self.make_engine()
        self.assertEqual(engine.search("gazebo", mode="keyword"), [])
        engine.add_document(gazebo_doc())
        self.assertEqual(self.ids(engine.search("gazebo", mode="keyword")), [3])

    def test_multi_word_and_search_mixes_old_and_new_words(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc())
        # "door" is also in an old document, "gazebo" only in the new one
        self.assertEqual(self.ids(engine.search("gazebo door", mode="keyword")), [3])
        self.assertEqual(self.ids(engine.search("window", mode="keyword")), [1])

    def test_barrel_and_delta_postings_are_merged(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc(body="Replace the window in the gazebo"))
        found = engine.search("window", mode="keyword")
        self.assertEqual(set(self.ids(found)), {1, 3})

    def test_semantic_finds_synonym_in_new_doc(self):
        engine = self.make_engine()
        engine.add_document(add_content.normalise(
            {"title": "Pergola kit", "body": "Assemble the pergola"}))
        # nobody wrote "gazebo", but GloVe says it is close to "pergola"
        self.assertEqual(engine.search("gazebo", mode="keyword"), [])
        found = engine.search("gazebo", mode="semantic")
        self.assertEqual(found[0]["doc_id"], 3)

    def test_hybrid_finds_new_doc(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc())
        self.assertIn(3, self.ids(engine.search("gazebo roof", mode="hybrid")))

    def test_df_and_num_docs_are_updated(self):
        engine = self.make_engine()
        lexicon = engine.keyword.lexicon
        door_before = lexicon.df[lexicon.get("door")]
        engine.add_document(gazebo_doc())
        self.assertEqual(lexicon.num_docs, 4)
        self.assertEqual(lexicon.df[lexicon.get("door")], door_before + 1)
        self.assertEqual(lexicon.df[lexicon.get("gazebo")], 1)

    def test_ranking_data_for_new_doc(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc())
        ranker = engine.keyword
        info = ranker.metadata[3]

        self.assertEqual((info["score"], info["views"], info["answer_count"]), (0, 0, 0))
        self.assertEqual(info["date"], date.today().isoformat())
        self.assertEqual(ranker.field_lengths[3][0], len(tokenize(GAZEBO["title"])))
        self.assertEqual(len(ranker.field_lengths), 4)

        average = sum(l[0] for l in ranker.field_lengths.values()) / 4
        self.assertAlmostEqual(ranker.avg_field_lengths[0], average)

        top = ranker.search("gazebo roof")[0]
        self.assertEqual(top["doc_id"], 3)
        self.assertGreater(top["bm25_score"], 0)

    def test_autocomplete_learns_words_and_title(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc())
        self.assertIn("gazebo", engine.suggest("gaz"))
        self.assertIn("gazebo roof", engine.suggest("gazebo r"))

    def test_get_document_reads_delta_file(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc())
        self.assertEqual(engine.get_document(3)["title"], GAZEBO["title"])
        self.assertEqual(engine.get_document(1)["se_id"], 3152)

    def test_indexing_is_fast(self):
        engine = self.make_engine()
        start = time.perf_counter()
        engine.add_document(gazebo_doc())
        self.assertLess(time.perf_counter() - start, 60)

    def test_search_runs_while_documents_are_added(self):
        engine = self.make_engine()
        errors, stop = [], threading.Event()

        def searcher():
            while not stop.is_set():
                try:
                    engine.search("door window gazebo", mode="hybrid")
                    engine.suggest("ga")
                except Exception as error:      # any error fails the test
                    errors.append(error)
                    return

        thread = threading.Thread(target=searcher)
        thread.start()

        for i in range(15):
            engine.add_document(add_content.normalise(
                {"title": f"Gazebo number{i}", "body": f"gazebo roof number{i} door"}))

        stop.set()
        thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(engine.keyword.lexicon.num_docs, 18)


class TestRestart(DeltaTestCase):

    def test_documents_survive_a_restart(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc())
        words = list(engine.keyword.lexicon.words)

        engine = self.make_engine()
        self.assertEqual(engine.keyword.lexicon.words, words)
        self.assertEqual(self.ids(engine.search("gazebo", mode="keyword")), [3])
        self.assertIn(3, self.ids(engine.search("gazebo", mode="semantic")))
        self.assertIn("gazebo", engine.suggest("gaz"))
        self.assertEqual(engine.add_document(gazebo_doc(title="Next")), 4)

    def test_missing_vector_file_is_rebuilt(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc())
        os.remove(engine.delta.vectors_path)

        engine = self.make_engine()
        self.assertTrue(os.path.exists(engine.delta.vectors_path))
        self.assertIn(3, self.ids(engine.search("gazebo", mode="semantic")))


class TestMerge(DeltaTestCase):

    def test_merge_folds_delta_into_main_index(self):
        engine = self.make_engine()
        engine.add_document(gazebo_doc())
        engine.add_document(gazebo_doc(title="Gazebo paint", body="paint the gazebo"))
        before = self.ids(engine.search("gazebo", mode="keyword"))
        del engine

        merged = merge_delta.merge(self.index_dir, self.questions, self.doc_info,
                                   self.semantic_dir, self.delta_dir)
        self.assertEqual(merged, 2)
        self.assertEqual(os.listdir(self.delta_dir), [])

        engine = self.make_engine()
        self.assertEqual(engine.delta.entries, [])
        self.assertEqual(engine.keyword.lexicon.num_docs, 5)
        self.assertEqual(self.ids(engine.search("gazebo", mode="keyword")), before)
        self.assertEqual(engine.get_document(3)["title"], GAZEBO["title"])
        self.assertEqual(engine.get_document(4)["title"], "Gazebo paint")
        self.assertEqual(engine.semantic.doc_vectors.shape[0], 5)
        self.assertIn(3, self.ids(engine.search("gazebo", mode="semantic")))

        # numbering continues after the merge
        self.assertEqual(engine.add_document(gazebo_doc(title="Third")), 5)

    def test_merge_with_empty_delta_does_nothing(self):
        merged = merge_delta.merge(self.index_dir, self.questions, self.doc_info,
                                   self.semantic_dir, self.delta_dir)
        self.assertEqual(merged, 0)


class TestParsers(unittest.TestCase):

    def test_manual_defaults(self):
        doc = add_content.parse_manual("A title", "A body", "Water-Heater, plumbing")[0]
        self.assertEqual(doc["tags"], ["water-heater", "plumbing"])
        self.assertEqual((doc["score"], doc["views"], doc["answer_count"]), (0, 0, 0))
        self.assertEqual(doc["date"], date.today().isoformat())

    def test_plain_text_first_line_is_title(self):
        doc = add_content.parse_text("My title\n\nFirst line.\nSecond line.\n")[0]
        self.assertEqual(doc["title"], "My title")
        self.assertEqual(doc["body"], "First line.\nSecond line.")

    def test_json_object_list_and_lines(self):
        one = {"title": "t1", "body": "b1", "tags": ["x"], "score": 4,
               "doc_id": 999, "answers": [{"text": "a", "score": 2}]}
        two = {"title": "t2", "body": "b2"}

        docs = add_content.parse_json(json.dumps(one))
        self.assertEqual((docs[0]["score"], docs[0]["answer_count"]), (4, 1))
        self.assertNotIn("doc_id", docs[0])        # ids come from the index

        self.assertEqual(len(add_content.parse_json(json.dumps([one, two]))), 2)
        self.assertEqual(len(add_content.parse_json(json.dumps(one) + "\n" + json.dumps(two))), 2)

    def test_bad_input_raises_value_error(self):
        for call in (lambda: add_content.parse_text("only a title"),
                     lambda: add_content.parse_text("   "),
                     lambda: add_content.parse_manual("", "body"),
                     lambda: add_content.parse_manual("title", "  "),
                     lambda: add_content.parse_json("[1, 2]"),
                     lambda: add_content.parse_json("{broken")):
            with self.assertRaises(ValueError):
                call()

    def test_batch_limit(self):
        docs = [add_content.normalise({"title": "t", "body": "b"})] * (add_content.MAX_BATCH + 1)
        with self.assertRaises(ValueError):
            add_content.add_documents(None, docs)


class TestApi(DeltaTestCase):

    def setUp(self):
        super().setUp()

        try:
            from fastapi.testclient import TestClient
            from src.api import create_app
        except ImportError:
            self.skipTest("fastapi / httpx not installed")

        self.engine = self.make_engine()
        self.client = TestClient(create_app(self.engine))

    def test_add_json(self):
        reply = self.client.post("/add/json", content=json.dumps(gazebo_doc()))
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.json()["doc_id"], 3)
        self.assertIn("seconds", reply.json())
        self.assertEqual(self.ids(self.engine.search("gazebo", mode="keyword")), [3])

    def test_add_text(self):
        reply = self.client.post("/add/text", content="Gazebo roof\nHow to build a gazebo roof")
        self.assertEqual(reply.json()["doc_id"], 3)

    def test_add_manual(self):
        reply = self.client.post("/add/manual", json={
            "title": "Gazebo roof", "body": "How to build a gazebo roof", "tags": ["outdoor"]})
        self.assertEqual(reply.json()["doc_id"], 3)

    def test_bad_input_gives_400(self):
        reply = self.client.post("/add/manual", json={"title": "", "body": "x"})
        self.assertEqual(reply.status_code, 400)
        self.assertEqual(self.client.post("/add/text", content="one line").status_code, 400)


if __name__ == "__main__":
    unittest.main()
