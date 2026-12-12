"""Coloured SQL: one highlighter for every box that shows SQL.

Why one, in `core`: a panel may import `core` and nothing else, and every SQL view
(the Weenie panel's SQL tab, the treasure and recipe previews, the Landblock
editor's, the Encounters' ...) should read the same way. A panel calls `attach(edit)`
and is done; `of(edit)` finds the highlighter again (the tests use it).

Two layers, so the rule can be tested without Qt:

  `split(line, state)` is a pure function. It takes one line and what the line before
  it left open (`NEUTRAL`, `COMMENT` for an unfinished `/* */`, `STRING` for an
  unfinished '...') and returns the coloured spans and what this line leaves open.
  `SqlColours` is a `QSyntaxHighlighter` that feeds it one block at a time and keeps
  the open state in the block's state, which is how a comment or a string runs over
  lines.

Decisions:

  - What ACE writes is what is read: `INSERT INTO`, `VALUES`, `DELETE FROM`, `WHERE`,
    `SET @parent_id = LAST_INSERT_ID();`, `True`/`False`/`NULL`, names in backticks,
    values followed by `/* Name - Meaning */`. The keyword list is those words and the
    few more a person typing SQL into the SQL tab is likely to use. Whole words only,
    any case, and never inside a string, a comment or a backticked name: those are
    taken first, so a word in them is never looked at.
  - A string ends at its own quote; `''` and a backslash and the character after it
    stay inside it. A string or a comment may run over lines.
  - `--` starts a comment only when a space, a tab or the line's end follows (MySQL's
    rule); `#` always does.
  - A number is an integer, decimal, exponent (`1e-05`) or `0x` hex, with an optional
    minus, and never the digits inside a word: `LAST_INSERT_ID` and `x1` are words, and
    `1abc` is nothing.
  - Colouring is character formatting on the layout and nothing else: it does not
    change the text, the modified flag or the undo stack. Qt reports a whole-text
    recolour (`rehighlight`) as a change of contents, though, so the edit's signals
    are held back while one is done (`recolour_all`), and the Weenie panel's SQL tab
    never takes a recolour for typing. The colouring of text as it is typed or set
    sends nothing beyond the change itself.
  - Two colour sets, light and night, picked with `theme.is_dark` and chosen against
    each theme's base colour (night's is #0f0a18). Comments use `theme.DIM`'s kind of
    grey. A theme switched while a window is open reaches the highlighter as a
    palette-change event on its edit (Qt sends one to every widget when the
    application's palette is set, at once to a box on screen and at the next turn of
    the event loop to one not yet shown; `ApplicationPaletteChange` follows it and is
    not needed), which colours the box again.
  - Attached to a box that already holds text, it colours that text at once.
  - A line costs one compiled-regex pass; plain words get no span at all.
"""
import re

from PySide6.QtCore import QEvent
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import QApplication

from . import theme

NEUTRAL, COMMENT, STRING = 0, 1, 2

KEYWORD, NAME, STRING_KIND, NUMBER, COMMENT_KIND, VARIABLE = (
    "keyword", "name", "string", "number", "comment", "variable")
KINDS = (KEYWORD, NAME, STRING_KIND, NUMBER, COMMENT_KIND, VARIABLE)

KEYWORDS = frozenset("""
    INSERT INTO VALUES DELETE FROM WHERE SET UPDATE AND OR NOT NULL TRUE FALSE SELECT
    REPLACE IN IS LIKE BETWEEN ON DUPLICATE KEY AS LIMIT ORDER BY GROUP JOIN LEFT
    DROP CREATE TABLE ALTER ADD DEFAULT BEGIN COMMIT START TRANSACTION USE UNION ALL
    DISTINCT EXISTS LAST_INSERT_ID
""".split())

# Light and night, each readable on its theme's base colour. Comments are the dim grey.
COLOURS = {
    False: {KEYWORD: "#1a4fb5", NAME: "#0b6a74", STRING_KIND: "#1f7a1f",
            NUMBER: "#a8480a", COMMENT_KIND: "#6b7482", VARIABLE: "#8a2a9a"},
    True: {KEYWORD: "#6cb2ff", NAME: "#4ec9b0", STRING_KIND: "#98c379",
           NUMBER: "#e5a35c", COMMENT_KIND: theme.DIM, VARIABLE: "#c792ea"},
}

_TOKEN = re.compile(r"""
    (?P<comment>/\*|--(?:[ \t]|$)|\#)
  | (?P<string>')
  | (?P<name>`[^`]*`?)
  | (?P<variable>@@?\w+)
  | (?P<word>[A-Za-z_]\w*)
  | (?P<number>(?<![\w.])-?(?:0[xX][0-9A-Fa-f]+|(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(?!\w))
""", re.X)
_STRING_BODY = re.compile(r"(?:[^'\\]|\\.|'')*('?)", re.S)


def split(line, state=NEUTRAL):
    """([(start, length, kind), ...], state left open) for one line."""
    spans = []
    n = len(line)
    pos = 0
    begin = 0          # where the comment or string being read began on this line
    while True:
        if state == COMMENT:
            end = line.find("*/", pos)
            if end < 0:
                if n > begin:
                    spans.append((begin, n - begin, COMMENT_KIND))
                return spans, COMMENT
            spans.append((begin, end + 2 - begin, COMMENT_KIND))
            pos, state = end + 2, NEUTRAL
        elif state == STRING:
            m = _STRING_BODY.match(line, pos)
            if m.end() > begin:
                spans.append((begin, m.end() - begin, STRING_KIND))
            if not m.group(1):
                return spans, STRING
            pos, state = m.end(), NEUTRAL
        else:
            m = _TOKEN.search(line, pos)
            if m is None:
                return spans, NEUTRAL
            kind = m.lastgroup
            start = m.start()
            pos = m.end()
            if kind == "word":
                if m.group().upper() in KEYWORDS:
                    spans.append((start, pos - start, KEYWORD))
            elif kind == "comment":
                if m.group() == "/*":
                    begin, state = start, COMMENT
                else:
                    spans.append((start, n - start, COMMENT_KIND))
                    return spans, NEUTRAL
            elif kind == "string":
                begin, state = start, STRING
            else:
                spans.append((start, pos - start,
                              {"name": NAME, "variable": VARIABLE, "number": NUMBER}[kind]))


def _formats(dark):
    out = {}
    for kind, hexcolour in COLOURS[dark].items():
        f = QTextCharFormat()
        f.setForeground(QColor(hexcolour))
        out[kind] = f
    return out


class SqlColours(QSyntaxHighlighter):
    """Colours one QPlainTextEdit's document as SQL."""

    def __init__(self, edit):
        super().__init__(edit.document())
        self._edit = edit
        self._dark = theme.is_dark(QApplication.instance())
        self._formats = _formats(self._dark)
        edit.installEventFilter(self)
        if not edit.document().isEmpty():
            self.recolour_all()     # text already there: Qt would only colour it a turn later

    def highlightBlock(self, text):
        prev = self.previousBlockState()
        spans, state = split(text, prev if prev > 0 else NEUTRAL)
        self.setCurrentBlockState(state)
        formats = self._formats
        for start, length, kind in spans:
            self.setFormat(start, length, formats[kind])

    def format_of(self, kind):
        """The format a kind is drawn with now (the tests read it)."""
        return self._formats[kind]

    def recolour(self):
        """Take the colours of the theme now in force, and colour the box again."""
        dark = theme.is_dark(QApplication.instance())
        if dark != self._dark:
            self._dark = dark
            self._formats = _formats(dark)
            self.recolour_all()

    def recolour_all(self):
        """Colour the whole text again. Qt reports that as a change of contents, which a
        box that listens for `textChanged` takes for typing (the Weenie panel's SQL
        tab would read it as an edit), so the edit's own signals are held back while
        it is done."""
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
    found = edit.document().findChildren(SqlColours)
    return found[0] if found else None


def attach(edit):
    """Colour this edit's text as SQL. Once only: a second call returns the first."""
    have = of(edit)
    if have is not None:
        return have
    colours = SqlColours(edit)
    edit._sql_colours = colours       # Python's own hold, beside the document's
    return colours
