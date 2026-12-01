# ------------------------------------------------------------
# tabs.py
# The custom tabs created by the user: each tab has a name and a list of games.
# They are saved in a small file, so they are still there the next time.
# ------------------------------------------------------------

import os
import json   # read and write JSON files (a simple text format to store data)

# The file tabs.json is placed in the same folder as this script.
TABS_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tabs.json")

MAX_TAB_NAME_LENGTH = 16   # a longer name would not fit in the tab button

# Names that cannot be used, because they are already taken by the fixed tabs.
RESERVED_NAMES = ("all", "favorites")


def load_tabs(file_path=TABS_FILE_PATH):
    """Reads the custom tabs from the file.
    Returns a list. Every item is a "dictionary" like:
    {"name": "Souls", "games": ["steam:1245620", "steam:2622380"]}"""
    if not os.path.exists(file_path):
        return []  # first start: no custom tabs yet

    try:
        with open(file_path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []  # the file is damaged or unreadable: we start from scratch

    tabs = []
    if isinstance(data, list):
        for item in data:
            # We keep only the items that have the shape we expect.
            if (isinstance(item, dict) and isinstance(item.get("name"), str)
                    and isinstance(item.get("games"), list)):
                tabs.append({"name": item["name"],
                             "games": [str(key) for key in item["games"]]})
    return tabs


def save_tabs(tabs, file_path=TABS_FILE_PATH):
    """Writes the custom tabs in the file."""
    with open(file_path, "w", encoding="utf-8") as f:
        # ensure_ascii=False keeps letters like "è" readable in the file.
        json.dump(tabs, f, indent=2, ensure_ascii=False)


def name_error(tabs, name, ignore_index=None):
    """Checks a name. Returns a message that explains the problem,
    or None (nothing) if the name is fine.
    ignore_index is the tab we are renaming: it can keep its own name."""
    name = name.strip()  # strip() removes the spaces at the beginning and at the end

    if not name:
        return "Please type a name."
    if len(name) > MAX_TAB_NAME_LENGTH:
        return "The name is too long."
    if name.lower() in RESERVED_NAMES:
        return "This name is already used."
    for number, tab in enumerate(tabs):
        if number == ignore_index:
            continue  # this is the tab we are renaming: we do not compare it with itself
        if tab["name"].lower() == name.lower():
            return "A tab with this name already exists."
    return None


def default_tab_name(tabs):
    """Proposes a free name: "Tab 1", "Tab 2", ..."""
    number = 1
    while name_error(tabs, "Tab " + str(number)) is not None:
        number += 1
    return "Tab " + str(number)


def create_tab(tabs, name):
    """Adds a new empty tab to the list and saves."""
    tabs.append({"name": name.strip(), "games": []})
    save_tabs(tabs)


def rename_tab(tabs, tab_index, new_name):
    """Gives a new name to a tab and saves."""
    tabs[tab_index]["name"] = new_name.strip()
    save_tabs(tabs)


def move_tab(tabs, tab_index, step):
    """Moves a tab one place to the left (step = -1) or to the right (step = 1)
    and saves. Returns the new place of the tab (the same place if the tab is
    already at the edge and cannot move)."""
    new_index = tab_index + step
    if new_index < 0 or new_index >= len(tabs):
        return tab_index                                      # at the edge: nothing to do
    tabs[tab_index], tabs[new_index] = tabs[new_index], tabs[tab_index]   # swap the two tabs
    save_tabs(tabs)
    return new_index


def move_tab_to(tabs, from_index, to_index):
    """Moves a tab to ANY place of the list (used when the user drags a tab)
    and saves. The tabs in between shift by one place.
    Returns the new place of the tab."""
    to_index = max(0, min(to_index, len(tabs) - 1))   # keep the place inside the list
    if to_index == from_index:
        return from_index                             # same place: nothing to do
    tab = tabs.pop(from_index)                        # take the tab out of the list...
    tabs.insert(to_index, tab)                        # ...and put it in its new place
    save_tabs(tabs)
    return to_index


def delete_tab(tabs, tab_index):
    """Removes a tab from the list and saves.
    The games are not deleted: only the tab (the list of games inside it)."""
    del tabs[tab_index]
    save_tabs(tabs)


def toggle_game(tabs, tab_index, key):
    """Adds the game to the tab, or removes it if it is already there. Then saves.
    Returns True if the game was added, False if it was removed."""
    games = tabs[tab_index]["games"]
    if key in games:
        games.remove(key)
        added = False
    else:
        games.append(key)
        added = True
    save_tabs(tabs)
    return added