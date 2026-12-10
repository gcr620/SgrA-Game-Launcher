# ------------------------------------------------------------
# tests/test_keyboard.py
# Automatic checks for keyboard.py, the on-screen keyboard.
# They run without opening a window (run: python -m unittest discover -s tests)
# ------------------------------------------------------------

import os
import sys
import unittest

# "dummy" = pygame draws in memory only, no real window is opened.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")   # no sound card needed either
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame
import keyboard as osk   # "osk" = on-screen keyboard


def press(kb, key, start=0, end=10):
    """Presses and releases a key quickly (a short tap). Returns all the actions."""
    row, col = osk.find_key(key)
    actions = osk.begin_press(kb, row, col, start)
    actions += osk.update(kb, end)
    actions += osk.end_press(kb, end)
    return actions


class PressTests(unittest.TestCase):
    def setUp(self):
        self.kb = osk.new_keyboard()

    def test_letter_types_itself(self):
        self.assertEqual(press(self.kb, "q"), [("type", "q")])

    def test_shift_gives_one_uppercase_letter(self):
        self.assertEqual(press(self.kb, "SHIFT"), [])
        self.assertTrue(self.kb["shift"])
        self.assertEqual(press(self.kb, "a"), [("type", "A")])
        self.assertFalse(self.kb["shift"])          # shift lasts for one letter only
        self.assertEqual(press(self.kb, "a"), [("type", "a")])

    def test_special_keys(self):
        self.assertEqual(press(self.kb, "SPACE"), [("type", " ")])
        self.assertEqual(press(self.kb, "DONE"), [("done",)])
        self.assertEqual(press(self.kb, "LEFT"), [("move", "left")])
        self.assertEqual(press(self.kb, "RIGHT"), [("move", "right")])

    def test_numbers_and_symbols(self):
        self.assertEqual(press(self.kb, "7"), [("type", "7")])
        self.assertEqual(press(self.kb, "&"), [("type", "&")])


class LongPressTests(unittest.TestCase):
    def setUp(self):
        self.kb = osk.new_keyboard()

    def test_holding_e_opens_the_accents(self):
        row, col = osk.find_key("e")
        self.assertEqual(osk.begin_press(self.kb, row, col, 0), [])
        self.assertEqual(osk.update(self.kb, 499), [])
        self.assertIsNone(self.kb["popup"])
        self.assertEqual(osk.update(self.kb, 500), [])
        self.assertEqual(self.kb["popup"]["choices"], list("èéêë"))
        # Releasing after the accents appeared must NOT type a plain "e".
        self.assertEqual(osk.end_press(self.kb, 600), [])
        osk.popup_move(self.kb, "right")
        self.assertEqual(osk.popup_choose(self.kb), [("type", "é")])
        self.assertIsNone(self.kb["popup"])

    def test_accents_are_uppercase_with_shift(self):
        press(self.kb, "SHIFT")
        row, col = osk.find_key("e")
        osk.begin_press(self.kb, row, col, 0)
        osk.update(self.kb, 500)
        self.assertEqual(self.kb["popup"]["choices"], list("ÈÉÊË"))
        self.assertEqual(osk.popup_choose(self.kb, 1), [("type", "É")])
        self.assertFalse(self.kb["shift"])

    def test_holding_a_key_without_accents_types_it(self):
        self.assertEqual(press(self.kb, "q", 0, 600), [("type", "q")])
        self.assertIsNone(self.kb["popup"])

    def test_close_popup_types_nothing(self):
        row, col = osk.find_key("a")
        osk.begin_press(self.kb, row, col, 0)
        osk.update(self.kb, 500)
        osk.end_press(self.kb, 600)
        osk.close_popup(self.kb)
        self.assertIsNone(self.kb["popup"])

    def test_popup_move_stays_inside(self):
        row, col = osk.find_key("c")    # only one variant: ç
        osk.begin_press(self.kb, row, col, 0)
        osk.update(self.kb, 500)
        osk.popup_move(self.kb, "left")
        osk.popup_move(self.kb, "right")
        self.assertEqual(osk.popup_choose(self.kb), [("type", "ç")])


class BackspaceRepeatTests(unittest.TestCase):
    def test_button_x_does_not_move_the_highlight(self):
        kb = osk.new_keyboard()
        kb["row"], kb["col"] = osk.find_key("g")
        row, col = osk.find_key("BACKSPACE")
        osk.begin_press(kb, row, col, 0, move_focus_to_key=False)
        osk.end_press(kb, 10)
        self.assertEqual(osk.focused_key(kb), "g")

    def test_backspace_repeats_while_held(self):
        kb = osk.new_keyboard()
        row, col = osk.find_key("BACKSPACE")
        self.assertEqual(osk.begin_press(kb, row, col, 0), [("backspace",)])
        self.assertEqual(osk.update(kb, 399), [])
        self.assertEqual(osk.update(kb, 400), [("backspace",)])
        self.assertEqual(osk.update(kb, 450), [("backspace",)])
        self.assertEqual(osk.end_press(kb, 460), [])
        self.assertEqual(osk.update(kb, 2000), [])     # released: no more deletes


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.kb = osk.new_keyboard()

    def focus(self, key):
        self.kb["row"], self.kb["col"] = osk.find_key(key)

    def test_down_goes_to_the_nearest_key(self):
        self.focus("0")
        osk.move_focus(self.kb, "down")
        self.assertEqual(osk.focused_key(self.kb), "o")
        self.focus("BACKSPACE")
        osk.move_focus(self.kb, "down")
        self.assertEqual(osk.focused_key(self.kb), "p")
        self.focus("SHIFT")
        osk.move_focus(self.kb, "down")
        self.assertEqual(osk.focused_key(self.kb), "SPACE")

    def test_edges_stop_the_focus(self):
        self.focus("1")
        osk.move_focus(self.kb, "up")
        self.assertEqual(osk.focused_key(self.kb), "1")
        osk.move_focus(self.kb, "left")
        self.assertEqual(osk.focused_key(self.kb), "1")
        self.focus("DONE")
        osk.move_focus(self.kb, "right")
        osk.move_focus(self.kb, "down")
        self.assertEqual(osk.focused_key(self.kb), "DONE")

    def test_reset_clears_everything(self):
        press(self.kb, "SHIFT")
        row, col = osk.find_key("e")
        osk.begin_press(self.kb, row, col, 0)
        osk.update(self.kb, 500)
        osk.reset(self.kb)
        self.assertFalse(self.kb["shift"])
        self.assertIsNone(self.kb["popup"])
        self.assertIsNone(self.kb["press"])


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.panel, self.keys = osk.layout_keyboard(1280, 780)

    def test_panel_is_at_the_bottom(self):
        self.assertEqual(self.panel.bottom, 780)
        self.assertEqual(self.panel.height, int(780 * osk.KEYBOARD_HEIGHT_RATIO))

    def test_every_key_has_a_rect_inside_the_panel(self):
        count = sum(len(row) for row in osk.ROWS)
        self.assertEqual(len(self.keys), count)
        for rect in self.keys.values():
            self.assertTrue(self.panel.contains(rect))

    def test_keys_do_not_overlap(self):
        rects = list(self.keys.values())
        for first in range(len(rects)):
            for second in range(first + 1, len(rects)):
                self.assertFalse(rects[first].colliderect(rects[second]))

    def test_key_at_finds_the_touched_key(self):
        position = osk.find_key("g")
        self.assertEqual(osk.key_at(self.keys, self.keys[position].center), position)
        self.assertIsNone(osk.key_at(self.keys, (0, 0)))

    def test_popup_rects_stay_on_screen(self):
        kb = osk.new_keyboard()
        row, col = osk.find_key("a")          # "a" is at the left edge, 6 accents
        osk.begin_press(kb, row, col, 0)
        osk.update(kb, 500)
        rects = osk.popup_rects(kb, self.keys, 1280)
        self.assertEqual(len(rects), 6)
        for rect in rects:
            self.assertGreaterEqual(rect.x, 0)
            self.assertLessEqual(rect.right, 1280)
            self.assertLessEqual(rect.bottom, self.keys[(row, col)].top)

    def test_drawing_works(self):
        pygame.init()
        screen = pygame.Surface((1280, 780))
        kb = osk.new_keyboard()
        self.assertEqual(osk.draw_keyboard(screen, kb, self.panel, self.keys), [])
        row, col = osk.find_key("e")
        osk.begin_press(kb, row, col, 0)
        osk.update(kb, 500)
        self.assertEqual(len(osk.draw_keyboard(screen, kb, self.panel, self.keys)), 4)


class TextSizeTests(unittest.TestCase):
    def test_sizes_on_the_rog_ally_screen(self):
        # Keys are 72 pixels tall on a 1920x1080 screen: the sizes approved on the Ally.
        panel, keys = osk.layout_keyboard(1920, 1080)
        self.assertEqual(keys[(0, 0)].height, 72)
        self.assertEqual(osk.font_sizes(72), (43, 33, 21))

    def test_sizes_never_get_too_small(self):
        letters, words, hint = osk.font_sizes(20)
        self.assertGreaterEqual(letters, 16)
        self.assertGreaterEqual(words, 14)
        self.assertGreaterEqual(hint, 17)

    def test_labels_fit_inside_their_keys(self):
        pygame.init()
        for width, height in ((1920, 1080), (1280, 780)):
            panel, keys = osk.layout_keyboard(width, height)
            letters, words, hint = osk.font_sizes(keys[(0, 0)].height)
            for key, size in (("SPACE", words), ("DONE", words), ("m", letters)):
                rect = keys[osk.find_key(key)]
                text = osk.SPECIAL_LABELS.get(key, key)
                label_width, label_height = osk.get_font(size).size(text)
                self.assertLess(label_width, rect.width, key)
                self.assertLessEqual(label_height, rect.height + 4, key)
            # The line of the controller commands fits in the window.
            self.assertLess(osk.get_font(hint).size(osk.HINT_TEXT)[0], width)


class ControllerHelpTests(unittest.TestCase):
    def test_toggle_shift_switches_uppercase(self):
        kb = osk.new_keyboard()
        osk.toggle_shift(kb)
        self.assertTrue(kb["shift"])
        self.assertEqual(press(kb, "b"), [("type", "B")])
        osk.toggle_shift(kb)
        osk.toggle_shift(kb)
        self.assertFalse(kb["shift"])

    def test_special_keys_show_their_controller_button(self):
        self.assertEqual(osk.BUTTON_BADGES, {"BACKSPACE": "X", "SPACE": "Y", "LEFT": "LB",
                                             "RIGHT": "RB", "SHIFT": "L3", "DONE": "START"})

    def test_badges_stay_in_the_top_right_corner_of_their_key(self):
        for width, height in ((1920, 1080), (1280, 780)):
            panel, keys = osk.layout_keyboard(width, height)
            for key, label in osk.BUTTON_BADGES.items():
                rect = keys[osk.find_key(key)]
                badge = osk.badge_rect(rect, label)
                self.assertTrue(rect.contains(badge), key)
                self.assertGreater(badge.centerx, rect.centerx, key)   # right half
                self.assertLess(badge.centery, rect.centery, key)      # top half


class SlideAnimationTests(unittest.TestCase):
    def test_starts_hidden_below_and_ends_in_place(self):
        self.assertEqual(osk.slide_offset(0, 400), 400)                    # fully below the window
        self.assertEqual(osk.slide_offset(osk.ANIMATION_MS, 400), 0)       # in its place
        self.assertEqual(osk.slide_offset(osk.ANIMATION_MS + 500, 400), 0)

    def test_moves_fast_at_the_start_and_slows_down_at_the_end(self):
        # Ease-out: at half of the time most of the way is already done.
        self.assertLess(osk.slide_offset(osk.ANIMATION_MS // 2, 400), 100)

    def test_always_goes_up_never_back(self):
        offsets = [osk.slide_offset(ms, 400) for ms in range(0, osk.ANIMATION_MS + 1)]
        self.assertEqual(offsets, sorted(offsets, reverse=True))

    def test_animation_is_fast(self):
        self.assertLessEqual(osk.ANIMATION_MS, 200)

    def test_is_animating(self):
        self.assertTrue(osk.is_animating(0))
        self.assertTrue(osk.is_animating(osk.ANIMATION_MS - 1))
        self.assertFalse(osk.is_animating(osk.ANIMATION_MS))


class CloseAnimationTests(unittest.TestCase):
    def test_starts_in_place_and_ends_hidden_below(self):
        self.assertEqual(osk.closing_offset(0, 400), 0)
        self.assertEqual(osk.closing_offset(osk.ANIMATION_MS, 400), 400)
        self.assertEqual(osk.closing_offset(osk.ANIMATION_MS + 500, 400), 400)

    def test_leaves_fast(self):
        # It starts moving at once: at half of the time most of the way is done.
        self.assertGreater(osk.closing_offset(osk.ANIMATION_MS // 2, 400), 300)

    def test_always_goes_down_never_back(self):
        offsets = [osk.closing_offset(ms, 400) for ms in range(0, osk.ANIMATION_MS + 1)]
        self.assertEqual(offsets, sorted(offsets))

    def test_reopening_continues_from_the_current_position(self):
        # opening_elapsed_for_offset() is the opposite of slide_offset():
        # it tells how far into the opening animation a given position is.
        for elapsed in (0, 20, 75, 120, osk.ANIMATION_MS):
            offset = osk.slide_offset(elapsed, 400)
            found = osk.opening_elapsed_for_offset(offset, 400)
            self.assertLessEqual(abs(osk.slide_offset(found, 400) - offset), 2)
        self.assertEqual(osk.opening_elapsed_for_offset(400, 400), 0)
        self.assertEqual(osk.opening_elapsed_for_offset(0, 400), osk.ANIMATION_MS)

    def test_closing_while_opening_continues_from_the_current_position(self):
        for elapsed in (0, 20, 75, 120, osk.ANIMATION_MS):
            offset = osk.closing_offset(elapsed, 400)
            found = osk.closing_elapsed_for_offset(offset, 400)
            self.assertLessEqual(abs(osk.closing_offset(found, 400) - offset), 2)
        self.assertEqual(osk.closing_elapsed_for_offset(0, 400), 0)
        self.assertEqual(osk.closing_elapsed_for_offset(400, 400), osk.ANIMATION_MS)


class SameLookOnEveryResolutionTests(unittest.TestCase):
    def test_keys_have_the_same_proportions_at_720p_and_1080p(self):
        # The same 16:9 screen at two resolutions must show the same keyboard,
        # only bigger: the key width compared to the screen height stays the same.
        small_panel, small_keys = osk.layout_keyboard(1280, 720)
        big_panel, big_keys = osk.layout_keyboard(1920, 1080)
        position = osk.find_key("g")
        small_ratio = small_keys[position].width / 720
        big_ratio = big_keys[position].width / 1080
        self.assertAlmostEqual(small_ratio, big_ratio, places=2)


class WarmUpTests(unittest.TestCase):
    def test_warm_up_creates_the_fonts_in_advance(self):
        # Creating fonts is slow: warm_up() creates them before the keyboard is
        # opened, so its animation does not stutter the first time.
        pygame.init()
        osk._fonts.clear()
        osk.warm_up(1920, 1200)
        count = len(osk._fonts)
        self.assertGreater(count, 0)
        panel, keys = osk.layout_keyboard(1920, 1200)
        osk.draw_keyboard(pygame.Surface((1920, 1200)), osk.new_keyboard(), panel, keys)
        self.assertEqual(len(osk._fonts), count)     # drawing needed no new font


if __name__ == "__main__":
    unittest.main()
