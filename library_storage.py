# ------------------------------------------------------------
# library_storage.py
# Saves the list of games in a file, so it is not lost when the program closes.
# ------------------------------------------------------------

import os
import json   # read and write JSON files (a simple text format to store data)

# The file games.json is placed in the same folder as this script.
GAMES_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "games.json")


def save_games(games, file_path=GAMES_FILE_PATH):
    """Saves the list of games in a JSON file."""
    # file_path=GAMES_FILE_PATH means: if nobody tells us which file to use,
    # we use the default one defined above.
    # "w" means "write": the file is created (or replaced if it already exists).
    with open(file_path, "w", encoding="utf-8") as f:
        # indent=2 makes the file readable, ensure_ascii=False keeps symbols like ™.
        json.dump(games, f, indent=2, ensure_ascii=False)