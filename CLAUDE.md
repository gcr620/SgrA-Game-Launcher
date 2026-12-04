# SgrA Game Launcher

SgrA (short for Sagittarius A*, the black hole at the center of the Milky Way) is a game
launcher that gathers games from different platforms (Steam, Xbox, Epic, etc.) in one place,
the way a black hole pulls in celestial bodies. Always use the name "SgrA" in code and UI.

## Target devices and platforms
- Designed first of all for handheld PCs (ROG Ally and similar, Steam Deck).
- Must also work on desktop with mouse and keyboard, and with touch screens.
- Must run on both **Windows** and **Linux** (Steam Deck / SteamOS). Avoid Windows-only
  code; when it's unavoidable, add a Linux path too (e.g. different Steam install folders).
- Every UI feature must be usable with: controller, keyboard, mouse and touch.

## Tech stack
- Python 3.15 (developed on Windows).
- **pygame-ce** for the GUI (installed as `pygame-ce`, imported as `import pygame`).
  Do not suggest installing the regular `pygame` package.
- Data is saved in JSON files: `games.json`, `favorites.json`, custom tabs data.

## Project structure
- `main.py` – entry point.
- `steam_scanner.py` – finds installed Steam games (and cover images from the local Steam cache).
- `library_storage.py` – saves and loads the game library and user data.
- `gui.py` – pygame interface: game grid, search, favorites, custom tabs, edit mode,
  tab drag & drop, controller navigation (LB/RB switch tabs, X opens the side panel).

## Current status and roadmap
- Done: Steam scanning, launching games, covers, search, favorites, custom tabs
  (create / rename / delete / reorder / drag with animation), text input with key repeat and cursor.
- Next: on-screen keyboard.
- Later: Epic Games and other platforms; recognizing the Steam Controller as a gamepad
  (today it acts as a keyboard); UI/UX polish.

## License
This project is open source under the **GNU GPLv3** license. Any dependency or copied code
must be compatible with GPLv3.