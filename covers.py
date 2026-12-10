# ------------------------------------------------------------
# covers.py
# Finds or downloads the cover images of the games and keeps them in a folder
# next to this script, so each image is prepared only once.
#
# At start SgrA only uses the covers already on the computer (fast), so the
# window opens at once. The missing covers are downloaded "in the background"
# by CoverDownloader while the window is already open.
# ------------------------------------------------------------

import os
import queue            # a safe "mailbox" to pass results from one thread to another
import shutil           # tools to copy files
import threading        # lets a second worker run at the same time as the window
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


# The high resolution cover (1200x1800), used by the detail page where the cover
# is big: the normal one (600x900) would be enlarged and look blurry there.
HIRES_CACHE_NAME = "library_600x900_2x.jpg"
HIRES_URLS = [
    "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900_2x.jpg",
    "https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_600x900_2x.jpg",
]


def cover_paths(appid):
    """Returns the paths used for a game: its cover file and its "no cover" marker."""
    cover_path = os.path.join(COVERS_FOLDER, appid + ".jpg")
    # A small marker file means: "we already checked, this game has no image online".
    missing_path = os.path.join(COVERS_FOLDER, appid + ".none")
    return cover_path, missing_path


def find_local_cover(appid, steam_folder=None):
    """Returns the cover of a game if it is already on this computer (in our folder
    or in the Steam cache), or None. It never uses the internet, so it is fast."""
    os.makedirs(COVERS_FOLDER, exist_ok=True)   # create the "covers" folder if needed
    cover_path, missing_path = cover_paths(appid)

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

    return None


def needs_download(appid):
    """True if the cover of this game is worth downloading: False when we already
    know that the game has no image online (the marker file exists)."""
    return not os.path.exists(cover_paths(appid)[1])


def download_cover(appid):
    """Downloads the normal cover of a game from the internet and returns its path, or None."""
    cover_path, missing_path = cover_paths(appid)
    return download_image(appid, COVER_URLS, cover_path, missing_path)


def hires_paths(appid):
    """The paths of the high resolution cover of a game and of its "none" marker."""
    return (os.path.join(COVERS_FOLDER, appid + "_2x.jpg"),
            os.path.join(COVERS_FOLDER, appid + "_2x.none"))


def find_local_hires(appid, steam_folder=None):
    """Returns the high resolution cover if it is already on this computer (our folder
    or the Steam cache), or None. Never uses the internet."""
    os.makedirs(COVERS_FOLDER, exist_ok=True)
    hires_path, _missing = hires_paths(appid)
    if os.path.exists(hires_path):
        return hires_path
    if steam_folder is None:
        return None
    game_folder = os.path.join(steam_folder, "appcache", "librarycache", appid)
    for folder, _subfolders, files in os.walk(game_folder):
        if HIRES_CACHE_NAME in files:
            try:
                shutil.copyfile(os.path.join(folder, HIRES_CACHE_NAME), hires_path)
                return hires_path
            except OSError:
                return os.path.join(folder, HIRES_CACHE_NAME)
    return None


def needs_hires_download(appid):
    """False when we already know that the game has no high resolution cover online."""
    return not os.path.exists(hires_paths(appid)[1])


def download_hires(appid):
    """Downloads the high resolution cover of a game and returns its path, or None."""
    hires_path, missing_path = hires_paths(appid)
    return download_image(appid, HIRES_URLS, hires_path, missing_path)


def download_image(appid, url_templates, cover_path, missing_path):
    """Downloads an image of a game, trying the addresses in order, and returns its
    path or None. The file is first written with a temporary name and renamed only
    at the end, so a download stopped half way never leaves a broken image.
    If every address answers "not found", the marker file is written."""
    os.makedirs(COVERS_FOLDER, exist_ok=True)
    temporary_path = cover_path + ".part"

    # True while every address answered "not found" (error 404).
    all_not_found = True

    for url_template in url_templates:
        url = url_template.format(appid=appid)  # put the game number in the address
        try:
            # We introduce ourselves with a name, some servers require it.
            request = urllib.request.Request(url, headers={"User-Agent": "SgrA"})
            # Download the file (timeout=10: give up after 10 seconds).
            with urllib.request.urlopen(request, timeout=10) as response:
                data = response.read()
            # Save the downloaded bytes, then give the file its real name.
            # "wb" = write binary data; os.replace renames in one single step.
            with open(temporary_path, "wb") as f:
                f.write(data)
            os.replace(temporary_path, cover_path)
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


def get_cover_path(appid, steam_folder=None):
    """Returns the cover of a game: from the computer, or downloaded (slow).
    Kept for simple scripts: the window uses find_local_cover + CoverDownloader."""
    local = find_local_cover(appid, steam_folder)
    if local is not None or not needs_download(appid):
        return local
    return download_cover(appid)


def add_covers(games, steam_folder=None):
    """Adds to every game the key "cover": the path of its image on this computer
    (or None). It does NOT download anything, so it is fast.
    Returns the list of the games to download in the background, as pairs
    (position in the list, appid)."""
    to_download = []
    for index, game in enumerate(games):
        game["cover"] = find_local_cover(game["appid"], steam_folder)
        if game["cover"] is None and needs_download(game["appid"]):
            to_download.append((index, game["appid"]))
    return to_download


class CoverDownloader:
    """Downloads missing covers in the background, one after the other, while the
    window keeps working. The window asks finished() at every frame to get the
    covers that are ready.

    A "thread" is a second worker inside the same program: it waits for the
    internet, so the window never has to."""

    def __init__(self, to_download):
        self.to_download = list(to_download)   # pairs (position, appid)
        self.results = queue.Queue()            # the worker puts here (position, path)
        # daemon=True: if SgrA is closed, this worker stops too (it does not keep it open).
        self.thread = threading.Thread(target=self.work, daemon=True)

    def start(self):
        """Starts the worker."""
        self.thread.start()

    def work(self):
        """What the worker does (in the background): download every cover in the list."""
        for position, appid in self.to_download:
            try:
                path = download_cover(appid)
            except Exception:
                path = None   # never let one bad download stop the others
            self.results.put((position, path))

    def finished(self):
        """Returns the covers finished since the last call, as pairs (position, path).
        path is None if the game has no cover. It never waits."""
        ready = []
        while True:
            try:
                ready.append(self.results.get_nowait())
            except queue.Empty:
                return ready

    def done(self):
        """True when the worker has finished the whole list."""
        return not self.thread.is_alive() and self.results.empty()


class RequestWorker:
    """A background worker that runs function(appid) for every request, one at a
    time, without blocking the window. Used for the high resolution covers of the
    detail page. The window calls request(appid) and, at every frame, finished()."""

    def __init__(self, function):
        self.function = function
        self.requests = queue.Queue()
        self.results = queue.Queue()
        self.thread = threading.Thread(target=self.work, daemon=True)   # stops with SgrA
        self.thread.start()

    def request(self, appid):
        """Asks the worker to run the function for this game."""
        self.requests.put(appid)

    def work(self):
        """Waits for requests forever and reports every result."""
        while True:
            appid = self.requests.get()
            try:
                result = self.function(appid)
            except Exception:
                result = None   # never let one bad request stop the worker
            self.results.put((appid, result))

    def finished(self):
        """Returns the results ready since the last call, as (appid, result). Never waits."""
        ready = []
        while True:
            try:
                ready.append(self.results.get_nowait())
            except queue.Empty:
                return ready
