# The files: what each column means

All three output files are plain text. Columns are separated by a TAB, and entries inside a line by a space. The examples below come from the first 10 questions of the dataset.

## Input: `questions.jsonl`

One JSON object per line.

| Field | Used for |
|---|---|
| `doc_id` | the question's number, used in every index |
| `title`, `body`, `tags` | indexed (as separate fields) |
| `answers[].text` | indexed (all answers together as one field) |
| `score`, `views`, `answer_count`, `date` | not indexed; used later for ranking |
| `images`, `links` (question and answers) | ignored; display only |

## 1. `lexicon.txt`

```
#docs	10
what	0	6
is	1	9
the	2	10
hood	6	1
vent	7	1
```

- **Line 1:** `#docs`, then the total number of questions.
- **Every other line has 3 columns:**

| Column | Meaning | Example (`hood 6 1`) |
|---|---|---|
| 1. word | the lowercase word | `hood` |
| 2. word id | its permanent number | `6` |
| 3. df | how many questions contain the word | `1` |

`df` counts a question once, however many times the word appears in it. "hood" appears 5 times in question 0, but `df` is still 1.

## 2. `forward_index.txt`

```
0	0:1:0:0:0:-1 1:1:0:3:5:23 ... 6:1:0:0:4:-1 7:0:1:0:0:-1 ...
```

One line per question. After the TAB, each space-separated chunk describes one word:

`word_id : title : tags : body : answers : first_body_position`

| Part | Meaning |
|---|---|
| word_id | the number from `lexicon.txt` |
| title | times the word appears in the title |
| tags | times it appears in the tags |
| body | times it appears in the question body |
| answers | times it appears in all the answers |
| first_body_position | position (starting at 0) of the first appearance in the body; `-1` if never in the body |

Examples from question 0:
- `6:1:0:0:4:-1` = word 6 ("hood"): once in the title, 4 times in the answers, not in the body.
- `7:0:1:0:0:-1` = word 7 ("vent"): only in the tags.
- `1:1:0:3:5:23` = word 1 ("is"): once in the title, 3 times in the body, 5 in the answers, first body position 23.

Position counts words in the body only, after splitting, so it is the 24th word of the body.

## 3. `inverted_index.txt`

```
6	0:1:0:0:4:-1
7	0:0:1:0:0:-1
```

One line per word, in word-id order. After the TAB, each chunk describes one question that contains the word:

`doc_id : title : tags : body : answers : first_body_position`

| Part | Meaning |
|---|---|
| doc_id | the question that contains the word |
| the 5 numbers after it | the same five numbers as in the forward index, for that word in that question |

- `6	0:1:0:0:4:-1` = word 6 ("hood") is in question 0 only, with 1 title hit and 4 answer hits.
- A common word has a long line: word 1 ("is") lists all 10 questions.
- The questions in each line are sorted by `doc_id`.

## How the three files connect

```
lexicon.txt        hood -> 6
forward_index.txt  question 0 contains word 6  (6:1:0:0:4:-1)
inverted_index.txt word 6 is in question 0     (0:1:0:0:4:-1)
```

The forward and inverted index hold the same information, organised in opposite directions. The number of lines in `lexicon.txt` (minus the header) equals the number of lines in `inverted_index.txt`, and the number of lines in `forward_index.txt` equals `#docs`.

## Checking by hand

1. Pick a word, find its id in `lexicon.txt`.
2. In `inverted_index.txt`, find the line starting with that id and note which questions are listed.
3. Count how many questions contain the word in `questions.jsonl`. It should equal the `df` in the lexicon.
4. Open one of those questions in `forward_index.txt` and compare the five numbers with what you count in the title, tags, body and answers.
