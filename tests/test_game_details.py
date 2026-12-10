# ------------------------------------------------------------
# tests/test_game_details.py
# Automatic checks for game_details.py: Steam Store descriptions, HTML to
# text, saved copies and the background loader. No real internet is used.
# (run: python -m unittest discover -s tests)
# ------------------------------------------------------------

import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import game_details

STORE_ANSWER = {
    "1245620": {
        "success": True,
        "data": {
            "name": "ELDEN RING",
            "short_description": "THE NEW FANTASY ACTION RPG. Rise, Tarnished &amp; be guided.",
            "about_the_game": ("<h1>About the Game</h1><p>A vast world.<br>Explore it.</p>"
                               "<img src=\"x.jpg\"><ul class=\"bb_ul\"><li>Open field</li>"
                               "<li><strong>Bosses</strong> everywhere</li></ul>"),
        },
    }
}


class FakeResponse:
    """Pretends to be the answer of a web server."""
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def store_reply(*args, **kwargs):
    return FakeResponse(json.dumps(STORE_ANSWER).encode("utf-8"))


class HtmlTests(unittest.TestCase):
    def test_html_becomes_headings_paragraphs_and_bullets(self):
        blocks = game_details.html_to_blocks(STORE_ANSWER["1245620"]["data"]["about_the_game"])
        self.assertEqual(blocks, [("heading", "About the Game"),
                                  ("paragraph", "A vast world."),
                                  ("paragraph", "Explore it."),
                                  ("bullet", "Open field"),
                                  ("bullet", "Bosses everywhere")])

    def test_entities_are_decoded(self):
        self.assertEqual(game_details.html_to_blocks("Tom &amp; Jerry&#39;s"),
                         [("paragraph", "Tom & Jerry's")])

    def test_empty_html(self):
        self.assertEqual(game_details.html_to_blocks(""), [])


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = mock.patch.object(game_details, "DETAILS_FOLDER", self.temp.name)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_parse_store_answer(self):
        details = game_details.parse_store_answer("1245620", STORE_ANSWER)
        self.assertEqual(details["short"], "THE NEW FANTASY ACTION RPG. Rise, Tarnished & be guided.")
        self.assertEqual(details["about"][0], ("heading", "About the Game"))

    def test_parse_failed_answer(self):
        self.assertIsNone(game_details.parse_store_answer("1", {"1": {"success": False}}))
        self.assertIsNone(game_details.parse_store_answer("1", {}))

    def test_fetch_asks_english_and_saves_a_copy(self):
        with mock.patch("urllib.request.urlopen", side_effect=store_reply) as urlopen:
            details = game_details.fetch_details("1245620")
        url = urlopen.call_args[0][0].full_url
        self.assertIn("appids=1245620", url)
        self.assertIn("l=english", url)
        self.assertEqual(details["short"][:7], "THE NEW")
        # The second time it comes from the saved copy, without internet.
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            self.assertEqual(game_details.load_saved_details("1245620"), details)

    def test_no_internet_gives_none(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            self.assertIsNone(game_details.fetch_details("1245620"))
        self.assertIsNone(game_details.load_saved_details("1245620"))

    def test_loader_works_in_the_background(self):
        with mock.patch("urllib.request.urlopen", side_effect=store_reply):
            loader = game_details.DetailsLoader()
            loader.request("1245620")
            results = []
            deadline = time.time() + 5
            while not results and time.time() < deadline:
                results += loader.finished()
                time.sleep(0.01)
        self.assertEqual(results[0][0], "1245620")
        self.assertEqual(results[0][1]["about"][-1], ("bullet", "Bosses everywhere"))


if __name__ == "__main__":
    unittest.main()
