"""Offline step: fold the delta index into the main index.

Stop the server and back up the index folder first. Run it once.

    python -m src.merge_delta --index data/index --questions questions.jsonl \
        --doc-info doc_info.json --semantic semantic_index --delta data/delta

What it does:
  1. lexicon.txt          new words, new df counts, new document count
  2. inverted_index.txt   delta postings added to the end of each word's list
  3. barrels/             split again from the merged inverted index
  4. forward_index.txt    delta lines appended
  5. questions.jsonl      new documents appended
  6. doc_info.json        metadata of the new documents (with real byte offsets)
  7. semantic_index/      new rows added to doc_vectors.npy and doc_ids.txt
  8. delta folder         emptied
"""

import argparse
import json
import os
import shutil

import numpy as np

from . import barrels
from .delta import DELTA_FILES, DeltaIndex, forward_line
from .lexicon import Lexicon


def replace(temp_path, final_path):
    os.replace(temp_path, final_path)


def merge_inverted(inverted_path, temp_path, postings, old_vocab, vocab):
    """Copy the inverted index and add the delta postings.

    Delta doc ids are larger than every old id, so each list stays sorted.
    New words have the largest word ids, so they go at the end in order.
    """

    with open(inverted_path, encoding="utf-8") as source, \
         open(temp_path, "w", encoding="utf-8", newline="\n") as out:
        for line in source:
            line = line.rstrip("\n")
            word_id = int(line.partition("\t")[0])
            extra = postings.get(word_id, [])

            if extra:
                line += " " + " ".join(extra)

            out.write(line + "\n")

        for word_id in range(old_vocab, vocab):
            out.write(f"{word_id}\t{' '.join(postings.get(word_id, []))}\n")


def append_questions(questions_path, entries):
    """Return the lines to append and each new document's byte offset."""

    offset = os.path.getsize(questions_path)
    prefix = b""

    with open(questions_path, "rb") as f:
        if offset:
            f.seek(-1, os.SEEK_END)

            if f.read(1) != b"\n":         # last line had no newline
                prefix = b"\n"
                offset += 1

    lines, offsets = [], []

    for entry in entries:
        line = (json.dumps(entry["doc"], ensure_ascii=False) + "\n").encode("utf-8")
        lines.append(line)
        offsets.append(offset)
        offset += len(line)

    return prefix, lines, offsets


def merge_vectors(semantic_dir, delta, entries):
    """Return (new doc_vectors, new doc id list), or None if there is no semantic index."""

    vectors_path = os.path.join(semantic_dir, "doc_vectors.npy")

    if not os.path.exists(vectors_path):
        return None

    if not os.path.exists(delta.vectors_path):
        raise RuntimeError("delta_vectors.npy is missing; start the engine once to rebuild it")

    extra = np.load(delta.vectors_path)

    if len(extra) != len(entries):
        raise RuntimeError("delta_vectors.npy does not match the documents; "
                           "start the engine once to rebuild it")

    with open(os.path.join(semantic_dir, "doc_ids.txt"), encoding="utf-8") as f:
        doc_ids = [line for line in f.read().split("\n") if line]

    doc_ids += [str(entry["doc_id"]) for entry in entries]

    return np.vstack([np.load(vectors_path), extra]), doc_ids


def clear_delta(delta_dir):
    for name in DELTA_FILES:
        path = os.path.join(delta_dir, name)

        if os.path.exists(path):
            os.remove(path)


def merge(index_dir, questions_path, doc_info_path, semantic_dir, delta_dir):
    """Merge the delta into the main index. Returns how many documents were merged."""

    lexicon_path = os.path.join(index_dir, "lexicon.txt")
    forward_path = os.path.join(index_dir, "forward_index.txt")
    inverted_path = os.path.join(index_dir, "inverted_index.txt")
    barrel_dir = os.path.join(index_dir, "barrels")

    # Loading the delta also updates this lexicon in memory.
    lexicon = Lexicon.load(lexicon_path)
    old_vocab = len(lexicon)
    delta = DeltaIndex(delta_dir, lexicon)
    entries = delta.entries

    if not entries:
        return 0

    semantic = merge_vectors(semantic_dir, delta, entries) if semantic_dir else None

    # Step 1: write every new file next to the old one.
    lexicon.save(lexicon_path + ".tmp")
    merge_inverted(inverted_path, inverted_path + ".tmp", delta.postings,
                   old_vocab, len(lexicon))

    new_barrels = barrel_dir + ".new"
    shutil.rmtree(new_barrels, ignore_errors=True)
    barrels.split(inverted_path + ".tmp", new_barrels, len(lexicon))

    prefix, lines, offsets = append_questions(questions_path, entries)

    with open(doc_info_path, encoding="utf-8") as f:
        doc_info = json.load(f)

    for entry, offset in zip(entries, offsets):
        info = dict(entry["info"], offset=offset)
        del info["in_delta"]
        doc_info[str(entry["doc_id"])] = info

    with open(doc_info_path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(doc_info, f, ensure_ascii=False)

    if semantic is not None:
        vectors_path = os.path.join(semantic_dir, "doc_vectors.npy")
        ids_path = os.path.join(semantic_dir, "doc_ids.txt")

        with open(vectors_path + ".tmp", "wb") as f:
            np.save(f, semantic[0])

        with open(ids_path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(semantic[1]))

    # Step 2: put them in place.
    with open(questions_path, "ab") as f:
        f.write(prefix + b"".join(lines))

    with open(forward_path, "a", encoding="utf-8", newline="\n") as f:
        for entry in entries:
            f.write(forward_line(entry["doc_id"], entry["record"]) + "\n")

    replace(lexicon_path + ".tmp", lexicon_path)
    replace(inverted_path + ".tmp", inverted_path)
    replace(doc_info_path + ".tmp", doc_info_path)

    if semantic is not None:
        replace(vectors_path + ".tmp", vectors_path)
        replace(ids_path + ".tmp", ids_path)

    shutil.rmtree(barrel_dir)
    os.replace(new_barrels, barrel_dir)

    clear_delta(delta_dir)

    return len(entries)


def main():
    parser = argparse.ArgumentParser(description="Fold the delta index into the main index")
    parser.add_argument("--index", default="data/index")
    parser.add_argument("--questions", default="questions.jsonl")
    parser.add_argument("--doc-info", default="doc_info.json")
    parser.add_argument("--semantic", default="semantic_index")
    parser.add_argument("--delta", default="data/delta")
    args = parser.parse_args()

    count = merge(args.index, args.questions, args.doc_info, args.semantic, args.delta)
    print(f"merged {count} documents")


if __name__ == "__main__":
    main()
