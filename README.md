# CS-250 Search Engine: lexicon, forward index, inverted index and barrels (Stage 2 & 3)

Dataset: Stack Exchange DIY (CC BY-SA), prepared as `questions.jsonl` (one question per line, top answers stored inside).

## Run

```bash
python -m unittest discover -s tests -t .
python -m src.build_index questions.jsonl --out data/index --limit 20000
python -m src.build_index questions.jsonl --out data/index
```

Needs Python 3.8+ and no extra packages. Put `questions.jsonl` in this folder first.

## Output (in `data/index`)

`lexicon.txt`, `forward_index.txt`, `inverted_index.txt`, four barrel files and a barrel manifest.

## Stage 3: Barrels and Search

The inverted index is divided into four balanced barrels based on posting counts rather than equal Word ID ranges.

This approach distributes the index data more evenly because different words have different numbers of postings.

A manifest stores each barrel's filename, Word ID range and posting count.

The search module uses the lexicon and manifest to locate and retrieve posting lists from the appropriate barrel. It supports individual-word searches, OR-based multi-word searches and AND-based searches.

## Folders

- `src/` the code (tokenizer, lexicon, forward index, inverted index, barrel generation, search and entry point)
- `tests/` unit tests
- `data/sample/` small sample of the data for testing
- `docs/` explanations of the code and of the file formats

