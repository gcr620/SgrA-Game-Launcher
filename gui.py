# ------------------------------------------------------------
# gui.py
# The graphical window of SgrA: a grid of game covers.
# Works with keyboard, mouse/touch and game controller.
# It has a search box and a list of favorites.
# ------------------------------------------------------------

import math     # used to draw the favorite star
import pygame   # the library that draws the window and reads keyboard/mouse/controller

# We reuse the code we already wrote in the other files.
from steam_scanner import scan_steam_games, find_steam_folder
from covers import add_covers
from favorites import game_key, load_favorites, toggle_favorite
from main import launch_game

# --- Settings: easy to change if you want a different look ---
WINDOW_SIZE = (1280, 780)   # starting size of the window (width, height)
TILE_WIDTH = 180            # size of each game tile (vertical, like a cover)
TILE_HEIGHT = 270
GAP = 24                    # empty space between tiles
TOP_BAR = 120               # height of the top area (title, search, buttons)
BOTTOM_BAR = 40             # height of the bottom area (help text)
TILE_PADDING = 12           # space between the tile border and its text
OUTLINE_WIDTH = 4           # thickness of the border around the selected tile

BAR_Y = 30                  # vertical position of the search box and the buttons
BAR_HEIGHT = 40             # their height
SEARCH_WIDTH = 300          # width of the search box
BADGE_SIZE = 36             # size of the dark circle behind the favorite star

# Colors are written as (red, green, blue), each number from 0 to 255.
BACKGROUND = (18, 18, 24)
TILE_COLOR = (40, 42, 58)
SELECTED_COLOR = (70, 110, 230)
TEXT_COLOR = (240, 240, 245)
HINT_COLOR = (140, 140, 160)
BOX_COLOR = (30, 32, 44)
BOX_BORDER = (60, 62, 80)
STAR_COLOR = (255, 200, 40)

# The sizes we can use for the game names, from the biggest to the smallest.
NAME_FONT_SIZES = (26, 22, 19, 16, 14)

# --- Controller settings ---
STICK_THRESHOLD = 0.6   # how far the stick must be pushed (0 = center, 1 = maximum)
BUTTON_LAUNCH = 0       # A on an Xbox controller: launch the game
BUTTON_BACK = 1         # B: go back / quit
BUTTON_TAB_LEFT = 4     # LB (left shoulder button): change tab
BUTTON_TAB_RIGHT = 5    # RB (right shoulder button): change tab
BUTTON_FAVORITE = 3     # Y: add or remove the favorite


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


def load_cover_image(path):
    """Loads a cover file and resizes it to fit the tile.
    Returns two things: the image and its "mode".
      mode "full": a vertical cover that fills the whole tile
      mode "top":  a wide image placed at the top of the tile (the name goes below)
    If there is no usable image, it returns (None, None)."""
    if path is None:
        return None, None

    try:
        # convert() prepares the image so that it is drawn faster.
        image = pygame.image.load(path).convert()
    except pygame.error:
        return None, None  # the file is damaged or not an image

    width, height = image.get_size()

    if height > width:
        # Vertical image: stretch it to the size of the tile.
        return pygame.transform.smoothscale(image, (TILE_WIDTH, TILE_HEIGHT)), "full"

    # Wide image: same width as the tile, height in proportion.
    new_height = int(height * TILE_WIDTH / width)
    return pygame.transform.smoothscale(image, (TILE_WIDTH, new_height)), "top"


def get_visible(games, search_text, favorites_only, favorites):
    """Returns the list of positions (in the list "games") of the games to show:
    only those whose name contains the search text and, if requested,
    only the favorites."""
    search_lower = search_text.lower()   # lowercase, so "elden" finds "ELDEN RING"
    visible = []
    for index, game in enumerate(games):
        # "a not in b" is True when the text a is NOT contained in the text b.
        if search_lower not in game["name"].lower():
            continue
        if favorites_only and game_key(game) not in favorites:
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
        pygame.draw.polygon(surface, (230, 230, 240), points, width=2)


def run():
    """Opens the window and keeps it alive until the user closes it."""
    games = sorted(scan_steam_games(), key=lambda game: game["name"].lower())

    # Download (or find) the covers we do not have yet. The first time it can take
    # a while (you can follow the progress in the terminal).
    add_covers(games, find_steam_folder())

    favorites = load_favorites()   # the set of favorite games saved last time

    pygame.init()  # starts pygame (and its controller support)
    screen = pygame.display.set_mode(WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("SgrA")

    title_font = pygame.font.SysFont("segoeui", 44, bold=True)
    hint_font = pygame.font.SysFont("segoeui", 20)
    small_font = pygame.font.SysFont("segoeui", 18)
    name_fonts = [pygame.font.SysFont("segoeui", size) for size in NAME_FONT_SIZES]

    # We prepare ONCE how every tile will be drawn: its image, and the name
    # (font and lines) if the tile needs it. This keeps the window fast.
    text_width = TILE_WIDTH - 2 * TILE_PADDING
    tiles = []
    for game in games:
        image, mode = load_cover_image(game["cover"])

        if mode == "full":
            # The cover already shows the title: no name to write.
            area_top = 0
            layout = None
        else:
            # No image: the name uses the whole tile.
            # Wide image: the name uses the space below the image.
            area_top = image.get_height() if mode == "top" else 0
            area_height = TILE_HEIGHT - area_top - 2 * TILE_PADDING
            layout = choose_layout(game["name"], name_fonts, text_width, area_height)

        tiles.append({"image": image, "area_top": area_top, "layout": layout})

    # The title is always the same: we draw it once and reuse it.
    title = title_font.render("SgrA", True, TEXT_COLOR)

    # The areas of the top bar that can be touched or clicked.
    search_x = GAP + title.get_width() + 40
    search_rect = pygame.Rect(search_x, BAR_Y, SEARCH_WIDTH, BAR_HEIGHT)
    all_rect = pygame.Rect(search_rect.right + 16, BAR_Y, 70, BAR_HEIGHT)
    favorites_rect = pygame.Rect(all_rect.right + 8, BAR_Y, 130, BAR_HEIGHT)

    # A dark semi-transparent circle, drawn behind the star to make it readable
    # on top of any cover. SRCALPHA means "this image can be transparent".
    badge = pygame.Surface((BADGE_SIZE, BADGE_SIZE), pygame.SRCALPHA)
    pygame.draw.circle(badge, (0, 0, 0, 150), (BADGE_SIZE // 2, BADGE_SIZE // 2),
                       BADGE_SIZE // 2)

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
    search_text = ""          # what the user has typed in the search box
    searching = False         # True while the user is typing in the search box
    favorites_only = False    # True when we show only the favorites
    tile_rects = {}           # where each tile is, for clicks and touches
    star_rects = {}           # where each star is, for clicks and touches
    running = True

    while running:
        width, height = screen.get_size()
        columns = max(1, (width - GAP) // (TILE_WIDTH + GAP))

        # The games to show right now (depends on the search and the filter).
        visible = get_visible(games, search_text, favorites_only, favorites)

        # --- 1) Read what the user did (keys, clicks, controller...) ---
        for event in pygame.event.get():
            # For every event we ask ourselves some questions:
            direction = None        # does the user want to move? ("left", "right", "up", "down")
            launch = False          # ...launch the selected game?
            toggle_fav = False      # ...add/remove the selected game from the favorites?
            toggle_filter = False   # ...switch between "all games" and "only favorites"?
            back = False            # ...go back (clear the search, or quit)?

            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if searching:
                    # While typing in the search box, the keys write the text.
                    if event.key == pygame.K_ESCAPE:
                        back = True
                    elif event.key in (pygame.K_RETURN, pygame.K_DOWN):
                        searching = False          # stop typing, keep the filter
                    elif event.key == pygame.K_BACKSPACE:
                        search_text = search_text[:-1]   # delete the last letter
                        selected = 0
                    elif event.unicode and event.unicode.isprintable():
                        # event.unicode is the character of the key (empty for
                        # keys like Shift); isprintable() excludes special keys.
                        search_text += event.unicode
                        selected = 0
                else:
                    if event.key == pygame.K_ESCAPE:
                        back = True
                    elif event.key == pygame.K_F11:
                        pygame.display.toggle_fullscreen()
                    elif event.unicode == "/":
                        searching = True           # start typing in the search box
                    elif event.key == pygame.K_f:
                        toggle_fav = True
                    elif event.key == pygame.K_TAB:
                        toggle_filter = True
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
                clicked = event.pos

                if search_rect.collidepoint(clicked):
                    searching = True               # click on the search box
                else:
                    searching = False              # a click elsewhere stops the typing

                    if all_rect.collidepoint(clicked):
                        favorites_only = False
                        selected = 0
                    elif favorites_rect.collidepoint(clicked):
                        favorites_only = True
                        selected = 0
                    else:
                        # First the stars (they are on top of the tiles)...
                        star_clicked = False
                        for position, rect in star_rects.items():
                            if rect.collidepoint(clicked):
                                toggle_favorite(favorites, games[visible[position]])
                                star_clicked = True

                        # ...then the tiles.
                        if not star_clicked:
                            for position, rect in tile_rects.items():
                                if rect.collidepoint(clicked):
                                    if position == selected:
                                        launch_game(games[visible[position]])  # second tap: launch
                                    else:
                                        selected = position                    # first tap: select

            # --- Controller events ---
            elif event.type == pygame.JOYDEVICEADDED:
                joystick = pygame.joystick.Joystick(event.device_index)
                controllers[joystick.get_instance_id()] = joystick

            elif event.type == pygame.JOYDEVICEREMOVED:
                controllers.pop(event.instance_id, None)

            elif event.type == pygame.JOYHATMOTION:
                # The directional pad (D-pad). event.value is a pair (x, y).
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
                    if event.axis == 0:
                        direction = "right" if new_state == 1 else "left"
                    else:
                        direction = "down" if new_state == 1 else "up"
                stick_state[event.axis] = new_state

            elif event.type == pygame.JOYBUTTONDOWN:
                if event.button == BUTTON_LAUNCH:
                    launch = True
                elif event.button == BUTTON_BACK:
                    back = True
                elif event.button in (BUTTON_TAB_LEFT, BUTTON_TAB_RIGHT):
                    toggle_filter = True
                elif event.button == BUTTON_FAVORITE:
                    toggle_fav = True

            # Now we apply what we understood.
            if toggle_filter:
                favorites_only = not favorites_only   # "not" flips True <-> False
                selected = 0

            if back:
                if searching or search_text:
                    # First "back": clear the search.
                    searching = False
                    search_text = ""
                    selected = 0
                else:
                    running = False                   # nothing to clear: quit

            if visible:  # these actions need at least one game on screen
                if direction:
                    selected = move_selection(selected, direction, columns, len(visible))
                if launch:
                    launch_game(games[visible[selected]])
                if toggle_fav:
                    toggle_favorite(favorites, games[visible[selected]])

        # After the events the list may have changed: we calculate it again
        # and we make sure the selection is still inside it.
        visible = get_visible(games, search_text, favorites_only, favorites)
        if visible:
            selected = min(selected, len(visible) - 1)
        else:
            selected = 0

        # --- 2) Draw the frame ---
        screen.fill(BACKGROUND)

        # Title (centered vertically with the search box).
        screen.blit(title, (GAP, BAR_Y + BAR_HEIGHT // 2 - title.get_height() // 2))

        # The search box.
        border_color = SELECTED_COLOR if searching else BOX_BORDER
        pygame.draw.rect(screen, BOX_COLOR, search_rect, border_radius=10)
        pygame.draw.rect(screen, border_color, search_rect, width=2, border_radius=10)

        if search_text or searching:
            shown = search_text
            # While typing, a "|" blinks every half a second (500 milliseconds).
            if searching and (pygame.time.get_ticks() // 500) % 2 == 0:
                shown += "|"
            # If the text is too long for the box, we show only its last part.
            while len(shown) > 1 and hint_font.size(shown)[0] > SEARCH_WIDTH - 24:
                shown = shown[1:]
            text_color = TEXT_COLOR
        else:
            shown = "Press / to search"
            text_color = HINT_COLOR
        search_label = hint_font.render(shown, True, text_color)
        screen.blit(search_label, (search_rect.x + 12,
                                   search_rect.centery - search_label.get_height() // 2))

        # The two buttons "All" and "Favorites": the active one is colored.
        buttons = ((all_rect, "All", not favorites_only),
                   (favorites_rect, "Favorites", favorites_only))
        for rect, button_text, active in buttons:
            pygame.draw.rect(screen, SELECTED_COLOR if active else TILE_COLOR,
                             rect, border_radius=10)
            button_label = hint_font.render(button_text, True, TEXT_COLOR)
            screen.blit(button_label, (rect.centerx - button_label.get_width() // 2,
                                       rect.centery - button_label.get_height() // 2))

        # Number of games and controller status, on the right.
        if len(visible) != len(games):
            count_text = str(len(visible)) + " / " + str(len(games)) + " games"
        else:
            count_text = str(len(games)) + " games"
        count = hint_font.render(count_text, True, HINT_COLOR)
        screen.blit(count, (width - count.get_width() - GAP, 20))

        if controllers:
            controller_text = "Controller: " + list(controllers.values())[0].get_name()
        else:
            controller_text = "No controller detected"
        status = hint_font.render(controller_text, True, HINT_COLOR)
        screen.blit(status, (width - status.get_width() - GAP, 50))

        tile_rects.clear()
        star_rects.clear()

        if not visible:
            # Nothing to show: we explain why.
            if not games:
                message_text = "No games found. Is Steam installed?"
            elif favorites_only and not search_text:
                message_text = "No favorites yet. Select a game and press F (or Y on the controller)."
            else:
                message_text = "No game matches your search."
            message = name_fonts[0].render(message_text, True, TEXT_COLOR)
            screen.blit(message, (GAP, TOP_BAR + GAP))
        else:
            grid_width = columns * TILE_WIDTH + (columns - 1) * GAP
            left = (width - grid_width) // 2

            # How many rows fit between the top bar and the bottom bar,
            # and which row to show first so that the selected tile is visible.
            available = height - TOP_BAR - BOTTOM_BAR
            visible_rows = max(1, (available + GAP) // (TILE_HEIGHT + GAP))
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

                x = left + col * (TILE_WIDTH + GAP)
                y = TOP_BAR + (row - first_row) * (TILE_HEIGHT + GAP)
                rect = pygame.Rect(x, y, TILE_WIDTH, TILE_HEIGHT)
                tile_rects[position] = rect

                # a) The background of the tile.
                pygame.draw.rect(screen, TILE_COLOR, rect, border_radius=10)

                # b) The cover image, if this game has one.
                if tile["image"] is not None:
                    screen.blit(tile["image"], (x, y))

                # c) The name, only for the tiles that need it.
                if tile["layout"] is not None:
                    font, lines = tile["layout"]
                    line_height = font.get_linesize()
                    block_height = len(lines) * line_height
                    area_height = TILE_HEIGHT - tile["area_top"]
                    text_y = y + tile["area_top"] + (area_height - block_height) // 2
                    for number, line in enumerate(lines):
                        label = font.render(line, True, TEXT_COLOR)
                        screen.blit(label, (x + TILE_PADDING, text_y + number * line_height))

                # d) The star: always shown for the favorites, and for the
                # selected game (as an empty star) so it can be touched.
                is_favorite = game_key(game) in favorites
                if is_favorite or position == selected:
                    badge_x = x + TILE_WIDTH - BADGE_SIZE - 6
                    badge_y = y + 6
                    screen.blit(badge, (badge_x, badge_y))
                    draw_star(screen, (badge_x + BADGE_SIZE // 2, badge_y + BADGE_SIZE // 2),
                              12, is_favorite)
                    # The touch area is a bit bigger than the star (44x44 pixels).
                    star_rects[position] = pygame.Rect(badge_x - 4, badge_y - 4,
                                                       BADGE_SIZE + 8, BADGE_SIZE + 8)

                # e) A colored border around the selected tile.
                if position == selected:
                    pygame.draw.rect(screen, SELECTED_COLOR, rect.inflate(16, 16),
                                     width=OUTLINE_WIDTH, border_radius=14)

        # Help text at the bottom.
        hint = small_font.render(
            "Arrows/D-pad: move | Enter/A: launch | F/Y: favorite | Tab/LB/RB: All/Favorites"
            " | /: search | Esc/B: back | F11: fullscreen",
            True, HINT_COLOR)
        screen.blit(hint, (GAP, height - hint.get_height() - 10))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


# Run the window only if this file is started directly.
if __name__ == "__main__":
    run()