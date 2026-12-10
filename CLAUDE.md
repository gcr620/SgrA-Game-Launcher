# CLAUDE.md — SgrA Game Launcher

This file gives Claude Code the context it needs to work on this project.
Read it fully before making changes.

## Communication and code rules (important)

- The project owner (GCR) is a beginner programmer and writes to Claude in **Italian**.
- **All code and all code comments must be in English.**
- **Explanations to the owner must be in Italian**, simple and step by step.
- Every part of the code must have **comments in English that explain its purpose**
  (what it does and why it is useful), written so a beginner can follow.
- Keep functions small and named clearly. Explain new concepts the first time they appear.
- Changes reach `main` through **Pull Requests** (see "Git" below). The owner tests each PR
  on their machine and merges it only when it works.
- Claude may ask the owner questions whenever a decision is theirs to make.
- **Suggest settings while working:** whenever a feature could become a user option, propose it as
  an entry of the future options screen. Add it to the roadmap (Phase 11) only after the owner approves.
- Small Italian spelling corrections in the owner's messages are welcome, but never
  correct the code's English in a way that changes behaviour.

## What the project is

SgrA (from Sagittarius A, the black hole at the centre of the Milky Way) is a launcher
that shows and starts games from several platforms in one place.

- **Goal:** a single library for Steam, then Epic, GOG, EA/Ubisoft, Xbox/Game Pass, and
  games added by hand (.exe).
- **Main target:** handheld PCs such as the **ROG Ally** and similar devices. Every UI
  decision must work with a small screen, touch, and a game controller.
- **Also required:** keyboard and mouse on desktop.
- **Platforms:** must run on **Windows** (current) and **Linux / Steam Deck** (planned).
- **Licence:** open source, **GNU GPLv3**. Keep the licence header/notice consistent.
- **Language of the code:** Python 3, graphics with **pygame-ce** (`import pygame`).

## Current status (roadmap)

Done so far:

- Phase 0: Python, VS Code, Git repository, project name chosen.
- Phase 1: reading installed Steam games (library folders, `appmanifest_*.acf`).
- Phases 2–3: saving the game list to `games.json`; starting games with `steam://rungameid/<appid>`.
- Phase 4: pygame window with a game grid, long names wrapped, controller and keyboard navigation,
  touch (two taps launch a game: the first tap selects it).
- Phase 6 (covers): vertical covers for every game, including recent games via Steam's local cache;
  missing covers downloaded in the background; info line with hours played and last played;
  detail page of a game (in review).
- Phase 7 (organisation), done: search by name, favourites (`favorites.json`), favourites filter,
  custom tabs (create, rename, delete, add/remove games, save to `tabs.json`), LB/RB to change tab,
  text fields with key repeat and cursor movement, edit mode with a pencil button to reorder tabs
  (arrows and drag with mouse or touch, with a lifting animation).

Next work, in order:

1. ~~On-screen keyboard~~ — done: see "On-screen keyboard" below.
2. ~~Layout for small screens~~ — done: see "Responsive layout" below.
3. ~~Steam Controller as a real gamepad~~ — done through Steam Input (no code change): see
   "Steam Controller" below. Direct support without Steam waits for pygame-ce on SDL3.
4. Phase 5 (style, UI, UX) — the current screen is intentionally plain.
5. Phase 8: Epic Games, GOG, EA App / Ubisoft Connect, Xbox / Microsoft Store, manual `.exe` games.
6. Phase 9: non-installed Steam games (Steam Web API, "Install" button).
7. Phase 10: fast start, packaging as `.exe`, test on ROG Ally, Smart App Control check.
   Phase 11: options screen (`settings.json`): interface size, start full screen, show help bar,
   controller vibration, on-screen keyboard options, download missing covers automatically,
   show hours played / last played, A on the home launches or opens the detail page,
   description language.
8. Linux / Steam Deck support (see "Known limitations").

The roadmap is also kept as an interactive page in the owner's Claude project (not in this repo).

## Project structure

| File | Purpose |
|------|---------|
| `main.py` | Starts the program; contains `launch_game()` used by the window. |
| `steam_scanner.py` | Finds Steam, its library folders and installed games; starts Steam games. |
| `library_storage.py` | Saves the game list to `games.json`. |
| `covers.py` | Covers (also high resolution `_2x` for the detail page, `RequestWorker`): `find_local_cover` (our folder / Steam cache, no internet), `download_cover` (temp file + rename, `.none` marker), `add_covers` (local only, returns what to download), `CoverDownloader` (background thread). |
| `play_stats.py` | Hours played / last played from Steam's `userdata/<user>/config/localconfig.vdf` (user from `loginusers.vdf` "MostRecent"); small VDF parser; `format_playtime`, `format_last_played`. |
| `game_details.py` | Detail page data: Steam Store `appdetails` (English, `LANGUAGE`), `html_to_blocks` (HTML → heading/paragraph/bullet), saved copies in `details/`, `DetailsLoader` (background thread). |
| `favorites.py` | Favourite games (`game_key` = `platform:appid`, `load_favorites`, `toggle_favorite`). |
| `tabs.py` | Custom tabs: load, save, create, rename, move, delete, add/remove games, name checks. |
| `gui.py` | The whole window: drawing, mouse/touch/keyboard/controller input, dialogs, edit mode. |
| `keyboard.py` | On-screen keyboard: layout, state, long-press accents, drawing. Returns actions, never edits text. |
| `layout.py` | Responsive layout: `compute_scale()`, `set_scale()`, `px()`, scaled `font()`, `fit_text()` ("…"). |
| `text_tools.py` | `fold_text()`: removes accents and case, so the search ignores them ("pokemon" finds "Pokémon"). |
| `tests/` | Automatic tests (`unittest`), run with `python -m unittest discover -s tests`. Must not import `gui.py`. |
| `test.py` | Very first test script from Phase 0. May be obsolete. |
| `.gitignore` | Must ignore `games.json`, `favorites.json`, `tabs.json`, `covers/`, `details/`, `__pycache__/`. |

Data files are written next to the scripts (`os.path.dirname(os.path.abspath(__file__))`).

## Architecture notes

### Responsive layout (`layout.py`)

- Every size in `gui.py` is a **reference size** for a 1280×780 window (scale 1.0) and must go through
  `px()`, both for drawing and for click/touch rectangles. Never write raw pixel numbers in drawing code.
- Fonts come from `layout.font(size)` (cached per real size) via `make_fonts()`; never `SysFont` directly.
- `compute_scale(width, height)`: height / 780, limited by width / 1100 in narrow windows, minimum 0.6,
  times `UI_SIZE` (future "interface size" option). 720p ≈ 0.92, 900p ≈ 1.15, 1080p ≈ 1.38.
- At the top of each frame `layout.set_scale(...)` returns True when the scale changed: only then fonts,
  tiles (`make_tiles()`: covers resized from the originals loaded once by `load_cover_original()`),
  title, search box, badge and the keyboard fonts (`osk.warm_up()`) are rebuilt. Never every frame.
- Texts that may not fit (controller name, help bar, edit banner) use `layout.fit_text()`.
- Target resolutions checked: 1280×720, 1280×800, 1600×900, 1920×1080, 1920×1200 (and small windows).
- SgrA starts **full screen** (`open_window(True)`, desktop resolution); **F11** switches to a resizable
  window of `WINDOWED_RATIO` (80%) of the screen and back. `enable_dpi_awareness()` runs before
  `pygame.init()` on Windows so the Windows scale (e.g. 150%) does not blur the image.

### Info line (hours played / last played)

- Above the help bar (`INFO_BAR`), for the selected game only: name · hours played · last played.
  Hidden in edit mode, on the "+" page and while the search box is in use or the keyboard is open.
- Data from `play_stats.load_play_stats(steam_folder)` once at start. Steam writes it when a game or
  Steam closes, so a game being played is updated later. Texts in English like the rest of the UI.

### Detail page

- `detail` (None when closed) has the game index, `scroll`, a finger `drag` and a `cache` (resized cover,
  wrapped lines) so nothing heavy is redone every frame. Priority: dialog > tab menu > panel > detail > normal.
- Opens with R3 / I / the "i" badge (left of "+" on the selected tile); A/Enter or a tap on the green
  Play button launches; B/Esc/R3/I closes; Up/Down, right stick (axis 3, continuous), wheel and finger
  drag scroll the description; Y/F toggles the favourite.
- The big cover uses the **high resolution** image (`find_local_hires`: Steam cache `library_600x900_2x.jpg`,
  else `download_hires` in the background via `RequestWorker`, saved as `covers/<appid>_2x.jpg`); the normal
  600x900 cover is shown until it arrives (it would look blurry when enlarged).
- Layout: cover on the left (2:3, max 40% of the width), name, Play, hours/last played, then the short
  description and "About this game" (Store text, scrollable with a thin bar).
- Description from `details_info[appid]`: details dict, "loading" or None (not available). First from
  the saved copy (`load_saved_details`), else requested to `DetailsLoader`.

### Main loop (`gui.py`, function `run()`)

Every frame does, in order:

1. **Read input** (`pygame.event.get()`): each event is turned into simple "intent" flags,
   for example `direction`, `confirm`, `back`, `tab_change`, `click`, `right_click`, `edit_toggle`,
   `typed`, `backspace`, `text_move`. Keyboard, mouse/touch and controller all produce the same flags.
2. **Act on the flags**, respecting priority:
   dialog (new / rename / delete) > tab menu > side panel "Add to tab" > normal use.
3. **Draw** everything, and refill the rectangles used for clicks (`tile_rects`, `tab_rects`,
   `star_rects`, `add_rects`, `edit_rect`, `arrow_rects`, `options_rect`, `new_tab_rect`).
4. `clock.tick(60)`.

Click and touch use the same rectangles, so a touch works wherever a click works.
Touch arrives as a left mouse button event.

### Tab numbering

- `0` = "All", `1` = "Favorites", `2 ..` = custom tabs, last number = the "+" page
  (`plus_index = 2 + len(custom_tabs)`).
- The tab strip is drawn inside a clipped area (`tab_area`) and slides horizontally so the open tab stays visible.
- Custom tab index in the list = tab number − 2.

### Edit mode

- Turned on/off by the pencil button, the `E` key or the View button on the controller.
- Games are dimmed and cannot be used. Arrows (or Left/Right) move the open custom tab.
- Drag: press a custom tab and move more than `DRAG_THRESHOLD` pixels. Drop with mouse/touch release.
  Esc or "back" during the drag cancels it. The tab order is saved with `move_tab_to()` in `tabs.py`.
- Important: `gui.py` uses `base_strip` (normal positions) and a per-frame `order` list to
  show the dragged tab in its target slot. Keep that logic when changing the tab strip.

### Controller mapping (Xbox layout)

| Button | Action |
|--------|--------|
| A | Launch game / confirm |
| B | Back / cancel |
| X | Open side panel "Add to tab" for the selected game |
| Y | Add/remove favourite |
| LB / RB | Previous / next tab |
| View | Edit mode |
| Start | Tab options (rename / delete) for the open custom tab |
| L3 (button 8) | Start searching directly (on the on-screen keyboard: uppercase) |
| R3 (button 9) | Open / close the detail page of the selected game (keyboard: I; touch: "i" badge) |
| Up (first row of games) | Highlight the search box only (`search_focus`); then A / Enter opens it, Down or B goes back |

While the on-screen keyboard is open the buttons change meaning:
A types the highlighted key (hold ~0.5 s for accents), X Backspace (repeats), Y space,
LB/RB move the cursor, L3 toggles uppercase, Start confirms (Done), B closes the accents strip or the keyboard
(search: keeps the text and the search box stays highlighted, so A opens the keyboard again;
New/Rename tab: Cancel). Done/Start in the search goes to the games (first result).
While the search box is in use (typing or highlighted) no game is drawn as selected.
Directions move the highlighted key.

### Steam Controller

- Tested with the **Steam Controller (2026)**. pygame-ce 2.5 uses SDL 2.32, which cannot read it
  directly (a probe found 0 controllers even with the SDL HIDAPI Steam hints): outside Steam it sends
  keyboard/mouse events (Steam closed: arrows, Enter, Esc, clicks; Steam open: its desktop layout,
  e.g. L1 = right click, which opened the "Add to tab" panel). SgrA cannot tell it is a controller.
- **Solution in use:** start SgrA from Steam as a non-Steam game with Steam Input enabled (steps in
  `README.md`). Steam then presents it as "Steam Controller" with the standard Xbox numbering
  (A 0, B 1, X 2, Y 3, LB 4, RB 5, View 6, Start 7, L3 8, R3 9, triggers = axes 4 and 5): every
  feature works with no code change, on-screen keyboard included (verified by the owner on the ROG Ally).
- Direct support without Steam needs SDL3 (support for the 2026 controller was added there in
  May 2026): revisit when pygame-ce moves to SDL3. The packaged `.exe` (Phase 10) will make adding
  SgrA to Steam simpler.

### Keyboard

Arrows move (Up from the first row highlights the search box, Enter opens it), Enter launches, Esc goes back, `/` starts search, `F` favourite, `A` add-to-tab panel,
`E` edit mode, Tab / Shift+Tab change tab, F2 rename, Delete removes a custom tab, F11 full screen ↔ window.

### Text input

`pygame.key.set_repeat` is enabled only while a text field is open. `edit_text()` applies one
editing action (typing, Backspace, Delete, cursor left/right/home/end) and returns the new text and cursor.

### On-screen keyboard

- Shown at the bottom (45% of the height) when a text field opens with touch or controller
  (`last_input` is "touch" or "pad"); hidden when the physical keyboard is used; a controller press
  or a finger on the field shows it again. Mouse clicks do not show it.
- `keyboard.py` returns actions (`("type", ch)`, `("backspace",)`, `("move", dir)`, `("done",)`);
  `gui.py` turns them into the usual flags (`typed`, `backspace`, `text_move`, `confirm`), so
  `edit_text()` stays the only code that changes text. Time-based actions (Backspace repeat,
  more than one action at once) are posted as the custom event `KEYBOARD_EVENT`.
- Long press (`LONG_PRESS_MS = 500`) on a, e, i, o, u, c, n opens the accents strip; keys with
  accents have a small dot. Shift is one-shot (L3 toggles it too).
- Special keys show the controller button that does the same job as a small badge in their
  top-right corner (`BUTTON_BADGES`: ⌫ X, Space Y, ←/→ LB/RB, ⇧ L3, Done Start). The hint line
  at the top only lists A and B, which have no key.
- Text sizes grow with the key height (`font_sizes()`, ratios `LETTER_SIZE_RATIO`, `WORD_SIZE_RATIO`,
  `HINT_SIZE_RATIO`): on the ROG Ally at 1080p (keys 72 px tall) letters 43 px, "Space"/"Done" 33 px,
  hints 21 px. Spaces and the maximum key width also grow with the window height (`REFERENCE_HEIGHT`).
- When it appears it slides up from the bottom in `ANIMATION_MS = 150` ms (ease-out,
  `slide_offset()`). While it slides (`kb_animating`), every touch, click and controller input is
  thrown away, so nothing is typed by mistake; the physical keyboard still works (it hides the OSK).
- When it closes it slides down in the same time (`closing_offset()`, `kb_hidden_at`), and touch/
  controller input is thrown away again until it is gone. Opened while closing (or closed while
  opening), it continues from its current position (`opening_elapsed_for_offset()`,
  `closing_elapsed_for_offset()`).
- While it is open, the grid ends at the keyboard top and dialogs are centered above it.

## Known limitations and open questions

- **Windows-only code today:** `steam_scanner.py` reads the Windows registry (`winreg`) and
  `launch_steam_game` uses `os.startfile()`. Linux / Steam Deck needs a different Steam folder
  search (for example `~/.local/share/Steam`) and a different way to start games (`xdg-open` or `subprocess`).
  Keep Windows-only calls isolated so they can be replaced by platform checks.
- **Windows Smart App Control** may block unsigned `.exe` files and some pygame-ce DLLs
  (an error once appeared as "criterio di controllo dell'applicazione"). Updating pygame-ce and Windows fixed it.
- The grid's text and layout are plain on purpose; the visual style is for Phase 5.
- Covers: at start only local covers are used, so the window opens at once; missing ones are
  downloaded by `CoverDownloader` (a daemon thread + `queue.Queue`). Each frame `gui.py` reads
  `downloader.finished()` and rebuilds only that tile (`make_tile`); waiting tiles show three
  animated dots (`draw_loading_dots`). Never touch pygame from the worker thread.

## Environment

- Python 3.15, **pygame-ce 2.5.x** (install with `python -m pip install pygame-ce`; plain `pygame` did not install on the owner's machine).
- Development machine: Windows. Repository is local Git, linked to GitHub
  (`gcr620/SgrA-Game-Launcher`).
- Claude works in a cloud copy of the repository, so it cannot run the pygame window on the
  owner's hardware: the owner does the real tests (screen, touch, controller) on Windows.

## Testing

- Test the window by running `gui.py` (or the main entry point) and checking keyboard, mouse,
  touch and controller behaviour: the automatic tests cannot check the real screen and devices.
- When a change touches `tabs.py` or `favorites.py`, check the saved JSON file after the change.
- Automatic tests: `python -m unittest discover -s tests` (keyboard, `layout.py`, `fold_text`, `covers.py`
  with a fake internet, `play_stats.py` with fake Steam files, `game_details.py` with a fake Store).
- A headless run of `gui.run()` with a fake `steam_scanner` and scripted touch/controller events
  was used to check the on-screen keyboard, the responsive layout at the target resolutions and F11
  (and earlier the tab drag). It is not in this repo.

## Git

- Use small, focused commits, one per confirmed change.
- Commit messages are in **English**: a short subject line (max ~70 characters), a blank line,
  then a few lines explaining what changed and why.
- **Workflow with Pull Requests:**
  1. Claude writes the code on its own branch (never directly on `main`), commits and pushes it.
  2. Claude opens a Pull Request towards `main`, with a description in English and the
     branch name, plus short Italian testing steps in chat for the owner.
  3. The owner tests the branch locally (`git fetch origin`, `git switch <branch>`, `python gui.py`,
     then `git switch main`).
  4. If something is wrong, the owner reports it; Claude fixes it on the same branch and the PR updates.
  5. When it works, the owner merges the PR on GitHub and runs `git pull` on `main`.
- Claude updates the roadmap page (the owner's claude.ai artifact "SgrA – Roadmap") whenever
  a task is completed.
- Never commit `games.json`, `favorites.json`, `tabs.json`, `covers/` or `__pycache__/`.

Example:

```
Add drag-and-drop reordering for custom tabs

Custom tabs can now be dragged with mouse or touch to change their order.
A tab becomes a drag only after moving a few pixels, so a simple tap still
opens it. Esc cancels the drag.

Adds move_tab_to() in tabs.py to move a tab to any position.
```
