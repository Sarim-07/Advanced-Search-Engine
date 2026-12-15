#Offline step: turn every document into one GloVe-based vector.

import math
import os
import sys

import numpy as np

from .lexicon import Lexicon

# Weights for title, tags, body, answers occurrences.
FIELD_WEIGHTS = (3.0, 4.0, 1.0, 0.5)

    #Parse a plain-text GloVe file into a list of words and a 2D NumPy matrix.
def load_glove(path):
    words, vectors = [], []

    with open(path, encoding="utf-8") as f:
        for line in f:
            word, _, values = line.rstrip().partition(" ")
            words.append(word)
            #convert the string of space-separated floats into a NumPy array(vector)
            vectors.append(np.array(values.split(), dtype=np.float32))

    return words, np.vstack(vectors)

#Build and save normalized document embeddings and binary GloVe matrices
def build(glove_path, lexicon_path, forward_index_path, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    lexicon = Lexicon.load(lexicon_path)
    words, vectors = load_glove(glove_path)     # Load pre-trained GloVe vocabulary and word embedding matrix
    rows = {word: i for i, word in enumerate(words)}     # Map each GloVe word string to its row index in vectors for O(1) lookup

    # Precompute a lookup table mapping each dataset word_id -> GloVe row index (-1 if missing)
    glove_row = [rows.get(word, -1) for word in lexicon.words]
    idf = [
        math.log(1 + (lexicon.num_docs - df + 0.5) / (df + 0.5))
        for df in lexicon.df
    ]

    with open(forward_index_path, encoding="utf-8") as f:
        num_docs = sum(1 for line in f if "\t" in line)
    #preallocate a 2D NumPy array to hold the document vectors, with shape (num_docs, embedding_dim)
    doc_vectors = np.zeros((num_docs, vectors.shape[1]), dtype=np.float32)
    doc_ids = []

    with open(forward_index_path, encoding="utf-8") as f:
        for line in f:
            doc_id, separator, postings = line.rstrip("\n").partition("\t")

            if not separator:
                continue

            indices, weights = [], []

            for posting in postings.split():
                parts = posting.split(":")
                word_id = int(parts[0])

                # If the word is not in the GloVe vocabulary, skip it
                if glove_row[word_id] < 0:
                    continue
                # Compute the field weighted term frequency (tf) across all fields
                tf = sum(
                    weight * int(count)
                    for weight, count in zip(FIELD_WEIGHTS, parts[1:5])
                )
                indices.append(glove_row[word_id])
                weights.append(idf[word_id] * math.log1p(tf))

            if indices:
                vector = np.asarray(weights, dtype=np.float32) @ vectors[indices]
                norm = np.linalg.norm(vector)

                if norm > 0:
                    doc_vectors[len(doc_ids)] = vector / norm

            doc_ids.append(doc_id)

    #save the document vectors and GloVe vectors as fast binary .npy files 
    np.save(os.path.join(output_dir, "doc_vectors.npy"), doc_vectors)
    np.save(os.path.join(output_dir, "glove_vectors.npy"), vectors)

    for name, items in (("doc_ids.txt", doc_ids), ("glove_words.txt", words)):
        with open(os.path.join(output_dir, name), "w",
                  encoding="utf-8", newline="\n") as f:
            f.write("\n".join(items))

    print(f"Indexed {len(doc_ids)} documents")


if __name__ == "__main__":
    build(*sys.argv[1:5])