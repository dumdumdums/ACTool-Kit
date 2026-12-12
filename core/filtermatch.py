"""The one matching rule of the Explorer's filter box and the Library's. No Qt: both panes call it, on a thread of their own (`core/explorer.py`).

**Every word typed must match, in any order** ("dark mono" finds Dark Monolith), each word tried against:

- **the number**, however it is written. A number shown in hex (a landblock's "0x0058", an outdoor spawn's,
  a model's "0x02000001") is found by 58, 0058 and 0x0058 alike (the word read as hex, "0x" or not); a
  number shown in decimal (a WCID, a spell's id, a recipe's) by 33060, or by 0x8124 written as hex. A word
  that is part of the number's own text ("3306" in 33060, "1d8" in 0x01D8) matches too, as the filter always
  did;
- **the name**, and **the words under it** (a Base ACE weenie's class name, what a generator spawns), any case;
  a word written with "0x" also without it in the name (a project's outdoor spawns file "0058.sql" by 0x0058);
- **the folder's own words**: the top folder's title and the folders the row stands in, so "outdoor" finds
  every outdoor spawn, "spell" every spell, "treasure" every treasure table, "wielded" every wielded table.

**Best first** (`rank`): 0 a word that is exactly the number, 1 a name starting with what was typed (the
words as typed, one space between), 2 the rest; `find` keeps the order rows were given in within a rank.

**Speed** (the shipped Base ACE library holds 43,916 weenies, 35,634 outdoor spawns and 6,266 spells): a row
is made into one lower-case haystack once per search, a folder's words once per folder, and the number words
of what was typed are worked out once; `stop()` is asked every 2,048 rows so a search overtaken by newer
words ends early.
"""

HEX_PREFIX = "0x"
STOP_EVERY = 2048
SPAN = 1 << 32                         # a match kept as rank × SPAN + its index: one plain number


def words_of(text):
    """The words typed, lower case, in order."""
    return [w for w in str(text or "").lower().split() if w]


def _value(word, hexed):
    """What `word` is as a number in a hex-shown kind (`hexed`) or a decimal one; None if it is not one."""
    w = word[2:] if word.startswith(HEX_PREFIX) else word
    if not w:
        return None
    try:
        if hexed or word.startswith(HEX_PREFIX):
            return int(w, 16)
        return int(w, 10)
    except ValueError:
        return None


def number_of(number):
    """(the number's value or None, its text lower case without "0x", whether it is shown in hex)."""
    if isinstance(number, int):
        return number, str(number), False
    text = str(number or "").strip().lower()
    if text.startswith(HEX_PREFIX):
        try:
            return int(text[2:], 16), text[2:], True
        except ValueError:
            return None, text[2:], True
    try:
        return int(text, 10), text, False
    except ValueError:
        return None, text, False


class Typed:
    """What was typed, worked out once for a whole search: its words, the phrase, each word's value as a
    hex number and as a decimal one, and each word as it is looked for in a number's text."""

    def __init__(self, text):
        self.words = words_of(text)
        self.phrase = " ".join(self.words)
        self.as_hex = [_value(w, True) for w in self.words]
        self.as_dec = [_value(w, False) for w in self.words]
        self.in_number = [w[2:] if w.startswith(HEX_PREFIX) else w for w in self.words]

    def __bool__(self):
        return bool(self.words)


def rank(typed, name, number, under="", folder=""):
    """How well a row matches what was typed (`Typed`, or the text): None when some word matches nothing,
    else 0 (a word is exactly its number), 1 (its name starts with what was typed) or 2. `under` is the
    words under the row (a class name, what it spawns), `folder` its folder's own words."""
    if not isinstance(typed, Typed):
        typed = Typed(typed)
    if not typed:
        return None
    value, text, hexed = number_of(number)
    name_l = str(name or "").lower()
    hay = f"{name_l}\n{str(under or '').lower()}"
    folder_l = str(folder or "").lower()
    exact = False
    for i, w in enumerate(typed.words):
        v = typed.as_hex[i] if hexed else typed.as_dec[i]
        if value is not None and v == value:
            exact = True
            continue
        if text and typed.in_number[i] and typed.in_number[i] in text:
            continue
        if w in hay or w in folder_l:
            continue
        if typed.in_number[i] != w and typed.in_number[i] and typed.in_number[i] in name_l:
            continue                       # "0x0058" finds a file named 0058 (a project's outdoor spawns)
        return None
    if exact:
        return 0
    return 1 if name_l.startswith(typed.phrase) else 2


def _keys(text, rows, stop):
    """rank × SPAN + i of each row matching, sorted; None when stopped. Plain numbers, not pairs: a search of
    100,000 rows keeps nothing the cycle collector has to look through (`core/gcwindow.py`: a full collection on
    the window's thread was what paused it, 0.3 s, when every match was a tuple)."""
    typed = Typed(text)
    if not typed:
        return []
    out = []
    for i, (name, number, under, folder) in enumerate(rows):
        if not i % STOP_EVERY and stop():
            return None
        r = rank(typed, name, number, under, folder)
        if r is not None:
            out.append(r * SPAN + i)
    out.sort()
    return out


def order(text, rows, stop=lambda: False):
    """[i] of the rows matching `text`, best first, each rank in the order given; `rows` may be a generator
    of (name, number, under, folder) as `rank` takes them, made one at a time. None when stopped."""
    got = _keys(text, rows, stop)
    return None if got is None else [k % SPAN for k in got]


def find(text, rows, stop=lambda: False):
    """[(rank, i)] of the rows matching `text`, best first, each rank in the order given (`order`, with
    the ranks). None when stopped."""
    got = _keys(text, rows, stop)
    return None if got is None else [divmod(k, SPAN) for k in got]
