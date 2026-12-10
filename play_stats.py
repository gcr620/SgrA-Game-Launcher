# ------------------------------------------------------------
# play_stats.py
# Reads, from the files Steam keeps on this computer, how long each game was
# played and when it was played last. No internet is used.
#
# Steam writes these numbers in Steam/userdata/<user>/config/localconfig.vdf
# when a game (or Steam) is closed, so a game being played right now is
# updated only after it is closed.
# ------------------------------------------------------------

import datetime
import os

# SteamID64 numbers (the long user numbers) start from this value: subtracting
# it gives the short "account id" used as the folder name inside userdata.
STEAMID64_BASE = 76561197960265728

# Month names written by hand, so the text is the same on every computer.
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def parse_vdf(text):
    """Reads a Steam ".vdf" text and returns it as nested dictionaries.
    VDF is made of "key" "value" pairs and "key" { ... } blocks.
    Raises ValueError if the text is broken."""
    tokens = tokenize_vdf(text)
    position = 0

    def read_block():
        # Reads pairs until the closing "}" (or the end of the text).
        nonlocal position
        block = {}
        while position < len(tokens):
            token = tokens[position]
            if token == "}":
                position += 1
                return block
            key = token
            position += 1
            if position >= len(tokens):
                raise ValueError("key without value: " + key)
            if tokens[position] == "{":
                position += 1
                block[key] = read_block()
            else:
                block[key] = tokens[position]
                position += 1
        return block

    result = read_block()
    return result


def tokenize_vdf(text):
    """Splits a VDF text into its pieces: quoted words, "{" and "}"."""
    tokens = []
    index = 0
    while index < len(text):
        char = text[index]
        if char in "{}":
            tokens.append(char)
            index += 1
        elif char == '"':
            # A quoted word: read until the next quote that is not escaped (\").
            index += 1
            word = []
            while index < len(text) and text[index] != '"':
                if text[index] == "\\" and index + 1 < len(text):
                    index += 1               # skip the backslash, keep the next char
                word.append(text[index])
                index += 1
            if index >= len(text):
                raise ValueError("unclosed quote")
            tokens.append("".join(word))
            index += 1
        else:
            index += 1                       # spaces, tabs, new lines: ignored
    # A block that is opened but never closed means the file is broken.
    if tokens.count("{") != tokens.count("}"):
        raise ValueError("unbalanced braces")
    return tokens


def get_ignoring_case(block, key):
    """Returns block[key] without caring about uppercase (Steam writes "apps"
    or "Apps" depending on the version). Returns {} if it is missing."""
    for name, value in block.items():
        if name.lower() == key.lower():
            return value
    return {}


def read_vdf_file(path):
    """Reads and parses a VDF file. Returns {} if it is missing or broken."""
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return parse_vdf(file.read())
    except (OSError, ValueError):
        return {}


def find_user_folder(steam_folder):
    """Returns the userdata folder of the last user who logged in to Steam,
    or None. If loginusers.vdf does not say it, the folder with the newest
    localconfig.vdf is used."""
    userdata = os.path.join(steam_folder, "userdata")
    if not os.path.isdir(userdata):
        return None

    # 1) loginusers.vdf marks the last user with "MostRecent" "1".
    users = get_ignoring_case(read_vdf_file(os.path.join(steam_folder, "config", "loginusers.vdf")),
                              "users")
    for steamid, info in users.items():
        if isinstance(info, dict) and get_ignoring_case(info, "MostRecent") == "1":
            try:
                folder = os.path.join(userdata, str(int(steamid) - STEAMID64_BASE))
            except ValueError:
                continue
            if os.path.isdir(folder):
                return folder

    # 2) Otherwise: the user whose localconfig.vdf was changed last.
    best, best_time = None, -1
    for name in os.listdir(userdata):
        config = os.path.join(userdata, name, "config", "localconfig.vdf")
        if os.path.isfile(config) and os.path.getmtime(config) > best_time:
            best, best_time = os.path.join(userdata, name), os.path.getmtime(config)
    return best


def to_int(value):
    """Turns a text number into an int, or 0 if it is not a number."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def load_play_stats(steam_folder):
    """Returns {appid: {"minutes": minutes played, "last_played": timestamp}}
    for the games of the current Steam user. Returns {} if nothing is found.
    "last_played" is a Unix timestamp (seconds since 1970), 0 = never."""
    if steam_folder is None:
        return {}
    user_folder = find_user_folder(steam_folder)
    if user_folder is None:
        return {}

    config = read_vdf_file(os.path.join(user_folder, "config", "localconfig.vdf"))
    # The path inside the file: UserLocalConfigStore > Software > Valve > Steam > apps
    apps = config
    for key in ("UserLocalConfigStore", "Software", "Valve", "Steam", "apps"):
        apps = get_ignoring_case(apps, key)
        if not isinstance(apps, dict):
            return {}

    stats = {}
    for appid, info in apps.items():
        if isinstance(info, dict):
            stats[appid] = {"minutes": to_int(get_ignoring_case(info, "Playtime")),
                            "last_played": to_int(get_ignoring_case(info, "LastPlayed"))}
    return stats


def format_playtime(minutes):
    """Turns minutes into a short text: "45 min played", "2.5 h played", "124 h played"."""
    if minutes <= 0:
        return "Never played"
    if minutes < 60:
        return str(minutes) + " min played"
    hours = minutes / 60
    if hours < 10:
        # One decimal for small numbers ("2.5 h"), without a useless ".0".
        return ("%.1f" % hours).rstrip("0").rstrip(".") + " h played"
    return str(round(hours)) + " h played"


def format_last_played(timestamp, now=None):
    """Turns the last played time into a short text: "Last played today",
    "yesterday", "3 days ago", or the date for old ones. "" if never played."""
    if timestamp <= 0:
        return ""
    now = now or datetime.datetime.now()
    played = datetime.datetime.fromtimestamp(timestamp)
    days = (now.date() - played.date()).days     # whole calendar days in between
    if days <= 0:
        return "Last played today"
    if days == 1:
        return "Last played yesterday"
    if days < 30:
        return "Last played " + str(days) + " days ago"
    return "Last played " + str(played.day) + " " + MONTHS[played.month - 1] + " " + str(played.year)
