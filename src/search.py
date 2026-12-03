
"""Retrieve and combine word postings from the barrels."""

import json
import os

from .lexicon import Lexicon
from .tokenizer import tokenize


class BarrelSearch:
    def __init__(self, lexicon_path, barrel_dir):
        self.lexicon = Lexicon.load(lexicon_path)
        self.barrel_dir = barrel_dir

        manifest_path = os.path.join(barrel_dir, "manifest.json")

        with open(manifest_path, encoding="utf-8") as f:
            self.manifest = json.load(f)

    def get_postings(self, word_id):
        """Find a word ID in its barrel and return all its postings."""

        if word_id < 0 or word_id >= self.manifest["vocab_size"]:
            return []

        for barrel in self.manifest["barrels"]:
            if barrel["start_id"] <= word_id <= barrel["end_id"]:
                path = os.path.join(self.barrel_dir, barrel["file"])
                break
        else:
            return []

        with open(path, encoding="utf-8") as f:
            for line in f:
                word_text, _, posting_text = line.rstrip("\n").partition("\t")
                current_id = int(word_text)

                if current_id == word_id:
                    return posting_text.split()

                if current_id > word_id:
                    break

        return []

    def search_word(self, word):
        """Convert a word into its ID and retrieve its postings."""

        words = tokenize(word)

        if len(words) != 1:
            return []

        word_id = self.lexicon.get(words[0])

        if word_id is None:
            return []

        return self.get_postings(word_id)

    def search_query(self, query):
        """Retrieve postings for every word in a query."""

        words = tokenize(query)
        results = {}

        for word in words:
            word_id = self.lexicon.get(word)

            if word_id is None:
                results[word] = []
            else:
                results[word] = self.get_postings(word_id)

        return results

    def search_and(self, query):
        """Return documents containing every word in the query."""

        words = list(dict.fromkeys(tokenize(query)))

        if not words:
            return {}

        postings_by_word = {}

        for word in words:
            postings = self.search_word(word)

            if not postings:
                return {}

            postings_by_word[word] = {
                int(posting.split(":", 1)[0]): posting
                for posting in postings
            }

        common_ids = set(postings_by_word[words[0]])

        for word in words[1:]:
            common_ids.intersection_update(postings_by_word[word])

        results = {}

        for doc_id in sorted(common_ids):
            results[doc_id] = {
                word: postings_by_word[word][doc_id]
                for word in words
            }

        return results
