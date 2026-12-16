"""Suggest queries from the lexicon, question titles and past searches."""

import heapq
import os
from bisect import bisect_left
from collections import Counter, defaultdict

from .tokenizer import tokenize

class Autocomplete:
    def __init__(self, lexicon, titles=(), log_path="query_log.txt",
                 min_df=2, keep=()):
        self.lexicon = lexicon

        # very rare words are often noise
        # Words of added documents (keep) are always suggested.
        self.df = {
            word: df for word, df in zip(lexicon.words, lexicon.df)
            if df >= min_df or word in keep
        }
        #sorts in alphabetical order, so we can binary search for prefixes
        self.words = sorted(self.df)

        # Short prefixes match the most words, so compute them once.
        groups = defaultdict(list)

        for word in self.words:
            #slice the first 1 and 2 characters of the word    
            for length in range(1, min(2, len(word)) + 1):
                groups[word[:length]].append(word)
        #keep the 5 most frequent words for each short prefix
        self.cache = {
            prefix: heapq.nlargest(5, words, key=self.df.get)
            for prefix, words in groups.items()
        }

        # Which words usually follow each word.
        self.next_words = defaultdict(Counter)

        for title in titles:
            self._learn(title)
        #load the past searches from the log file and remember them for future suggestions
        self.log_path = log_path
        self.history = Counter()

        if os.path.exists(log_path):
            with open(log_path, encoding="utf-8") as f:
                for line in f:
                    self._remember(line.strip())

    def _learn(self, text):
        #extracts adjacent word pairs to learn which words usually follow each other
        words = tokenize(text)

        for first, second in zip(words, words[1:]):
            self.next_words[first][second] += 1
    
    def _remember(self, query):
        if query:
            self.history[query] += 1
            self._learn(query)

    def record(self, query):
        #Call when a search is submitted, not on every keystroke

        query = " ".join(query.lower().split())

        if query:
            self._remember(query)

            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(query + "\n")

    def add_document(self, title, words):
        """Learn the words and the title of a document that was just added."""

        fresh = {}

        for word in set(words):
            word_id = self.lexicon.get(word)

            if word_id is not None:
                fresh[word] = self.lexicon.df[word_id]

        self.df.update(fresh)
        self.words = sorted(self.df)        # new list, swapped in one step

        for word in fresh:
            for length in range(1, min(2, len(word)) + 1):
                prefix = word[:length]
                pool = set(self.cache.get(prefix, [])) | {word}
                self.cache[prefix] = heapq.nlargest(5, pool, key=self.df.get)

        self._learn(title)

    def complete_word(self, prefix, limit=5):
        #Finds the most frequent single words in the lexicon starting with prefix

        if len(prefix) <= 2:
            return self.cache.get(prefix, [])[:limit]

        start = bisect_left(self.words, prefix)
        end = bisect_left(self.words, prefix + "\U0010ffff")
        return heapq.nlargest(limit, self.words[start:end], key=self.df.get)

    def suggest(self, text, limit=5):
        #Generates full query completions ranked by history, context, and word frequency
        typed = " ".join(text.lower().split())

        if not typed:
            return []

        if text[-1].isspace():
            typed += " "

        head, space, prefix = typed.rpartition(" ")

        #Past searches that start with what has been typed.
        past = [q for q in self.history
                if q.startswith(typed) and q != typed]
        suggestions = heapq.nlargest(limit, past, key=self.history.get)

        #Words that usually follow the previous word.
        previous = head.split()[-1] if head else None
        # A copy, because add_document may add words while we read.
        followers = dict(self.next_words.get(previous, {}))
        matching = [w for w in followers
                    if w.startswith(prefix) and w != prefix]
        endings = heapq.nlargest(limit, matching, key=followers.get)

        #Common words from the lexicon.
        if prefix:
            endings += self.complete_word(prefix, limit)

        for word in endings:
            candidate = head + space + word

            if candidate not in suggestions and candidate != typed:
                suggestions.append(candidate)

        return suggestions[:limit]
