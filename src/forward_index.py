"""Forward index: for each document, the words it contains.

Line format:   doc_id <TAB> word_id:title:tags:body:answers:first_body_pos  ...
  title/tags/body/answers = how many times the word appears in that field
  first_body_pos          = position of its first appearance in the body (-1 if none)
"""
import json
from .tokenizer import doc_tokens, FIELDS


def read_questions(path, limit=None):
    """Yield one question at a time so the 200 MB file is never fully in memory."""
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f):
            if limit is not None and n >= limit:
                break
            line = line.strip()
            if line:
                yield json.loads(line)


def make_record(fields, lexicon):
    """Count each word per field. Returns a sorted list of (word_id, [t, g, b, a, pos])."""
    rec = {}
    for idx, name in enumerate(FIELDS):          # idx picks the counter: 0 title ... 3 answers
        for pos, word in enumerate(fields[name]):
            wid = lexicon.get_or_add(word)
            entry = rec.get(wid)
            if entry is None:
                entry = rec[wid] = [0, 0, 0, 0, -1]   # four counters + first body position
            entry[idx] += 1
            if name == "body" and entry[4] == -1:     # remember only the first body hit
                entry[4] = pos
    return sorted(rec.items())


def build(docs, lexicon, out_path):
    """Write the forward index; as a side effect this also fills the lexicon and its df."""
    count = 0
    with open(out_path, "w", encoding="utf-8") as out:
        for doc in docs:
            record = make_record(doc_tokens(doc), lexicon)
            for wid, _ in record:
                lexicon.df[wid] += 1              # +1 per document, however often the word repeats
            chunks = " ".join(f"{wid}:{':'.join(map(str, e))}" for wid, e in record)
            out.write(f"{doc['doc_id']}\t{chunks}\n")
            count += 1
    lexicon.num_docs = count
    return count
