# ------------------------------------------------------------
# gui.py
# The graphical window of SgrA: a grid of game covers.
# Works with keyboard, mouse/touch and game controller.
# It has a search box, favorites and custom tabs (that can be renamed and deleted).
# ------------------------------------------------------------

import math     # used to draw the favorite star
import sys      # tells us on which system we run (Windows, Linux...)
import pygame   # the library that draws the window and reads keyboard/mouse/controller

# We reuse the code we already wrote in the other files.
from steam_scanner import scan_steam_games, find_steam_folder
from covers import (add_covers, CoverDownloader, RequestWorker, find_local_hires,
                    needs_hires_download, download_hires)
from favorites import game_key, load_favorites, toggle_favorite
from tabs import (MAX_TAB_NAME_LENGTH, load_tabs, create_tab, rename_tab, delete_tab,
                  default_tab_name, name_error, toggle_game, move_tab, move_tab_to)
from main import launch_game
from play_stats import load_play_stats, format_playtime, format_last_played
from game_details import DetailsLoader, load_saved_details
from text_tools import fold_text
import keyboard as osk   # the on-screen keyboard ("osk"), for touch and controller
import layout            # makes every size grow with the window (see layout.py)
from layout import px    # px(180) = 180 "reference" pixels turned into real pixels

# --- Settings: easy to change if you want a different look ---
# All the sizes below are for the "reference" window of 1280x780 pixels: the code
# always uses them through px(), so they grow or shrink with the real window.
WINDOWED_RATIO = 0.8        # F11 window: this part of the screen (80%); SgrA starts full screen
TILE_WIDTH = 180            # size of each game tile (vertical, like a cover)
TILE_HEIGHT = 270
GAP = 24                    # empty space between tiles
TOP_BAR = 120               # height of the top area (title, search, tabs)
BOTTOM_BAR = 40             # height of the bottom area (help text)
INFO_BAR = 34               # height of the line with hours played / last played (above the help)
TILE_PADDING = 12           # space between the tile border and its text
OUTLINE_WIDTH = 4           # thickness of the border around the selected tile

BAR_Y = 30                  # vertical position of the search box and the tabs
BAR_HEIGHT = 40             # their height
SEARCH_WIDTH = 300          # width of the search box
SEARCH_MAX_LENGTH = 24      # maximum number of letters in the search box
BADGE_SIZE = 36             # size of the dark circle behind the star and the "+"
PANEL_WIDTH = 340           # width of the side panel "Add to tab"
PANEL_ROW_HEIGHT = 52       # height of each row of the panels
OPTIONS_WIDTH = 30          # extra width of the open custom tab, for the "..." button
ARROW_WIDTH = 30            # width of each arrow of the open custom tab (edit mode)
EDIT_BUTTON_WIDTH = 44      # width of the pencil button
DRAG_THRESHOLD = 10         # pixels to move before a press becomes a drag (a tap stays a tap)
SLIDE_SPEED = 0.3           # how fast tabs glide to their place (0 = never, 1 = instantly)
EDGE_SCROLL_ZONE = 50       # while dragging, this close to the edge of the tabs the strip scrolls
EDGE_SCROLL_SPEED = 10      # pixels the strip scrolls at every frame in that case
TOAST_MILLISECONDS = 2200   # how long the small messages stay on screen
DETAIL_SCROLL_STEP = 60     # detail page: how far one press (or wheel step) scrolls the text

# Colors are written as (red, green, blue), each number from 0 to 255.
BACKGROUND = (18, 18, 24)
TILE_COLOR = (40, 42, 58)
PANEL_COLOR = (28, 30, 42)
SELECTED_COLOR = (70, 110, 230)
TEXT_COLOR = (240, 240, 245)
HINT_COLOR = (140, 140, 160)
BOX_COLOR = (30, 32, 44)
BOX_BORDER = (60, 62, 80)
STAR_COLOR = (255, 200, 40)
CHECK_COLOR = (110, 220, 140)
ERROR_COLOR = (240, 110, 110)
DANGER_COLOR = (190, 70, 70)
PLAY_COLOR = (50, 160, 80)       # the green "Play" button of the detail page

# The sizes we can use for the game names, from the biggest to the smallest.
NAME_FONT_SIZES = (26, 22, 19, 16, 14)

# --- Controller settings (button numbers of an Xbox controller) ---
STICK_THRESHOLD = 0.6     # how far the stick must be pushed (0 = center, 1 = maximum)
BUTTON_LAUNCH = 0         # A: launch / confirm
BUTTON_BACK = 1           # B: go back / cancel
BUTTON_CONTEXT = 2        # X: open the panel "Add to tab"
BUTTON_FAVORITE = 3       # Y: add or remove the favorite
BUTTON_TAB_PREVIOUS = 4   # LB: previous tab
BUTTON_TAB_NEXT = 5       # RB: next tab
BUTTON_START = 7          # Start (the "menu" button): options of the open custom tab
BUTTON_EDIT = 6           # View (the small button left of the center): edit mode
BUTTON_DETAILS = 9        # R3 (press the right stick): open the detail page of the game
BUTTON_SEARCH = 8         # L3 (press the left stick): start searching,
                          # and uppercase on / off while the on-screen keyboard is open

# How the tabs are numbered:
#   0 = "All", 1 = "Favorites", 2 and more = the custom tabs,
#   and the last number is the "+" page, where a new tab is created.


def wrap_text(text, font, max_width):
    """Splits a text into lines, so that every line fits inside max_width pixels."""
    lines = []       # the finished lines
    current = ""     # the line we are building right now

    for word in text.split(" "):
        test = (current + " " + word).strip()

        # font.size(text)[0] is the width in pixels of that text.
        if font.size(test)[0] <= max_width:
            current = test  # it fits: keep it
        else:
            # It does not fit: close the current line and start a new one.
            if current:
                lines.append(current)

            # If one single word is wider than the whole tile, we cut it.
            while font.size(word)[0] > max_width:
                cut = len(word)
                while cut > 1 and font.size(word[:cut])[0] > max_width:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]

            current = word

    if current:
        lines.append(current)

    return lines


def choose_layout(name, fonts, max_width, max_height):
    """Finds the biggest font for which the whole name fits in the given space.
    Returns the chosen font and the list of lines to write."""
    for font in fonts:
        lines = wrap_text(name, font, max_width)
        if len(lines) * font.get_linesize() <= max_height:
            return font, lines

    # Nothing fitted: we use the smallest font anyway (the last one tried).
    return font, lines


def move_selection(selected, direction, columns, total):
    """Returns the new selected position after a move.
    direction can be "left", "right", "up" or "down"."""
    if direction == "right":
        new_index = selected + 1          # next tile in the row
    elif direction == "left":
        new_index = selected - 1          # previous tile in the row
    elif direction == "down":
        new_index = selected + columns    # same column, next row
    else:  # "up"
        new_index = selected - columns    # same column, previous row

    # Keep the result between 0 (first game) and total - 1 (last game).
    return max(0, min(new_index, total - 1))


def load_cover_original(path):
    """Loads a cover file at its original size, or returns None if there is no
    usable image. The original is kept in memory, so the cover can be resized
    again (sharp) every time the window changes size."""
    if path is None:
        return None
    try:
        # convert() prepares the image so that it is drawn faster.
        return pygame.image.load(path).convert()
    except pygame.error:
        return None  # the file is damaged or not an image


def fit_cover(image):
    """Resizes an original cover to the tile size of the current window.
    Returns two things: the image and its "mode".
      mode "full": a vertical cover that fills the whole tile
      mode "top":  a wide image placed at the top of the tile (the name goes below)
    If there is no image, it returns (None, None)."""
    if image is None:
        return None, None

    width, height = image.get_size()

    if height > width:
        # Vertical image: stretch it to the size of the tile.
        return pygame.transform.smoothscale(image, (px(TILE_WIDTH), px(TILE_HEIGHT))), "full"

    # Wide image: same width as the tile, height in proportion.
    new_height = int(height * px(TILE_WIDTH) / width)
    return pygame.transform.smoothscale(image, (px(TILE_WIDTH), new_height)), "top"


def get_allowed_keys(current_tab, favorites, custom_tabs):
    """Returns the set of games that belong to the current tab,
    or None if every game is allowed (the "All" tab)."""
    if current_tab == 0:
        return None                 # the "All" tab
    if current_tab == 1:
        return favorites            # the "Favorites" tab

    index = current_tab - 2         # the custom tabs start from number 2
    if index < len(custom_tabs):
        return set(custom_tabs[index]["games"])

    return set()                    # the "+" page: no games to show


def get_visible(games, search_text, allowed_keys):
    """Returns the list of positions (in the list "games") of the games to show:
    only those that belong to the current tab and whose name contains the
    search text."""
    # fold_text() removes accents and uppercase, so "elden" finds "ELDEN RING"
    # and "pokemon" finds "Pokémon".
    search_simple = fold_text(search_text)
    visible = []
    for index, game in enumerate(games):
        # "a not in b" is True when the text a is NOT contained in the text b.
        if search_simple not in fold_text(game["name"]):
            continue
        if allowed_keys is not None and game_key(game) not in allowed_keys:
            continue
        visible.append(index)
    return visible


def draw_star(surface, center, radius, filled):
    """Draws a 5-pointed star. Filled if the game is a favorite, only the outline if not."""
    points = []
    inner_radius = radius * 0.45   # the "inner" corners of the star are closer to the center
    for i in range(10):
        # 10 corners, alternating outer and inner ones, starting from the top.
        angle = math.pi / 5 * i - math.pi / 2
        corner_radius = radius if i % 2 == 0 else inner_radius
        points.append((center[0] + corner_radius * math.cos(angle),
                       center[1] + corner_radius * math.sin(angle)))

    if filled:
        pygame.draw.polygon(surface, STAR_COLOR, points)
    else:
        pygame.draw.polygon(surface, (230, 230, 240), points, width=px(2))


def draw_plus(surface, center, size, color):
    """Draws a "+" sign made of two lines, one horizontal and one vertical."""
    half = size // 2
    pygame.draw.line(surface, color, (center[0] - half, center[1]),
                     (center[0] + half, center[1]), px(3))
    pygame.draw.line(surface, color, (center[0], center[1] - half),
                     (center[0], center[1] + half), px(3))


def draw_pencil(surface, center, size, color):
    """Draws a small pencil, pointing to the bottom left corner."""
    k = size / 20                      # everything is drawn for size 20, then scaled
    cx, cy = center

    def point(dx, dy):
        return (cx + dx * k, cy + dy * k)

    # The body of the pencil: a thin rectangle along the diagonal.
    body = [point(10.1, -5.9), point(5.9, -10.1), point(-5.1, 0.9), point(-0.9, 5.1)]
    # The tip: a small triangle at the end of the body.
    tip = [point(-0.9, 5.1), point(-5.1, 0.9), point(-8, 8)]
    pygame.draw.polygon(surface, color, body)
    pygame.draw.polygon(surface, color, tip)
    # A thin line near the top, to separate the "eraser" from the body.
    pygame.draw.line(surface, (40, 42, 58), point(4.6, -3.6), point(8.4, -7.4), max(1, int(k * 2)))


def draw_check(surface, center, size, color):
    """Draws a check mark (the "done" symbol)."""
    half = size / 2
    pygame.draw.lines(surface, color, False,
                      [(center[0] - half * 0.8, center[1]),
                       (center[0] - half * 0.2, center[1] + half * 0.6),
                       (center[0] + half * 0.8, center[1] - half * 0.6)], px(3))


def draw_arrow(surface, center, size, direction, color):
    """Draws a small triangle that points to the left or to the right."""
    half = size / 2
    if direction == "left":
        points = [(center[0] + half * 0.6, center[1] - half), (center[0] + half * 0.6, center[1] + half),
                  (center[0] - half * 0.8, center[1])]
    else:
        points = [(center[0] - half * 0.6, center[1] - half), (center[0] - half * 0.6, center[1] + half),
                  (center[0] + half * 0.8, center[1])]
    pygame.draw.polygon(surface, color, points)


def dim_area(screen, rect):
    """Darkens only a part of the window (used to dim the games in edit mode)."""
    shade = pygame.Surface(rect.size, pygame.SRCALPHA)
    shade.fill((0, 0, 0, 130))   # black, semi-transparent
    screen.blit(shade, rect.topleft)


def layout_tab_strip(labels, font, current_tab, edit_mode):
    """Calculates the position of each tab button, one after the other.
    The positions start from x = 0: we move them to the right place later.
    The last label is the "+" button, which is a bit smaller.
    The open custom tab is a bit wider: on the right for the "..." button or,
    in edit mode, on both sides for the two arrows."""
    rects = []
    x = 0
    for number, label in enumerate(labels):
        if number == len(labels) - 1:
            width = px(44)                               # the "+" button
        else:
            width = max(px(70), font.size(label)[0] + px(32))   # name + some space around it
            # The open custom tab gets extra space.
            if number == current_tab and number >= 2:
                width += 2 * px(ARROW_WIDTH) if edit_mode else px(OPTIONS_WIDTH)
        rects.append(pygame.Rect(x, px(BAR_Y), width, px(BAR_HEIGHT)))
        x += width + px(8)
    return rects


def drag_x(drag, width, tab_area, offset):
    """Where the dragged tab is while the finger / mouse moves, measured in the
    same coordinates as the tab strip. The tab follows the pointer but cannot
    leave the tab area."""
    x = drag["pos"][0] - drag["grab_dx"] - (tab_area.x - offset)
    low = offset
    high = max(low, offset + tab_area.width - width)
    return max(low, min(x, high))


def drag_target(drag, base_strip, plus_index, tab_area, offset):
    """The place (among the custom tabs) where the dragged tab would land if the
    user let it go now. We count how many of the OTHER custom tabs have their
    centre on the left of the centre of the dragged tab."""
    number = drag["number"]
    width = base_strip[number].width
    centre = drag_x(drag, width, tab_area, offset) + width / 2
    target = 0
    for other in range(2, plus_index):
        if other != number and base_strip[other].centerx < centre:
            target += 1
    return target


def edit_text(text, cursor, typed, backspace, delete_forward, move, max_length):
    """Applies ONE editing action to a text and returns the new text and the new cursor.
    "cursor" is the place where the next letter will be written:
    0 = before the first letter, len(text) = after the last one."""
    if move == "left":
        cursor = max(0, cursor - 1)
    elif move == "right":
        cursor = min(len(text), cursor + 1)
    elif move == "home":
        cursor = 0                                       # the beginning of the text
    elif move == "end":
        cursor = len(text)                               # the end of the text
    elif backspace and cursor > 0:
        text = text[:cursor - 1] + text[cursor:]         # delete the letter BEFORE the cursor
        cursor -= 1
    elif delete_forward and cursor < len(text):
        text = text[:cursor] + text[cursor + 1:]         # delete the letter AFTER the cursor
    elif typed and len(text) < max_length:
        text = text[:cursor] + typed + text[cursor:]     # write the letter AT the cursor
        cursor += 1
    return text, cursor


def new_dialog(custom_tabs, game_index):
    """Information for the window that asks the name of a NEW tab.
    game_index is the game to add to the new tab (or None)."""
    proposed = default_tab_name(custom_tabs)
    return {
        "kind": "new",
        "text": proposed,              # the proposed name
        "cursor": len(proposed),       # the cursor starts at the end of the text
        "error": "",                   # the message shown if the name is wrong
        "fresh": True,                 # True until the user types: then the proposed name is replaced
        "game_index": game_index,
        "tab_index": None,
    }


def rename_dialog(custom_tabs, tab_index):
    """Information for the window that asks the NEW NAME of an existing tab."""
    name = custom_tabs[tab_index]["name"]
    return {
        "kind": "rename",
        "text": name,                # the current name: the user edits it
        "cursor": len(name),         # the cursor starts at the end of the name
        "error": "",
        "fresh": False,              # the name is NOT replaced: small corrections are possible
        "game_index": None,
        "tab_index": tab_index,
    }


def delete_dialog(custom_tabs, tab_index):
    """Information for the window that asks to confirm the deletion of a tab."""
    return {
        "kind": "delete",
        "tab_index": tab_index,
        "tab_name": custom_tabs[tab_index]["name"],
        "focus": 1,   # which button is selected: 0 = "Delete", 1 = "Cancel" (the safe one)
    }


def dim_screen(screen):
    """Darkens the whole window, to put the attention on a panel or a window."""
    width, height = screen.get_size()
    shade = pygame.Surface((width, height), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 150))   # black, semi-transparent
    screen.blit(shade, (0, 0))


def draw_panel(screen, fonts, game, custom_tabs, selected_row):
    """Draws the side panel "Add to tab" on the right of the window.
    Returns the rectangle of the panel and the rectangle of each row (for clicks)."""
    width, height = screen.get_size()
    dim_screen(screen)

    panel_rect = pygame.Rect(width - px(PANEL_WIDTH), 0, px(PANEL_WIDTH), height)
    pygame.draw.rect(screen, PANEL_COLOR, panel_rect)
    pygame.draw.line(screen, BOX_BORDER, panel_rect.topleft, panel_rect.bottomleft, px(2))

    x = panel_rect.x + px(24)

    # Title and name of the game.
    title = fonts["names"][0].render("Add to tab", True, TEXT_COLOR)
    screen.blit(title, (x, px(24)))
    font, lines = choose_layout(game["name"], fonts["names"], px(PANEL_WIDTH) - px(48), px(60))
    for number, line in enumerate(lines):
        label = font.render(line, True, HINT_COLOR)
        screen.blit(label, (x, px(66) + number * font.get_linesize()))

    if not custom_tabs:
        note = fonts["small"].render("You have no custom tabs yet.", True, HINT_COLOR)
        screen.blit(note, (x, px(128)))

    # The rows: one for each custom tab, plus the last one "New tab".
    key = game_key(game)
    rows_top = px(160)
    rows_count = len(custom_tabs) + 1
    max_rows = max(1, (height - rows_top - px(70)) // px(PANEL_ROW_HEIGHT))
    first_row = max(0, selected_row - max_rows + 1)   # simple scrolling

    row_rects = {}
    for row in range(first_row, min(rows_count, first_row + max_rows)):
        rect = pygame.Rect(panel_rect.x + px(16), rows_top + (row - first_row) * px(PANEL_ROW_HEIGHT),
                           px(PANEL_WIDTH) - px(32), px(PANEL_ROW_HEIGHT) - px(6))
        row_rects[row] = rect

        color = SELECTED_COLOR if row == selected_row else TILE_COLOR
        pygame.draw.rect(screen, color, rect, border_radius=px(10))

        if row < len(custom_tabs):
            # A square box with a check mark if the game is already in this tab.
            box = pygame.Rect(rect.x + px(14), rect.centery - px(11), px(22), px(22))
            pygame.draw.rect(screen, TEXT_COLOR, box, width=px(2), border_radius=px(4))
            if key in custom_tabs[row]["games"]:
                pygame.draw.lines(screen, CHECK_COLOR, False,
                                  [(box.x + px(4), box.y + px(11)), (box.x + px(9), box.y + px(17)),
                                   (box.x + px(18), box.y + px(5))], px(3))
            text = custom_tabs[row]["name"]
        else:
            draw_plus(screen, (rect.x + px(25), rect.centery), px(14), TEXT_COLOR)
            text = "New tab"

        label = fonts["text"].render(text, True, TEXT_COLOR)
        screen.blit(label, (rect.x + px(52), rect.centery - label.get_height() // 2))

    # Help text at the bottom of the panel.
    help_1 = fonts["small"].render("Enter / A: add or remove", True, HINT_COLOR)
    help_2 = fonts["small"].render("B / X / Esc: close", True, HINT_COLOR)
    screen.blit(help_1, (x, height - px(62)))
    screen.blit(help_2, (x, height - px(38)))

    return panel_rect, row_rects


def draw_tab_menu(screen, fonts, tab_name, selected_row):
    """Draws the small menu with the options of a custom tab: Rename and Delete.
    Returns the rectangle of the menu and the rectangle of each row (for clicks)."""
    width, height = screen.get_size()
    dim_screen(screen)

    box = pygame.Rect(0, 0, px(380), px(250))
    box.center = (width // 2, height // 2)
    pygame.draw.rect(screen, PANEL_COLOR, box, border_radius=px(16))
    pygame.draw.rect(screen, BOX_BORDER, box, width=px(2), border_radius=px(16))

    title = fonts["names"][0].render(tab_name, True, TEXT_COLOR)
    screen.blit(title, (box.x + px(28), box.y + px(22)))
    subtitle = fonts["small"].render("Tab options", True, HINT_COLOR)
    screen.blit(subtitle, (box.x + px(28), box.y + px(62)))

    row_rects = {}
    for row, text in enumerate(("Rename", "Delete")):
        rect = pygame.Rect(box.x + px(20), box.y + px(96) + row * px(PANEL_ROW_HEIGHT),
                           box.width - px(40), px(PANEL_ROW_HEIGHT) - px(6))
        row_rects[row] = rect
        color = SELECTED_COLOR if row == selected_row else TILE_COLOR
        pygame.draw.rect(screen, color, rect, border_radius=px(10))
        label = fonts["text"].render(text, True, TEXT_COLOR)
        screen.blit(label, (rect.x + px(18), rect.centery - label.get_height() // 2))

    help_text = fonts["small"].render("Enter / A: choose   B / Esc: close", True, HINT_COLOR)
    screen.blit(help_text, (box.x + px(28), box.bottom - px(34)))

    return box, row_rects


def draw_dialog(screen, fonts, dialog, area=None):
    """Draws the window of a dialog: "New tab", "Rename tab" or "Delete tab?".
    area = the part of the window where the dialog is centered (None = the whole
    window). When the on-screen keyboard is open, area is the space above it.
    Returns the rectangles of the window and of the two buttons (for clicks)."""
    width, height = screen.get_size()
    dim_screen(screen)
    if area is None:
        area = screen.get_rect()

    kind = dialog["kind"]
    box = pygame.Rect(0, 0, px(520), px(250) if kind == "delete" else px(280))
    box.center = area.center
    pygame.draw.rect(screen, PANEL_COLOR, box, border_radius=px(16))
    pygame.draw.rect(screen, BOX_BORDER, box, width=px(2), border_radius=px(16))

    # The two buttons are at the bottom of the window.
    main_rect = pygame.Rect(box.x + px(28), box.bottom - px(66), px(220), px(44))
    cancel_rect = pygame.Rect(box.right - px(28) - px(220), box.bottom - px(66), px(220), px(44))

    if kind == "delete":
        title = fonts["names"][0].render("Delete tab?", True, TEXT_COLOR)
        screen.blit(title, (box.x + px(28), box.y + px(22)))
        line_1 = fonts["text"].render('Delete the tab "' + dialog["tab_name"] + '"?',
                                      True, TEXT_COLOR)
        screen.blit(line_1, (box.x + px(28), box.y + px(72)))
        line_2 = fonts["small"].render("Your games are not deleted: only the tab.",
                                       True, HINT_COLOR)
        screen.blit(line_2, (box.x + px(28), box.y + px(108)))
        line_3 = fonts["small"].render("Left / Right: choose   Enter / A: confirm",
                                       True, HINT_COLOR)
        screen.blit(line_3, (box.x + px(28), box.y + px(132)))

        buttons = ((main_rect, "Delete", DANGER_COLOR, 0),
                   (cancel_rect, "Cancel", TILE_COLOR, 1))
    else:
        title_text = "New tab" if kind == "new" else "Rename tab"
        title = fonts["names"][0].render(title_text, True, TEXT_COLOR)
        screen.blit(title, (box.x + px(28), box.y + px(22)))
        label = fonts["small"].render("Name your tab:", True, HINT_COLOR)
        screen.blit(label, (box.x + px(28), box.y + px(68)))

        # The field where the name appears.
        field = pygame.Rect(box.x + px(28), box.y + px(96), box.width - px(56), px(46))
        pygame.draw.rect(screen, BOX_COLOR, field, border_radius=px(10))
        pygame.draw.rect(screen, SELECTED_COLOR, field, width=px(2), border_radius=px(10))

        text_x = field.x + px(14)
        text = fonts["text"].render(dialog["text"], True, TEXT_COLOR)
        screen.blit(text, (text_x, field.centery - text.get_height() // 2))

        # The blinking cursor (every half a second = 500 milliseconds), placed after
        # the letters that come before it.
        if (pygame.time.get_ticks() // 500) % 2 == 0:
            caret_x = text_x + fonts["text"].size(dialog["text"][:dialog["cursor"]])[0]
            pygame.draw.line(screen, TEXT_COLOR, (caret_x, field.y + px(10)),
                             (caret_x, field.bottom - px(10)), px(2))

        # The error message, if there is one.
        if dialog["error"]:
            error = fonts["small"].render(dialog["error"], True, ERROR_COLOR)
            screen.blit(error, (box.x + px(28), box.y + px(152)))

        # With the on-screen keyboard (controller or touch) Start confirms, because
        # A types the highlighted key. Without it, Enter confirms.
        keyboard_open = area != screen.get_rect()
        confirm_key = "Start" if keyboard_open else "Enter"
        cancel_key = "B" if keyboard_open else "Esc"
        main_text = ("Create (" if kind == "new" else "Save (") + confirm_key + ")"
        buttons = ((main_rect, main_text, SELECTED_COLOR, -1),
                   (cancel_rect, "Cancel (" + cancel_key + ")", TILE_COLOR, -1))

    for rect, button_text, color, focus_number in buttons:
        pygame.draw.rect(screen, color, rect, border_radius=px(10))
        button_label = fonts["text"].render(button_text, True, TEXT_COLOR)
        screen.blit(button_label, (rect.centerx - button_label.get_width() // 2,
                                   rect.centery - button_label.get_height() // 2))
        # In the "delete" window, the selected button gets a white border.
        if kind == "delete" and dialog["focus"] == focus_number:
            pygame.draw.rect(screen, TEXT_COLOR, rect.inflate(px(8), px(8)), width=px(3),
                             border_radius=px(12))

    return {"box": box, "main": main_rect, "cancel": cancel_rect}


def open_detail_page(game_index, game, details_info, loader):
    """Opens the detail page of a game. Its description comes from the saved copy
    (instant) or, the first time, it is asked to the background loader.
    details_info remembers, for every appid: the details, "loading" or None (failed)."""
    appid = game.get("appid")
    if appid not in details_info:
        saved = load_saved_details(appid)
        if saved is not None:
            details_info[appid] = saved
        else:
            details_info[appid] = "loading"
            loader.request(appid)
    # scroll = how far the description is scrolled; drag = finger/mouse dragging the text;
    # cache = things prepared once (resized cover, wrapped lines) instead of at every frame.
    return {"game": game_index, "scroll": 0.0, "drag": None, "cache": {}}


def detail_lines(state, fonts, max_width):
    """Prepares the lines of the description column, wrapped to max_width.
    Returns a list of (font, color, indent, text, space_before, bullet)."""
    text_font = fonts["text"]
    heading_font = layout.font(24, bold=True)     # titles in bold, a bit bigger than the text
    lines = []

    def add(text, font, color, indent=0, space_before=0, bullet=False):
        for number, line in enumerate(wrap_text(text, font, max_width - indent)):
            first = number == 0
            lines.append((font, color, indent, line, space_before if first else 0, bullet and first))

    if state == "loading":
        add("Loading description…", text_font, HINT_COLOR)
    elif state is None:
        add("Description not available (no internet, or no page on the Steam Store).",
            text_font, HINT_COLOR)
    else:
        if state.get("short"):
            add(state["short"], text_font, TEXT_COLOR)
        about = state.get("about", [])
        # Our own title, unless the Store text already starts with one ("About the Game").
        if about and about[0][0] != "heading":
            add("About this game", heading_font, TEXT_COLOR, space_before=px(28))
        elif about:
            about = [(about[0][0], about[0][1], "first")] + about[1:]
        for kind, text, *first in about:
            if kind == "heading":
                add(text, heading_font, TEXT_COLOR, space_before=px(28) if first else px(20))
            elif kind == "bullet":
                add(text, text_font, (215, 215, 225), indent=px(26), space_before=px(6), bullet=True)
            else:
                add(text, text_font, (215, 215, 225), space_before=px(12))
    return lines


def draw_play_icon(surface, center, size, color):
    """Draws the "play" triangle, pointing to the right."""
    half = size / 2
    points = [(center[0] - half * 0.7, center[1] - half), (center[0] - half * 0.7, center[1] + half),
              (center[0] + half * 0.9, center[1])]
    pygame.draw.polygon(surface, color, points)


def draw_detail_page(screen, fonts, detail, game, original, stats_text, state):
    """Draws the detail page of a game over the whole window: the cover on the
    left; on the right the name, the green Play button, hours played and the
    description, which can scroll. Returns the rectangles of the Play button and
    of the description (for clicks and touches)."""
    width, height = screen.get_size()
    screen.fill(BACKGROUND)
    cache = detail["cache"]

    top = px(40)
    bottom = height - px(BOTTOM_BAR) - px(10)
    margin = px(48)

    # The cover: as tall as possible, with the shape of a vertical cover (2:3),
    # but never wider than 40% of the window. It is resized once, then reused.
    box_height = bottom - top
    box_width = min(int(box_height * 2 / 3), int(width * 0.4))
    box_height = min(box_height, int(box_width * 3 / 2))
    box = pygame.Rect(margin, top, box_width, box_height)
    if original is not None:
        # Resized again only if the box or the image changed (the high resolution
        # cover may arrive while the page is open).
        if cache.get("cover_key") != (box.size, id(original)):
            image_width, image_height = original.get_size()
            ratio = min(box.width / image_width, box.height / image_height)
            size = (max(1, int(image_width * ratio)), max(1, int(image_height * ratio)))
            cache["cover"] = pygame.transform.smoothscale(original, size)
            cache["cover_key"] = (box.size, id(original))
        cover = cache["cover"]
        screen.blit(cover, (box.x + (box.width - cover.get_width()) // 2, box.y))
    else:
        # No cover: a dark tile with the name of the game.
        pygame.draw.rect(screen, TILE_COLOR, box, border_radius=px(14))
        font, lines = choose_layout(game["name"], fonts["names"], box.width - px(40), box.height)
        y = box.centery - len(lines) * font.get_linesize() // 2
        for line in lines:
            label = font.render(line, True, TEXT_COLOR)
            screen.blit(label, (box.centerx - label.get_width() // 2, y))
            y += font.get_linesize()

    # The right column.
    x = box.right + px(40)
    column_width = max(px(100), width - x - margin)
    title = fonts["title"].render(layout.fit_text(game["name"], fonts["title"], column_width),
                                  True, TEXT_COLOR)
    screen.blit(title, (x, top))

    # The green Play button, with a white border: A / Enter presses it.
    play_rect = pygame.Rect(x, top + title.get_height() + px(18), px(240), px(70))
    pygame.draw.rect(screen, PLAY_COLOR, play_rect, border_radius=px(14))
    pygame.draw.rect(screen, TEXT_COLOR, play_rect.inflate(px(8), px(8)), width=px(3),
                     border_radius=px(18))
    play_label = fonts["names"][0].render("Play", True, TEXT_COLOR)
    icon_size = px(26)
    content_width = icon_size + px(14) + play_label.get_width()
    left = play_rect.centerx - content_width // 2
    draw_play_icon(screen, (left + icon_size // 2, play_rect.centery), icon_size, TEXT_COLOR)
    screen.blit(play_label, (left + icon_size + px(14), play_rect.centery - play_label.get_height() // 2))

    # Hours played and last played.
    stats_label = fonts["text"].render(stats_text, True, HINT_COLOR)
    stats_y = play_rect.bottom + px(20)
    screen.blit(stats_label, (x, stats_y))

    # The description: prepared once for this width, then drawn moved by "scroll".
    area = pygame.Rect(x, stats_y + stats_label.get_height() + px(26), column_width,
                       max(0, bottom - (stats_y + stats_label.get_height() + px(26))))
    state_tag = state if isinstance(state, str) or state is None else id(state)
    key = (area.width, layout.get_scale(), state_tag)
    if cache.get("lines_key") != key:
        cache["lines"] = detail_lines(state, fonts, area.width - px(14))
        cache["lines_key"] = key
    lines = cache["lines"]
    content_height = sum(space + font.get_linesize() for font, _c, _i, _t, space, _b in lines)
    max_scroll = max(0, content_height - area.height)
    detail["scroll"] = max(0.0, min(detail["scroll"], float(max_scroll)))   # stay inside the text

    screen.set_clip(area)
    y = area.y - round(detail["scroll"])
    for font, color, indent, text, space, bullet in lines:
        y += space
        if y + font.get_linesize() >= area.y and y <= area.bottom:   # draw only what is visible
            if bullet:
                pygame.draw.circle(screen, color, (x + indent - px(14), y + font.get_linesize() // 2),
                                   px(3))
            screen.blit(font.render(text, True, color), (x + indent, y))
        y += font.get_linesize()
    screen.set_clip(None)

    # A thin bar on the right shows where we are in a long text.
    if max_scroll > 0 and area.height > 0:
        bar_height = max(px(30), area.height * area.height // content_height)
        bar_y = area.y + (area.height - bar_height) * detail["scroll"] / max_scroll
        pygame.draw.rect(screen, BOX_BORDER, (area.right - px(5), area.y, px(4), area.height),
                         border_radius=px(2))
        pygame.draw.rect(screen, HINT_COLOR, (area.right - px(5), bar_y, px(4), bar_height),
                         border_radius=px(2))

    # Help text at the bottom.
    hint = layout.fit_text("Enter/A: play | Esc/B or R3/I: back | Up/Down, right stick, wheel or drag: "
                           "scroll | F/Y: favorite", fonts["small"], width - 2 * px(GAP))
    hint_label = fonts["small"].render(hint, True, HINT_COLOR)
    screen.blit(hint_label, (px(GAP), height - hint_label.get_height() - px(10)))
    return play_rect, area


def make_fonts():
    """Creates the fonts for the current scale, kept together in a "dictionary".
    Called again every time the scale changes (the fonts must grow with the window)."""
    return {
        "title": layout.font(44, bold=True),
        "text": layout.font(20),
        "small": layout.font(18),
        "names": [layout.font(size) for size in NAME_FONT_SIZES],
    }


def make_tile(game, original, fonts):
    """Prepares how ONE tile will be drawn at the current scale: its image, and
    the name (font and lines) if the tile needs it."""
    image, mode = fit_cover(original)

    if mode == "full":
        # The cover already shows the title: no name to write.
        area_top = 0
        name_layout = None
    else:
        # No image: the name uses the whole tile.
        # Wide image: the name uses the space below the image.
        area_top = image.get_height() if mode == "top" else 0
        area_height = px(TILE_HEIGHT) - area_top - 2 * px(TILE_PADDING)
        text_width = px(TILE_WIDTH) - 2 * px(TILE_PADDING)
        name_layout = choose_layout(game["name"], fonts["names"], text_width, area_height)

    return {"image": image, "area_top": area_top, "layout": name_layout}


def make_tiles(games, originals, fonts):
    """Prepares every tile at the current scale. Done once per scale, never at
    every frame, so the window stays fast."""
    return [make_tile(game, original, fonts) for game, original in zip(games, originals)]


def draw_loading_dots(surface, rect):
    """Draws three small dots at the bottom of a tile, lighting up one after the
    other: the cover of this game is being downloaded."""
    lit = (pygame.time.get_ticks() // 300) % 3          # which dot is lit (changes every 0.3 s)
    for number in range(3):
        center = (rect.centerx + (number - 1) * px(14), rect.bottom - px(18))
        color = TEXT_COLOR if number == lit else HINT_COLOR
        pygame.draw.circle(surface, color, center, px(4))


def make_badge():
    """A dark semi-transparent circle, drawn behind the star and the "+" to make
    them readable on top of any cover. SRCALPHA means "this image can be transparent"."""
    size = px(BADGE_SIZE)
    badge = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(badge, (0, 0, 0, 150), (size // 2, size // 2), size // 2)
    return badge


def enable_dpi_awareness():
    """On Windows, tells the system that SgrA handles the screen scale by itself.
    Without this, with the Windows scale at 150% (common on handhelds) Windows
    would stretch SgrA's image and make it blurry. Elsewhere it does nothing."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)    # 2 = aware of every monitor
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()     # older versions of Windows
        except (AttributeError, OSError):
            pass                                          # not possible: keep going anyway


def open_window(fullscreen):
    """Opens the window of SgrA, full screen or as a normal window, and returns it.
    Full screen uses the resolution of the screen ((0, 0) = "the desktop size").
    The normal window is WINDOWED_RATIO of the screen and can be resized."""
    if fullscreen:
        return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    desktop_width, desktop_height = pygame.display.get_desktop_sizes()[0]
    size = (int(desktop_width * WINDOWED_RATIO), int(desktop_height * WINDOWED_RATIO))
    return pygame.display.set_mode(size, pygame.RESIZABLE)


def run():
    """Opens the window and keeps it alive until the user closes it."""
    games = sorted(scan_steam_games(), key=lambda game: game["name"].lower())

    # Find the covers already on this computer (fast, no internet). The missing
    # ones are downloaded in the background once the window is open.
    steam_folder = find_steam_folder()
    to_download = add_covers(games, steam_folder)
    # Hours played and last played date of every game, read from Steam's files.
    play_stats = load_play_stats(steam_folder)

    favorites = load_favorites()   # the set of favorite games saved last time
    custom_tabs = load_tabs()      # the custom tabs saved last time

    enable_dpi_awareness()   # must happen before the window is opened
    pygame.init()  # starts pygame (and its controller support)
    fullscreen = True        # SgrA starts full screen, like a console (F11 switches)
    screen = open_window(fullscreen)
    pygame.display.set_caption("SgrA")

    # The covers are loaded ONCE at their original size: when the window changes
    # size they are resized again from these originals, so they stay sharp.
    originals = [load_cover_original(game["cover"]) for game in games]

    # The missing covers are downloaded by a second worker while the window is
    # already open: each one appears in its tile as soon as it is ready.
    downloading = {position for position, _appid in to_download}   # tiles still waiting
    downloader = CoverDownloader(to_download)
    downloader.start()

    # The detail page of a game (None when it is closed) and its descriptions,
    # downloaded in the background from the Steam Store the first time.
    detail = None
    details_info = {}                  # appid -> details, "loading" or None (failed)
    details_loader = DetailsLoader()
    # The big cover of the detail page uses the high resolution image (1200x1800):
    # the normal one would be enlarged and look blurry. appid -> image, "loading" or None.
    hires = {}
    hires_worker = RequestWorker(download_hires)
    play_rect = None                   # where the Play button is (for clicks)
    detail_area = None                 # where the description is (for dragging it)
    # Fonts, tiles, title, search box and badge depend on the scale of the window:
    # they are prepared at the start of the first frame, and again when it changes.
    scale_ready = False

    # Controllers: a "dictionary" that links the id of each controller to its
    # object. We must keep these objects, otherwise pygame stops listening to them.
    controllers = {}

    # Connect the controllers that are already plugged in when the program starts.
    for device_index in range(pygame.joystick.get_count()):
        joystick = pygame.joystick.Joystick(device_index)
        controllers[joystick.get_instance_id()] = joystick

    # Remembers where the left stick was pushed the last time:
    # 0 = center, 1 = right/down, -1 = left/up. Axis 0 is horizontal, axis 1 vertical.
    stick_state = {0: 0, 1: 0}

    clock = pygame.time.Clock()
    selected = 0              # position of the selected game among the VISIBLE ones
    current_tab = 0           # the open tab (0 = "All")
    search_text = ""          # what the user has typed in the search box
    searching = False         # True while the user is typing in the search box
    search_focus = False      # True while the search box is highlighted (Up from the first row)
    search_cursor = 0         # where the cursor is inside the search text
    repeat_on = False         # True while a key held down repeats (only in text fields)
    edit_mode = False         # True while the user is editing the tabs (reordering them)

    panel_open = False        # True while the side panel "Add to tab" is open
    panel_game = 0            # the game the panel is about (position in "games")
    panel_row = 0             # the highlighted row of the panel
    tab_menu = None           # the menu "Rename / Delete" (None when it is closed)
    dialog = None             # the window "New tab" / "Rename tab" / "Delete tab?"
    toast_text = ""           # the small message at the bottom of the window
    toast_until = 0           # when the message must disappear

    # Where things are on screen, for clicks and touches. We refill them at every frame.
    tile_rects = {}
    star_rects = {}
    add_rects = {}
    info_rects = {}
    tab_rects = {}
    tab_area = pygame.Rect(0, 0, 0, 0)
    options_rect = None
    edit_rect = pygame.Rect(0, 0, 0, 0)
    arrow_rects = {}
    new_tab_rect = None
    panel_rect = None
    panel_rects = {}
    tab_menu_rect = None
    tab_menu_rects = {}
    dialog_rects = None

    # Dragging a tab with the mouse or a finger.
    drag = None               # None, or information about the tab that is being dragged
    base_strip = []           # the tab positions in their normal order (used by the drag)
    slide = {}                # the position each tab shows right now (for the gliding effect)
    view_offset = 0.0         # how much the strip is slid to the left right now (it glides too)

    # The on-screen keyboard (see keyboard.py).
    kb = osk.new_keyboard()   # its state: highlighted key, shift, held key, accents strip
    kb_visible = False        # True while it is shown at the bottom of the window
    kb_popup = []             # where the accented letters are (for touches)
    last_input = "mouse"      # the device used last: "keyboard", "mouse", "touch" or "pad"
    was_typing = False        # was a text field open in the previous frame?
    kb_was_visible = False    # was the keyboard shown in the previous frame?
    kb_shown_at = 0           # when the keyboard appeared (milliseconds), for its slide-up animation
    kb_hidden_at = None       # when the keyboard started to close (None = it is not closing)
    # A custom kind of event: the keyboard uses it to send actions that happen
    # with time (holding Backspace repeats it) or more than one at once.
    KEYBOARD_EVENT = pygame.event.custom_type()

    running = True

    while running:
        width, height = screen.get_size()

        # The scale follows the size of the window (see layout.py). When it changes
        # (start, F11, window resized) everything that depends on it is made again.
        if layout.set_scale(layout.compute_scale(width, height)) or not scale_ready:
            scale_ready = True
            fonts = make_fonts()
            title_font, hint_font, small_font = fonts["title"], fonts["text"], fonts["small"]
            name_fonts = fonts["names"]
            tiles = make_tiles(games, originals, fonts)
            badge = make_badge()
            # The title is always the same: we draw it once and reuse it.
            title = title_font.render("SgrA", True, TEXT_COLOR)
            search_rect = pygame.Rect(px(GAP) + title.get_width() + px(40), px(BAR_Y),
                                      px(SEARCH_WIDTH), px(BAR_HEIGHT))
            # The on-screen keyboard prepares its fonts now, so it opens smoothly.
            osk.warm_up(width, height)

        # Descriptions arrived from the Steam Store since the last frame.
        for appid, details in details_loader.finished():
            details_info[appid] = details    # None = not available

        # High resolution covers downloaded in the background.
        for appid, path in hires_worker.finished():
            hires[appid] = load_cover_original(path) if path else None

        # Detail page: find its high resolution cover once (Steam cache first, then
        # a background download). Until it arrives, the normal cover is used.
        if detail is not None:
            appid = games[detail["game"]].get("appid")
            if appid not in hires:
                path = find_local_hires(appid, steam_folder)
                if path is not None:
                    hires[appid] = load_cover_original(path)
                elif needs_hires_download(appid):
                    hires[appid] = "loading"
                    hires_worker.request(appid)
                else:
                    hires[appid] = None

        # Detail page: the right stick scrolls the description smoothly while held.
        if detail is not None:
            for joystick in controllers.values():
                if joystick.get_numaxes() > 3 and abs(joystick.get_axis(3)) > 0.25:
                    detail["scroll"] += joystick.get_axis(3) * px(20)

        # Covers downloaded in the background since the last frame: show them now.
        for position, path in downloader.finished():
            downloading.discard(position)
            if path is not None:
                games[position]["cover"] = path
                originals[position] = load_cover_original(path)
                tiles[position] = make_tile(games[position], originals[position], fonts)

        columns = max(1, (width - px(GAP)) // (px(TILE_WIDTH) + px(GAP)))

        plus_index = 2 + len(custom_tabs)   # the number of the "+" page
        visible = get_visible(games, search_text,
                              get_allowed_keys(current_tab, favorites, custom_tabs))
        # Where the on-screen keyboard and its keys are, for this window size.
        kb_panel, kb_keys = osk.layout_keyboard(width, height)

        # --- 1) Read what the user did (keys, clicks, controller...) ---
        for event in pygame.event.get():
            # For every event we ask ourselves some questions:
            direction = None        # does the user want to move? ("left", "right", "up", "down")
            confirm = False         # ...confirm / launch?
            back = False            # ...go back / cancel?
            tab_change = 0          # ...change tab? (-1 = previous, 1 = next)
            toggle_fav = False      # ...add/remove the selected game from the favorites?
            open_panel = False      # ...open (or close) the panel "Add to tab"?
            edit_tab = False        # ...open (or close) the options of the open custom tab?
            edit_toggle = False     # ...turn the edit mode on or off?
            rename_key = False      # ...rename the open custom tab (F2)?
            delete_key = False      # ...delete the open custom tab (Delete key)?
            start_search = False    # ...start typing in the search box?
            leave_search = False    # ...stop typing in the search box?
            back_to_box = False     # ...and keep the search box highlighted (B on the keyboard)?
            typed = ""              # a letter typed on the keyboard
            backspace = False       # the Backspace key
            delete_forward = False  # the Delete key inside a text field
            text_move = ""          # moving the cursor: "left", "right", "home" or "end"
            click = None            # position of a left click / touch
            click_touch = False     # True if that click was a finger on the screen
            release = None          # position where the left button / finger was released
            right_click = None      # position of a right click
            open_details = False    # ...open (or close) the detail page of the selected game?
            wheel = 0               # mouse wheel: 1 = up, -1 = down
            pad_input = False       # True if this event comes from the controller
            pad_button = None       # the controller button pressed now (its number)
            pad_release = None      # the controller button released now (its number)
            kb_actions = []         # actions of the on-screen keyboard to apply

            # While the search box or a window with a name field is active,
            # the letter keys must write text instead of giving commands.
            typing = searching or (dialog is not None and dialog["kind"] != "delete")

            # Remember which device the user used last.
            if event.type == pygame.KEYDOWN:
                last_input = "keyboard"
            elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                # pygame-ce marks the clicks that were really a finger with "touch".
                last_input = "touch" if getattr(event, "touch", False) else "mouse"
            elif (event.type in (pygame.JOYBUTTONDOWN, pygame.JOYHATMOTION)
                  or (event.type == pygame.JOYAXISMOTION and event.axis in (0, 1)
                      and abs(event.value) > STICK_THRESHOLD)):
                last_input = "pad"

            # While typing, the on-screen keyboard follows the device in use:
            # typing on the physical keyboard hides it, the controller shows it again.
            if typing:
                if last_input == "keyboard":
                    kb_visible = False
                elif last_input == "pad" and not kb_visible:
                    kb_visible = True
                    continue   # this press only brings the keyboard back

            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if typing:
                    if event.key == pygame.K_ESCAPE:
                        back = True
                    elif event.key == pygame.K_RETURN:
                        confirm = True
                    elif event.key == pygame.K_BACKSPACE:
                        backspace = True
                    elif event.key == pygame.K_DELETE:
                        delete_forward = True
                    elif event.key == pygame.K_LEFT:
                        text_move = "left"
                    elif event.key == pygame.K_RIGHT:
                        text_move = "right"
                    elif event.key == pygame.K_HOME:
                        text_move = "home"
                    elif event.key == pygame.K_END:
                        text_move = "end"
                    elif event.key == pygame.K_DOWN:
                        leave_search = True
                    elif event.unicode and event.unicode.isprintable():
                        # event.unicode is the character of the key (empty for
                        # keys like Shift); isprintable() excludes special keys.
                        typed = event.unicode
                else:
                    if event.key == pygame.K_ESCAPE:
                        back = True
                    elif event.key == pygame.K_F11:
                        # Full screen <-> window. The new size changes the scale,
                        # so the next frame prepares everything again for it.
                        fullscreen = not fullscreen
                        screen = open_window(fullscreen)
                    elif event.key == pygame.K_F2:
                        rename_key = True
                    elif event.key == pygame.K_DELETE:
                        delete_key = True
                    elif event.unicode == "/":
                        start_search = True
                    elif event.key == pygame.K_i:
                        open_details = True
                    elif event.key == pygame.K_e:
                        edit_toggle = True
                    elif event.key == pygame.K_f:
                        toggle_fav = True
                    elif event.key == pygame.K_a:
                        open_panel = True
                    elif event.key == pygame.K_TAB:
                        # Tab = next tab, Shift+Tab = previous tab.
                        tab_change = -1 if event.mod & pygame.KMOD_SHIFT else 1
                    elif event.key == pygame.K_RIGHT:
                        direction = "right"
                    elif event.key == pygame.K_LEFT:
                        direction = "left"
                    elif event.key == pygame.K_DOWN:
                        direction = "down"
                    elif event.key == pygame.K_UP:
                        direction = "up"
                    elif event.key == pygame.K_RETURN:
                        confirm = True

            elif event.type == pygame.MOUSEBUTTONDOWN:
                # A touch on the screen also arrives here, like a left click.
                if event.button == 1:
                    click = event.pos
                    click_touch = getattr(event, "touch", False)
                elif event.button == 3:
                    right_click = event.pos

            elif event.type == pygame.MOUSEWHEEL:
                wheel = event.y

            elif event.type == pygame.MOUSEMOTION:
                # Detail page: dragging the description with the finger scrolls it.
                if detail is not None and detail["drag"] is not None:
                    detail["scroll"] = detail["drag"]["scroll"] - (event.pos[1] - detail["drag"]["y"])
                # The pointer (or the finger) moved: if a tab is held, it follows.
                if drag is not None:
                    drag["pos"] = event.pos
                    distance = (abs(event.pos[0] - drag["start"][0])
                                + abs(event.pos[1] - drag["start"][1]))
                    if distance > px(DRAG_THRESHOLD):
                        drag["active"] = True      # it moved enough: this is a real drag
                    if drag["active"]:
                        drag["target"] = drag_target(drag, base_strip, plus_index,
                                                     tab_area, round(view_offset))

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                release = event.pos
                if detail is not None:
                    detail["drag"] = None          # the finger left the description
                # The pointer (or the finger) was released: the tab lands in its new place.
                if drag is not None:
                    if drag["active"] and 2 <= drag["number"] < plus_index:
                        drag["pos"] = event.pos
                        target = drag_target(drag, base_strip, plus_index,
                                             tab_area, round(view_offset))
                        current_tab = move_tab_to(custom_tabs, drag["number"] - 2, target) + 2
                    drag = None

            # --- Controller events ---
            elif event.type == pygame.JOYDEVICEADDED:
                joystick = pygame.joystick.Joystick(event.device_index)
                controllers[joystick.get_instance_id()] = joystick

            elif event.type == pygame.JOYDEVICEREMOVED:
                controllers.pop(event.instance_id, None)

            elif event.type == pygame.JOYHATMOTION:
                # The directional pad (D-pad). event.value is a pair (x, y).
                pad_input = True
                hat_x, hat_y = event.value
                if hat_x == 1:
                    direction = "right"
                elif hat_x == -1:
                    direction = "left"
                elif hat_y == 1:
                    direction = "up"
                elif hat_y == -1:
                    direction = "down"

            elif event.type == pygame.JOYAXISMOTION and event.axis in (0, 1):
                # The left stick. event.value goes from -1 to 1.
                if event.value > STICK_THRESHOLD:
                    new_state = 1
                elif event.value < -STICK_THRESHOLD:
                    new_state = -1
                else:
                    new_state = 0

                # One push of the stick = one step.
                if new_state != 0 and new_state != stick_state[event.axis]:
                    pad_input = True
                    if event.axis == 0:
                        direction = "right" if new_state == 1 else "left"
                    else:
                        direction = "down" if new_state == 1 else "up"
                stick_state[event.axis] = new_state

            elif event.type == pygame.JOYBUTTONDOWN:
                pad_input = True
                pad_button = event.button
                if event.button == BUTTON_LAUNCH:
                    confirm = True
                elif event.button == BUTTON_BACK:
                    back = True
                elif event.button == BUTTON_CONTEXT:
                    open_panel = True
                elif event.button == BUTTON_FAVORITE:
                    toggle_fav = True
                elif event.button == BUTTON_TAB_PREVIOUS:
                    tab_change = -1
                elif event.button == BUTTON_TAB_NEXT:
                    tab_change = 1
                elif event.button == BUTTON_START:
                    edit_tab = True
                elif event.button == BUTTON_EDIT:
                    edit_toggle = True
                elif event.button == BUTTON_SEARCH:
                    start_search = True
                elif event.button == BUTTON_DETAILS:
                    open_details = True

            elif event.type == pygame.JOYBUTTONUP:
                pad_input = True
                pad_release = event.button

            elif event.type == KEYBOARD_EVENT:
                kb_actions.append(event.action)   # an action sent by the on-screen keyboard

            # While the keyboard slides down (closing), touches, clicks and controller
            # input are thrown away too: the games behind it are appearing again and
            # a touch there could start a game that is not fully visible yet.
            # (The physical keyboard keeps working.)
            if (not kb_visible and kb_hidden_at is not None
                    and osk.is_animating(pygame.time.get_ticks() - kb_hidden_at)):
                click = right_click = release = None
                if pad_input:
                    pad_input = False
                    pad_button = pad_release = None
                    direction = None
                    confirm = back = toggle_fav = open_panel = False
                    edit_tab = edit_toggle = start_search = False
                    tab_change = 0

            # --- The on-screen keyboard, when it is shown ---
            # Touches on it and controller buttons become keyboard presses, and the
            # buttons lose their normal meaning (A types instead of launching a game).
            if typing and kb_visible:
                now = pygame.time.get_ticks()

                # While the keyboard slides up it ignores EVERY touch, click and controller
                # input (they are thrown away), so nothing can be typed or chosen by mistake.
                # It is still sliding if it appeared in this frame, or less than
                # ANIMATION_MS milliseconds ago.
                kb_animating = (not kb_was_visible
                                or osk.is_animating(now - kb_shown_at))
                if kb_animating:
                    click = right_click = release = None
                    kb_actions = []
                    if pad_input:
                        pad_input = False
                        pad_button = pad_release = None
                        direction = None
                        confirm = back = toggle_fav = open_panel = False
                        edit_tab = edit_toggle = start_search = False
                        tab_change = 0

                if click is not None:
                    if kb["popup"] is not None:
                        # The strip of the accents is open: a touch picks an accent,
                        # a touch anywhere else closes the strip.
                        hits = [index for index, rect in enumerate(kb_popup)
                                if rect.collidepoint(click)]
                        if hits:
                            kb_actions += osk.popup_choose(kb, hits[0])
                        else:
                            osk.close_popup(kb)
                        click = None
                    elif kb_panel.collidepoint(click):
                        position = osk.key_at(kb_keys, click)
                        if position is not None:
                            kb_actions += osk.begin_press(kb, position[0], position[1], now)
                        click = None   # a touch on the keyboard is not a normal click
                if release is not None and kb["press"] is not None:
                    kb_actions += osk.end_press(kb, now)

                if pad_input:
                    if direction:
                        if kb["popup"] is not None:
                            osk.popup_move(kb, direction)
                        else:
                            osk.move_focus(kb, direction)
                    if pad_button == BUTTON_LAUNCH:          # A: press the highlighted key
                        if kb["popup"] is not None:
                            kb_actions += osk.popup_choose(kb)
                        else:
                            kb_actions += osk.begin_press(kb, kb["row"], kb["col"], now)
                    elif pad_button == BUTTON_CONTEXT:       # X: Backspace (repeats while held)
                        row, col = osk.find_key(osk.BACKSPACE)
                        kb_actions += osk.begin_press(kb, row, col, now, move_focus_to_key=False)
                    elif pad_button == BUTTON_FAVORITE:      # Y: space
                        kb_actions.append(("type", " "))
                    elif pad_button == BUTTON_TAB_PREVIOUS:  # LB: cursor to the left
                        kb_actions.append(("move", "left"))
                    elif pad_button == BUTTON_TAB_NEXT:      # RB: cursor to the right
                        kb_actions.append(("move", "right"))
                    elif pad_button == BUTTON_START:         # Start: done
                        kb_actions.append(("done",))
                    elif pad_button == BUTTON_SEARCH:        # L3: uppercase on / off
                        osk.toggle_shift(kb)
                    elif pad_button == BUTTON_BACK:          # B: close the accents, or the keyboard
                        if kb["popup"] is not None:
                            osk.close_popup(kb)
                        else:
                            kb_actions.append(("close",))
                    if pad_release in (BUTTON_LAUNCH, BUTTON_CONTEXT) and kb["press"] is not None:
                        kb_actions += osk.end_press(kb, now)
                    # The buttons were used by the keyboard: they must do nothing else.
                    direction = None
                    confirm = back = toggle_fav = open_panel = False
                    edit_tab = edit_toggle = start_search = False
                    tab_change = 0

                # Turn the keyboard actions into the same flags the physical keyboard uses.
                # One action per event: the others are sent again as new events.
                for number, action in enumerate(kb_actions):
                    if number > 0:
                        pygame.event.post(pygame.event.Event(KEYBOARD_EVENT, action=action))
                        continue
                    if action[0] == "type":
                        typed = action[1]
                    elif action[0] == "backspace":
                        backspace = True
                    elif action[0] == "move":
                        text_move = action[1]
                    elif action[0] == "done":
                        confirm = True
                    elif action[0] == "close":
                        if searching:
                            leave_search = True   # search: close the keyboard, keep the text,
                            back_to_box = True    # and stay on the search box (A types again)
                        else:
                            back = True           # New / Rename tab: same as Cancel

            # --- Now we apply what we understood. ---
            # Four situations, in order of priority:
            #   1) a window (new / rename / delete) is open
            #   2) the menu "Rename / Delete" is open
            #   3) the side panel "Add to tab" is open
            #   4) normal use

            # ===== 1) A window =====
            if dialog is not None:
                kind = dialog["kind"]

                if kind == "delete":
                    # The window "Delete tab?": two buttons, "Delete" and "Cancel".
                    if direction in ("left", "right"):
                        dialog["focus"] = 1 - dialog["focus"]   # switch between 0 and 1

                    if click is not None and dialog_rects is not None:
                        if dialog_rects["main"].collidepoint(click):
                            dialog["focus"] = 0
                            confirm = True
                        elif dialog_rects["cancel"].collidepoint(click):
                            back = True

                    if back:
                        dialog = None
                    elif confirm:
                        if dialog["focus"] == 0:
                            tab_index = dialog["tab_index"]
                            name = custom_tabs[tab_index]["name"]
                            delete_tab(custom_tabs, tab_index)

                            # Keep "current_tab" pointing to a tab that still exists.
                            deleted_number = tab_index + 2
                            if current_tab == deleted_number:
                                current_tab = max(0, current_tab - 1)   # go to the previous tab
                                selected = 0
                            elif current_tab > deleted_number:
                                current_tab -= 1   # the tabs after the deleted one shift back

                            toast_text = "Tab " + name + " deleted"
                            toast_until = pygame.time.get_ticks() + TOAST_MILLISECONDS
                        dialog = None   # in both cases the window closes

                else:
                    # The windows with a name field: "New tab" and "Rename tab".
                    if typed or backspace or delete_forward or text_move:
                        if dialog["fresh"]:
                            # The proposed name ("Tab 1") is replaced by the first letter
                            # typed. Moving the cursor instead means "I want to edit it".
                            if typed or backspace:
                                dialog["text"] = ""
                                dialog["cursor"] = 0
                            dialog["fresh"] = False
                        dialog["text"], dialog["cursor"] = edit_text(
                            dialog["text"], dialog["cursor"], typed, backspace,
                            delete_forward, text_move, MAX_TAB_NAME_LENGTH)
                        dialog["error"] = ""

                    if click is not None and dialog_rects is not None:
                        if dialog_rects["main"].collidepoint(click):
                            confirm = True
                        elif dialog_rects["cancel"].collidepoint(click):
                            back = True
                        elif click_touch and dialog_rects["box"].collidepoint(click):
                            kb_visible = True   # a finger on the window: show the keyboard

                    if back:
                        dialog = None                  # cancel
                    elif confirm:
                        # When renaming, the tab can keep its own name (ignore_index).
                        error = name_error(custom_tabs, dialog["text"], dialog["tab_index"])
                        if error:
                            dialog["error"] = error    # the window stays open and shows the problem
                        else:
                            name = dialog["text"].strip()

                            if kind == "new":
                                create_tab(custom_tabs, name)
                                new_index = len(custom_tabs) - 1    # the new tab is the last one

                                if dialog["game_index"] is not None:
                                    # Created from the panel: the game is added at once.
                                    toggle_game(custom_tabs, new_index,
                                                game_key(games[dialog["game_index"]]))
                                    panel_row = new_index
                                    toast_text = "Added to " + name
                                else:
                                    # Created from the "+" page: we open the new tab.
                                    current_tab = new_index + 2
                                    selected = 0
                                    toast_text = "Tab " + name + " created"
                            else:
                                rename_tab(custom_tabs, dialog["tab_index"], name)
                                toast_text = "Renamed to " + name

                            toast_until = pygame.time.get_ticks() + TOAST_MILLISECONDS
                            dialog = None

            # ===== 2) The menu "Rename / Delete" =====
            elif tab_menu is not None:
                if direction == "up":
                    tab_menu["row"] = 0
                elif direction == "down":
                    tab_menu["row"] = 1

                activate = confirm
                if click is not None:
                    if tab_menu_rect is not None and tab_menu_rect.collidepoint(click):
                        for row, rect in tab_menu_rects.items():
                            if rect.collidepoint(click):
                                tab_menu["row"] = row
                                activate = True
                    else:
                        back = True                  # a click outside closes the menu

                if back or edit_tab:
                    tab_menu = None
                elif activate:
                    tab_index = tab_menu["tab_index"]
                    if tab_menu["row"] == 0:
                        dialog = rename_dialog(custom_tabs, tab_index)
                    else:
                        dialog = delete_dialog(custom_tabs, tab_index)
                    tab_menu = None

            # ===== 3) The side panel "Add to tab" =====
            elif panel_open:
                rows_count = len(custom_tabs) + 1    # the custom tabs + "New tab"
                if direction == "up":
                    panel_row = max(0, panel_row - 1)
                elif direction == "down":
                    panel_row = min(rows_count - 1, panel_row + 1)

                activate = confirm
                if click is not None:
                    if panel_rect is not None and panel_rect.collidepoint(click):
                        for row, rect in panel_rects.items():
                            if rect.collidepoint(click):
                                panel_row = row
                                activate = True
                    else:
                        back = True                  # a click outside closes the panel

                if back or open_panel:
                    panel_open = False
                elif activate:
                    if panel_row < len(custom_tabs):
                        # Add the game to this tab, or remove it if it is already there.
                        added = toggle_game(custom_tabs, panel_row,
                                            game_key(games[panel_game]))
                        name = custom_tabs[panel_row]["name"]
                        toast_text = ("Added to " if added else "Removed from ") + name
                        toast_until = pygame.time.get_ticks() + TOAST_MILLISECONDS
                    else:
                        # The last row: create a new tab for this game.
                        dialog = new_dialog(custom_tabs, panel_game)

            # ===== 3b) The detail page of a game =====
            elif detail is not None:
                game = games[detail["game"]]
                if back or open_details:
                    detail = None                  # B / Esc / R3 / I: back to the games
                elif confirm:
                    launch_game(game)              # A / Enter: the Play button
                else:
                    if direction == "down":
                        detail["scroll"] += px(DETAIL_SCROLL_STEP)
                    elif direction == "up":
                        detail["scroll"] -= px(DETAIL_SCROLL_STEP)
                    if wheel:
                        detail["scroll"] -= wheel * px(DETAIL_SCROLL_STEP)
                    if toggle_fav:
                        toggle_favorite(favorites, game)
                    if click is not None:
                        if play_rect is not None and play_rect.collidepoint(click):
                            launch_game(game)
                        elif detail_area is not None and detail_area.collidepoint(click):
                            detail["drag"] = {"y": click[1], "scroll": detail["scroll"]}

            # ===== 4) Normal use =====
            else:
                # The custom tab that is open now (None if the open tab is not a custom one).
                open_custom = current_tab - 2 if 2 <= current_tab < plus_index else None

                # The pencil (or E, or the View button) turns the edit mode on and off.
                if edit_toggle:
                    edit_mode = not edit_mode
                    searching = False
                    search_focus = False

                if searching:
                    if typed or backspace or delete_forward or text_move:
                        search_text, search_cursor = edit_text(
                            search_text, search_cursor, typed, backspace,
                            delete_forward, text_move, SEARCH_MAX_LENGTH)
                        if typed or backspace or delete_forward:
                            selected = 0   # the text changed: back to the first game
                    if confirm or leave_search:
                        searching = False
                        confirm = False   # this Enter only stops the typing: it must not launch
                        # B on the on-screen keyboard: the search box stays highlighted, so a
                        # second A opens the keyboard again instead of launching a game.
                        # Done / Start / Enter instead go to the games (the first result).
                        search_focus = back_to_box

                # "Up" from the first row of games only HIGHLIGHTS the search box: the
                # keyboard does not open, so a push too many while scrolling is harmless.
                # Then A / Enter starts typing, Down or B / Esc goes back to the games.
                if (direction == "up" and not edit_mode and not searching and not search_focus
                        and current_tab != plus_index and (not visible or selected < columns)):
                    search_focus = True
                    direction = None
                elif search_focus:
                    if direction == "down" or back:
                        search_focus = False      # back to the games, nothing else happens
                        back = False
                    elif confirm:
                        search_focus = False
                        start_search = True       # A / Enter on the box: start typing
                        confirm = False           # it must not launch a game
                    # While the box is highlighted, the game commands do nothing.
                    direction = None
                    toggle_fav = open_panel = False

                if start_search and not edit_mode:
                    searching = True
                    search_focus = False   # typing now: the highlight is no longer needed
                    search_cursor = len(search_text)   # the cursor goes at the end

                if tab_change:
                    # "%" wraps around: after the last tab we go back to the first.
                    current_tab = (current_tab + tab_change) % (plus_index + 1)
                    selected = 0

                if back and drag is not None and drag["active"]:
                    drag = None                 # "back" while dragging: the tab goes back
                    back = False

                if back:
                    if edit_mode:
                        edit_mode = False       # first "back": leave the edit mode
                    elif searching or search_text:
                        searching = False       # first "back": clear the search
                        search_text = ""
                        search_cursor = 0
                        selected = 0
                    elif current_tab == plus_index:
                        current_tab = 0         # from the "+" page: go back to "All"
                        selected = 0
                    else:
                        running = False         # nothing to clear: quit

                # Edit the open custom tab: Start opens the menu, F2 renames, Delete deletes.
                if open_custom is not None:
                    if edit_tab:
                        tab_menu = {"tab_index": open_custom, "row": 0}
                    elif rename_key:
                        dialog = rename_dialog(custom_tabs, open_custom)
                    elif delete_key:
                        dialog = delete_dialog(custom_tabs, open_custom)

                # In edit mode the left and right arrows move the open custom tab,
                # and Enter / A means "done".
                if edit_mode:
                    if direction in ("left", "right") and open_custom is not None:
                        step = -1 if direction == "left" else 1
                        current_tab = move_tab(custom_tabs, open_custom, step) + 2
                    if confirm:
                        edit_mode = False
                        confirm = False   # this Enter only ends the edit mode: it must not launch

                # Right click: on a custom tab it opens the menu, on a game it opens the panel.
                if right_click is not None:
                    if tab_area.collidepoint(right_click):
                        for number, rect in tab_rects.items():
                            if 2 <= number < plus_index and rect.collidepoint(right_click):
                                tab_menu = {"tab_index": number - 2, "row": 0}
                    elif not edit_mode:   # in edit mode the games cannot be used
                        for position, rect in tile_rects.items():
                            if rect.collidepoint(right_click):
                                selected = position
                                open_panel = True

                # Left click / touch.
                if click is not None:
                    search_focus = False     # the mouse or the finger chooses by itself
                    if search_rect.collidepoint(click):
                        edit_mode = False    # clicking the search box ends the edit mode
                        searching = True
                        search_cursor = len(search_text)
                        if click_touch:
                            kb_visible = True   # a finger on the search box: show the keyboard
                    else:
                        searching = False
                        handled = False

                        # 0) the pencil button (edit mode on / off)
                        if edit_rect.collidepoint(click):
                            edit_mode = not edit_mode
                            handled = True

                        # 0b) in edit mode, the two arrows of the open custom tab
                        if not handled and edit_mode:
                            for arrow_name, rect in arrow_rects.items():
                                if rect.collidepoint(click):
                                    step = -1 if arrow_name == "left" else 1
                                    current_tab = move_tab(custom_tabs, current_tab - 2, step) + 2
                                    handled = True

                        # a) the tabs (and the "..." button of the open custom tab)
                        if not handled and tab_area.collidepoint(click):
                            if options_rect is not None and options_rect.collidepoint(click):
                                tab_menu = {"tab_index": current_tab - 2, "row": 0}
                                handled = True
                            else:
                                for number, rect in tab_rects.items():
                                    if rect.collidepoint(click):
                                        current_tab = number
                                        selected = 0
                                        handled = True
                                        if 2 <= number < plus_index:
                                            # A custom tab: it may be the start of a drag.
                                            # It becomes a real drag only if the pointer moves.
                                            drag = {"number": number, "start": click,
                                                    "pos": click, "grab_dx": click[0] - rect.x,
                                                    "active": False, "target": number - 2}

                        # b) the big "New Tab" button of the "+" page
                        if (not handled and new_tab_rect is not None
                                and new_tab_rect.collidepoint(click)):
                            dialog = new_dialog(custom_tabs, None)
                            handled = True

                        # c) the "i" badge (detail page), the "+" badge, then the star...
                        if not handled and not edit_mode:
                            for position, rect in info_rects.items():
                                if rect.collidepoint(click):
                                    selected = position
                                    detail = open_detail_page(visible[position], games[visible[position]],
                                                              details_info, details_loader)
                                    handled = True
                        if not handled and not edit_mode:
                            for position, rect in add_rects.items():
                                if rect.collidepoint(click):
                                    selected = position
                                    open_panel = True
                                    handled = True
                        if not handled and not edit_mode:
                            for position, rect in star_rects.items():
                                if rect.collidepoint(click):
                                    toggle_favorite(favorites, games[visible[position]])
                                    handled = True

                        # d) ...and finally the tiles.
                        if not handled and not edit_mode:
                            for position, rect in tile_rects.items():
                                if rect.collidepoint(click):
                                    if position == selected:
                                        launch_game(games[visible[position]])  # second tap: launch
                                    else:
                                        selected = position                    # first tap: select

                if visible and not edit_mode:  # these actions need a game on screen (and no edit mode)
                    if direction:
                        selected = move_selection(selected, direction, columns, len(visible))
                    if confirm:
                        launch_game(games[visible[selected]])
                    if toggle_fav:
                        toggle_favorite(favorites, games[visible[selected]])
                    if open_panel:
                        panel_game = visible[selected]
                        panel_row = 0
                        panel_open = True
                    if open_details and not (searching or search_focus) and detail is None:
                        detail = open_detail_page(visible[selected], games[visible[selected]],
                                                  details_info, details_loader)
                elif current_tab == plus_index and confirm and dialog is None:
                    dialog = new_dialog(custom_tabs, None)   # Enter / A on the "+" page

        # While the user types, a key held down must repeat (like in any text field):
        # after 400 milliseconds it repeats every 40 milliseconds. Outside the text
        # fields the repeat stays OFF, otherwise holding Enter would launch a game
        # many times.
        # The on-screen keyboard appears when a text field opens with a finger or
        # the controller (not with the physical keyboard or the mouse), and it
        # disappears when the text field closes.
        typing_now = searching or (dialog is not None and dialog["kind"] != "delete")
        if typing_now and not was_typing:
            kb_visible = last_input in ("touch", "pad")
            osk.reset(kb)
        elif not typing_now:
            kb_visible = False
            osk.reset(kb)
        was_typing = typing_now
        now = pygame.time.get_ticks()
        closing = kb_hidden_at is not None and osk.is_animating(now - kb_hidden_at)
        if kb_visible and not kb_was_visible:
            # The keyboard has just appeared: its slide-up animation starts now...
            kb_shown_at = now
            if closing:
                # ...but if it was still closing, it goes up again from where it is.
                position = osk.closing_offset(now - kb_hidden_at, kb_panel.height)
                kb_shown_at = now - osk.opening_elapsed_for_offset(position, kb_panel.height)
            kb_hidden_at = None
        elif kb_was_visible and not kb_visible:
            # The keyboard has just been closed: its slide-down animation starts now,
            # from where it is (it may still have been opening).
            position = osk.slide_offset(now - kb_shown_at, kb_panel.height)
            kb_hidden_at = now - osk.closing_elapsed_for_offset(position, kb_panel.height)
        kb_was_visible = kb_visible
        if kb_visible:
            # A key held down: Backspace repeats, a letter may open its accents.
            for action in osk.update(kb, pygame.time.get_ticks()):
                pygame.event.post(pygame.event.Event(KEYBOARD_EVENT, action=action))

        want_repeat = searching or (dialog is not None and dialog["kind"] != "delete")
        if want_repeat != repeat_on:
            if want_repeat:
                pygame.key.set_repeat(400, 40)
            else:
                pygame.key.set_repeat()   # with no numbers: the repeat is switched off
            repeat_on = want_repeat

        # After the events everything may have changed: we calculate it again
        # and we make sure the numbers are still valid.
        plus_index = 2 + len(custom_tabs)
        if current_tab > plus_index:
            current_tab = 0
        if tab_menu is not None and tab_menu["tab_index"] >= len(custom_tabs):
            tab_menu = None
        visible = get_visible(games, search_text,
                              get_allowed_keys(current_tab, favorites, custom_tabs))
        selected = min(selected, len(visible) - 1) if visible else 0
        panel_row = min(panel_row, len(custom_tabs))

        # --- 2) Draw the frame ---
        screen.fill(BACKGROUND)

        # Title (centered vertically with the search box).
        screen.blit(title, (px(GAP), px(BAR_Y) + px(BAR_HEIGHT) // 2 - title.get_height() // 2))

        # The search box.
        border_color = SELECTED_COLOR if (searching or search_focus) else BOX_BORDER
        pygame.draw.rect(screen, BOX_COLOR, search_rect, border_radius=px(10))
        pygame.draw.rect(screen, border_color, search_rect, width=px(2), border_radius=px(10))
        if search_focus:
            # Highlighted with the controller: the same thick border as the selected game.
            pygame.draw.rect(screen, SELECTED_COLOR, search_rect.inflate(px(12), px(12)),
                             width=px(OUTLINE_WIDTH), border_radius=px(14))

        if search_text or searching:
            shown = search_text
            text_color = TEXT_COLOR
        elif search_focus:
            shown = "Press A / Enter to search"
            text_color = TEXT_COLOR
        else:
            shown = "Press / or L3 to search"
            text_color = HINT_COLOR
        search_label = hint_font.render(shown, True, text_color)
        screen.set_clip(search_rect.inflate(-px(8), -px(4)))   # whatever is too long is cut at the edge
        screen.blit(search_label, (search_rect.x + px(12),
                                   search_rect.centery - search_label.get_height() // 2))
        # While typing, a blinking cursor (every half a second) shows where
        # the next letter will be written.
        if searching and (pygame.time.get_ticks() // 500) % 2 == 0:
            caret_x = search_rect.x + px(12) + hint_font.size(search_text[:search_cursor])[0]
            pygame.draw.line(screen, TEXT_COLOR, (caret_x, search_rect.y + px(9)),
                             (caret_x, search_rect.bottom - px(9)), px(2))
        screen.set_clip(None)

        # Number of games and controller status, on the right.
        if len(visible) != len(games) and current_tab != plus_index:
            count_text = str(len(visible)) + " / " + str(len(games)) + " games"
        else:
            count_text = str(len(games)) + " games"
        count = hint_font.render(count_text, True, HINT_COLOR)
        screen.blit(count, (width - count.get_width() - px(GAP), px(20)))

        if controllers:
            controller_text = "Controller: " + list(controllers.values())[0].get_name()
        else:
            controller_text = "No controller detected"
        # On small screens a long controller name is shortened with "…".
        controller_text = layout.fit_text(controller_text, hint_font, px(260))
        status = hint_font.render(controller_text, True, HINT_COLOR)
        screen.blit(status, (width - status.get_width() - px(GAP), px(50)))

        # The tabs: "All", "Favorites", the custom ones and the "+" button.
        labels = ["All", "Favorites"] + [tab["name"] for tab in custom_tabs] + ["+"]
        # The normal positions of the tabs, in their normal order.
        base_strip = layout_tab_strip(labels, hint_font, current_tab, edit_mode)

        # The area available for the tabs: between the search box and the right texts.
        area_left = search_rect.right + px(16)
        area_right = width - px(GAP) - max(count.get_width(), status.get_width()) - px(16)
        # The pencil button is fixed at the right end of the tabs (it does not slide).
        edit_rect = pygame.Rect(max(area_left, area_right - px(EDIT_BUTTON_WIDTH)), px(BAR_Y),
                                px(EDIT_BUTTON_WIDTH), px(BAR_HEIGHT))
        tab_area = pygame.Rect(area_left, px(BAR_Y), max(0, edit_rect.x - px(8) - area_left),
                               px(BAR_HEIGHT))

        # A drag only makes sense for the open custom tab (if it changed, the drag is over).
        if drag is not None and (drag["number"] != current_tab or current_tab >= plus_index):
            drag = None
        dragging = drag is not None and drag["active"]
        drag_number = drag["number"] if dragging else None

        # The order in which the tabs are shown. While dragging, the dragged tab
        # leaves its place and the others make room where it would land.
        order = list(range(len(labels)))
        if dragging:
            drag["target"] = drag_target(drag, base_strip, plus_index, tab_area,
                                         round(view_offset))
            customs = [n for n in range(2, plus_index) if n != drag_number]
            customs.insert(drag["target"], drag_number)
            order = [0, 1] + customs + [plus_index]
        shown_labels = [labels[n] for n in order]
        shown = layout_tab_strip(shown_labels, hint_font, order.index(current_tab), edit_mode)
        strip = {number: shown[place] for place, number in enumerate(order)}

        # If the tabs are too many to fit, we slide them to the left
        # so that the open tab is always fully visible. The slide glides smoothly.
        max_offset = max(0, shown[-1].right - tab_area.width)   # 0 when all the tabs fit
        if dragging:
            # While dragging near the left or right edge of the tab area, the strip
            # scrolls by itself, so the tab can reach tabs that are out of view.
            if drag["pos"][0] > tab_area.right - px(EDGE_SCROLL_ZONE):
                view_offset += px(EDGE_SCROLL_SPEED)
            elif drag["pos"][0] < tab_area.x + px(EDGE_SCROLL_ZONE):
                view_offset -= px(EDGE_SCROLL_SPEED)
            view_offset = max(0.0, min(view_offset, float(max_offset)))
        else:
            target_offset = 0
            if max_offset > 0:
                target_offset = max(0, strip[current_tab].right - tab_area.width)
            view_offset += (target_offset - view_offset) * SLIDE_SPEED
            if abs(target_offset - view_offset) < 0.5:
                view_offset = float(target_offset)
        offset = round(view_offset)

        # Every tab glides from where it is to where it should be (instead of jumping).
        # We find a tab again by its name, so it keeps gliding even if its number changes.
        slide_keys = {}
        for number in range(len(labels)):
            if 2 <= number < plus_index:
                slide_keys[number] = ("tab", labels[number])
            else:
                slide_keys[number] = ("fixed", min(number, 2))
        for old_key in [key for key in slide if key not in slide_keys.values()]:
            del slide[old_key]                     # a tab that does not exist any more
        for number, key in slide_keys.items():
            goal = strip[number].x
            if key not in slide:
                slide[key] = float(goal)           # a new tab simply appears in its place
            elif dragging and number == drag_number:
                slide[key] = float(drag_x(drag, strip[number].width, tab_area, offset))
            else:
                slide[key] += (goal - slide[key]) * SLIDE_SPEED
                if abs(goal - slide[key]) < 0.5:
                    slide[key] = float(goal)

        tab_rects.clear()
        arrow_rects.clear()
        options_rect = None
        # Everything we draw now is cut at the edges of tab_area
        # (a bit taller while dragging, so the "lifted" tab and its shadow are not cut).
        screen.set_clip(tab_area.inflate(0, px(16)) if dragging else tab_area)

        # The dragged tab is drawn last, so it stays above all the others.
        draw_order = [n for n in order if n != drag_number]
        if dragging:
            draw_order.append(drag_number)

        for number in draw_order:
            is_dragged = dragging and number == drag_number
            relative_rect = pygame.Rect(round(slide[slide_keys[number]]), px(BAR_Y),
                                        strip[number].width, px(BAR_HEIGHT))
            rect = relative_rect.move(tab_area.x - offset, 0)
            tab_rects[number] = rect
            fill_color = SELECTED_COLOR if number == current_tab else TILE_COLOR

            if is_dragged:
                # The empty "slot" where the tab will land if it is released now.
                slot = strip[number].move(tab_area.x - offset, 0)
                pygame.draw.rect(screen, HINT_COLOR, slot, width=px(2), border_radius=px(10))
                # The tab is "lifted": bigger, with a soft shadow below it.
                rect = rect.inflate(px(10), px(8)).move(0, -px(4))
                shadow = pygame.Surface(rect.size, pygame.SRCALPHA)
                pygame.draw.rect(shadow, (0, 0, 0, 110), shadow.get_rect(), border_radius=px(12))
                screen.blit(shadow, rect.move(0, px(7)).topleft)
                pygame.draw.rect(screen, fill_color, rect, border_radius=px(12))
                pygame.draw.rect(screen, TEXT_COLOR, rect, width=px(2), border_radius=px(12))
            else:
                pygame.draw.rect(screen, fill_color, rect, border_radius=px(10))

            if number == plus_index:
                draw_plus(screen, rect.center, px(16), TEXT_COLOR)   # the "+" button
            else:
                # The open custom tab has extra space: on the right for the "..." button
                # or, in edit mode, one arrow on each side.
                # (while it is being dragged, the tab shows only its name)
                is_open_custom = number == current_tab and number >= 2 and not is_dragged
                left_margin = px(ARROW_WIDTH) if (is_open_custom and edit_mode) else 0
                if is_open_custom:
                    right_margin = px(ARROW_WIDTH) if edit_mode else px(OPTIONS_WIDTH)
                else:
                    right_margin = 0
                label_width = rect.width - left_margin - right_margin
                tab_label = hint_font.render(labels[number], True, TEXT_COLOR)
                screen.blit(tab_label, (rect.x + left_margin + label_width // 2
                                        - tab_label.get_width() // 2,
                                        rect.centery - tab_label.get_height() // 2))

                if is_open_custom and edit_mode:
                    # An arrow on each side: grey (and not clickable) when the tab
                    # cannot move in that direction.
                    index = number - 2
                    can_left = index > 0
                    can_right = index < len(custom_tabs) - 1
                    left_rect = pygame.Rect(rect.x, rect.y, px(ARROW_WIDTH), rect.height)
                    right_rect = pygame.Rect(rect.right - px(ARROW_WIDTH), rect.y,
                                             px(ARROW_WIDTH), rect.height)
                    draw_arrow(screen, left_rect.center, px(14), "left",
                               TEXT_COLOR if can_left else HINT_COLOR)
                    draw_arrow(screen, right_rect.center, px(14), "right",
                               TEXT_COLOR if can_right else HINT_COLOR)
                    if can_left:
                        arrow_rects["left"] = left_rect
                    if can_right:
                        arrow_rects["right"] = right_rect
                elif is_open_custom:
                    # Three dots, one above the other: the "options" button.
                    dots_x = rect.right - px(OPTIONS_WIDTH) // 2 - px(2)
                    for dot_y in (-px(7), 0, px(7)):
                        pygame.draw.circle(screen, TEXT_COLOR, (dots_x, rect.centery + dot_y), px(2))
                    options_rect = pygame.Rect(rect.right - px(OPTIONS_WIDTH) - px(4), rect.y,
                                               px(OPTIONS_WIDTH) + px(4), rect.height)
        screen.set_clip(None)        # back to drawing on the whole window

        # The pencil button: it turns the edit mode on. In edit mode it becomes a
        # check mark ("done") and a colored bar explains what to do.
        pygame.draw.rect(screen, SELECTED_COLOR if edit_mode else TILE_COLOR,
                         edit_rect, border_radius=px(10))
        if edit_mode:
            draw_check(screen, edit_rect.center, px(18), TEXT_COLOR)
        else:
            draw_pencil(screen, edit_rect.center, px(20), TEXT_COLOR)

        if edit_mode:
            banner = pygame.Rect(px(GAP), px(BAR_Y) + px(BAR_HEIGHT) + px(10),
                                 width - 2 * px(GAP), px(28))
            pygame.draw.rect(screen, (36, 48, 90), banner, border_radius=px(8))
            pygame.draw.rect(screen, SELECTED_COLOR, banner, width=px(1), border_radius=px(8))
            if 2 <= current_tab < plus_index:
                banner_text = ("Edit mode: drag a tab, or Left / Right moves the open tab  |  "
                               "LB / RB chooses another tab  |  Enter / A / B: done")
            else:
                banner_text = ("Edit mode: this tab cannot be moved  |  "
                               "LB / RB chooses another tab  |  Enter / A / B: done")
            banner_text = layout.fit_text(banner_text, small_font, banner.width - px(28))
            banner_label = small_font.render(banner_text, True, TEXT_COLOR)
            screen.blit(banner_label, (banner.x + px(14),
                                       banner.centery - banner_label.get_height() // 2))

        tile_rects.clear()
        star_rects.clear()
        add_rects.clear()
        info_rects.clear()
        new_tab_rect = None

        if current_tab == plus_index:
            # The "+" page: a big "New Tab" button in the middle.
            new_tab_rect = pygame.Rect(0, 0, px(380), px(130))
            new_tab_rect.center = (width // 2, (px(TOP_BAR) + height - px(BOTTOM_BAR)) // 2)
            pygame.draw.rect(screen, TILE_COLOR, new_tab_rect, border_radius=px(20))
            pygame.draw.rect(screen, SELECTED_COLOR, new_tab_rect, width=px(OUTLINE_WIDTH),
                             border_radius=px(20))
            new_label = title_font.render("New Tab", True, TEXT_COLOR)
            screen.blit(new_label, (new_tab_rect.centerx - new_label.get_width() // 2,
                                    new_tab_rect.y + px(22)))
            new_hint = small_font.render("Press Enter / A or click to name it", True, HINT_COLOR)
            screen.blit(new_hint, (new_tab_rect.centerx - new_hint.get_width() // 2,
                                   new_tab_rect.bottom - px(38)))

        elif not visible:
            # Nothing to show: we explain why.
            if not games:
                message_lines = ["No games found. Is Steam installed?"]
            elif search_text:
                message_lines = ["No game matches your search."]
            elif current_tab == 1:
                message_lines = ["No favorites yet.",
                                 "Select a game and press F (or Y on the controller)."]
            else:
                message_lines = ["This tab is empty.",
                                 "Select a game in another tab, then press X "
                                 "(or right-click) to add it here."]
            for number, line in enumerate(message_lines):
                message = name_fonts[0].render(line, True, TEXT_COLOR if number == 0 else HINT_COLOR)
                screen.blit(message, (px(GAP), px(TOP_BAR) + px(GAP) + number * px(40)))

        else:
            grid_width = columns * px(TILE_WIDTH) + (columns - 1) * px(GAP)
            left = (width - grid_width) // 2

            # How many rows fit between the top bar and the bottom bar,
            # and which row to show first so that the selected tile is visible.
            # (when the on-screen keyboard is open, the games end where it begins)
            grid_bottom = kb_panel.top if kb_visible else height - px(BOTTOM_BAR) - px(INFO_BAR)
            available = grid_bottom - px(TOP_BAR)
            visible_rows = max(1, (available + px(GAP)) // (px(TILE_HEIGHT) + px(GAP)))
            selected_row = selected // columns
            first_row = max(0, selected_row - visible_rows + 1)

            # "position" is the place in the grid, "game_index" the place in the
            # full list of games.
            for position, game_index in enumerate(visible):
                row = position // columns
                col = position % columns

                if row < first_row or row >= first_row + visible_rows:
                    continue

                game = games[game_index]
                tile = tiles[game_index]

                x = left + col * (px(TILE_WIDTH) + px(GAP))
                y = px(TOP_BAR) + (row - first_row) * (px(TILE_HEIGHT) + px(GAP))
                rect = pygame.Rect(x, y, px(TILE_WIDTH), px(TILE_HEIGHT))
                tile_rects[position] = rect

                # a) The background of the tile.
                pygame.draw.rect(screen, TILE_COLOR, rect, border_radius=px(10))

                # b) The cover image, if this game has one.
                if tile["image"] is not None:
                    screen.blit(tile["image"], (x, y))

                # c) The name, only for the tiles that need it.
                if tile["layout"] is not None:
                    font, lines = tile["layout"]
                    line_height = font.get_linesize()
                    block_height = len(lines) * line_height
                    area_height = px(TILE_HEIGHT) - tile["area_top"]
                    text_y = y + tile["area_top"] + (area_height - block_height) // 2
                    for number, line in enumerate(lines):
                        label = font.render(line, True, TEXT_COLOR)
                        screen.blit(label, (x + px(TILE_PADDING), text_y + number * line_height))

                # d) The star: always shown for the favorites, and for the
                # selected game (as an empty star) so it can be touched.
                is_favorite = game_key(game) in favorites
                badge_x = x + px(TILE_WIDTH) - px(BADGE_SIZE) - px(6)
                badge_y = y + px(6)
                # While the search box is in use (typing, or highlighted with the
                # controller) no game looks selected: the user is working on the box.
                game_selected = position == selected and not (searching or search_focus)
                if is_favorite or game_selected:
                    screen.blit(badge, (badge_x, badge_y))
                    draw_star(screen, (badge_x + px(BADGE_SIZE) // 2, badge_y + px(BADGE_SIZE) // 2),
                              px(12), is_favorite)
                    # The touch area is a bit bigger than the star (44x44 pixels).
                    star_rects[position] = pygame.Rect(badge_x - px(4), badge_y - px(4),
                                                       px(BADGE_SIZE) + px(8), px(BADGE_SIZE) + px(8))

                # e) For the selected game, a "+" next to the star: it opens the
                # panel "Add to tab" (useful with the touch screen).
                if game_selected:
                    plus_x = badge_x - px(BADGE_SIZE) - px(6)
                    screen.blit(badge, (plus_x, badge_y))
                    draw_plus(screen, (plus_x + px(BADGE_SIZE) // 2, badge_y + px(BADGE_SIZE) // 2),
                              px(14), TEXT_COLOR)
                    add_rects[position] = pygame.Rect(plus_x - px(2), badge_y - px(4),
                                                      px(BADGE_SIZE) + px(4), px(BADGE_SIZE) + px(8))
                    # ...and an "i" that opens the detail page of the game.
                    info_x = plus_x - px(BADGE_SIZE) - px(6)
                    screen.blit(badge, (info_x, badge_y))
                    info_label = layout.font(22, bold=True).render("i", True, TEXT_COLOR)
                    screen.blit(info_label, (info_x + (px(BADGE_SIZE) - info_label.get_width()) // 2,
                                             badge_y + (px(BADGE_SIZE) - info_label.get_height()) // 2))
                    info_rects[position] = pygame.Rect(info_x - px(2), badge_y - px(4),
                                                       px(BADGE_SIZE) + px(4), px(BADGE_SIZE) + px(8))

                # e2) The cover is still downloading: three animated dots.
                if game_index in downloading and tile["image"] is None:
                    draw_loading_dots(screen, rect)

                # f) A colored border around the selected tile.
                if game_selected:
                    pygame.draw.rect(screen, SELECTED_COLOR, rect.inflate(px(16), px(16)),
                                     width=px(OUTLINE_WIDTH), border_radius=px(14))

        # In edit mode the games are dimmed: they cannot be used until the edit mode ends.
        if edit_mode:
            dim_area(screen, pygame.Rect(0, px(TOP_BAR) - px(10), width,
                                         height - px(TOP_BAR) + px(10) - px(BOTTOM_BAR)))

        # The info line of the selected game: its name, hours played and last played.
        # Shown only when a game is really selected (not while using the search box).
        show_info = (visible and not edit_mode and current_tab != plus_index
                     and not (searching or search_focus or kb_visible))
        if show_info:
            game = games[visible[selected]]
            stats = play_stats.get(game.get("appid"), {})
            details = [format_playtime(stats.get("minutes", 0)),
                       format_last_played(stats.get("last_played", 0))]
            details_text = "   ·   ".join(part for part in details if part)
            info_y = height - px(BOTTOM_BAR) - px(INFO_BAR)
            details_label = hint_font.render("   ·   " + details_text, True, HINT_COLOR)
            # The name gets the space that is left (shortened with "…" if needed).
            name_space = width - 2 * px(GAP) - details_label.get_width()
            name_label = hint_font.render(layout.fit_text(game["name"], hint_font, max(0, name_space)),
                                          True, TEXT_COLOR)
            text_y = info_y + (px(INFO_BAR) - name_label.get_height()) // 2
            screen.blit(name_label, (px(GAP), text_y))
            screen.blit(details_label, (px(GAP) + name_label.get_width(), text_y))

        # Help text at the bottom (a custom tab has a few extra commands).
        hint_text = ("Enter/A: launch | I/R3: info | F/Y: favorite | X/right-click: add to tab"
                     " | LB/RB/Tab: change tab | E/View: edit tabs | / or L3: search | Esc/B: back")
        if 2 <= current_tab < plus_index:
            hint_text = hint_text.replace("/ or L3: search", "Start/F2/Del: edit tab")
        if edit_mode:
            hint_text = ("Edit mode | Left/Right: move tab | LB/RB: choose tab"
                         " | Enter/A/B/Esc: done | Start/F2/Del: tab options")
        # On small screens the help text is shortened with "…" so it never leaves the window.
        hint_text = layout.fit_text(hint_text, small_font, width - 2 * px(GAP))
        hint = small_font.render(hint_text, True, HINT_COLOR)
        screen.blit(hint, (px(GAP), height - hint.get_height() - px(10)))

        # The detail page covers the whole window.
        if detail is not None:
            game = games[detail["game"]]
            stats = play_stats.get(game.get("appid"), {})
            stats_text = "   ·   ".join(part for part in (format_playtime(stats.get("minutes", 0)),
                                                         format_last_played(stats.get("last_played", 0)))
                                         if part)
            big_cover = hires.get(game.get("appid"))
            if not isinstance(big_cover, pygame.Surface):
                big_cover = originals[detail["game"]]     # no high resolution (yet): the normal one
            play_rect, detail_area = draw_detail_page(screen, fonts, detail, game, big_cover,
                                                      stats_text, details_info.get(game.get("appid")))
        else:
            play_rect, detail_area = None, None

        # The panels and windows are drawn on top of everything.
        if panel_open:
            panel_rect, panel_rects = draw_panel(screen, fonts, games[panel_game],
                                                 custom_tabs, panel_row)
        else:
            panel_rect, panel_rects = None, {}

        if tab_menu is not None:
            tab_menu_rect, tab_menu_rects = draw_tab_menu(
                screen, fonts, custom_tabs[tab_menu["tab_index"]]["name"], tab_menu["row"])
        else:
            tab_menu_rect, tab_menu_rects = None, {}

        if dialog is not None:
            # With the keyboard open, the window moves to the space above it.
            area = pygame.Rect(0, 0, width, kb_panel.top) if kb_visible else None
            dialog_rects = draw_dialog(screen, fonts, dialog, area)
        else:
            dialog_rects = None

        # The on-screen keyboard is drawn above everything else.
        if kb_visible:
            # During the animation the keyboard is drawn lower, then it reaches its place.
            offset = osk.slide_offset(pygame.time.get_ticks() - kb_shown_at, kb_panel.height)
            if offset > 0:
                moved_keys = {position: rect.move(0, offset) for position, rect in kb_keys.items()}
                osk.draw_keyboard(screen, kb, kb_panel.move(0, offset), moved_keys)
                kb_popup = []    # nothing can be touched while it moves
            else:
                kb_popup = osk.draw_keyboard(screen, kb, kb_panel, kb_keys)
        elif kb_hidden_at is not None and osk.is_animating(pygame.time.get_ticks() - kb_hidden_at):
            # The keyboard was closed: it slides down out of the window.
            offset = osk.closing_offset(pygame.time.get_ticks() - kb_hidden_at, kb_panel.height)
            moved_keys = {position: rect.move(0, offset) for position, rect in kb_keys.items()}
            osk.draw_keyboard(screen, kb, kb_panel.move(0, offset), moved_keys)
            kb_popup = []
        else:
            kb_popup = []

        # The small message ("Added to ...") appears for a moment at the bottom.
        if toast_text and pygame.time.get_ticks() < toast_until:
            toast = hint_font.render(toast_text, True, TEXT_COLOR)
            toast_rect = toast.get_rect().inflate(px(40), px(24))
            toast_rect.midbottom = (width // 2, height - px(BOTTOM_BAR) - px(INFO_BAR) - px(6))
            pygame.draw.rect(screen, PANEL_COLOR, toast_rect, border_radius=px(14))
            pygame.draw.rect(screen, SELECTED_COLOR, toast_rect, width=px(2), border_radius=px(14))
            screen.blit(toast, (toast_rect.x + px(20), toast_rect.y + px(12)))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


# Run the window only if this file is started directly.
if __name__ == "__main__":
    run()