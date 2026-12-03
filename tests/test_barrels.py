
import os
import tempfile
import unittest

from src import barrels


class TestBarrels(unittest.TestCase):

    def test_split_preserves_all_postings(self):
        with tempfile.TemporaryDirectory() as d:
            inverted = os.path.join(d, "inverted.txt")
            output = os.path.join(d, "barrels")

            original = [
                f"{i}\t{i}:1:2:3:4:5\n"
                for i in range(8)
            ]

            with open(inverted, "w", encoding="utf-8") as f:
                f.writelines(original)

            total = barrels.split(inverted, output, 8)

            self.assertEqual(total, 8)

            combined = []

            for i in range(4):
                path = os.path.join(output, f"barrel_{i}.txt")
                with open(path, encoding="utf-8") as f:
                    combined.extend(f.readlines())

            self.assertEqual(combined, original)

    def test_word_id_lookup(self):
        with tempfile.TemporaryDirectory() as d:
            inverted = os.path.join(d, "inverted.txt")
            output = os.path.join(d, "barrels")

            with open(inverted, "w", encoding="utf-8") as f:
                for i in range(8):
                    f.write(f"{i}\t{i}:1:2:3:4:5\n")

            barrels.split(inverted, output, 8)

            self.assertEqual(
                barrels.get_barrel_path(0, output),
                os.path.join(output, "barrel_0.txt")
            )

            self.assertEqual(
                barrels.get_barrel_path(7, output),
                os.path.join(output, "barrel_3.txt")
            )

            self.assertIsNone(barrels.get_barrel_path(8, output))


if __name__ == "__main__":
    unittest.main()
