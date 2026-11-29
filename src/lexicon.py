"""Lexicon: every distinct word gets a permanent number (word_id) and a document frequency."""


class Lexicon:
    def __init__(self):
        self.word_to_id = {}   # hash table: word -> id, for fast lookups
        self.words = []        # list: id -> word (the reverse direction)
        self.df = []           # list: id -> number of questions containing the word
        self.num_docs = 0

    def get_or_add(self, word):
        """Return the word's id. A new word gets the next free number, so ids never change."""
        wid = self.word_to_id.get(word)
        if wid is None:
            wid = len(self.words)
            self.word_to_id[word] = wid
            self.words.append(word)
            self.df.append(0)
        return wid

    def get(self, word):
        return self.word_to_id.get(word)   # None if the word is not in the lexicon

    def __len__(self):
        return len(self.words)

    def save(self, path):
        # line 1 is a header with the document count, then one line per word: word, id, df
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"#docs\t{self.num_docs}\n")
            for wid, word in enumerate(self.words):
                f.write(f"{word}\t{wid}\t{self.df[wid]}\n")

    @classmethod
    def load(cls, path):
        lex = cls()
        with open(path, encoding="utf-8") as f:
            lex.num_docs = int(f.readline().split("\t")[1])
            for line in f:
                word, wid, df = line.rstrip("\n").split("\t")
                lex.word_to_id[word] = int(wid)
                lex.words.append(word)   # lines are in id order, so list position == id
                lex.df.append(int(df))
        return lex
