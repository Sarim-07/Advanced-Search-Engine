"""Retrieve and combine word postings from the barrels."""

import json
import os

from .delta import DeltaIndex
from .lexicon import Lexicon
from .tokenizer import tokenize


class BarrelSearch:
    def __init__(self, lexicon_path, barrel_dir, delta_dir=None):
        self.lexicon = Lexicon.load(lexicon_path)
        self.barrel_dir = barrel_dir

        # Documents added after the build. Loading it also adds the new
        # words and df counts to the lexicon.
        self.delta = DeltaIndex(delta_dir, self.lexicon) if delta_dir else None
        manifest_path = os.path.join(barrel_dir, "manifest.json")

        with open(manifest_path, encoding="utf-8") as f:
            self.manifest = json.load(f)

        self.offsets = self._load_offsets()

    #Added this to reduce the whole barrel search time by using the offsets to seek directly to the word's line in the barrel file,its only built once at startup and then used for all queries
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

    def _barrel_postings(self, word_id):
        #Return all postings for a word ID (reads one line of one barrel).

        location = self.offsets.get(word_id)

        if location is None:
            return []

        path, position = location

        with open(path, "rb") as f:
            f.seek(position)
            line = f.readline().decode("utf-8")

        return line.partition("\t")[2].split()

    def get_postings(self, word_id):
        """Return all postings for a word ID: barrels first, then new documents.

        New documents always have larger doc IDs, so the joined list stays sorted.
        """

        postings = self._barrel_postings(word_id)

        if self.delta is not None:
            postings = postings + self.delta.postings_for(word_id)

        return postings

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

        results = {}

        for word in tokenize(query):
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

        word_ids = [self.lexicon.get(word) for word in words]

        # One unknown word means no document can contain all of them
        if any(word_id is None for word_id in word_ids):
            return {}

        # Start with the rarest word to keep the candidate set small
        ordered = sorted(zip(words, word_ids),key=lambda pair: self.lexicon.df[pair[1]])
        results = None

        #loop through all the words in the query
        for word, _ in ordered:
            postings = self._postings_by_doc(word)

            #first time through the loop, results is None, so we just take the postings for the first word(rarest one)
            if results is None:
                results = {
                    doc_id: {word: posting}
                    for doc_id, posting in postings.items()
                }
            #for subsequent words, we filter the results to only include documents that also contain the current word
            else:
                results = {
                    doc_id: {**matched, word: postings[doc_id]}
                    for doc_id, matched in results.items()
                    if doc_id in postings
                }
            #exit early if there are no documents that contain all the words seen so far
            if not results:
                return {}

        return results


    #added this method to search for documents containing any of the words in the query,might use later for hybrid search or for OR queries
    def search_or(self, query):
        """Return {doc_id: {word: posting}} for docs containing ANY word."""

        results = {}

        for word in dict.fromkeys(tokenize(query)):
            for doc_id, posting in self._postings_by_doc(word).items():
                results.setdefault(doc_id, {})[word] = posting

        return results
