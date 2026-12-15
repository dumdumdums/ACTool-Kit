"""Coloured EmoteScript: one highlighter for every box that shows a script.

The same shape as `core.sqlcolour`, beside it: a pure `split(line)` that can be
tested without Qt, a `QSyntaxHighlighter` that feeds it a block at a time, and
`attach(edit)` / `of(edit)`. `core.scriptedit.ScriptEditor` attaches it to its text
box, which is how the Weenie panel's Emotes tab (Script view), the Encounters script
pane and the EmoteScript file tab all get it.

Decisions:

  - What is a set header, an action and a named argument comes from the reader's own
    tables and nowhere else: `EmoteCategory` and `EmoteType` in the generated enums,
    and the field names in `core.weenie.emotescript` (`ACTION_COLUMN`, `SET_COLUMN`,
    `NAMED`, `RANGE_FIELDS`, `STAT_FIELDS`) and `_emotefields` (`DEFAULT_FIELDS`,
    `SET_FIELDS`). There is no list of words in this file.
  - A line is told apart the way `emotescript.parse` tells it (an action wins unless it
    is `Give` without a dash; otherwise a category; otherwise nothing), so a line the
    reader would refuse is not coloured at all, and a leading `Delay: 2,` / `Extent:`
    is a named argument as it is there.
  - Every line stands alone: there is no state carried to the next line, so a line that
    does not read can never change the colours of the ones after it. (The reader's
    text values are one line too.)
  - Roles: the set header's word (`Use`, `Heartbeat`), the action's (`Tell`), a named
    argument's name (`Delay`, `Probability`, `Style`), text in a matched pair of
    double quotes, numbers (decimal, `0x` hex, with a `%`), and the toolkit's own
    stamp line, which the reader skips, as the comment. A number inside the free text
    of a `Tell` or of a quest name is not a number.
  - Colouring is character formatting only: no change to the text, the modified flag or
    the undo stack, and the whole-text recolour holds the edit's signals back, as in
    `core.sqlcolour`, so it never counts as an edit (the script is not applied again,
    the weenie is not marked unsaved).
  - Colours: the roles that match SQL's (strings, numbers, comments) are SQL's own;
    header, action and argument name are one each, picked for Night and Light against
    the theme's base colours.
"""
import re

from PySide6.QtCore import QEvent
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QApplication

from . import sqlcolour, theme
from .enums._generated import ENUMS
from .weenie import _emotefields as _tables
from .weenie import emotescript as _es

HEADER, ACTION, ARGUMENT, STRING_KIND, NUMBER, COMMENT_KIND = (
    "header", "action", "argument", "string", "number", "comment")
KINDS = (HEADER, ACTION, ARGUMENT, STRING_KIND, NUMBER, COMMENT_KIND)

_SQL_LIGHT, _SQL_NIGHT = sqlcolour.COLOURS[False], sqlcolour.COLOURS[True]
COLOURS = {
    False: {HEADER: "#6541c2", ACTION: "#b3205f", ARGUMENT: "#7a5c00",
            STRING_KIND: _SQL_LIGHT[sqlcolour.STRING_KIND], NUMBER: _SQL_LIGHT[sqlcolour.NUMBER],
            COMMENT_KIND: _SQL_LIGHT[sqlcolour.COMMENT_KIND]},
    True: {HEADER: theme._D["link"], ACTION: "#ff8fb1", ARGUMENT: "#d7ba7d",
           STRING_KIND: _SQL_NIGHT[sqlcolour.STRING_KIND], NUMBER: _SQL_NIGHT[sqlcolour.NUMBER],
           COMMENT_KIND: _SQL_NIGHT[sqlcolour.COMMENT_KIND]},
}
BOLD = frozenset({HEADER})

# ---- the reader's own tables, as lookups -------------------------------------------------
_CATEGORIES = {n.lower(): n for n in ENUMS["EmoteCategory"]}
_TYPES = {n.lower(): n for n in ENUMS["EmoteType"]}
_ARGUMENTS = frozenset(_es.ACTION_COLUMN) | frozenset(_es.SET_COLUMN) | frozenset(_es.NAMED) \
    | frozenset(_es.RANGE_FIELDS) | frozenset(_es.STAT_FIELDS)
_TEXT_FIRST = frozenset(("Message", "TestString"))

_LEAD = re.compile(r"(Delay|Extent)\s*[:=]\s*[^,]+,\s*", re.I)       # emotescript._strip_delay_extent
_ARG = re.compile(r"(?:^|,)\s*(\w+)\s*[:=]")
_NUMBER = re.compile(r"(?<![\w.])[-+]?(?:0[xX][0-9A-Fa-f]+|\d{1,3}(?:,\d{3})+(?!\d)|(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?%?)(?!\w)")


def _text_first(kind, name):
    """Does this head's first positional argument hold free text (a message, a quest)?"""
    if kind == ACTION:
        return _tables.DEFAULT_FIELDS.get(name, [None])[0] in _TEXT_FIRST
    return (_tables.SET_FIELDS.get(name) or ["Quest"])[0] == "Quest"


def split(line):
    """[(start, length, kind), ...] for one line, in order, never overlapping."""
    n = len(line)
    body = len(line) - len(line.lstrip())
    dashed = line.startswith("-", body)
    if dashed:
        body += 1
        body += len(line) - body - len(line[body:].lstrip())
    if body >= n:
        return []
    first = line[body:].split(":", 1)[0].strip()
    if not dashed and first == _es.STAMP_WORD:
        return [(body, len(line.rstrip()) - body, COMMENT_KIND)]

    spans = []
    pos = body
    while True:                                         # a leading Delay / Extent
        m = _LEAD.match(line, pos)
        if not m:
            break
        spans.append((pos, len(m.group(1)), ARGUMENT))
        pos = m.end()
    colon = line.find(":", pos)
    if colon < 0:
        colon = line.find(" ", pos)
    end = colon if colon >= 0 else n
    head = line[pos:end].strip()
    start = pos + (len(line[pos:end]) - len(line[pos:end].lstrip()))
    type_name = _TYPES.get(head.lower())
    category = _CATEGORIES.get(head.lower())
    if type_name is not None and (type_name != "Give" or dashed):
        kind, name = ACTION, type_name
    elif category is not None:
        kind, name = HEADER, category
    else:
        return []                                       # a line the reader refuses: nothing
    spans.append((start, len(head), kind))
    a0 = end + 1 if colon >= 0 else n

    strings = []                                        # text in a matched pair of quotes
    tail = len(line.rstrip())
    quote = re.compile(r'(?:(?<=[:,\s])|^)"').search(line, a0)
    if quote and line[tail - 1] == '"' and tail - 1 > quote.start():
        strings.append((quote.start(), tail - quote.start()))

    def inside(i):
        return any(a <= i < a + ln for a, ln in strings)

    free = n                                            # where free text stops: the first named argument
    for m in _ARG.finditer(line[a0:]):
        at = a0 + m.start(1)
        if m.group(1) in _ARGUMENTS and not inside(at):
            spans.append((at, len(m.group(1)), ARGUMENT))
            free = min(free, at)
    text_end = free if _text_first(kind, name) else a0
    spans.extend((a, ln, STRING_KIND) for a, ln in strings)
    for m in _NUMBER.finditer(line, a0):
        i = m.start()
        if i >= text_end and not inside(i) and not any(a <= i < a + ln for a, ln, k in spans if k == ARGUMENT):
            spans.append((i, m.end() - i, NUMBER))
    spans.sort()
    return spans


def _formats(dark):
    out = {}
    for kind, hexcolour in COLOURS[dark].items():
        f = QTextCharFormat()
        f.setForeground(QColor(hexcolour))
        if kind in BOLD:
            f.setFontWeight(QFont.Bold)
        out[kind] = f
    return out


class ScriptColours(QSyntaxHighlighter):
    """Colours one QPlainTextEdit's document as EmoteScript."""

    def __init__(self, edit):
        super().__init__(edit.document())
        self._edit = edit
        self._dark = theme.is_dark(QApplication.instance())
        self._formats = _formats(self._dark)
        edit.installEventFilter(self)
        if not edit.document().isEmpty():
            self.recolour_all()

    def highlightBlock(self, text):
        formats = self._formats
        for start, length, kind in split(text):
            self.setFormat(start, length, formats[kind])

    def format_of(self, kind):
        return self._formats[kind]

    def recolour(self):
        dark = theme.is_dark(QApplication.instance())
        if dark != self._dark:
            self._dark = dark
            self._formats = _formats(dark)
            self.recolour_all()

    def recolour_all(self):
        """Colour the whole text again with the edit's own signals held back: Qt reports a
        rehighlight as a change of contents, which a listener would take for typing."""
        held = self._edit.blockSignals(True)
        try:
            self.rehighlight()
        finally:
            self._edit.blockSignals(held)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.PaletteChange:
            self.recolour()
        return False


def of(edit):
    """The highlighter on this edit, or None."""
    found = edit.document().findChildren(ScriptColours)
    return found[0] if found else None


def attach(edit):
    """Colour this edit's text as EmoteScript. Once only: a second call returns the first."""
    have = of(edit)
    if have is not None:
        return have
    colours = ScriptColours(edit)
    edit._script_colours = colours
    return colours
