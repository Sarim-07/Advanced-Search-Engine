"""Tests for the tokenizer, lexicon and the three index files (run on the 3-question sample)."""
import os
import tempfile
import unittest

from src.tokenizer import tokenize, doc_tokens
from src.lexicon import Lexicon
from src import forward_index, inverted_index

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "questions_sample.jsonl")


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


class TestTokenizer(unittest.TestCase):
    def test_lowercase_and_split(self):
        self.assertEqual(tokenize("Water-Heater 240V"), ["water", "heater", "240v"])

    def test_apostrophe_and_url(self):
        self.assertEqual(tokenize("It's http://x.com/a.jpg ok"), ["its", "ok"])

    def test_keeps_small_words(self):
        self.assertEqual(tokenize("The and is"), ["the", "and", "is"])

    def test_images_links_not_indexed(self):
        doc = {"title": "a", "body": "b", "tags": [], "images": ["https://i.sstatic.net/xSnnk.jpg"],
               "links": ["http://zzz.com"], "answers": [{"text": "c", "links": ["http://qqq.com"]}]}
        t = doc_tokens(doc)
        self.assertEqual(sum(len(v) for v in t.values()), 3)   # only a, b, c

    def test_answers_are_indexed(self):
        t = doc_tokens({"title": "x", "body": "y", "tags": [], "answers": [{"text": "cfm"}, {"text": "sone"}]})
        self.assertEqual(t["answers"], ["cfm", "sone"])


class TestLexicon(unittest.TestCase):
    def test_ids_stable_and_save_load(self):
        lex = Lexicon()
        # repeating "a" must give the same id, new words get the next number
        self.assertEqual([lex.get_or_add(w) for w in ["a", "b", "a", "c"]], [0, 1, 0, 2])
        lex.df[0] = 5
        lex.num_docs = 9
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "lex.txt")
            lex.save(p)
            back = Lexicon.load(p)
        self.assertEqual((back.get("b"), back.df[0], back.num_docs, len(back)), (1, 5, 9, 3))


class TestPipeline(unittest.TestCase):
    def build(self, d, batch=50000):
        """Run the whole pipeline on the sample and return what the tests need."""
        lex = Lexicon()
        fwd, inv = os.path.join(d, "f.txt"), os.path.join(d, "i.txt")
        n = forward_index.build(forward_index.read_questions(SAMPLE), lex, fwd)
        posts = inverted_index.build(fwd, inv, len(lex), batch)
        return lex, fwd, inv, n, posts

    def test_forward_record_counts(self):
        lex = Lexicon()
        doc = {"title": "water heater", "body": "my heater is old", "tags": ["heater"], "answers": [{"text": "heater"}]}
        rec = dict(forward_index.make_record(doc_tokens(doc), lex))
        # heater: once in each field, first body position 1; water: title only
        self.assertEqual(rec[lex.get("heater")], [1, 1, 1, 1, 1])
        self.assertEqual(rec[lex.get("water")], [1, 0, 0, 0, -1])

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            lex, fwd, inv, n, posts = self.build(d)
            self.assertEqual(n, 3)
            self.assertEqual(lex.num_docs, 3)
            # "cfm" appears only in an answer of question 0
            lines = dict(l.split("\t") for l in read_lines(inv))
            self.assertEqual(lines[str(lex.get("cfm"))], "0:0:0:0:1:-1")
            self.assertEqual(lex.df[lex.get("doors")], 1)

    def test_inverted_is_flip_of_forward_and_sorted(self):
        with tempfile.TemporaryDirectory() as d:
            lex, fwd, inv, n, posts = self.build(d)
            from_fwd = set()
            for line in read_lines(fwd):
                doc, _, rest = line.partition("\t")
                for ch in rest.split():
                    w, _, tail = ch.partition(":")
                    from_fwd.add((int(w), f"{doc}:{tail}"))
            from_inv, last_word = set(), -1
            for line in read_lines(inv):
                w, _, rest = line.partition("\t")
                self.assertGreater(int(w), last_word)             # words in increasing order
                last_word = int(w)
                docs = [int(p.split(":")[0]) for p in rest.split()]
                self.assertEqual(docs, sorted(docs))              # postings sorted by doc id
                from_inv |= {(int(w), p) for p in rest.split()}
            self.assertEqual(from_fwd, from_inv)                  # both hold the same information
            self.assertEqual(posts, len(from_inv))

    def test_batching_gives_same_result(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            _, _, inv1, _, _ = self.build(d1, 50000)
            _, _, inv2, _, _ = self.build(d2, 7)                  # tiny batches, many passes
            self.assertEqual(read_lines(inv1), read_lines(inv2))


if __name__ == "__main__":
    unittest.main()
