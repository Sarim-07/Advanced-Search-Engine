
"""Split the inverted index into four smaller barrel files."""

import json
import os


def split(inverted_path, output_dir, vocab_size, num_barrels=4):
    if num_barrels != 4:
        raise ValueError("This implementation uses exactly 4 barrels")

    if vocab_size < 0:
        raise ValueError("Vocabulary size cannot be negative")

    os.makedirs(output_dir, exist_ok=True)

    # Calculate the word ID ranges for each barrel.
    ranges = []

    for i in range(num_barrels):
        start = (i * vocab_size) // num_barrels
        end = ((i + 1) * vocab_size) // num_barrels
        ranges.append((start, end))

    paths = [
        os.path.join(output_dir, f"barrel_{i}.txt")
        for i in range(num_barrels)
    ]

    total_words = 0
    last_word_id = -1

    with open(inverted_path, encoding="utf-8") as source:
        with open(paths[0], "w", encoding="utf-8") as f0, \
             open(paths[1], "w", encoding="utf-8") as f1, \
             open(paths[2], "w", encoding="utf-8") as f2, \
             open(paths[3], "w", encoding="utf-8") as f3:

            outputs = [f0, f1, f2, f3]

            for line in source:
                word_text = line.partition("\t")[0]

                if not word_text.isdigit():
                    raise ValueError("Invalid word ID in inverted index")

                word_id = int(word_text)

                if word_id <= last_word_id:
                    raise ValueError("Word IDs must be in increasing order")

                if word_id >= vocab_size:
                    raise ValueError("Word ID is outside the lexicon range")

                barrel_number = next(
                    i for i, (start, end) in enumerate(ranges)
                    if start <= word_id < end
                )

                outputs[barrel_number].write(line)

                last_word_id = word_id
                total_words += 1

    if total_words != vocab_size:
        raise ValueError(
            f"Expected {vocab_size} word IDs, found {total_words}"
        )

    # Save the barrel ranges for future lookup.
    manifest = {
        "num_barrels": num_barrels,
        "vocab_size": vocab_size,
        "barrels": [
            {
                "file": f"barrel_{i}.txt",
                "start_id": start,
                "end_id": end - 1
            }
            for i, (start, end) in enumerate(ranges)
        ]
    }

    manifest_path = os.path.join(output_dir, "manifest.json")

    with open(manifest_path, "w", encoding="utf-8") as f:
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
