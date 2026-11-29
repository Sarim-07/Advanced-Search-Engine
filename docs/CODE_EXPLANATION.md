# Indexing code: how it works

## 1. The big picture

Input: `questions.jsonl`, one question per line. Each question already has its top answers stored inside it.

Output: three text files that a search engine can use later.

```
questions.jsonl
      |
      v   tokenizer.py   (split text into lowercase words)
      |
      v   forward_index.py  --> lexicon (word -> number)  --> forward_index.txt
      |
      v   inverted_index.py --> inverted_index.txt
```

`build_index.py` runs all the steps with one command.

Results on the full dataset: 91,028 questions, 100,082 distinct words, 15,363,691 postings, built in about 3.7 minutes. This is a one-time job.

## 2. What each file does

### `tokenizer.py` - text to words
- `tokenize(text)`: lowercases, removes web links, deletes apostrophes ("it's" becomes "its"), then cuts the text into runs of letters and digits. "Water-Heater 240V" becomes `water`, `heater`, `240v`. Words longer than 30 characters are dropped as junk.
- `doc_tokens(doc)`: splits one question into four word lists: title, tags, body, answers. All answers are joined into one list. `images` and `links` are never read, because they are only for display.

### `lexicon.py` - the numbered word list
- A `Lexicon` holds a dictionary (`word_to_id`, a hash table) and two lists (`words`, `df`).
- `get_or_add(word)`: returns the word's number, or gives a new word the next free number. Numbers never change, so new documents can be added later without breaking old ones.
- `df` (document frequency) = how many questions contain the word.
- `save` / `load`: write and read `lexicon.txt`.

### `forward_index.py` - words in each question
- `read_questions` reads the jsonl file one line at a time, so the 200 MB file is never fully in memory.
- `make_record` goes through the four fields and, for each word, keeps five numbers: counts in title, tags, body, answers, and the position of its first appearance in the body.
- `build` writes one line per question and adds 1 to a word's `df` once per question.

### `inverted_index.py` - questions for each word
- Flips the forward index: instead of "question -> words" it writes "word -> questions".
- It works in batches of 50,000 word numbers. Each pass reads the forward index and keeps only the words in the current range, so memory stays small.
- Lists come out sorted by question number, because the forward index is read in question order. Sorted lists are needed later for multi-word search.

### `build_index.py` - the entry point
Reads the command-line options (`--out`, `--limit`, `--batch-words`), runs forward index then inverted index, and prints counts and times.

## 3. Design decisions (and the reason for each)

| Decision | Reason |
|---|---|
| Lowercase all words | "Water" and "water" must match. Results still show the original text from `questions.jsonl`. |
| No stemming | Stemmed words look odd in autocomplete and may not match word vectors for semantic search. |
| No stop-word removal | Keeps "and" searchable, as the spec's "Data structures and Algorithms" example needs. Costs a bigger index. |
| Answers are indexed | Answers hold the real solutions; a word like "cfm" is only in answers. |
| Images and links not indexed | They are display-only extras. |
| Word numbers never change | New documents can be appended later. |
| Text files, not JSON | The inverted index is too big to load whole; lines can be read one at a time (needed for barrels). JSON adds quotes and brackets to every posting. |
| Files, not a database | Required by the project spec. |
| Inverted index built in batches | Keeps RAM low (limit is 2 GB for under 100,000 documents). |

## 4. How to run

```
python -m unittest discover -s tests -t .
python -m src.build_index questions.jsonl --out data/index --limit 20000
python -m src.build_index questions.jsonl --out data/index
```

Expected for `--limit 20000`: 20000 documents, 47651 words, 3167162 postings.

To make a small real sample: `python scripts/make_sample.py questions.jsonl data/sample/sample10.jsonl 10`

## 5. Questions the instructor may ask

- **Forward vs inverted index?** Forward: question to its words. Inverted: word to its questions. We build the forward one first and flip it.
- **Why do word numbers never change?** So that new documents only append and old index lines stay valid.
- **What is `df`?** How many questions contain the word. Rare words (low `df`) will count for more in ranking.
- **Why are the lists already sorted?** The forward index is read in question order, so each word's list is filled in order.
- **Why batches?** To avoid holding all 15 million postings in RAM.
- **Why is the lexicon a dictionary?** A hash table finds a word's number in constant time.
- **What does `-1` mean?** The word never appears in the question body, so it has no body position.
- **What is not done yet?** Barrels (6 Dec), search and ranking, semantic search, autocomplete, adding new documents, web page, deployment.
