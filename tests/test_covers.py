# ------------------------------------------------------------
# tests/test_covers.py
# Automatic checks for covers.py: local covers, downloads, background worker.
# No real internet is used: the download function is replaced by a fake one.
# (run: python -m unittest discover -s tests)
# ------------------------------------------------------------

import os
import sys
import tempfile
import time
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import covers


class FakeResponse:
    """Pretends to be the answer of a web server, with some bytes inside."""
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def not_found(*args, **kwargs):
    """Pretends that the server answered "404 not found"."""
    raise urllib.error.HTTPError("url", 404, "Not Found", None, None)


class CoversTestCase(unittest.TestCase):
    """Every test uses its own empty temporary "covers" folder."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = os.path.join(self.temp.name, "covers")
        patcher = mock.patch.object(covers, "COVERS_FOLDER", self.folder)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.temp.cleanup)


class LocalCoverTests(CoversTestCase):
    def test_cover_already_in_our_folder(self):
        os.makedirs(self.folder)
        path = os.path.join(self.folder, "10.jpg")
        open(path, "wb").close()
        self.assertEqual(covers.find_local_cover("10", None), path)

    def test_cover_copied_from_the_steam_cache(self):
        steam = os.path.join(self.temp.name, "Steam")
        cache = os.path.join(steam, "appcache", "librarycache", "20", "abc")
        os.makedirs(cache)
        with open(os.path.join(cache, "library_600x900.jpg"), "wb") as f:
            f.write(b"image")
        path = covers.find_local_cover("20", steam)
        self.assertEqual(path, os.path.join(self.folder, "20.jpg"))
        self.assertTrue(os.path.isfile(path))

    def test_no_local_cover_and_no_internet_used(self):
        with mock.patch("urllib.request.urlopen") as urlopen:
            self.assertIsNone(covers.find_local_cover("30", None))
            urlopen.assert_not_called()

    def test_needs_download(self):
        self.assertTrue(covers.needs_download("40"))
        os.makedirs(self.folder)
        open(os.path.join(self.folder, "40.none"), "w").close()   # known: no image online
        self.assertFalse(covers.needs_download("40"))


class DownloadTests(CoversTestCase):
    def test_download_saves_the_image(self):
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(b"jpeg data")):
            path = covers.download_cover("50")
        self.assertEqual(path, os.path.join(self.folder, "50.jpg"))
        with open(path, "rb") as f:
            self.assertEqual(f.read(), b"jpeg data")
        # No temporary file is left behind.
        self.assertEqual(os.listdir(self.folder), ["50.jpg"])

    def test_image_not_online_writes_the_marker(self):
        with mock.patch("urllib.request.urlopen", side_effect=not_found):
            self.assertIsNone(covers.download_cover("60"))
        self.assertFalse(covers.needs_download("60"))

    def test_no_internet_does_not_write_the_marker(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("no network")):
            self.assertIsNone(covers.download_cover("70"))
        self.assertTrue(covers.needs_download("70"))   # it will be retried next time


class BackgroundDownloaderTests(CoversTestCase):
    def test_worker_downloads_in_the_background_and_reports(self):
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(b"x")):
            worker = covers.CoverDownloader([(0, "80"), (3, "81")])
            worker.start()
            results = []
            deadline = time.time() + 5
            while len(results) < 2 and time.time() < deadline:
                results += worker.finished()
                time.sleep(0.01)
        self.assertEqual(sorted(results), [(0, os.path.join(self.folder, "80.jpg")),
                                           (3, os.path.join(self.folder, "81.jpg"))])
        self.assertTrue(worker.done())

    def test_worker_reports_games_without_image(self):
        with mock.patch("urllib.request.urlopen", side_effect=not_found):
            worker = covers.CoverDownloader([(5, "90")])
            worker.start()
            deadline = time.time() + 5
            results = []
            while not results and time.time() < deadline:
                results += worker.finished()
                time.sleep(0.01)
        self.assertEqual(results, [(5, None)])


class HighResolutionTests(CoversTestCase):
    def test_high_resolution_cover_from_the_steam_cache(self):
        steam = os.path.join(self.temp.name, "Steam")
        cache = os.path.join(steam, "appcache", "librarycache", "20", "abc")
        os.makedirs(cache)
        with open(os.path.join(cache, "library_600x900.jpg"), "wb") as f:
            f.write(b"small")
        self.assertIsNone(covers.find_local_hires("20", steam))   # only the small one exists
        with open(os.path.join(cache, "library_600x900_2x.jpg"), "wb") as f:
            f.write(b"big")
        path = covers.find_local_hires("20", steam)
        self.assertEqual(path, os.path.join(self.folder, "20_2x.jpg"))
        with open(path, "rb") as f:
            self.assertEqual(f.read(), b"big")

    def test_download_high_resolution_cover(self):
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(b"big")) as urlopen:
            path = covers.download_hires("30")
        self.assertIn("library_600x900_2x.jpg", urlopen.call_args[0][0].full_url)
        self.assertEqual(path, os.path.join(self.folder, "30_2x.jpg"))
        self.assertEqual(covers.find_local_hires("30", None), path)

    def test_no_high_resolution_online_is_remembered(self):
        with mock.patch("urllib.request.urlopen", side_effect=not_found):
            self.assertIsNone(covers.download_hires("40"))
        self.assertFalse(covers.needs_hires_download("40"))
        self.assertTrue(covers.needs_download("40"))       # the normal cover is not affected

    def test_request_worker(self):
        worker = covers.RequestWorker(lambda appid: appid + "!")
        worker.request("50")
        results = []
        deadline = time.time() + 5
        while not results and time.time() < deadline:
            results += worker.finished()
            time.sleep(0.01)
        self.assertEqual(results, [("50", "50!")])


if __name__ == "__main__":
    unittest.main()
