# ------------------------------------------------------------
# text_tools.py
# Small helpers to work with text.
# ------------------------------------------------------------

import unicodedata   # standard Python module that knows every letter and its accents


def fold_text(text):
    """Returns a simplified copy of the text, useful to compare names:
    no accents and no uppercase. Example: "Pokémon" -> "pokemon".
    This way a search for "pokemon" also finds "Pokémon"."""
    # "NFKD" splits every accented letter in two parts: the plain letter and
    # its accent (for example "é" becomes "e" + "´").
    decomposed = unicodedata.normalize("NFKD", text)
    # We keep only the parts that are not accents ("combining" marks)...
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    # ...and casefold() turns everything into lowercase (it is a stronger lower()).
    return plain.casefold()
