# ------------------------------------------------------------
# tests/test_layout.py
# Automatic checks for layout.py: how the whole window grows with its size.
# (run: python -m unittest discover -s tests)
# ------------------------------------------------------------

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # no real window
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")   # no sound card needed
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame
import layout


class ScaleTests(unittest.TestCase):
    def test_reference_window_is_scale_one(self):
        self.assertEqual(layout.compute_scale(1280, 780), 1.0)

    def test_handheld_resolutions_grow_with_the_height(self):
        self.assertAlmostEqual(layout.compute_scale(1280, 720), 720 / 780, places=3)
        self.assertAlmostEqual(layout.compute_scale(1280, 800), 800 / 780, places=3)
        self.assertAlmostEqual(layout.compute_scale(1600, 900), 900 / 780, places=3)
        self.assertAlmostEqual(layout.compute_scale(1920, 1080), 1080 / 780, places=3)
        self.assertAlmostEqual(layout.compute_scale(1920, 1200), 1200 / 780, places=3)

    def test_narrow_windows_are_limited_by_the_width(self):
        self.assertAlmostEqual(layout.compute_scale(800, 780), 800 / 1100, places=3)

    def test_never_smaller_than_the_minimum(self):
        self.assertEqual(layout.compute_scale(400, 300), layout.MIN_SCALE)
        self.assertEqual(layout.compute_scale(0, 0), layout.MIN_SCALE)


class PxTests(unittest.TestCase):
    def tearDown(self):
        layout.set_scale(1.0)

    def test_px_multiplies_by_the_scale(self):
        layout.set_scale(1.5)
        self.assertEqual(layout.px(180), 270)
        self.assertEqual(layout.px(0), 0)

    def test_thin_lines_never_disappear(self):
        layout.set_scale(0.6)
        self.assertEqual(layout.px(1), 1)
        self.assertEqual(layout.px(2), 1)

    def test_set_scale_tells_if_something_changed(self):
        layout.set_scale(1.0)
        self.assertTrue(layout.set_scale(1.2))
        self.assertFalse(layout.set_scale(1.2))
        self.assertEqual(layout.get_scale(), 1.2)


class FontTests(unittest.TestCase):
    def setUp(self):
        pygame.init()

    def tearDown(self):
        layout.set_scale(1.0)

    def test_fonts_grow_with_the_scale(self):
        layout.set_scale(1.0)
        small = layout.font(20).get_height()
        layout.set_scale(1.5)
        big = layout.font(20).get_height()
        self.assertGreater(big, small)

    def test_fonts_are_reused(self):
        self.assertIs(layout.font(20), layout.font(20))

    def test_fit_text_keeps_short_text(self):
        used = layout.font(20)
        self.assertEqual(layout.fit_text("Hades", used, 500), "Hades")

    def test_fit_text_shortens_long_text(self):
        used = layout.font(20)
        text = "Controller: Xbox Series X Controller"
        short = layout.fit_text(text, used, 150)
        self.assertTrue(short.endswith("…"))
        self.assertLessEqual(used.size(short)[0], 150)

    def test_fit_text_with_no_space(self):
        self.assertEqual(layout.fit_text("Hades", layout.font(20), 0), "")


if __name__ == "__main__":
    unittest.main()
