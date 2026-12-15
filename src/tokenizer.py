"""Turns text into a list of lowercase words. Used for every field we index."""
import re

# compiled once so the patterns are not rebuilt for every call
_URL = re.compile(r"https?://\S+|www\.\S+")
_APOSTROPHE = re.compile(r"['\u2019`]")
_TOKEN = re.compile(r"[a-z0-9]+")
MAX_WORD_LEN = 30  # longer tokens are junk (hashes, glued strings)

# the four parts of a question we index; forward_index stores counts in this order
FIELDS = ("title", "tags", "body", "answers")


def tokenize(text):
    """'Water-Heater 240V' -> ['water', 'heater', '240v'].
    Lowercase only: no stop-word removal and no stemming."""
    if not text:
        return []
    text = _URL.sub(" ", text.lower())      # links are noise, replace with a space
    text = _APOSTROPHE.sub("", text)        # "it's" -> "its" instead of "it", "s"
    return [t for t in _TOKEN.findall(text) if len(t) <= MAX_WORD_LEN]


def doc_tokens(doc):
    """Split one question record into a word list per field.
    The images and links fields are display-only, so they are never read here."""
    answers_text = " ".join(a.get("text", "") for a in doc.get("answers", []))
    return {
        "title": tokenize(doc.get("title", "")),
        "tags": tokenize(" ".join(doc.get("tags", []))),
        "body": tokenize(doc.get("body", "")),
        "answers": tokenize(answers_text),   # all answers are treated as one field
    }
