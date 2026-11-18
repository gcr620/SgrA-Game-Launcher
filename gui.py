# ------------------------------------------------------------
# gui.py
# The graphical window of GameLibrary: a grid of game tiles.
# Works with keyboard, mouse/touch and game controller.
# ------------------------------------------------------------

import pygame   # the library that draws the window and reads keyboard/mouse/controller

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
NAME_FONT_SIZES = (26, 22, 19, 16, 14)

# --- Controller settings ---
STICK_THRESHOLD = 0.6   # how far the stick must be pushed (0 = center, 1 = maximum)
BUTTON_LAUNCH = 0       # button number for "launch" (A on an Xbox controller)
BUTTON_QUIT = 1         # button number for "quit" (B on an Xbox controller)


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
    """Finds the biggest font for which the whole name fits in the tile.
    Returns the chosen font and the list of lines to write."""
    for font in fonts:
        lines = wrap_text(name, font, max_width)
        if len(lines) * font.get_linesize() <= max_height:
            return font, lines

    # Nothing fitted: we use the smallest font anyway (the last one tried).
    return font, lines


def move_selection(selected, direction, columns, total):
    """Returns the new selected index after a move.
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


def run():
    """Opens the window and keeps it alive until the user closes it."""
    games = sorted(scan_steam_games(), key=lambda game: game["name"].lower())

    pygame.init()  # starts pygame (and its controller support)
    screen = pygame.display.set_mode(WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("GameLibrary")

    title_font = pygame.font.SysFont("segoeui", 44, bold=True)
    hint_font = pygame.font.SysFont("segoeui", 20)
    name_fonts = [pygame.font.SysFont("segoeui", size) for size in NAME_FONT_SIZES]

    # We decide ONCE how each name is written (font and lines).
    text_width = TILE_WIDTH - 2 * TILE_PADDING
    text_height = TILE_HEIGHT - 2 * TILE_PADDING
    layouts = [choose_layout(game["name"], name_fonts, text_width, text_height)
               for game in games]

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
    selected = 0
    tile_rects = {}
    running = True

    while running:
        width, height = screen.get_size()
        columns = max(1, (width - GAP) // (TILE_WIDTH + GAP))

        # --- 1) Read what the user did (keys, clicks, controller...) ---
        for event in pygame.event.get():
            # For every event we ask ourselves two things:
            direction = None   # does the user want to move? ("left", "right", "up", "down")
            launch = False     # does the user want to launch the selected game?

            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
                elif event.key == pygame.K_RIGHT:
                    direction = "right"
                elif event.key == pygame.K_LEFT:
                    direction = "left"
                elif event.key == pygame.K_DOWN:
                    direction = "down"
                elif event.key == pygame.K_UP:
                    direction = "up"
                elif event.key == pygame.K_RETURN:
                    launch = True

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # A touch on the screen also arrives here, like a mouse click.
                for index, rect in tile_rects.items():
                    if rect.collidepoint(event.pos):
                        if index == selected:
                            launch_game(games[index])  # second tap: launch
                        else:
                            selected = index           # first tap: select

            # --- Controller events ---
            elif event.type == pygame.JOYDEVICEADDED:
                # A controller has just been connected.
                joystick = pygame.joystick.Joystick(event.device_index)
                controllers[joystick.get_instance_id()] = joystick

            elif event.type == pygame.JOYDEVICEREMOVED:
                # A controller has just been disconnected.
                controllers.pop(event.instance_id, None)

            elif event.type == pygame.JOYHATMOTION:
                # The directional pad (D-pad). event.value is a pair (x, y):
                # x is -1 (left) / 1 (right), y is 1 (up) / -1 (down).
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

                # We move only when the stick GOES from the center to a side,
                # so one push of the stick = one step.
                if new_state != 0 and new_state != stick_state[event.axis]:
                    if event.axis == 0:
                        direction = "right" if new_state == 1 else "left"
                    else:
                        direction = "down" if new_state == 1 else "up"
                stick_state[event.axis] = new_state

            elif event.type == pygame.JOYBUTTONDOWN:
                # This line helps us find the number of each button.
                # We can remove it when everything works.
                print("Controller button pressed:", event.button)
                if event.button == BUTTON_LAUNCH:
                    launch = True
                elif event.button == BUTTON_QUIT:
                    running = False

            # Now we apply what we understood (only if there are games).
            if games:
                if direction:
                    selected = move_selection(selected, direction, columns, len(games))
                if launch:
                    launch_game(games[selected])

        # --- 2) Draw the frame ---
        screen.fill(BACKGROUND)

        title = title_font.render("GAMELIBRARY", True, TEXT_COLOR)
        screen.blit(title, (GAP, 20))

        # Number of games and controller status, on the right.
        count = hint_font.render(str(len(games)) + " games", True, HINT_COLOR)
        screen.blit(count, (width - count.get_width() - GAP, 20))

        if controllers:
            # list(...)[0] takes the first connected controller.
            controller_text = "Controller: " + list(controllers.values())[0].get_name()
        else:
            controller_text = "No controller detected"
        status = hint_font.render(controller_text, True, HINT_COLOR)
        screen.blit(status, (width - status.get_width() - GAP, 50))

        tile_rects.clear()

        if not games:
            message = name_fonts[0].render(
                "No games found. Is Steam installed?", True, TEXT_COLOR)
            screen.blit(message, (GAP, TOP_BAR + GAP))
        else:
            grid_width = columns * TILE_WIDTH + (columns - 1) * GAP
            left = (width - grid_width) // 2

            visible_rows = max(1, (height - TOP_BAR - 40) // (TILE_HEIGHT + GAP))
            selected_row = selected // columns
            first_row = max(0, selected_row - visible_rows + 1)

            for index, game in enumerate(games):
                row = index // columns
                col = index % columns

                if row < first_row or row >= first_row + visible_rows:
                    continue

                x = left + col * (TILE_WIDTH + GAP)
                y = TOP_BAR + (row - first_row) * (TILE_HEIGHT + GAP)
                rect = pygame.Rect(x, y, TILE_WIDTH, TILE_HEIGHT)
                tile_rects[index] = rect

                color = SELECTED_COLOR if index == selected else TILE_COLOR
                pygame.draw.rect(screen, color, rect, border_radius=16)

                font, lines = layouts[index]
                line_height = font.get_linesize()
                block_height = len(lines) * line_height
                text_y = y + (TILE_HEIGHT - block_height) // 2
                for number, line in enumerate(lines):
                    label = font.render(line, True, TEXT_COLOR)
                    screen.blit(label, (x + TILE_PADDING, text_y + number * line_height))

        hint = hint_font.render(
            "Arrows / D-pad / stick: move   Enter / A: launch   F11: fullscreen   Esc / B: quit",
            True, HINT_COLOR)
        screen.blit(hint, (GAP, height - hint.get_height() - 10))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


# Run the window only if this file is started directly.
if __name__ == "__main__":
    run()