[README.md](https://github.com/user-attachments/files/35579751/README.md)
.
# CS-250 Search Engine: lexicon, forward index and inverted index (Stage 2)

Dataset: Stack Exchange DIY (CC BY-SA), prepared as `questions.jsonl` (one question per line, top answers stored inside).

## Run
```
python -m unittest discover -s tests -t .
python -m src.build_index questions.jsonl --out data/index --limit 20000
python -m src.build_index questions.jsonl --out data/index
```
Needs Python 3.8+ and no extra packages. Put `questions.jsonl` in this folder first.

## Output (in `data/index`)
`lexicon.txt`, `forward_index.txt`, `inverted_index.txt`.

## Folders
- `src/` the code (tokenizer, lexicon, forward index, inverted index, entry point)
- `tests/` unit tests
- `data/sample/` small sample of the data for testing
- `scripts/make_sample.py` copies the first N lines of `questions.jsonl` into a sample file
- `docs/` explanations of the code and of the file formats
