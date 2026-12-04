# ------------------------------------------------------------
# keyboard.py
# The on-screen keyboard of SgrA: a keyboard drawn at the bottom of the window,
# used with a finger (touch screen) or with a game controller, for handheld PCs
# like the ROG Ally that have no physical keyboard.
#
# This file knows:
#   - which keys exist and where they are (the "layout");
#   - what happens when a key is pressed, held down or released;
#   - the small strip with the accented letters (hold a key to open it);
#   - how to draw everything.
# It does NOT change any text by itself: it returns "actions" (for example
# ("type", "a") or ("backspace",)) and gui.py applies them to the text field.
# ------------------------------------------------------------

import pygame

# --- Settings: easy to change ---
LONG_PRESS_MS = 500            # hold a key this long (milliseconds) to see its accents
REPEAT_DELAY_MS = 400          # holding Backspace: it starts repeating after this time...
REPEAT_EVERY_MS = 50           # ...and then deletes one letter every this many milliseconds
KEYBOARD_HEIGHT_RATIO = 0.45   # the keyboard uses this part of the window height (45%)
MAX_UNIT = 110                 # maximum width of a normal key, in pixels (very wide windows)
KEY_GAP = 8                    # empty space between two keys
PANEL_PADDING = 14             # empty space between the keys and the border of the panel
HINT_HEIGHT = 30               # height of the line with the controller commands

# Colors (the same family of colors used by gui.py).
PANEL_COLOR = (24, 26, 36)
PANEL_BORDER = (60, 62, 80)
KEY_COLOR = (44, 46, 62)
SPECIAL_KEY_COLOR = (34, 36, 50)
DONE_COLOR = (70, 110, 230)
FOCUS_COLOR = (240, 240, 245)
TEXT_COLOR = (240, 240, 245)
HINT_COLOR = (140, 140, 160)
MARK_COLOR = (150, 170, 230)
ACTIVE_COLOR = (70, 110, 230)

# --- The layout: the keys, row by row ---
# A key is a single character (it types itself) or one of these special names.
BACKSPACE = "BACKSPACE"
SHIFT = "SHIFT"
SPACE = "SPACE"
LEFT = "LEFT"
RIGHT = "RIGHT"
DONE = "DONE"

ROWS = [
    list("1234567890") + [BACKSPACE],
    list("qwertyuiop"),
    list("asdfghjkl") + ["-", "'"],
    [SHIFT] + list("zxcvbnm") + [".", "&", ":"],
    [SPACE, LEFT, RIGHT, DONE],
]

# How wide each key is, measured in "units" (a normal key = 1 unit).
KEY_UNITS = {BACKSPACE: 2, SHIFT: 1.5, SPACE: 5, LEFT: 1.5, RIGHT: 1.5, DONE: 2.5}

# The accented letters that appear when a key is held down.
VARIANTS = {
    "a": "àáâäãå",
    "e": "èéêë",
    "i": "ìíîï",
    "o": "òóôöõ",
    "u": "ùúûü",
    "c": "ç",
    "n": "ñ",
}

# The text written on the special keys (Backspace and Shift are drawn as icons).
SPECIAL_LABELS = {SPACE: "Space", LEFT: "←", RIGHT: "→", DONE: "Done"}


# ============================================================
# Part 1: the state of the keyboard and what the keys do
# ============================================================

def new_keyboard():
    """Creates the "state" of the keyboard: a dictionary that remembers
    everything that can change while the keyboard is used."""
    row, col = find_key("q")
    return {
        "row": row,        # the highlighted key (for the controller): its row...
        "col": col,        # ...and its position in that row
        "shift": False,    # True = the next letter will be uppercase
        "popup": None,     # the strip with the accents (None when it is closed)
        "press": None,     # the key held down right now (None when no key is held)
    }


def reset(kb):
    """Puts the keyboard back to normal: nothing pressed, no accents, lowercase.
    Used when the keyboard is closed."""
    kb["shift"] = False
    kb["popup"] = None
    kb["press"] = None


def find_key(key):
    """Returns (row, column) of a key in ROWS. Example: find_key("q") -> (1, 0)."""
    for row_number, row in enumerate(ROWS):
        if key in row:
            return row_number, row.index(key)
    raise ValueError("No such key: " + key)


def focused_key(kb):
    """Returns the key highlighted by the controller."""
    return ROWS[kb["row"]][kb["col"]]


def key_text(key, shift):
    """Returns the text a key writes, or None for keys that do not write.
    With shift on, letters become uppercase."""
    if key == SPACE:
        return " "
    if len(key) == 1:
        return key.upper() if shift else key
    return None


def variants(key, shift):
    """Returns the list of accented letters of a key (empty if it has none)."""
    letters = list(VARIANTS.get(key, ""))
    if shift:
        letters = [letter.upper() for letter in letters]
    return letters


def key_centers(row):
    """Returns the horizontal center of every key of a row, in "units",
    measured from the middle of the row (rows are centered on screen).
    It is used to find which key is "above" or "below" another one."""
    widths = [KEY_UNITS.get(key, 1) for key in row]
    total = sum(widths)
    centers = []
    start = 0
    for width in widths:
        centers.append(start + width / 2 - total / 2)
        start += width
    return centers


def move_focus(kb, direction):
    """Moves the highlighted key with the controller (D-pad or stick).
    Up/down go to the key that is visually closest in the next row,
    because rows have different numbers of keys."""
    row = kb["row"]
    col = kb["col"]
    if direction == "left":
        kb["col"] = max(0, col - 1)
    elif direction == "right":
        kb["col"] = min(len(ROWS[row]) - 1, col + 1)
    elif direction in ("up", "down"):
        new_row = row - 1 if direction == "up" else row + 1
        if 0 <= new_row < len(ROWS):
            here = key_centers(ROWS[row])[col]
            there = key_centers(ROWS[new_row])
            # The key whose center is closest to the center of the current key.
            kb["col"] = min(range(len(there)), key=lambda index: abs(there[index] - here))
            kb["row"] = new_row


def tap_actions(kb, key):
    """What a short press on a key does. Returns the list of actions."""
    if key == SHIFT:
        kb["shift"] = not kb["shift"]
        return []
    if key == BACKSPACE:
        return [("backspace",)]
    if key == LEFT:
        return [("move", "left")]
    if key == RIGHT:
        return [("move", "right")]
    if key == DONE:
        return [("done",)]
    text = key_text(key, kb["shift"])
    if key != SPACE:
        kb["shift"] = False   # shift lasts for one letter only (like on a phone)
    return [("type", text)]


def begin_press(kb, row, col, now):
    """A key was pressed (finger down, or A held on the controller).
    Most keys act when they are RELEASED, because holding them may open
    the accents instead. Backspace acts at once and then repeats."""
    key = ROWS[row][col]
    kb["row"], kb["col"] = row, col
    kb["popup"] = None
    kb["press"] = {"key": key, "row": row, "col": col, "start": now, "long": False}
    if key == BACKSPACE:
        kb["press"]["next_repeat"] = now + REPEAT_DELAY_MS
        return [("backspace",)]
    return []


def update(kb, now):
    """Called at every frame while the keyboard is open: it checks how long
    the key has been held. Returns the actions to apply (Backspace repeats)."""
    press = kb["press"]
    if press is None:
        return []
    actions = []
    if press["key"] == BACKSPACE:
        # Every time we reach the next repeat time, one more letter is deleted.
        while now >= press["next_repeat"]:
            actions.append(("backspace",))
            press["next_repeat"] += REPEAT_EVERY_MS
    elif not press["long"] and now - press["start"] >= LONG_PRESS_MS:
        letters = variants(press["key"], kb["shift"])
        if letters:
            # Held long enough: the strip with the accents opens.
            press["long"] = True
            kb["popup"] = {"row": press["row"], "col": press["col"],
                           "choices": letters, "index": 0}
    return actions


def end_press(kb, now):
    """The key was released. A short press types the key; if the accents
    opened while it was held, nothing is typed (the user now picks an accent)."""
    press = kb["press"]
    kb["press"] = None
    if press is None or press["key"] == BACKSPACE or press["long"]:
        return []
    return tap_actions(kb, press["key"])


def popup_move(kb, direction):
    """Moves the highlight inside the strip of the accents (left / right)."""
    popup = kb["popup"]
    if popup is None:
        return
    if direction == "left":
        popup["index"] = max(0, popup["index"] - 1)
    elif direction == "right":
        popup["index"] = min(len(popup["choices"]) - 1, popup["index"] + 1)


def popup_choose(kb, index=None):
    """Types an accented letter from the strip and closes it.
    index = which letter (touch); None = the highlighted one (controller)."""
    popup = kb["popup"]
    if popup is None:
        return []
    if index is None:
        index = popup["index"]
    kb["popup"] = None
    kb["shift"] = False
    return [("type", popup["choices"][index])]


def close_popup(kb):
    """Closes the strip of the accents without typing anything."""
    kb["popup"] = None
