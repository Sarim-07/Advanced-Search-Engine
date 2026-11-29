"""Entry point.  python -m src.build_index questions.jsonl --out data/index [--limit N]"""
import argparse
import os
import time

from .lexicon import Lexicon
from . import forward_index, inverted_index


def main():
    p = argparse.ArgumentParser(description="Build lexicon, forward index and inverted index")
    p.add_argument("input", help="path to questions.jsonl")
    p.add_argument("--out", default="data/index", help="output folder")
    p.add_argument("--limit", type=int, default=None, help="only index the first N questions")
    p.add_argument("--batch-words", type=int, default=50000, help="words per inversion pass")
    a = p.parse_args()

    os.makedirs(a.out, exist_ok=True)
    lex_path = os.path.join(a.out, "lexicon.txt")
    fwd_path = os.path.join(a.out, "forward_index.txt")
    inv_path = os.path.join(a.out, "inverted_index.txt")

    # step 1: forward index (also builds the lexicon while reading the questions)
    t0 = time.time()
    lexicon = Lexicon()
    n_docs = forward_index.build(forward_index.read_questions(a.input, a.limit), lexicon, fwd_path)
    lexicon.save(lex_path)
    t1 = time.time()
    # step 2: flip the forward index into the inverted index
    n_post = inverted_index.build(fwd_path, inv_path, len(lexicon), a.batch_words)
    t2 = time.time()

    print(f"documents: {n_docs}")
    print(f"lexicon words: {len(lexicon)}")
    print(f"postings: {n_post}")
    print(f"lexicon + forward index: {t1 - t0:.1f}s, inverted index: {t2 - t1:.1f}s")


if __name__ == "__main__":
    main()
