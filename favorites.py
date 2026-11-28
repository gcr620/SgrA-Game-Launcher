# ------------------------------------------------------------
# favorites.py
# Remembers which games are marked as favorites, in a small file.
# ------------------------------------------------------------

import os
import json   # read and write JSON files (a simple text format to store data)

# The file favorites.json is placed in the same folder as this script.
FAVORITES_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "favorites.json")


def game_key(game):
    """Returns a unique name for a game, like "steam:1245620".
    We use the platform too, because in the future two platforms
    could have games with the same number."""
    return game["platform"] + ":" + game["appid"]


def load_favorites(file_path=FAVORITES_FILE_PATH):
    """Reads the favorites from the file.
    Returns a "set": a collection of unique items (no duplicates)."""
    if not os.path.exists(file_path):
        return set()  # first start: no favorites yet

    try:
        with open(file_path, encoding="utf-8") as f:
            return set(json.load(f))
    except (OSError, ValueError, TypeError):
        # The file is damaged or unreadable: we start from an empty list
        # instead of crashing.
        return set()


def save_favorites(favorites, file_path=FAVORITES_FILE_PATH):
    """Writes the favorites in the file."""
    with open(file_path, "w", encoding="utf-8") as f:
        # sorted() puts them in order, so the file stays tidy.
        json.dump(sorted(favorites), f, indent=2)


def toggle_favorite(favorites, game):
    """If the game is a favorite it removes it, otherwise it adds it. Then saves."""
    key = game_key(game)
    if key in favorites:
        favorites.remove(key)
    else:
        favorites.add(key)
    save_favorites(favorites)