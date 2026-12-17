"""Download real DIY data and GloVe, then build keyword and semantic indexes.

    python -m src.fetch_data        (DOC_LIMIT=10000 by default)
"""

import io
import os
import shutil
import tempfile
import urllib.request
import zipfile
from itertools import islice

import parser as dump_parser

from . import build_semantic_index, setup_data
from .lexicon import Lexicon

POSTS_URL = "https://archive.org/download/stackexchange/diy.stackexchange.com.7z"
# Stanford NLP's own copy on Hugging Face first; their web server is the backup.
GLOVE_URLS = (
    "https://huggingface.co/stanfordnlp/glove/resolve/main/glove.6B.zip",
    "https://nlp.stanford.edu/data/glove.6B.zip",
)
GLOVE_FILE = "glove.6B.100d.txt"
COMMON_WORDS = 50000     # kept so query synonyms outside the dataset still work


def download(url, path):
    print("downloading", url, flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "cs250-search"})
    with urllib.request.urlopen(request, timeout=120) as reply, open(path, "wb") as f:
        shutil.copyfileobj(reply, f, 1 << 20)


def make_questions(temp, limit):
    """Return a questions.jsonl with the first `limit` questions."""

    own = os.path.join(setup_data.ROOT, "questions.jsonl")
    full = own

    if not os.path.exists(own):
        import py7zr

        archive = os.path.join(temp, "diy.7z")
        download(POSTS_URL, archive)
        with py7zr.SevenZipFile(archive) as z:
            z.extract(path=temp, targets=["Posts.xml"])

        posts = os.path.join(temp, "Posts.xml")
        full = os.path.join(temp, "full.jsonl")
        dump_parser.build_questions(
            posts, dump_parser.collect_answers(posts), full,
            os.path.join(temp, "full_info.json"))

    subset = os.path.join(temp, "subset.jsonl")
    with open(full, "rb") as source, open(subset, "wb") as out:
        out.writelines(islice(source, limit))
    return subset


def trim_glove(lines, wanted, out_path):
    with open(out_path, "w", encoding="utf-8") as out:
        for number, line in enumerate(lines):
            if number < COMMON_WORDS or line.partition(" ")[0] in wanted:
                out.write(line)


def build_semantic(temp, path):
    """Build the semantic index. If GloVe cannot be downloaded, deploy keyword only."""

    archive = os.path.join(temp, "glove.zip")

    for url in GLOVE_URLS:
        try:
            download(url, archive)
            break
        except OSError as error:        # network errors are OSErrors
            print(f"WARNING: could not download {url}: {error}", flush=True)
    else:
        print("WARNING: no GloVe file, so SEMANTIC SEARCH IS OFF.", flush=True)
        return

    trimmed = os.path.join(temp, "glove.txt")
    with zipfile.ZipFile(archive) as z, z.open(GLOVE_FILE) as raw:
        trim_glove(io.TextIOWrapper(raw, encoding="utf-8"),
                   set(Lexicon.load(path("lexicon.txt")).words), trimmed)

    build_semantic_index.build(trimmed, path("lexicon.txt"),
                               path("forward_index.txt"), path("semantic"))


def main():
    limit = int(os.environ.get("DOC_LIMIT", "10000"))
    index = setup_data.INDEX

    def path(name):
        return os.path.join(index, name)

    with tempfile.TemporaryDirectory() as temp:
        setup_data.build(make_questions(temp, limit), index)

        build_semantic(temp, path)


if __name__ == "__main__":
    main()
