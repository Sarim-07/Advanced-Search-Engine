"""Build everything the API needs.  python -m src.setup_data [questions.jsonl]"""

import json
import os
import shutil
import sys

from . import barrels, forward_index, inverted_index
from .lexicon import Lexicon

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE = os.path.join(ROOT, "data", "sample", "questions_sample_200.jsonl")
INDEX = os.path.join(ROOT, "data", "index")


def build(source, out):
    os.makedirs(out, exist_ok=True)

    def path(name):
        return os.path.join(out, name)

    # Own copy, so doc_info offsets always match the file.
    shutil.copyfile(source, path("questions.jsonl"))

    lexicon = Lexicon()
    forward_index.build(forward_index.read_questions(path("questions.jsonl")),
                        lexicon, path("forward_index.txt"))
    lexicon.save(path("lexicon.txt"))
    inverted_index.build(path("forward_index.txt"), path("inverted_index.txt"),
                         len(lexicon))
    barrels.split(path("inverted_index.txt"), path("barrels"), len(lexicon))

    info, offset = {}, 0
    keys = ("se_id", "title", "tags", "score", "views", "answer_count",
            "date", "year")

    with open(path("questions.jsonl"), "rb") as f:
        for raw in f:
            doc = json.loads(raw)
            info[str(doc["doc_id"])] = {
                **{k: doc.get(k) for k in keys},
                "snippet": doc["body"][:200], "offset": offset}
            offset += len(raw)

    with open(path("doc_info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False)


if __name__ == "__main__":
    full = os.path.join(ROOT, "questions.jsonl")
    default = full if os.path.exists(full) else SAMPLE
    build(sys.argv[1] if len(sys.argv) > 1 else default, INDEX)
