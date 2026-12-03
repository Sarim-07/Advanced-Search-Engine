
"""Split the inverted index into four balanced barrel files."""

import json
import os


def split(inverted_path, output_dir, vocab_size, num_barrels=4):
    if num_barrels != 4:
        raise ValueError("This implementation uses exactly 4 barrels")

    if vocab_size < num_barrels:
        raise ValueError("Vocabulary must contain at least 4 words")

    os.makedirs(output_dir, exist_ok=True)

    # Pass 1: Count postings for every word ID.
    prefix = [0]
    total_words = 0
    total_postings = 0
    last_word_id = -1

    with open(inverted_path, encoding="utf-8") as source:
        for line in source:
            word_text, separator, posting_text = line.rstrip("\n").partition("\t")

            if not separator or not word_text.isdigit():
                raise ValueError("Invalid inverted index line")

            word_id = int(word_text)

            if word_id <= last_word_id or word_id >= vocab_size:
                raise ValueError("Invalid word ID order or range")

            posting_count = len(posting_text.split())
            total_postings += posting_count
            total_words += 1
            prefix.append(total_postings)
            last_word_id = word_id

    if total_words != vocab_size:
        raise ValueError(
            f"Expected {vocab_size} word IDs, found {total_words}"
        )

    # Find boundaries that balance the total posting count.
    cuts = [0]
    previous = 0

    for i in range(1, num_barrels):
        target = total_postings * i / num_barrels

        min_cut = previous + 1
        max_cut = vocab_size - (num_barrels - i)

        best_cut = min(
            range(min_cut, max_cut + 1),
            key=lambda cut: abs(prefix[cut] - target)
        )

        cuts.append(best_cut)
        previous = best_cut

    cuts.append(vocab_size)

    # Pass 2: Write complete word posting lists into their barrels.
    paths = [
        os.path.join(output_dir, f"barrel_{i}.txt")
        for i in range(num_barrels)
    ]

    with open(inverted_path, encoding="utf-8") as source:
        with open(paths[0], "w", encoding="utf-8") as f0, \
             open(paths[1], "w", encoding="utf-8") as f1, \
             open(paths[2], "w", encoding="utf-8") as f2, \
             open(paths[3], "w", encoding="utf-8") as f3:

            outputs = [f0, f1, f2, f3]
            barrel_number = 0

            for word_index, line in enumerate(source):
                while (
                    barrel_number < num_barrels - 1
                    and word_index >= cuts[barrel_number + 1]
                ):
                    barrel_number += 1

                outputs[barrel_number].write(line)

    # Save barrel ranges and posting counts.
    manifest = {
        "num_barrels": num_barrels,
        "vocab_size": vocab_size,
        "total_postings": total_postings,
        "barrels": [
            {
                "file": f"barrel_{i}.txt",
                "start_id": cuts[i],
                "end_id": cuts[i + 1] - 1,
                "posting_count": prefix[cuts[i + 1]] - prefix[cuts[i]]
            }
            for i in range(num_barrels)
        ]
    }

    with open(
        os.path.join(output_dir, "manifest.json"),
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(manifest, f, indent=4)

    return total_words


def get_barrel_path(word_id, output_dir):
    manifest_path = os.path.join(output_dir, "manifest.json")

    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)

    if word_id < 0 or word_id >= manifest["vocab_size"]:
        return None

    for barrel in manifest["barrels"]:
        if barrel["start_id"] <= word_id <= barrel["end_id"]:
            return os.path.join(output_dir, barrel["file"])

    return None
