# ------------------------------------------------------------
# gui.py
# The graphical window of GameLibrary: a grid of game tiles.
# ------------------------------------------------------------

import pygame   # the library that draws the window and reads keyboard/mouse

# We reuse the code we already wrote in the other files.
from steam_scanner import scan_steam_games
from main import launch_game

# --- Settings: easy to change if you want a different look ---
WINDOW_SIZE = (1280, 720)   # starting size of the window (width, height)
TILE_WIDTH = 280            # size of each game tile
TILE_HEIGHT = 160
GAP = 24                    # empty space between tiles
TOP_BAR = 90                # height of the title area at the top
TILE_PADDING = 16           # space between the tile border and its text

# Colors are written as (red, green, blue), each number from 0 to 255.
BACKGROUND = (18, 18, 24)
TILE_COLOR = (40, 42, 58)
SELECTED_COLOR = (70, 110, 230)
TEXT_COLOR = (240, 240, 245)
HINT_COLOR = (140, 140, 160)

# The sizes we can use for the game names, from the biggest to the smallest.
# If a name is very long, the program tries the next smaller size.
NAME_FONT_SIZES = (26, 22, 19, 16, 14)


def wrap_text(text, font, max_width):
    """Splits a text into lines, so that every line fits inside max_width pixels."""
    lines = []       # the finished lines
    current = ""     # the line we are building right now

    # Take the words one by one.
    for word in text.split(" "):
        # Try to add the word to the current line.
        test = (current + " " + word).strip()

        # font.size(text)[0] is the width in pixels of that text.
        if font.size(test)[0] <= max_width:
            current = test  # it fits: keep it
        else:
            # It does not fit: close the current line and start a new one.
            if current:
                lines.append(current)

            # If one single word is wider than the whole tile,
            # we cut it into pieces that fit.
            while font.size(word)[0] > max_width:
                cut = len(word)
                while cut > 1 and font.size(word[:cut])[0] > max_width:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]

            current = word  # the rest of the word starts the new line

    if current:
        lines.append(current)  # do not forget the last line

    return lines


def choose_layout(name, fonts, max_width, max_height):
    """Finds the biggest font for which the whole name fits in the tile.
    Returns the chosen font and the list of lines to write."""
    # "fonts" is sorted from the biggest to the smallest, so the first one
    # that fits is also the most readable.
    for font in fonts:
        lines = wrap_text(name, font, max_width)
        # font.get_linesize() is the height of one line of text.
        if len(lines) * font.get_linesize() <= max_height:
            return font, lines

    # Nothing fitted: we use the smallest font anyway (the last one tried).
    return font, lines


def run():
    """Opens the window and keeps it alive until the user closes it."""
    # Find the games and sort them alphabetically (ignoring uppercase/lowercase).
    games = sorted(scan_steam_games(), key=lambda game: game["name"].lower())

    pygame.init()  # starts pygame
    screen = pygame.display.set_mode(WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("GameLibrary")

    # Fonts: if "segoeui" is missing, pygame picks a default one.
    title_font = pygame.font.SysFont("segoeui", 44, bold=True)
    hint_font = pygame.font.SysFont("segoeui", 20)
    # One font for each size in NAME_FONT_SIZES (a list built in a single line).
    name_fonts = [pygame.font.SysFont("segoeui", size) for size in NAME_FONT_SIZES]

    # We decide ONCE, before the window starts, how each name is written:
    # which font and which lines. The result is a list with one item per game.
    # (Doing it here and not at every frame keeps the window fast.)
    text_width = TILE_WIDTH - 2 * TILE_PADDING
    text_height = TILE_HEIGHT - 2 * TILE_PADDING
    layouts = [choose_layout(game["name"], name_fonts, text_width, text_height)
               for game in games]

    clock = pygame.time.Clock()  # used to keep the program at 60 frames per second
    selected = 0                 # index of the selected game (0 = the first one)
    tile_rects = {}              # remembers where each tile is, for mouse/touch clicks
    running = True

    # The "main loop": every turn of this loop draws one frame of the window.
    while running:
        width, height = screen.get_size()

        # How many tiles fit in one row, given the current window width.
        columns = max(1, (width - GAP) // (TILE_WIDTH + GAP))

        # --- 1) Read what the user did (keys, clicks, closing the window) ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
                elif games:  # the arrows only make sense if there are games
                    if event.key == pygame.K_RIGHT:
                        selected = min(selected + 1, len(games) - 1)
                    elif event.key == pygame.K_LEFT:
                        selected = max(selected - 1, 0)
                    elif event.key == pygame.K_DOWN:
                        selected = min(selected + columns, len(games) - 1)
                    elif event.key == pygame.K_UP:
                        selected = max(selected - columns, 0)
                    elif event.key == pygame.K_RETURN:
                        launch_game(games[selected])

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # A touch on the screen also arrives here, like a mouse click.
                for index, rect in tile_rects.items():
                    if rect.collidepoint(event.pos):
                        if index == selected:
                            launch_game(games[index])  # second tap: launch
                        else:
                            selected = index           # first tap: select

        # --- 2) Draw the frame ---
        screen.fill(BACKGROUND)

        # Title at the top, and the number of games on the right.
        title = title_font.render("GAMELIBRARY", True, TEXT_COLOR)
        screen.blit(title, (GAP, 20))
        count = hint_font.render(str(len(games)) + " games", True, HINT_COLOR)
        screen.blit(count, (width - count.get_width() - GAP, 36))

        tile_rects.clear()  # forget the old positions: we will save the new ones

        if not games:
            message = name_fonts[0].render(
                "No games found. Is Steam installed?", True, TEXT_COLOR)
            screen.blit(message, (GAP, TOP_BAR + GAP))
        else:
            # Center the grid horizontally.
            grid_width = columns * TILE_WIDTH + (columns - 1) * GAP
            left = (width - grid_width) // 2

            # How many rows fit on screen, and which row to show first
            # so that the selected tile is always visible (simple scrolling).
            visible_rows = max(1, (height - TOP_BAR - 40) // (TILE_HEIGHT + GAP))
            selected_row = selected // columns
            first_row = max(0, selected_row - visible_rows + 1)

            for index, game in enumerate(games):
                row = index // columns   # which row this tile belongs to
                col = index % columns    # which column (% = remainder of a division)

                # Skip the tiles that are scrolled out of the screen.
                if row < first_row or row >= first_row + visible_rows:
                    continue

                x = left + col * (TILE_WIDTH + GAP)
                y = TOP_BAR + (row - first_row) * (TILE_HEIGHT + GAP)
                rect = pygame.Rect(x, y, TILE_WIDTH, TILE_HEIGHT)
                tile_rects[index] = rect  # remember it for the clicks

                # The selected tile has a different color.
                color = SELECTED_COLOR if index == selected else TILE_COLOR
                pygame.draw.rect(screen, color, rect, border_radius=16)

                # Take the font and the lines we prepared for this game.
                font, lines = layouts[index]
                line_height = font.get_linesize()

                # Write the lines one under the other, as a block centered
                # vertically inside the tile.
                block_height = len(lines) * line_height
                text_y = y + (TILE_HEIGHT - block_height) // 2
                for number, line in enumerate(lines):
                    label = font.render(line, True, TEXT_COLOR)
                    screen.blit(label, (x + TILE_PADDING, text_y + number * line_height))

        # Small help text at the bottom.
        hint = hint_font.render(
            "Arrows: move   Enter / second tap: launch   F11: fullscreen   Esc: quit",
            True, HINT_COLOR)
        screen.blit(hint, (GAP, height - hint.get_height() - 10))

        pygame.display.flip()  # show the frame we just drew
        clock.tick(60)         # wait so we do not go faster than 60 frames per second

    pygame.quit()  # closes pygame properly


# Run the window only if this file is started directly.
if __name__ == "__main__":
    run()