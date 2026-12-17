"""Check the handout's speed and memory limits.  python -m src.benchmark

Needs an index in data/index (python -m src.fetch_data, or src.setup_data).
Adding is tested on a temporary delta folder, so the real index is not changed.
"""

import os
import tempfile
import time

import psutil

from . import add_content
from .engine import SearchEngine
from .setup_data import INDEX


def timed(call):
    start = time.perf_counter()
    call()
    return time.perf_counter() - start


def main():
    def path(name):
        return os.path.join(INDEX, name)

    with tempfile.TemporaryDirectory() as temp:
        engine = SearchEngine(
            path("lexicon.txt"), path("barrels"), path("forward_index.txt"),
            path("doc_info.json"), path("questions.jsonl"), path("semantic"),
            log_path=os.path.join(temp, "log.txt"),
            delta_dir=os.path.join(temp, "delta"))

        lexicon = engine.keyword.lexicon
        # The most common words have the longest posting lists: the worst case.
        common = [w for _, w in sorted(zip(lexicon.df, lexicon.words), reverse=True)[:5]]
        modes = ["keyword"] + (["semantic", "hybrid"] if engine.semantic else [])
        ok = True

        def report(name, seconds, limit):
            nonlocal ok
            ok = ok and seconds <= limit
            print(f"{'PASS' if seconds <= limit else 'FAIL'}  {name}: "
                  f"{seconds * 1000:.1f} ms (limit {limit * 1000:.0f} ms)")

        print(f"documents: {engine.keyword.num_docs}, modes: {', '.join(modes)}")
        for mode in modes:
            for words, limit in ((common[:1], 0.5), (common, 1.5)):
                query = " ".join(words)
                report(f"{mode}, {len(words)} word(s)",
                       max(timed(lambda: engine.search(query, mode)) for _ in range(3)), limit)

        report("autocomplete", max(timed(lambda: engine.suggest(p))
                                   for p in (common[0][:1], common[0][:3], common[1] + " ")), 0.1)
        doc = add_content.normalise({"title": "benchmark post", "body": "a test post"})
        report("add one post", timed(lambda: engine.add_document(doc)), 60)

        ram = psutil.Process().memory_info().rss / 2**20
        ok = ok and ram <= 2048
        print(f"{'PASS' if ram <= 2048 else 'FAIL'}  memory: {ram:.0f} MB "
              "(limit 2048 MB; Render free plan has 512 MB)")
        print("all limits met" if ok else "some limits were missed")


if __name__ == "__main__":
    main()
