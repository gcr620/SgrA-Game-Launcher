# ------------------------------------------------------------
# game_details.py
# The information shown in the detail page of a game: the short description
# and the long "About this game" text from the Steam Store (in English for now).
#
# The Store answers in JSON, and the long text is written in HTML (the language
# of web pages): html_to_blocks() turns it into simple blocks of text.
# Every answer is saved in the "details" folder, so the next time it appears at
# once, even without internet. Downloads happen in the background (DetailsLoader).
# ------------------------------------------------------------

import html                 # decodes things like "&amp;" into "&"
import json                 # reads and writes the JSON format
import os
import queue                # a safe "mailbox" between the worker and the window
import threading            # a second worker that waits for the internet
import urllib.request
from html.parser import HTMLParser

# The folder "details" is created next to this script (one file per game).
DETAILS_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "details")

# The public address of the Steam Store with the information of a game.
STORE_URL = "https://store.steampowered.com/api/appdetails?appids={appid}&l={language}"
LANGUAGE = "english"        # the future option "description language" will change this


class BlockMaker(HTMLParser):
    """Reads HTML piece by piece and builds a list of text blocks:
    ("heading", text), ("paragraph", text) and ("bullet", text).
    Images and other decorations are skipped."""

    BREAKS = {"p", "br", "div", "h1", "h2", "h3", "h4", "h5", "li", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)   # "&amp;" becomes "&" automatically
        self.blocks = []
        self.words = []          # the text of the block being read
        self.kind = "paragraph"  # the kind of the block being read

    def finish_block(self):
        """Closes the block being read (if it has some text) and starts a new one."""
        text = " ".join("".join(self.words).split())   # tidy spaces
        if text:
            self.blocks.append((self.kind, text))
        self.words = []
        self.kind = "paragraph"

    def handle_starttag(self, tag, attrs):
        if tag in self.BREAKS:
            self.finish_block()
        if tag in ("h1", "h2", "h3", "h4", "h5"):
            self.kind = "heading"
        elif tag == "li":
            self.kind = "bullet"

    def handle_endtag(self, tag):
        if tag in self.BREAKS:
            self.finish_block()

    def handle_data(self, data):
        self.words.append(data)


def html_to_blocks(text):
    """Turns an HTML text into a list of blocks (see BlockMaker)."""
    maker = BlockMaker()
    maker.feed(text or "")
    maker.close()
    maker.finish_block()
    return maker.blocks


def parse_store_answer(appid, answer):
    """Takes the JSON answer of the Store and returns the details of the game:
    {"short": short description, "about": list of blocks}, or None."""
    entry = answer.get(appid) if isinstance(answer, dict) else None
    if not entry or not entry.get("success") or not isinstance(entry.get("data"), dict):
        return None
    data = entry["data"]
    return {"short": html.unescape(data.get("short_description", "")).strip(),
            "about": html_to_blocks(data.get("about_the_game", ""))}


def saved_path(appid):
    """The file where the details of a game are saved."""
    return os.path.join(DETAILS_FOLDER, appid + ".json")


def load_saved_details(appid):
    """Returns the saved details of a game, or None if they were never downloaded."""
    try:
        with open(saved_path(appid), encoding="utf-8") as file:
            saved = json.load(file)
        # JSON has no tuples: blocks come back as lists, we turn them into tuples again.
        saved["about"] = [tuple(block) for block in saved.get("about", [])]
        return saved
    except (OSError, ValueError, AttributeError):
        return None


def fetch_details(appid):
    """Downloads the details of a game from the Steam Store and saves a copy.
    Returns them, or None (no internet, or the Store has no page for the game)."""
    url = STORE_URL.format(appid=appid, language=LANGUAGE)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "SgrA"})
        with urllib.request.urlopen(request, timeout=10) as response:
            answer = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    details = parse_store_answer(appid, answer)
    if details is not None:
        try:
            os.makedirs(DETAILS_FOLDER, exist_ok=True)
            temporary = saved_path(appid) + ".part"
            with open(temporary, "w", encoding="utf-8") as file:
                json.dump(details, file, ensure_ascii=False)
            os.replace(temporary, saved_path(appid))   # never leaves a half-written file
        except OSError:
            pass   # saving failed: the details are still shown this time
    return details


class DetailsLoader:
    """Downloads game details in the background, one request at a time.
    The window calls request(appid) when a detail page opens, and finished()
    at every frame to get the answers, as pairs (appid, details or None)."""

    def __init__(self):
        self.requests = queue.Queue()   # appids to download
        self.results = queue.Queue()    # (appid, details) ready for the window
        # daemon=True: the worker stops when SgrA is closed.
        self.thread = threading.Thread(target=self.work, daemon=True)
        self.thread.start()

    def request(self, appid):
        """Asks the worker to download the details of a game."""
        self.requests.put(appid)

    def work(self):
        """What the worker does: wait for a request, download, report. Forever."""
        while True:
            appid = self.requests.get()
            try:
                details = fetch_details(appid)
            except Exception:
                details = None   # never let one bad answer stop the worker
            self.results.put((appid, details))

    def finished(self):
        """Returns the answers ready since the last call. It never waits."""
        ready = []
        while True:
            try:
                ready.append(self.results.get_nowait())
            except queue.Empty:
                return ready
