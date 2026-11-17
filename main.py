# ------------------------------------------------------------
# main.py
# The main program: it uses the other files to find, save and launch games.
# ------------------------------------------------------------

# "from ... import ..." lets us use the functions written in our other files.
# The files must be in the same folder as this one.
from steam_scanner import scan_steam_games, launch_steam_game
from library_storage import save_games, GAMES_FILE_PATH


def launch_game(game):
    """Launches a game using the right method for its platform."""
    if game["platform"] == "steam":
        launch_steam_game(game["appid"])
    else:
        # This will be useful when we add Epic, Xbox and the others.
        print("Unknown platform:", game["platform"])


def show_menu(games):
    """Shows a numbered list of games and launches the one chosen by the user."""
    # "while True" repeats forever, until we stop it with "break".
    while True:
        print()
        print("=== GAMELIBRARY ===")

        # enumerate() gives us each game together with a counter (starting from 1).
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
            break  # exit from the "while" loop
        elif 1 <= number <= len(games):
            # The list starts counting from 0, so we subtract 1.
            game = games[number - 1]
            print("Launching", game["name"], "...")
            launch_game(game)
        else:
            print("That number is not in the list.")


def main():
    """The starting point of the program."""
    games = scan_steam_games()

    if not games:
        print("No games found. Is Steam installed?")
        return  # stop here

    # Sort the games alphabetically (ignoring uppercase/lowercase).
    games = sorted(games, key=lambda game: game["name"].lower())

    save_games(games)
    print("Saved", len(games), "games in:", GAMES_FILE_PATH)

    show_menu(games)


# This line means: "run main() only if this file is started directly".
# It lets other files (like the future graphical window) import our functions
# without starting the text menu by mistake.
if __name__ == "__main__":
    main()