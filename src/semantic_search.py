"""Rank documents by cosine similarity between GloVe-based vectors."""

import math
import os

import numpy as np  #used for calculations on multidimensional arrays

from .tokenizer import tokenize


class SemanticSearch:

    """Performs semantic search on a collection of documents."""

    #loads the document vectors, GloVe word vectors, and the document IDs from the specified index directory.
    def __init__(self, index_dir, lexicon):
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

    def search(self, query, limit=10):
        """Return [(doc_id, similarity)] with the best match first."""
        #compares the query vector against every document vector at the exact same time using fast matrix multiplication

        vector = self.query_vector(query)

        if vector is None or limit <= 0 or not self.doc_ids:
            return []

        # Both sides are unit length, so the dot product is the cosine.
        scores = self.doc_vectors @ vector
        limit = min(limit, len(scores))
        top = np.argpartition(-scores, limit - 1)[:limit]
        top = top[np.argsort(-scores[top])]
        #sorts from best to worst and returns a list of (doc_id, score) tuples 
        return [
            (self.doc_ids[i], float(scores[i]))
            for i in top if scores[i] > 0
        ]
