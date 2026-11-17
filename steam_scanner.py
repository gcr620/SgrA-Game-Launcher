# ------------------------------------------------------------
# steam_scanner.py
# Everything related to Steam: finding the installed games and launching them.
# ------------------------------------------------------------

import os        # work with files and folders
import re        # search for patterns inside text
import winreg    # read the Windows registry (where Windows stores settings)

# Default folder where Steam is usually installed (used only as a backup plan).
DEFAULT_STEAM_FOLDER = r"C:\Program Files (x86)\Steam"

# Technical Steam "tools" that look like games but are not: we hide them.
IGNORED_APPIDS = {"228980"}  # 228980 = Steamworks Common Redistributables


def find_steam_folder():
    """Returns the folder where Steam is installed, or None if not found."""
    try:
        # Windows remembers where Steam is installed in its registry.
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam_path, _ = winreg.QueryValueEx(key, "SteamPath")
        # normpath() cleans the path so it uses the Windows style (with "\").
        return os.path.normpath(steam_path)
    except OSError:
        # Backup plan: check the default folder.
        if os.path.exists(DEFAULT_STEAM_FOLDER):
            return DEFAULT_STEAM_FOLDER
        return None


def find_library_folders(steam_folder):
    """Returns the list of folders where Steam keeps games (there may be several disks)."""
    libraries = [steam_folder]

    # Steam writes the extra game folders in this file:
    list_file = os.path.join(steam_folder, "steamapps", "libraryfolders.vdf")

    if os.path.exists(list_file):
        with open(list_file, encoding="utf-8") as f:
            content = f.read()

        # Look for every line like:  "path"   "D:\\SteamLibrary"
        for path in re.findall(r'"path"\s+"([^"]+)"', content):
            # In the file each "\" is written twice ("\\"): we turn it back into one.
            path = os.path.normpath(path.replace("\\\\", "\\"))

            # Add the path only if we do not already have it.
            known = [p.lower() for p in libraries]
            if path.lower() not in known:
                libraries.append(path)

    return libraries


def read_installed_games(library_folders):
    """Reads the 'appmanifest' files and returns a list of games (name + appid)."""
    games = []

    for library in library_folders:
        steamapps = os.path.join(library, "steamapps")

        if not os.path.isdir(steamapps):
            continue

        for file_name in os.listdir(steamapps):
            # We are only interested in files named appmanifest_XXXX.acf
            if file_name.startswith("appmanifest_") and file_name.endswith(".acf"):
                full_path = os.path.join(steamapps, file_name)

                with open(full_path, encoding="utf-8", errors="ignore") as f:
                    content = f.read()

                # Search the game number and the game name inside the text.
                appid = re.search(r'"appid"\s+"(\d+)"', content)
                name = re.search(r'"name"\s+"([^"]*)"', content)

                if appid and name and appid.group(1) not in IGNORED_APPIDS:
                    games.append({"appid": appid.group(1), "name": name.group(1)})

    return games


def scan_steam_games():
    """Does the whole job in one step: returns the list of installed Steam games.
    Returns an empty list if Steam is not installed."""
    steam_folder = find_steam_folder()
    if steam_folder is None:
        return []

    libraries = find_library_folders(steam_folder)
    games = read_installed_games(libraries)

    # We note the platform of every game. Today only "steam", but when we add
    # Epic, Xbox and the others, this will tell us where each game comes from.
    for game in games:
        game["platform"] = "steam"

    return games


def launch_steam_game(appid):
    """Asks Steam to start the game with the given appid."""
    # The f before the quotes lets us put the value of "appid" inside the text.
    # os.startfile() opens that address, and Windows hands it over to Steam.
    os.startfile(f"steam://rungameid/{appid}")