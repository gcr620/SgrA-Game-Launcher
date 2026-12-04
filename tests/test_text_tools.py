# ------------------------------------------------------------
# tests/test_text_tools.py
# Automatic checks for text_tools.py (run: python -m unittest discover -s tests)
# ------------------------------------------------------------

import os
import sys
import unittest

# The tests live in a sub-folder: we add the project folder to the places
# where Python looks for modules, so "import text_tools" works.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from text_tools import fold_text


class FoldTextTests(unittest.TestCase):
    def test_accents_are_removed(self):
        self.assertEqual(fold_text("Pokémon"), "pokemon")

    def test_uppercase_becomes_lowercase(self):
        self.assertEqual(fold_text("ELDEN RING"), "elden ring")

    def test_cedilla_is_removed(self):
        self.assertEqual(fold_text("Ça"), "ca")

    def test_empty_text(self):
        self.assertEqual(fold_text(""), "")


if __name__ == "__main__":
    unittest.main()
