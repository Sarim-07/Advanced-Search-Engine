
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

        self.offsets = self._load_offsets()

    #added this to reduce the whole barrel search time by using the offsets to seek directly to the word's line in the barrel file,its only built once at startup and then used for all queries
    def _load_offsets(self):
    #Map each word ID to (barrel path, byte offset of its line).

        offsets = {}

        for barrel in self.manifest["barrels"]:
            path = os.path.join(self.barrel_dir, barrel["file"])
            position = 0

            with open(path, "rb") as f:
                for line in f:
                    word_text, separator, _ = line.partition(b"\t")

                    if separator:
                        offsets[int(word_text)] = (path, position)

                    position += len(line)

        return offsets


    def get_postings(self, word_id):
        #Return all postings for a word ID (reads one line of one barrel).

        location = self.offsets.get(word_id)

        if location is None:
            return []

        path, position = location

        with open(path, "rb") as f:
            f.seek(position)
            line = f.readline().decode("utf-8")

        return line.partition("\t")[2].split()

    def _postings_by_doc(self, word):
        """Return {doc_id: posting} for one already-tokenized word."""

        word_id = self.lexicon.get(word)

        if word_id is None:
            return {}

        return {
            int(posting.partition(":")[0]): posting
            for posting in self.get_postings(word_id)
        }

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
    #added this method to search for documents containing any of the words in the query,might use later for hybrid search or for OR queries
    def search_or(self, query):
        """Return {doc_id: {word: posting}} for docs containing ANY word."""

        results = {}

        for word in dict.fromkeys(tokenize(query)):
            for doc_id, posting in self._postings_by_doc(word).items():
                results.setdefault(doc_id, {})[word] = posting

        return results