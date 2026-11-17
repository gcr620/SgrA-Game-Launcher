# ------------------------------------------------------------
# steam_games.py
# Finds the games installed through Steam and prints their names.
# ------------------------------------------------------------

# Tools that Python already has:
import json      # read and write JSON files (a simple text format to store data)
import os        # work with files and folders
import re        # "regular expressions": search for patterns inside text
import winreg    # read the Windows registry (where Windows stores settings)

# Default folder where Steam is usually installed (used only as a backup plan).
DEFAULT_STEAM_FOLDER = r"C:\Program Files (x86)\Steam"

# Steam also installs some technical "tools" that look like games but are not.
# We list their numbers here so we can hide them.
IGNORED_APPIDS = {"228980"}  # 228980 = Steamworks Common Redistributables


# A "function" is a named block of code that does one job.
# We can reuse it later just by writing its name.
def find_steam_folder():
    """Returns the folder where Steam is installed, or None if not found."""
    try:
        # Windows remembers where Steam is installed in its registry.
        # We open the Steam entry and read the value called "SteamPath".
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam_path, _ = winreg.QueryValueEx(key, "SteamPath")
        # normpath() cleans the path so it uses the Windows style (with "\").
        return os.path.normpath(steam_path)
    except OSError:
        # If the registry entry does not exist, we end up here.
        # Backup plan: check the default folder.
        if os.path.exists(DEFAULT_STEAM_FOLDER):
            return DEFAULT_STEAM_FOLDER
        # Steam was not found anywhere.
        return None


def find_library_folders(steam_folder):
    """Returns the list of folders where Steam keeps games (there may be several disks)."""
    # We start the list with the main Steam folder.
    libraries = [steam_folder]

    # Steam writes the extra game folders in this file:
    list_file = os.path.join(steam_folder, "steamapps", "libraryfolders.vdf")

    if os.path.exists(list_file):
        # Open the file and read all its text.
        with open(list_file, encoding="utf-8") as f:
            content = f.read()

        # Look for every line like:  "path"   "D:\\SteamLibrary"
        # findall() gives back all the paths it finds.
        for path in re.findall(r'"path"\s+"([^"]+)"', content):
            # In the file each "\" is written twice ("\\"): we turn it back into one.
            path = os.path.normpath(path.replace("\\\\", "\\"))

            # Add the path only if we do not already have it
            # (.lower() ignores uppercase/lowercase differences).
            known = [p.lower() for p in libraries]
            if path.lower() not in known:
                libraries.append(path)

    return libraries


def read_installed_games(library_folders):
    """Reads the 'appmanifest' files and returns a list of games (name + appid)."""
    games = []  # an empty list: we will fill it with the games we find

    # A "for" loop repeats the same steps for every item in a list.
    # Here: repeat for every Steam library folder.
    for library in library_folders:
        steamapps = os.path.join(library, "steamapps")

        # If this folder does not exist, skip to the next library.
        if not os.path.isdir(steamapps):
            continue

        # Look at every file inside the "steamapps" folder.
        for file_name in os.listdir(steamapps):
            # We are only interested in files named appmanifest_XXXX.acf
            if file_name.startswith("appmanifest_") and file_name.endswith(".acf"):
                full_path = os.path.join(steamapps, file_name)

                # Read the text inside the file.
                with open(full_path, encoding="utf-8", errors="ignore") as f:
                    content = f.read()

                # Search the game number and the game name inside the text.
                appid = re.search(r'"appid"\s+"(\d+)"', content)
                name = re.search(r'"name"\s+"([^"]*)"', content)

                # If we found both, and it is not an ignored tool, save the game.
                if appid and name and appid.group(1) not in IGNORED_APPIDS:
                    games.append({"appid": appid.group(1), "name": name.group(1)})

    return games


# ------------------------------------------------------------
# New functions: save the games, launch a game, show the menu
# ------------------------------------------------------------

# Where to save the list of games: a file called games.json, placed in the
# same folder as this script. (__file__ is the path of the script itself.)
GAMES_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "games.json")


def save_games(games, file_path):
    """Saves the list of games in a JSON file."""
    # "w" means "write": the file is created (or replaced if it already exists).
    with open(file_path, "w", encoding="utf-8") as f:
        # json.dump() writes the list inside the file.
        # indent=2 makes it nicely readable, ensure_ascii=False keeps symbols like ™.
        json.dump(games, f, indent=2, ensure_ascii=False)


def launch_steam_game(appid):
    """Asks Steam to start the game with the given appid."""
    # The f before the quotes lets us put the value of "appid" inside the text,
    # where we wrote {appid}. Example: steam://rungameid/1245620
    # os.startfile() opens that address, and Windows hands it over to Steam.
    os.startfile(f"steam://rungameid/{appid}")


def show_menu(games):
    """Shows a numbered list of games and launches the one chosen by the user."""
    # "while True" repeats forever, until we stop it with "break".
    while True:
        print()  # an empty line, just for spacing
        print("=== GAMELIBRARY ===")

        # enumerate() gives us each game together with a counter.
        # start=1 makes the counter begin from 1 instead of 0.
        for number, game in enumerate(games, start=1):
            print(number, "-", game["name"], "[" + game["platform"] + "]")

        # input() waits for the user to type something and press Enter.
        choice = input("Type the number of the game to launch (0 = exit): ")

        # isdigit() checks that the text contains only digits (no letters).
        if not choice.isdigit():
            print("Please type a number.")
            continue  # go back to the start of the "while" loop

        number = int(choice)  # turn the text "3" into the real number 3

        if number == 0:
            print("Bye!")
            break  # exit from the "while" loop, the program ends
        elif 1 <= number <= len(games):
            # The list starts counting from 0, so we subtract 1.
            game = games[number - 1]
            print("Launching", game["name"], "...")
            launch_steam_game(game["appid"])
        else:
            print("That number is not in the list.")


# ------------------------------------------------------------
# From here the program really starts: it uses the functions above.
# ------------------------------------------------------------
steam_folder = find_steam_folder()

if steam_folder is None:
    print("Steam was not found on this computer.")
else:
    libraries = find_library_folders(steam_folder)
    games = read_installed_games(libraries)

    # Sort the games alphabetically (ignoring uppercase/lowercase).
    games = sorted(games, key=lambda game: game["name"].lower())

    # We note the platform of every game. Today only "steam", but when we add
    # Epic, Xbox and the others, this will tell us where each game comes from.
    for game in games:
        game["platform"] = "steam"

    save_games(games, GAMES_FILE_PATH)
    print("Saved", len(games), "games in:", GAMES_FILE_PATH)

    show_menu(games)