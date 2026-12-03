
"""Entry point.  python -m src.build_index questions.jsonl --out data/index [--limit N]"""

import argparse
import os
import time

from .lexicon import Lexicon
from . import forward_index, inverted_index, barrels


def main():
    p = argparse.ArgumentParser(
        description="Build lexicon, forward index, inverted index and barrels"
    )
    p.add_argument("input", help="path to questions.jsonl")
    p.add_argument("--out", default="data/index", help="output folder")
    p.add_argument("--limit", type=int, default=None, help="only index the first N questions")
    p.add_argument("--batch-words", type=int, default=50000, help="words per inversion pass")
    a = p.parse_args()

    os.makedirs(a.out, exist_ok=True)

    lex_path = os.path.join(a.out, "lexicon.txt")
    fwd_path = os.path.join(a.out, "forward_index.txt")
    inv_path = os.path.join(a.out, "inverted_index.txt")
    barrel_dir = os.path.join(a.out, "barrels")

    # Step 1: Build the forward index and lexicon.
    t0 = time.time()

    lexicon = Lexicon()
    n_docs = forward_index.build(
        forward_index.read_questions(a.input, a.limit),
        lexicon,
        fwd_path
    )
    lexicon.save(lex_path)

    t1 = time.time()

    # Step 2: Build the inverted index.
    n_post = inverted_index.build(
        fwd_path,
        inv_path,
        len(lexicon),
        a.batch_words
    )

    t2 = time.time()

    # Step 3: Split the inverted index into four barrels.
    n_words = barrels.split(
        inv_path,
        barrel_dir,
        len(lexicon),
        num_barrels=4
    )

    t3 = time.time()

    print(f"documents: {n_docs}")
    print(f"lexicon words: {len(lexicon)}")
    print(f"postings: {n_post}")
    print(f"barrel word IDs: {n_words}")
    print(f"number of barrels: 4")
    print(f"barrel files saved in: {barrel_dir}")
    print(f"lexicon + forward index: {t1 - t0:.1f}s")
    print(f"inverted index: {t2 - t1:.1f}s")
    print(f"barrel splitting: {t3 - t2:.1f}s")


if __name__ == "__main__":
    main()
