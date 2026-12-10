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
ANIMATION_MS = 150             # how long the keyboard takes to slide up when it appears
MAX_UNIT = 110                 # maximum width of a normal key (very wide windows), at the reference size
REFERENCE_HEIGHT = 780         # the sizes in pixels above are for a window this tall; they grow with it
KEY_GAP = 8                    # empty space between two keys
PANEL_PADDING = 14             # empty space between the keys and the border of the panel
HINT_HEIGHT = 30               # height of the line with the controller commands
# Text sizes, as a part of the key height (bigger number = bigger text).
LETTER_SIZE_RATIO = 0.60       # letters, numbers and symbols
WORD_SIZE_RATIO = 0.46         # the words "Space" and "Done"
HINT_SIZE_RATIO = 0.30         # the line with the controller commands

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

# The controller button that does the same job as a key. It is drawn as a small
# "badge" in the top-right corner of the key, so the user learns the shortcut.
# "START" is drawn as the symbol of the Start (menu) button: three short lines.
BUTTON_BADGES = {BACKSPACE: "X", SPACE: "Y", LEFT: "LB", RIGHT: "RB", SHIFT: "L3", DONE: "START"}
BADGE_COLOR = (215, 215, 225)        # light grey badge...
BADGE_TEXT_COLOR = (24, 26, 36)      # ...with dark text, readable on any key color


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


def toggle_shift(kb):
    """Turns uppercase on or off: used by the Shift key and by L3 on the controller."""
    kb["shift"] = not kb["shift"]


def tap_actions(kb, key):
    """What a short press on a key does. Returns the list of actions."""
    if key == SHIFT:
        toggle_shift(kb)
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


def begin_press(kb, row, col, now, move_focus_to_key=True):
    """A key was pressed (finger down, or A held on the controller).
    Most keys act when they are RELEASED, because holding them may open
    the accents instead. Backspace acts at once and then repeats.
    move_focus_to_key=False keeps the highlight where it is: used by the
    X button, which presses Backspace without the user choosing that key."""
    key = ROWS[row][col]
    if move_focus_to_key:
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


def is_animating(elapsed_ms):
    """True while the keyboard is still sliding up (elapsed_ms = time since it appeared).
    During the animation the keyboard ignores every input, so a press made
    while it moves cannot type a letter by mistake."""
    return elapsed_ms < ANIMATION_MS


def slide_offset(elapsed_ms, panel_height):
    """How many pixels the keyboard is still below its place, elapsed_ms after it appeared.
    It starts fully hidden below the window and ends in its place.
    The movement is "ease-out": fast at the start, slower at the end, so it
    feels quick and stops gently instead of hitting its place."""
    progress = min(1.0, max(0.0, elapsed_ms / ANIMATION_MS))   # from 0 (start) to 1 (end)
    remaining = (1 - progress) ** 3                            # the cube gives the soft stop
    return round(panel_height * remaining)


def closing_offset(elapsed_ms, panel_height):
    """How many pixels the keyboard has gone down, elapsed_ms after it started to close.
    It starts in its place and ends fully hidden below the window, in the same
    time as the opening. It leaves fast and slows down at the end, so the
    keyboard gets out of the way at once."""
    progress = min(1.0, max(0.0, elapsed_ms / ANIMATION_MS))   # from 0 (start) to 1 (end)
    return round(panel_height * (1 - (1 - progress) ** 3))


def opening_elapsed_for_offset(offset, panel_height):
    """The opposite of slide_offset(): how many milliseconds into the opening
    animation the keyboard is, when it is "offset" pixels below its place.
    Used when the keyboard is opened again while it is still closing: the
    opening continues from where it is, instead of jumping to the bottom."""
    remaining = min(1.0, max(0.0, offset / panel_height))      # 1 = fully hidden, 0 = in place
    progress = 1 - remaining ** (1 / 3)                        # undo the cube of slide_offset()
    return round(progress * ANIMATION_MS)


def closing_elapsed_for_offset(offset, panel_height):
    """The opposite of closing_offset(): how many milliseconds into the closing
    animation the keyboard is, when it has gone "offset" pixels down.
    Used when the keyboard is closed while it is still opening: the closing
    continues from where it is, instead of jumping back to its place first."""
    done = min(1.0, max(0.0, offset / panel_height))           # 0 = in place, 1 = fully hidden
    progress = 1 - (1 - done) ** (1 / 3)                       # undo the cube of closing_offset()
    return round(progress * ANIMATION_MS)


# ============================================================
# Part 2: where the keys are on screen
# ============================================================

def layout_keyboard(width, height):
    """Calculates where the keyboard and every key are, for a window of this size.
    Returns (panel, keys): panel is the rectangle of the whole keyboard,
    keys is a dictionary {(row, column): rectangle of that key}.
    The same rectangles are used to draw the keys and to find the touched key."""
    panel_height = int(height * KEYBOARD_HEIGHT_RATIO)
    panel = pygame.Rect(0, height - panel_height, width, panel_height)

    # Spaces and the maximum key width grow with the window too, so 720p and
    # 1080p show the same keyboard, only sharper (like the rest of SgrA).
    grow = height / REFERENCE_HEIGHT
    padding = round(PANEL_PADDING * grow)
    gap = max(2, round(KEY_GAP * grow))

    # The keys use the panel minus the border space and the line of the hints.
    top = panel.y + padding + round(HINT_HEIGHT * grow)
    area_height = panel.bottom - padding - top
    row_height = (area_height - (len(ROWS) - 1) * gap) // len(ROWS)

    # The widest row is 12 units: one unit is the width of a normal key.
    widest = max(sum(KEY_UNITS.get(key, 1) for key in row) for row in ROWS)
    unit = min(MAX_UNIT * grow, (width - 2 * padding) / widest)

    keys = {}
    for row_number, row in enumerate(ROWS):
        total = sum(KEY_UNITS.get(key, 1) for key in row)
        left = panel.centerx - total * unit / 2     # every row is centered
        y = top + row_number * (row_height + gap)
        start = 0
        for col, key in enumerate(row):
            units = KEY_UNITS.get(key, 1)
            # The gap is taken from the right side of each key, so keys never touch.
            keys[(row_number, col)] = pygame.Rect(round(left + start * unit), y,
                                                  round(units * unit) - gap, row_height)
            start += units
    return panel, keys


def key_at(keys, pos):
    """Returns (row, column) of the key under a point (a touch), or None."""
    for position, rect in keys.items():
        if rect.collidepoint(pos):
            return position
    return None


def popup_rects(kb, keys, screen_width):
    """Returns the rectangles of the accented letters: a strip just above
    the held key, moved left or right if needed so it stays on screen."""
    popup = kb["popup"]
    if popup is None:
        return []
    key_rect = keys[(popup["row"], popup["col"])]
    size = key_rect.width                   # every accent is as big as the key
    count = len(popup["choices"])
    total = count * size + (count - 1) * KEY_GAP
    x = key_rect.centerx - total // 2
    x = max(0, min(x, screen_width - total))   # keep it inside the window
    y = key_rect.top - KEY_GAP - key_rect.height
    return [pygame.Rect(x + index * (size + KEY_GAP), y, size, key_rect.height)
            for index in range(count)]


# ============================================================
# Part 3: drawing
# ============================================================

# The text of the line with the controller commands (at the top of the keyboard).
# The other buttons are shown as badges on their keys (see BUTTON_BADGES).
HINT_TEXT = "A: type (hold for accents)      B: close keyboard"

_fonts = {}   # fonts already created, by size (creating a font is slow)


def font_sizes(key_height):
    """Returns the three text sizes (letters, words, hints) for keys of this height.
    The text grows with the keys, so it stays readable on any screen,
    but never gets smaller than a minimum."""
    letters = max(16, int(key_height * LETTER_SIZE_RATIO))
    words = max(14, int(key_height * WORD_SIZE_RATIO))
    hint = max(17, min(24, int(key_height * HINT_SIZE_RATIO)))   # between 17 and 24
    return letters, words, hint


def get_font(size):
    """Returns the font of this size, creating it only the first time."""
    if size not in _fonts:
        _fonts[size] = pygame.font.SysFont("segoeui", size)
    return _fonts[size]


def draw_backspace_icon(screen, rect, color):
    """Draws the Backspace symbol: an arrow-shaped box with an "x" inside."""
    h = rect.height // 3
    w = h * 2
    cx, cy = rect.center
    left = cx - w // 2
    points = [(left, cy), (left + h // 2 + 2, cy - h // 2), (left + w, cy - h // 2),
              (left + w, cy + h // 2), (left + h // 2 + 2, cy + h // 2)]
    pygame.draw.polygon(screen, color, points, width=2)
    x_center = left + w * 0.62
    d = h // 4
    pygame.draw.line(screen, color, (x_center - d, cy - d), (x_center + d, cy + d), 2)
    pygame.draw.line(screen, color, (x_center - d, cy + d), (x_center + d, cy - d), 2)


def draw_shift_icon(screen, rect, color, filled):
    """Draws the Shift symbol: an arrow pointing up (filled when shift is on)."""
    s = rect.height // 3
    cx, cy = rect.center
    points = [(cx, cy - s // 2 - 4), (cx + s // 2 + 2, cy), (cx + s // 4, cy),
              (cx + s // 4, cy + s // 2), (cx - s // 4, cy + s // 2), (cx - s // 4, cy),
              (cx - s // 2 - 2, cy)]
    pygame.draw.polygon(screen, color, points, width=0 if filled else 2)


def badge_rect(key_rect, label):
    """Returns where the controller badge of a key goes: its top-right corner.
    One-letter badges (X, Y) and the Start symbol are round; LB, RB, L3 are wider."""
    size = max(18, int(key_rect.height * 0.38))
    width = size if (len(label) == 1 or label == "START") else int(size * 1.6)
    return pygame.Rect(key_rect.right - width - 6, key_rect.y + 6, width, size)


def draw_badge(screen, key_rect, label):
    """Draws the badge of a controller button on a key (for example "Y" on Space)."""
    rect = badge_rect(key_rect, label)
    if len(label) == 1 or label == "START":
        pygame.draw.circle(screen, BADGE_COLOR, rect.center, rect.height // 2)   # round button
    else:
        pygame.draw.rect(screen, BADGE_COLOR, rect, border_radius=rect.height // 3)  # shoulder button
    if label == "START":
        # The Start (menu) button symbol: three short horizontal lines.
        half = rect.height // 4
        for dy in (-half + 1, 0, half - 1):
            pygame.draw.line(screen, BADGE_TEXT_COLOR, (rect.centerx - half, rect.centery + dy),
                             (rect.centerx + half, rect.centery + dy), 2)
    else:
        text = get_font(max(11, int(rect.height * 0.62))).render(label, True, BADGE_TEXT_COLOR)
        screen.blit(text, (rect.centerx - text.get_width() // 2,
                           rect.centery - text.get_height() // 2))


def warm_up(width, height):
    """Prepares in advance the fonts the keyboard needs for a window of this size,
    by drawing it once on an invisible image. Creating fonts is slow: doing it
    before the keyboard opens keeps its slide-up animation smooth."""
    panel, keys = layout_keyboard(width, height)
    draw_keyboard(pygame.Surface((width, height)), new_keyboard(), panel, keys)


def draw_keyboard(screen, kb, panel, keys):
    """Draws the keyboard (and the strip of the accents, if it is open).
    Returns the rectangles of the accents, so gui.py knows where they are."""
    pygame.draw.rect(screen, PANEL_COLOR, panel)
    pygame.draw.line(screen, PANEL_BORDER, panel.topleft, panel.topright, 2)

    # The line with the controller commands, at the top of the panel.
    any_key = next(iter(keys.values()))
    letter_size, word_size, hint_size = font_sizes(any_key.height)
    hint = get_font(hint_size).render(HINT_TEXT, True, HINT_COLOR)
    # It is centered in the space between the top of the panel and the first row of keys.
    first_row_top = keys[(0, 0)].top
    screen.blit(hint, (panel.centerx - hint.get_width() // 2,
                       panel.y + (first_row_top - panel.y - hint.get_height()) // 2))

    font = get_font(letter_size)        # letters, numbers, symbols and accents
    small_font = get_font(word_size)    # the words "Space" and "Done"
    press = kb["press"]

    for (row, col), rect in keys.items():
        key = ROWS[row][col]
        is_pressed = press is not None and (press["row"], press["col"]) == (row, col)

        # The color of the key: blue while pressed (and Shift while on), "Done" always blue.
        if is_pressed or (key == SHIFT and kb["shift"]):
            color = ACTIVE_COLOR
        elif key == DONE:
            color = DONE_COLOR
        elif len(key) == 1:
            color = KEY_COLOR
        else:
            color = SPECIAL_KEY_COLOR
        pygame.draw.rect(screen, color, rect, border_radius=8)

        # What is written on the key.
        if key == BACKSPACE:
            draw_backspace_icon(screen, rect, TEXT_COLOR)
        elif key == SHIFT:
            draw_shift_icon(screen, rect, TEXT_COLOR, kb["shift"])
        else:
            text = SPECIAL_LABELS.get(key) or key_text(key, kb["shift"])
            label = (small_font if key in (SPACE, DONE) else font).render(text, True, TEXT_COLOR)
            screen.blit(label, (rect.centerx - label.get_width() // 2,
                                rect.centery - label.get_height() // 2))

        # The controller button that does the same job (for example "Y" on Space).
        if key in BUTTON_BADGES:
            draw_badge(screen, rect, BUTTON_BADGES[key])

        # The small mark: this key has accented letters (hold it to see them).
        if key in VARIANTS:
            pygame.draw.circle(screen, MARK_COLOR, (rect.right - 9, rect.y + 9), 3)

        # The white border shows the key chosen with the controller.
        if (row, col) == (kb["row"], kb["col"]) and kb["popup"] is None:
            pygame.draw.rect(screen, FOCUS_COLOR, rect.inflate(6, 6), width=3, border_radius=10)

    # The strip of the accents, on top of everything.
    rects = popup_rects(kb, keys, screen.get_width())
    if rects:
        background = rects[0].union(rects[-1]).inflate(KEY_GAP * 2, KEY_GAP * 2)
        pygame.draw.rect(screen, PANEL_COLOR, background, border_radius=12)
        pygame.draw.rect(screen, PANEL_BORDER, background, width=2, border_radius=12)
        for index, rect in enumerate(rects):
            chosen = index == kb["popup"]["index"]
            pygame.draw.rect(screen, ACTIVE_COLOR if chosen else KEY_COLOR, rect, border_radius=8)
            label = font.render(kb["popup"]["choices"][index], True, TEXT_COLOR)
            screen.blit(label, (rect.centerx - label.get_width() // 2,
                                rect.centery - label.get_height() // 2))
            if chosen:
                pygame.draw.rect(screen, FOCUS_COLOR, rect.inflate(6, 6), width=3, border_radius=10)
    return rects
