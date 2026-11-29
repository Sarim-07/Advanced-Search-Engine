"""Inverted index: for each word, the documents containing it (the forward index flipped).

Line format:   word_id <TAB> doc_id:title:tags:body:answers:first_body_pos  ...
Lines are in word_id order and each posting list is sorted by doc_id, because the
forward index is read in document order.

To keep RAM small we flip in batches of word-id ranges: each pass over the forward
index only collects the words that fall in the current range.
"""


def build(forward_path, inverted_path, vocab_size, batch_words=50000):
    total = 0
    with open(inverted_path, "w", encoding="utf-8") as out:
        for start in range(0, vocab_size, batch_words):
            end = start + batch_words
            postings = {}                       # word_id -> list of "doc:counts" strings
            with open(forward_path, encoding="utf-8") as fwd:
                for line in fwd:
                    doc_id, _, rest = line.rstrip("\n").partition("\t")
                    for chunk in rest.split():
                        cut = chunk.index(":")
                        wid = int(chunk[:cut])
                        if start <= wid < end:  # skip words that belong to another batch
                            postings.setdefault(wid, []).append(f"{doc_id}:{chunk[cut + 1:]}")
            for wid in sorted(postings):        # write in word_id order
                out.write(f"{wid}\t{' '.join(postings[wid])}\n")
                total += len(postings[wid])
    return total
