"""Delta index: documents added after the build live in small separate files.

The barrels are never rewritten. A search reads the barrel postings plus the
delta postings. New doc ids are always larger than old ones, so the joined
list is still sorted by doc id.

Files in the delta folder:
    delta_docs.jsonl     full new documents (a doc exists once its line is here)
    delta_forward.txt    forward index lines, same format as forward_index.txt
    delta_inverted.txt   inverted index of the new docs, same format as inverted_index.txt
    delta_lexicon.txt    words that are new to the lexicon: word <TAB> word_id
    delta_vectors.npy    semantic vectors of the new docs (written by SemanticSearch)

Threads: one writer at a time (self.lock). Searches never take a lock.
The writer builds the new state first and publishes it last, in an order
that a reader can never see half of a document (see add()).
"""

import json
import os
import threading

from .forward_index import make_record
from .tokenizer import doc_tokens

SNIPPET_CHARS = 200

DELTA_FILES = (
    "delta_docs.jsonl",
    "delta_forward.txt",
    "delta_inverted.txt",
    "delta_lexicon.txt",
    "delta_vectors.npy",
)


def forward_line(doc_id, record):
    """One forward index line: doc_id <TAB> word_id:title:tags:body:answers:pos ..."""

    chunks = " ".join(
        f"{word_id}:{':'.join(map(str, counts))}" for word_id, counts in record
    )
    return f"{doc_id}\t{chunks}"


class _StagedLexicon:
    """Hands out word ids without touching the live lexicon.

    make_record() only needs get_or_add(), so a new document can be
    counted before anything becomes visible to searches.
    """

    def __init__(self, lexicon):
        self.lexicon = lexicon
        self.new = {}                 # new word -> id (insertion order = id order)
        self.next_id = len(lexicon)

    def get_or_add(self, word):
        word_id = self.lexicon.get(word)

        if word_id is None:
            word_id = self.new.get(word)

        if word_id is None:
            word_id = self.new[word] = self.next_id
            self.next_id += 1

        return word_id


class DeltaIndex:
    def __init__(self, delta_dir, lexicon):
        os.makedirs(delta_dir, exist_ok=True)

        self.lexicon = lexicon
        self.docs_path = os.path.join(delta_dir, "delta_docs.jsonl")
        self.forward_path = os.path.join(delta_dir, "delta_forward.txt")
        self.inverted_path = os.path.join(delta_dir, "delta_inverted.txt")
        self.lexicon_path = os.path.join(delta_dir, "delta_lexicon.txt")
        self.vectors_path = os.path.join(delta_dir, "delta_vectors.npy")

        # Main doc ids are 0..N-1, so the first new doc gets id N.
        self.first_id = lexicon.num_docs

        self.lock = threading.Lock()
        self.postings = {}        # word_id -> list of postings (replaced, never edited)
        self.entries = []         # one dict per new doc (replaced, never edited)
        self.new_words = set()    # words that are not in the main lexicon

        self._load()

    # ---------- reading ----------

    def postings_for(self, word_id):
        """Postings of the new documents for one word ([] if none)."""

        return self.postings.get(word_id, [])

    def _load(self):
        """Rebuild the in-memory state from the delta files (used at start-up)."""

        for word, word_id in self._read_lexicon():
            if word_id == len(self.lexicon.words):    # ids must continue in order
                self.lexicon.words.append(word)
                self.lexicon.df.append(0)
                self.lexicon.word_to_id[word] = word_id
                self.new_words.add(word)

        forward = self._read_forward()

        for doc, offset in self._read_docs():
            record = forward.get(doc["doc_id"])

            if record is None:
                continue

            entry = self._make_entry(doc, record, offset)
            self._publish_words(entry, {})
            self._add_postings(self.postings, entry)
            self.entries.append(entry)

    def _read_lexicon(self):
        if not os.path.exists(self.lexicon_path):
            return

        with open(self.lexicon_path, encoding="utf-8") as f:
            for line in f:
                word, separator, word_id = line.rstrip("\n").partition("\t")

                if separator:
                    yield word, int(word_id)

    def _read_forward(self):
        """Return {doc_id: [(word_id, [t, g, b, a, pos])]}; a later line wins."""

        forward = {}

        if not os.path.exists(self.forward_path):
            return forward

        with open(self.forward_path, encoding="utf-8") as f:
            for line in f:
                doc_text, separator, chunks = line.rstrip("\n").partition("\t")

                if not separator:
                    continue

                record = []

                for chunk in chunks.split():
                    parts = chunk.split(":")
                    record.append((int(parts[0]), [int(x) for x in parts[1:6]]))

                forward[int(doc_text)] = record

        return forward

    def _read_docs(self):
        """Yield (document, byte offset of its line)."""

        if not os.path.exists(self.docs_path):
            return

        offset = 0

        with open(self.docs_path, "rb") as f:
            for raw in f:
                if not raw.endswith(b"\n"):      # half-written line: ignore it
                    break

                if raw.strip():
                    yield json.loads(raw.decode("utf-8")), offset

                offset += len(raw)

    # ---------- building one document ----------

    def _make_entry(self, doc, record, offset):
        """Collect everything the other modules need to know about a new doc."""

        doc_id = doc["doc_id"]

        postings = [
            (word_id, f"{doc_id}:{':'.join(map(str, counts))}")
            for word_id, counts in record
        ]

        # Same field lengths that RankingSearch reads from the forward index.
        lengths = tuple(sum(counts[i] for _, counts in record) for i in range(4))

        info = {
            "se_id": doc.get("se_id"),
            "title": doc["title"],
            "tags": doc["tags"],
            "score": doc["score"],
            "views": doc["views"],
            "answer_count": doc["answer_count"],
            "date": doc["date"],
            "year": doc["year"],
            "snippet": doc["body"][:SNIPPET_CHARS],
            "offset": offset,
            "in_delta": True,       # tells the engine to read delta_docs.jsonl
        }

        return {
            "doc_id": doc_id,
            "doc": doc,
            "info": info,
            "lengths": lengths,
            "record": record,
            "postings": postings,
        }

    @staticmethod
    def _add_postings(target, entry):
        """Add a doc's postings to a dict. Lists are replaced, never edited."""

        for word_id, posting in entry["postings"]:
            target[word_id] = target.get(word_id, []) + [posting]

    def _publish_words(self, entry, new_words):
        """Make the new words and the new df counts visible.

        The lists grow before the dict, so a reader that finds a word id in
        word_to_id can always read its df.
        """

        lexicon = self.lexicon

        for word in new_words:
            lexicon.words.append(word)
            lexicon.df.append(0)

        for word_id, _ in entry["record"]:
            lexicon.df[word_id] += 1

        for word, word_id in new_words.items():
            lexicon.word_to_id[word] = word_id

        lexicon.num_docs += 1
        self.new_words.update(new_words)

    # ---------- adding ----------

    def add(self, doc, on_words=None):
        """Index one normalised document and return its entry.

        Order of events:
          1. count the words (nothing is visible yet)
          2. write the delta files; the delta_docs line is written last
          3. publish the new words and df counts
          4. on_words(entry): other modules register the doc (metadata,
             field lengths, vector, autocomplete). Still invisible, because
             no posting points to the doc yet.
          5. publish the postings with ONE assignment. This is the commit
             point: from here on, searches can find the document.
        """

        with self.lock:
            doc_id = self.first_id + len(self.entries)
            doc = {**doc, "doc_id": doc_id}

            staged = _StagedLexicon(self.lexicon)
            record = make_record(doc_tokens(doc), staged)

            entry = self._make_entry(doc, record, self._docs_size())

            new_postings = dict(self.postings)
            self._add_postings(new_postings, entry)

            self._write_files(entry, staged.new, new_postings)
            self._publish_words(entry, staged.new)

            if on_words is not None:
                on_words(entry)

            self.postings = new_postings
            self.entries = self.entries + [entry]

        return entry

    def _docs_size(self):
        if os.path.exists(self.docs_path):
            return os.path.getsize(self.docs_path)

        return 0

    def _write_files(self, entry, new_words, new_postings):
        """Persist one document. delta_docs.jsonl goes last (it is the commit mark)."""

        if new_words:
            with open(self.lexicon_path, "a", encoding="utf-8", newline="\n") as f:
                for word, word_id in new_words.items():
                    f.write(f"{word}\t{word_id}\n")

        with open(self.forward_path, "a", encoding="utf-8", newline="\n") as f:
            f.write(forward_line(entry["doc_id"], entry["record"]) + "\n")

        # The delta is small, so the inverted file is simply written again.
        temp_path = self.inverted_path + ".tmp"

        with open(temp_path, "w", encoding="utf-8", newline="\n") as f:
            for word_id in sorted(new_postings):
                f.write(f"{word_id}\t{' '.join(new_postings[word_id])}\n")

        os.replace(temp_path, self.inverted_path)

        line = json.dumps(entry["doc"], ensure_ascii=False) + "\n"

        with open(self.docs_path, "ab") as f:
            f.write(line.encode("utf-8"))
