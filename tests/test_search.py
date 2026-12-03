
import unittest

from src.search import BarrelSearch


class TestSearch(unittest.TestCase):

    def setUp(self):
        self.search = BarrelSearch(
            "data/full_barrel_balanced/lexicon.txt",
            "data/full_barrel_balanced/barrels"
        )

    def test_search_existing_word(self):
        postings = self.search.search_word("water")

        self.assertGreater(len(postings), 0)

        print("\nWater postings:", len(postings))
        print("First posting:", postings[0])

    def test_search_unknown_word(self):
        postings = self.search.search_word("xyznotaword123")

        self.assertEqual(postings, [])

    def test_search_multiple_words(self):
        results = self.search.search_query("water pipe leakage")

        self.assertEqual(len(results), 3)

        for word, postings in results.items():
            self.assertGreater(len(postings), 0)
            print(f"\n{word}: {len(postings)} postings")

    def test_search_and(self):
        results = self.search.search_and("water pipe")

        self.assertGreater(len(results), 0)

        print("\nDocuments containing both words:", len(results))

    def test_search_and_unknown_word(self):
        results = self.search.search_and("water xyznotaword123")

        self.assertEqual(results, {})


if __name__ == "__main__":
    unittest.main()
