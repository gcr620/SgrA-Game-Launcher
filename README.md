# SgrA

SgrA (short for Sagittarius A, the black hole at the center of the Milky Way) is a
game launcher that gathers the games from several platforms (Steam, Epic Games,
Xbox and more) in one place. Just like the black hole slowly attracted the
celestial bodies that formed the galaxy, SgrA attracts all your games into a
single library, where you can browse them and launch any of them.

It is designed mainly for handheld gaming PCs such as the ROG Ally and similar
devices, with the goal of running on both Windows and Linux (Steam Deck).

## Current status

- Windows, written in Python (pygame-ce)
- Steam: detects the installed games and shows them as a grid of covers
- Works with keyboard, mouse, touch and game controller
- Search (accents ignored), favorites and custom tabs
- On-screen keyboard for touch and controller
- Responsive layout: the same look at 720p, 900p and 1080p on handhelds, starts full screen (F11: window)

## Running SgrA

Install pygame-ce, then start the window:

```
python -m pip install pygame-ce
python gui.py
```

## Using the Steam Controller

Outside Steam, the Steam Controller acts as a keyboard and mouse, so SgrA cannot
see it as a gamepad (for example, its on-screen keyboard does not open). Started
from Steam, Steam Input presents it as a normal controller and every button works.

To add SgrA to Steam as a non-Steam game:

1. In Steam open **Library** → **Add a Game** (bottom left) → **Add a Non-Steam Game…** → **Browse…**
2. Choose your **python.exe** (run `where python` in a terminal to find it).
3. Right-click the new entry → **Properties**:
   - **Start In**: the SgrA folder (the one that contains `gui.py`)
   - **Launch Options**: `gui.py`
   - rename the entry to "SgrA" if you like
4. In **Properties → Controller**, make sure **Steam Input** is enabled.
5. Start SgrA from Steam with **Play**.

SgrA then shows "Controller: Steam Controller" at the top right. Tested with the
Steam Controller (2026) on a ROG Ally.

## Planned features

- Support for Epic Games, GOG, Xbox and other platforms
- A polished UI/UX designed for handhelds
- Options screen (interface size, full screen at start, help bar, vibration...)
- Packaging as an `.exe` (simpler to add to Steam)
- Linux / Steam Deck support
- Direct Steam Controller support without Steam, once pygame-ce moves to SDL3

## License

SgrA is open source software released under the GNU GPLv3.