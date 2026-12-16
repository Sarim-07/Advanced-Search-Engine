"""Rank documents by cosine similarity between GloVe-based vectors."""

import math
import os

import numpy as np  #used for calculations on multidimensional arrays

from .build_semantic_index import FIELD_WEIGHTS
from .tokenizer import tokenize


class SemanticSearch:

    """Performs semantic search on a collection of documents."""

    #loads the document vectors, GloVe word vectors, and the document IDs from the specified index directory.
    def __init__(self, index_dir, lexicon, delta=None):
        self.lexicon = lexicon  #store lexicon to get df for IDF weighting

        #helper function to construct file paths within the index directory
        def path(name):
            return os.path.join(index_dir, name)
        
        
        self.doc_vectors = np.load(path("doc_vectors.npy"))
        self.word_vectors = np.load(path("glove_vectors.npy"), mmap_mode="r")

        with open(path("doc_ids.txt"), encoding="utf-8") as f:
            self.doc_ids = [int(line) for line in f.read().split("\n") if line]

        with open(path("glove_words.txt"), encoding="utf-8") as f:
            self.rows = {w: i for i, w in enumerate(f.read().split("\n"))}

        # Vectors of documents added after the build: (matrix, doc ids).
        # One tuple, replaced as a whole, so a search never sees a matrix
        # and an id list of different lengths.
        dim = self.doc_vectors.shape[1]
        self._extra = (np.zeros((0, dim), dtype=np.float32), [])
        self.vectors_path = None

        if delta is not None:
            self.vectors_path = delta.vectors_path
            self._load_delta(delta.entries)

    def _idf(self, word_id):
        df = self.lexicon.df[word_id]
        return math.log(1 + (self.lexicon.num_docs - df + 0.5) / (df + 0.5))

    def query_vector(self, query):
        """IDF-weighted, unit-length average of the query word vectors.

        Words missing from the dataset still count if GloVe knows them,
        which is how synonyms can find documents.
        """

        total = np.zeros(self.doc_vectors.shape[1], dtype=np.float32)

        #tokenize the query words and loop through each word
        for word in tokenize(query):
            #find the corresponding row index in the GloVe word vectors for the current word
            row = self.rows.get(word)

            if row is None:
                continue
            #check if the word exists in the lexicon to see rarety
            word_id = self.lexicon.get(word)
            #if the word is not in the dataset,it gets a high IDF value(very rare)
            df = 0 if word_id is None else self.lexicon.df[word_id]
            idf = math.log(1 + (self.lexicon.num_docs - df + 0.5) / (df + 0.5))
            total += idf * self.word_vectors[row]

        norm = np.linalg.norm(total)
        return total / norm if norm > 0 else None

    def doc_vector(self, record):
        """Unit vector of one new document; same formula as build_semantic_index.

        record is [(word_id, [title, tags, body, answers, first_body_pos])].
        """

        rows, weights = [], []

        for word_id, counts in record:
            row = self.rows.get(self.lexicon.words[word_id])

            if row is None:
                continue

            tf = sum(w * c for w, c in zip(FIELD_WEIGHTS, counts[:4]))
            rows.append(row)
            weights.append(self._idf(word_id) * math.log1p(tf))

        vector = np.zeros(self.doc_vectors.shape[1], dtype=np.float32)

        if rows:
            vector = np.asarray(weights, dtype=np.float32) @ self.word_vectors[rows]
            norm = np.linalg.norm(vector)

            if norm > 0:
                vector = vector / norm

        return vector.astype(np.float32)

    def _load_delta(self, entries):
        """Load delta_vectors.npy; rebuild it if it does not match the documents."""

        if not entries:
            return

        vectors = None

        if os.path.exists(self.vectors_path):
            vectors = np.load(self.vectors_path)

        if vectors is None or len(vectors) != len(entries):
            vectors = np.vstack([self.doc_vector(e["record"]) for e in entries])
            self._save_vectors(vectors)

        self._extra = (vectors, [e["doc_id"] for e in entries])

    def _save_vectors(self, vectors):
        temp_path = self.vectors_path + ".tmp"

        with open(temp_path, "wb") as f:
            np.save(f, vectors)

        os.replace(temp_path, self.vectors_path)

    def add_document(self, entry):
        """Add the vector of a new document (saved to disk, then published)."""

        vectors, ids = self._extra
        vector = self.doc_vector(entry["record"])
        vectors = np.vstack([vectors, vector[None, :]])

        self._save_vectors(vectors)
        self._extra = (vectors, ids + [entry["doc_id"]])

    @staticmethod
    def _top(scores, ids, limit):
        """Best `limit` (doc_id, similarity) pairs with a positive score."""

        if len(scores) == 0:
            return []

        limit = min(limit, len(scores))
        top = np.argpartition(-scores, limit - 1)[:limit]
        top = top[np.argsort(-scores[top])]
        #sorts from best to worst and returns a list of (doc_id, score) tuples 
        return [
            (ids[i], float(scores[i]))
            for i in top if scores[i] > 0
        ]

    def search(self, query, limit=10):
        """Return [(doc_id, similarity)] with the best match first."""
        #compares the query vector against every document vector at the exact same time using fast matrix multiplication

        vector = self.query_vector(query)

        if vector is None or limit <= 0:
            return []

        # Both sides are unit length, so the dot product is the cosine.
        found = self._top(self.doc_vectors @ vector, self.doc_ids, limit)

        extra_vectors, extra_ids = self._extra

        if extra_ids:
            found += self._top(extra_vectors @ vector, extra_ids, limit)
            found.sort(key=lambda pair: -pair[1])
            found = found[:limit]

        return found
