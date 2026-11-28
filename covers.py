# ------------------------------------------------------------
# covers.py
# Finds or downloads the cover images of the games and keeps them in a folder
# next to this script, so each image is prepared only once.
# ------------------------------------------------------------

import os
import shutil           # tools to copy files
import urllib.request   # tools to download files from the internet
import urllib.error     # the errors that can happen while downloading

# The folder "covers" is created next to this script.
COVERS_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "covers")

# The names Steam gives to the vertical cover inside its own cache folder.
# We look for them in this order (best first).
STEAM_CACHE_NAMES = ["library_600x900_2x.jpg", "library_600x900.jpg", "library_capsule.jpg"]

# Addresses where Steam keeps the images on the internet. {appid} is replaced by
# the game number. We try them in order and stop at the first one that works:
# the first two are the vertical covers, the last two are the wide "header" images.
COVER_URLS = [
    "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900.jpg",
    "https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_600x900.jpg",
    "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg",
    "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg",
]


def find_in_steam_cache(appid, steam_folder):
    """Looks for the vertical cover inside the cache of the Steam program.
    Returns the path of the file, or None if it is not there."""
    if steam_folder is None:
        return None

    cache_folder = os.path.join(steam_folder, "appcache", "librarycache")

    # Old Steam versions: the file is directly inside the cache folder.
    old_style = os.path.join(cache_folder, appid + "_library_600x900.jpg")
    if os.path.isfile(old_style):
        return old_style

    # New Steam versions: every game has its own folder, with sub-folders inside.
    game_folder = os.path.join(cache_folder, appid)
    if not os.path.isdir(game_folder):
        return None

    # We look for the best name first. os.walk() visits the folder of the game
    # and all the folders inside it, one after the other.
    for wanted_name in STEAM_CACHE_NAMES:
        for folder, _subfolders, files in os.walk(game_folder):
            if wanted_name in files:
                return os.path.join(folder, wanted_name)

    return None


def get_cover_path(appid, steam_folder=None):
    """Returns the path of the cover image of a game.
    It looks in our folder, then in the Steam cache, and only at the end
    it downloads the image. Returns None if the game has no image."""
    # Create the "covers" folder if it does not exist yet.
    os.makedirs(COVERS_FOLDER, exist_ok=True)

    cover_path = os.path.join(COVERS_FOLDER, appid + ".jpg")
    # A small marker file means: "we already checked, this game has no image".
    missing_path = os.path.join(COVERS_FOLDER, appid + ".none")

    # 1) We already have the image in our folder: nothing to do.
    if os.path.exists(cover_path):
        return cover_path

    # 2) Steam already has the image on this computer: we copy it.
    local_cover = find_in_steam_cache(appid, steam_folder)
    if local_cover is not None:
        try:
            shutil.copyfile(local_cover, cover_path)
        except OSError:
            return local_cover  # the copy failed: we use the Steam file directly

        # If an old "no cover" marker exists, we delete it: now we have a cover.
        if os.path.exists(missing_path):
            os.remove(missing_path)
        return cover_path

    # 3) We already checked the internet and there is no image.
    if os.path.exists(missing_path):
        return None

    # 4) Last chance: download the image from the internet.
    # True while every address answered "not found" (error 404).
    all_not_found = True

    for url_template in COVER_URLS:
        url = url_template.format(appid=appid)  # put the game number in the address
        try:
            # We introduce ourselves with a name, some servers require it.
            request = urllib.request.Request(url, headers={"User-Agent": "SgrA"})
            # Download the file (timeout=10: give up after 10 seconds).
            with urllib.request.urlopen(request, timeout=10) as response:
                data = response.read()
            # Save the downloaded bytes in a file. "wb" = write binary data.
            with open(cover_path, "wb") as f:
                f.write(data)
            return cover_path
        except urllib.error.HTTPError as error:
            # The server answered with an error. 404 means "this image does not exist".
            if error.code != 404:
                all_not_found = False
        except OSError:
            # Other problems (for example no internet): we will retry next time.
            all_not_found = False

    # Every address said "not found": remember it, so we do not retry every time.
    if all_not_found:
        with open(missing_path, "w") as f:
            f.write("no cover")

    return None


def add_covers(games, steam_folder=None):
    """Adds to every game the key "cover": the path of its image (or None)."""
    total = len(games)
    for number, game in enumerate(games, start=1):
        # This line shows the progress in the terminal.
        print("Covers:", number, "/", total, "-", game["name"])
        game["cover"] = get_cover_path(game["appid"], steam_folder)