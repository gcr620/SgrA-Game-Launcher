# ------------------------------------------------------------
# layout.py
# Makes the whole window of SgrA grow with its size, like a console:
# at 720p, 900p and 1080p the screen looks the same, only sharper or softer.
#
# Every size in gui.py is written for a "reference" window of 1280x780 pixels
# (scale 1.0). px() turns such a size into real pixels for the current window,
# and font() gives fonts of the right size. This way text and covers are always
# drawn at their real size, so they stay sharp (nothing is stretched).
# ------------------------------------------------------------

import pygame

# --- Settings: easy to change ---
BASE_WIDTH = 1100     # below this width (at scale 1.0) the top bar would not fit
BASE_HEIGHT = 780     # the height of the reference window: here the scale is 1.0
MIN_SCALE = 0.6       # the window never gets smaller than this (text stays readable)
UI_SIZE = 1.0         # extra multiplier, ready for the future option "interface size"
FONT_NAME = "segoeui" # the font used everywhere

_scale = 1.0          # the scale of the current window (changed by set_scale)
_fonts = {}           # fonts already created, by (real size, bold): creating one is slow


def compute_scale(width, height):
    """Returns the scale for a window of this size.
    It follows the HEIGHT of the window (720p, 900p, 1080p look the same), but
    in narrow windows it follows the width, so the top bar always fits.
    It never goes below MIN_SCALE."""
    by_height = height / BASE_HEIGHT
    by_width = width / BASE_WIDTH
    return max(MIN_SCALE, min(by_height, by_width) * UI_SIZE)


def set_scale(scale):
    """Sets the scale of the window. Returns True if it changed, so the caller
    knows it must prepare again what depends on it (fonts, covers)."""
    global _scale
    if scale == _scale:
        return False
    _scale = scale
    return True


def get_scale():
    """Returns the current scale."""
    return _scale


def px(value):
    """Turns a size of the reference window into real pixels.
    Example: px(180) is 180 at scale 1.0 and 270 at scale 1.5.
    A positive size never becomes 0, so thin lines never disappear."""
    if value <= 0:
        return round(value * _scale)
    return max(1, round(value * _scale))


def font(size, bold=False):
    """Returns the font for a text of this reference size, already scaled.
    Each font is created only the first time and then reused."""
    real_size = max(8, px(size))
    key = (real_size, bold)
    if key not in _fonts:
        _fonts[key] = pygame.font.SysFont(FONT_NAME, real_size, bold=bold)
    return _fonts[key]


def fit_text(text, used_font, max_width):
    """Returns the text shortened with "…" so it fits in max_width pixels.
    Used for texts that may not fit on small screens (controller name, help bar)."""
    if used_font.size(text)[0] <= max_width:
        return text
    # Remove letters from the end until the text plus "…" fits.
    while text and used_font.size(text + "…")[0] > max_width:
        text = text[:-1]
    return text.rstrip() + "…" if text else ""
