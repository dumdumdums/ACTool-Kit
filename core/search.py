"""Searching a labelled list the way a person types.

Qt's own completer matches a prefix, which is no help at all against a list of
"307  DamageRating": nothing you would type is at the front of it. `MatchContains`
fixes the prefix problem but not the spelling one - "damage rating" still does not
find "DamageRating", and that is exactly how a person types it.

So matching normalises both sides to letters and digits, then requires every
whitespace-separated word of the query to appear somewhere. Ranking puts whole-name
matches first and initials ("dr") last, and ties keep the list's own order, which is
ascending property id.

A list of properties is the exception: there the matches keep the list's own order,
property number, whatever matched better (`ordered`; a tester's note 21, of "dea" on
the Int tab giving 139, 194, 43, 231, 232: "should probably stay numerical"). The
same rows match; only their order differs.

In `core` rather than `panels/` because every panel that offers a list - properties,
values, icons, spells - has the same problem.
"""
import re

from PySide6.QtCore import QEvent, QObject, QStringListModel, Qt, QTimer
from PySide6.QtWidgets import QComboBox, QCompleter

_NOISE = re.compile(r"[^0-9a-z]+")
# Longest-first so a run of capitals ("PK", "ACID") stays one word rather than
# becoming one word per letter.
_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z][a-z0-9]*|[a-z]+|[0-9]+")
_LEADING_ID = re.compile(r"\s*-?\d+\s+(.*)$", re.S)

LIMIT = 300          # rows the popup will show; beyond that the query is too broad


def norm(text):
    """Letters and digits only, lowercased - so "Damage Rating" == "DamageRating"."""
    return _NOISE.sub("", str(text).lower())


def words(text):
    """CamelCase and digit runs split into their parts."""
    return _WORD.findall(str(text))


def initials(text):
    """"DamageRating" -> "dr". Digit runs are skipped: they are ids, not words."""
    return "".join(w[0].lower() for w in words(text) if w[0].isalpha())


def tail(label):
    """A label without its leading id: "307  DamageRating" -> "DamageRating"."""
    m = _LEADING_ID.match(str(label))
    return m.group(1) if m else str(label)


def score(query, label):
    """How well a label matches, lower being better, or None for no match.

    0  the whole query starts the label or its name
    1  the query starts one of the label's words
    2  the query appears anywhere
    3  every word of the query appears somewhere, in any order
    4  the query is the label's initials
    """
    q = norm(query)
    if not q:
        return 0
    text = str(label)
    n = norm(text)
    if n.startswith(q) or norm(tail(text)).startswith(q):
        return 0
    if any(w.lower().startswith(q) for w in words(text)):
        return 1
    if q in n:
        return 2
    parts = [norm(p) for p in str(query).split()]
    parts = [p for p in parts if p]
    if len(parts) > 1 and all(p in n for p in parts):
        return 3
    # Initials only for a short single word, or "cd" would drag in half the list by
    # coincidence rather than by intent.
    if len(q) <= 5 and len(parts) <= 1 and q in initials(text):
        return 4
    return None


def _forms(label):
    """What `score` works out about a label, worked out once.

    (whole label, label without its id, " word word word", initials), all
    normalised. The words are kept as one string with a space before each rather
    than a list: a query, once normalised, holds only letters and digits, so " "+q
    occurs in that string exactly when q starts one of the words - the test `score`
    makes - and is faster to test than a list, and over 50,334 labels holds 15.9 MB
    where a list held 26.6 MB.
    """
    text = str(label)
    ws = words(text)
    return (norm(text), norm(tail(text)),
            "".join(" " + w.lower() for w in ws),
            "".join(w[0].lower() for w in ws if w[0].isalpha()))


class Haystack:
    """A list of labels with their normalised forms worked out once.

    `score` normalises the label it is given every time it is called - a regex
    substitution and two findalls per label per keystroke. Against a few hundred
    rows nobody notices; against 50,334 labels - a folder the size of the author's -
    it is a quarter of a second per keypress: 247 ms, against 14 ms from here.

    Working the forms out costs about one such keystroke (201 ms for those 50,334),
    so whoever holds a Haystack builds it when it is first searched, keeps it while
    its labels stay the same, and throws it away when they change.

    The forms are the same ones `score` works out, so the ranking is identical;
    they are just not recomputed. A test checks that against the whole list rather
    than taking it on trust.
    """

    def __init__(self, labels):
        self.labels = list(labels)
        self._rows = [_forms(label) for label in self.labels]

    def __len__(self):
        return len(self.labels)

    def score_at(self, index, q, parts):
        """`score` for one row, from the forms worked out in __init__."""
        if not q:
            return 0
        whole, name, ws, inits = self._rows[index]
        if whole.startswith(q) or name.startswith(q):
            return 0
        if " " + q in ws:
            return 1
        if q in whole:
            return 2
        if len(parts) > 1 and all(p in whole for p in parts):
            return 3
        if len(q) <= 5 and len(parts) <= 1 and q in inits:
            return 4
        return None

    def search(self, query, limit=None, ordered=False):
        """[(index, label)] matching, best first and ties in the list's own order - or,
        `ordered`, every match in the list's own order."""
        q = norm(query)
        parts = [p for p in (norm(p) for p in str(query).split()) if p]
        hits = []
        for i in range(len(self._rows)):
            s = self.score_at(i, q, parts)
            if s is not None:
                hits.append((s, i))
        hits.sort(key=(lambda h: h[1]) if ordered else (lambda h: (h[0], h[1])))
        if limit:
            hits = hits[:limit]
        return [(i, self.labels[i]) for _s, i in hits]

    def matching(self, query):
        """The set of indexes that match - for showing and hiding rows in place."""
        q = norm(query)
        parts = [p for p in (norm(p) for p in str(query).split()) if p]
        return {i for i in range(len(self._rows))
                if self.score_at(i, q, parts) is not None}


def search(query, labels, limit=None):
    """[(index, label)] matching, best first; ties keep the list's own order."""
    hits = []
    for i, label in enumerate(labels):
        s = score(query, label)
        if s is not None:
            hits.append((s, i, label))
    hits.sort(key=lambda h: (h[0], h[1]))
    if limit:
        hits = hits[:limit]
    return [(i, label) for _s, i, label in hits]


def best(query, labels):
    """The one index a query unambiguously means, or None.

    Unambiguous means exactly one match, or a match whose name the query spells out
    in full. Anything else is a question for the user, not a guess: adding the wrong
    property quietly is worse than being asked which one.
    """
    hits = search(query, labels)
    if not hits:
        return None
    if len(hits) == 1:
        return hits[0][0]
    q = norm(query)
    for i, label in hits:
        if q == norm(label) or q == norm(tail(label)):
            return i
    return None


class SearchCompleter(QCompleter):
    """A completer that filters by `search` instead of by prefix.

    Qt has no hook for "filter differently", so this uses the documented one: the
    completer is told its prefix is always empty and shows the whole model, and
    `splitPath` - which Qt calls on every keystroke - rewrites the model to the
    matches. Set a filter mode instead and you get MatchContains at best.

    The search runs on a Haystack made on the first keystroke, not on creation: an
    editor made for every cell of a table is mostly never typed into. Its labels
    are fixed for its lifetime, so it never needs remaking. Over the spell column's
    6,360 spells a keystroke cost 24 ms through `search`, and costs 2 ms this way;
    the first, which builds it, about what one keystroke used to.
    """

    def __init__(self, labels=(), parent=None, limit=LIMIT, ordered=False):
        self._labels = list(labels)
        self._limit = limit
        self._ordered = ordered
        self._hay = None
        self._model = QStringListModel(self._labels[:limit])
        super().__init__(self._model, parent)
        self.setCaseSensitivity(Qt.CaseInsensitive)
        self.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        self.setMaxVisibleItems(16)

    def labels(self):
        return list(self._labels)

    def shown(self):
        """What the popup is currently offering - the hook the tests check."""
        return list(self._model.stringList())

    def splitPath(self, path):
        text = "" if path is None else str(path)
        if not text.strip():
            self._model.setStringList(self._labels[:self._limit])
        else:
            if self._hay is None:
                self._hay = Haystack(self._labels)
            self._model.setStringList(
                [lab for _i, lab in self._hay.search(text, self._limit, self._ordered)])
        return [""]


class _SelectAllOnFocus(QObject):
    """Typing into a combo should replace what is in it, not append to it."""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.FocusIn:
            # Deferred: Qt places the cursor after this event, undoing an eager call.
            QTimer.singleShot(0, obj.selectAll)
        return False


def attach_search(combo, placeholder="Type to search", ordered=False):
    """Make an editable combo box searchable. Returns its completer.

    Reads the combo's current items, so call it after they are added. `ordered`: the
    matches stay in the combo's own order (a list of properties, by number) instead
    of best first.
    """
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.NoInsert)
    labels = [combo.itemText(i) for i in range(combo.count())]
    comp = SearchCompleter(labels, combo, ordered=ordered)
    combo.setCompleter(comp)
    line = combo.lineEdit()
    if line is not None:
        line.setPlaceholderText(placeholder)
        guard = _SelectAllOnFocus(line)
        line.installEventFilter(guard)
        combo._search_guard = guard      # the filter is not owned by the widget
    combo._search_completer = comp
    return comp


def resolve_combo(combo, parse_number=None):
    """What an editable combo means: (data, note).

    `data` is the chosen item's data, or None. `note` says why not, for a status
    line. Order matters - an exact item first, then a number typed straight in, then
    an unambiguous search - because the visible selection is the least reliable of
    the three once someone has typed over it.
    """
    text = combo.currentText().strip()
    if not text:
        idx = combo.currentIndex()
        return (combo.itemData(idx) if idx >= 0 else None), "Nothing is picked"

    hit = combo.findText(text)
    if hit >= 0:
        return combo.itemData(hit), None

    if parse_number is not None:
        n = parse_number(text.split()[0])
        if isinstance(n, int):
            for i in range(combo.count()):
                if combo.itemData(i) == n:
                    return n, None
            return n, None

    labels = [combo.itemText(i) for i in range(combo.count())]
    i = best(text, labels)
    if i is not None:
        return combo.itemData(i), None
    hits = search(text, labels)
    if not hits:
        return None, f"Nothing matches {text!r}"
    return None, (f"{len(hits)} match {text!r} - "
                  f"pick one (closest: {hits[0][1]})")
