"""The EmoteScript editor two panels share: the text, its problems, and the rule
that nothing with an error is applied.

A weenie's emotes are edited as EmoteScript text (`core.weenie.emotescript`, a
port of ACEmulator's `.es`) in the Weenie panel's Emotes tab and in the
Encounters panel's script pane beside the Build page's boxes. A panel may import
`core` alone, so what both need is here and each panel keeps only what is its
own: the Weenie panel its Load/Save buttons, its library and its applying as you
type; the Encounters panel its heading, its applying as he pauses and its draft.

* `ScriptEditor` - the text (monospaced, unwrapped, tabs four spaces, coloured by
  `core.scriptcolour`, which is character formatting and never an edit) over the
  list of what is wrong with it: syntax errors first, each with its line (a
  click goes there), then what the emote rules (`core.weenie.emoterules`) make
  of a script that compiles. `show_text` puts text in without counting as an
  edit; `edited` is emitted for typing alone.
* `check_text(text, object_id)` - what `recheck` lists, made without Qt: the
  Script, errors and all, and the rules' findings. Pure, so a panel may make it
  on a thread of its own and hand it to `recheck` (the Weenie panel's reader
  does, for the largest weenies: writing Vincadi's script and reading it back
  was most of the 94ms its opening held the window, container, Nov 20).
* `refusal(script)` - why a script may not be applied, or None: any error at
  all, since half a chain is worse than none.
* `compile(object_id)` parses with the weenie's own id, so every set compiled
  is already keyed to the weenie it is put on.
* `read_file(path)` and `write_file(path, text)` - a `.es` file read (UTF-8,
  a byte-order mark dropped, any newline read as one) and written (UTF-8,
  `\n`), each failure said in one sentence: the Weenie panel's Load .es… and
  Save .es… and the script pane's.
* `names(folder, lookups)` - the weenie names a script is written with: the
  folder's own first, then the shipped stock names, looked through, not copied
  (copying the 44,731 stock names was 4.6ms of every weenie opened).
"""
from collections import ChainMap

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtWidgets import (QListWidget, QListWidgetItem, QPlainTextEdit, QSplitter, QStackedWidget,
                               QVBoxLayout, QWidget)

from .counting import counted
from core import safewrite, scriptcolour, settings, theme
from core.weenie.emoterules import check as check_emotes
from core.weenie.emotescript import INDENT, parse, tabs_to_spaces

ERROR, WARNING, NOTE = "#d9534f", "#d8973c", "#6c8ebf"


def names(folder, lookups):
    """The names a script is written with: the folder's (a mapping, or None)
    first, then the stock names."""
    return ChainMap(folder if folder is not None else {},
                    getattr(lookups, "weenie_names", None) or {})


def read_file(path):
    """(text, None) of an EmoteScript file, or (None, why it could not be read)."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return fh.read(), None
    except (OSError, UnicodeDecodeError) as exc:
        return None, f"Could not read it - {type(exc).__name__}: {exc}"


def write_file(path, text):
    """None when written, else why not, in a sentence."""
    try:
        safewrite.write_text(path, text, "utf-8", "\n")
    except OSError as exc:
        return f"Could not save - {exc}"
    return None


def check_text(text, object_id=None):
    """(Script, findings) for this text: the Script, errors and all, and what the
    emote rules make of it when it compiles (none where it does not). No Qt: any
    thread may make it."""
    script = parse(text, object_id=object_id)
    found = list(check_emotes(_Shadow(script.sets))) if not script.errors and script.sets else []
    return script, found


def refusal(script):
    """Why this compiled script may not be applied, in words; None when it may."""
    if not script.errors:
        return None
    return f"{counted(len(script.errors), 'problem')} - nothing applied. First: {script.errors[0]}"


class ScriptBox(QPlainTextEdit):
    """The script's text box, which cannot be made to mix tabs and spaces by typing.

    Tab puts spaces up to the next level (`INDENT` wide, as `render` writes), over
    several lines it indents each; Shift+Tab takes one level off each line
    touched (a tab a line starts with goes whole); Enter starts the next line at
    the indentation this one has up to the cursor; and pasted text has the tabs a
    line starts with made into `INDENT` each, but only where `tabs_to_spaces`
    finds them unambiguous - otherwise it goes in as it is and the script's
    problems list says the line mixes tabs and spaces (`core.weenie.emotescript.parse`).
    """

    pasting = False                       # True while a paste goes in: a panel may count it as one step

    def keyPressEvent(self, event):
        key, mods = event.key(), event.modifiers()
        plain = not (mods & ~Qt.ShiftModifier & ~Qt.KeypadModifier)
        if plain and key == Qt.Key_Tab and not mods & Qt.ShiftModifier:
            self._indent()
        elif plain and key in (Qt.Key_Backtab, Qt.Key_Tab):
            self._outdent()
        elif plain and key in (Qt.Key_Return, Qt.Key_Enter):
            self._newline()
        else:
            super().keyPressEvent(event)

    def _lines_touched(self, cursor):
        """First and last block numbers a selection covers (the cursor's own when none; a
        selection ending at a line's very start does not touch that line)."""
        doc = self.document()
        a, b = cursor.selectionStart(), cursor.selectionEnd()
        first = doc.findBlock(a).blockNumber()
        last = doc.findBlock(b).blockNumber()
        if b > a and doc.findBlock(b).position() == b:
            last -= 1
        return first, max(first, last)

    def _indent(self):
        cur = self.textCursor()
        if cur.hasSelection() and cur.selectionStart() != cur.selectionEnd() \
                and cur.document().findBlock(cur.selectionStart()) != cur.document().findBlock(cur.selectionEnd()):
            first, last = self._lines_touched(cur)
            cur.beginEditBlock()
            for n in range(first, last + 1):
                c = QTextCursor(self.document().findBlockByNumber(n))
                if c.block().text().strip():
                    c.insertText(INDENT)
            cur.endEditBlock()
            return
        cur.insertText(" " * (len(INDENT) - cur.positionInBlock() % len(INDENT)))

    def _outdent(self):
        cur = self.textCursor()
        first, last = self._lines_touched(cur)
        cur.beginEditBlock()
        for n in range(first, last + 1):
            c = QTextCursor(self.document().findBlockByNumber(n))
            text = c.block().text()
            if text.startswith("\t"):
                take = 1
            else:
                take = min(len(INDENT), len(text) - len(text.lstrip(" ")))
            if take:
                c.movePosition(QTextCursor.Right, QTextCursor.KeepAnchor, take)
                c.removeSelectedText()
        cur.endEditBlock()

    def _newline(self):
        cur = self.textCursor()
        before = cur.block().text()[:cur.positionInBlock()]
        keep = before[:len(before) - len(before.lstrip())]
        cur.insertText("\n" + keep)
        self.ensureCursorVisible()

    def insertFromMimeData(self, source):
        self.pasting = True
        try:
            if source.hasText():
                text = source.text().replace("\r\n", "\n").replace("\r", "\n")
                fixed = tabs_to_spaces(text)
                if fixed != text:
                    self.textCursor().insertText(fixed)
                    return
            super().insertFromMimeData(source)
        finally:
            self.pasting = False


class ScriptEditor(QWidget):
    """The text over its problems, in a splitter remembered under `key`."""
    edited = Signal()

    def __init__(self, key=None, parent=None):
        super().__init__(parent)
        self._loading = False
        self.last = None
        self.editor = ScriptBox()
        self.editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        theme.mono(self.editor)
        self.editor.setTabStopDistance(4 * self.editor.fontMetrics().horizontalAdvance(" "))
        self.editor.textChanged.connect(self._changed)
        self.editor.setMinimumSize(40, 40)
        scriptcolour.attach(self.editor)

        self.problems = QListWidget()
        self.problems.setAlternatingRowColors(True)
        self.problems.itemClicked.connect(self.goto)
        self.problems.setMinimumSize(40, 20)

        split = QSplitter(Qt.Vertical)
        split.addWidget(self.editor)
        split.addWidget(self.problems)
        split.setStretchFactor(0, 4)
        split.setSizes([520, 140])
        if key:
            settings.restore_splitter(split, key)
            split.splitterMoved.connect(lambda *_a: settings.keep_splitter(split, key))
        self.split = split
        self.code = self.stack = None           # the docked VS Code beside the text (`add_code`)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)

    # ---- the same text in the docked VS Code (core/vscodeview.py) -----------------
    def add_code(self, view, switch):
        """Give the text a second side: `view` (a `core.vscodeview.CodeView`) in its place,
        over the same problem list, when `show_code(True)`; `switch` (a
        `core.vscodeview.Switch`) is the author's to place."""
        self.code, self._switch = view, switch
        self.stack = QStackedWidget()
        self.split.replaceWidget(0, self.stack)
        self.stack.addWidget(self.editor)
        self.stack.addWidget(view)
        self.stack.setMinimumSize(40, 40)

    def code_shown(self):
        return self.code is not None and self.stack.currentWidget() is self.code

    def show_code(self, on):
        if self.code is None:
            return False
        if on:
            self.stack.setCurrentWidget(self.code)
            self.code.put(self.text(), self.editor.isReadOnly())
        else:
            self.stack.setCurrentWidget(self.editor)
        self._switch.sync(self.code_shown())
        return self.code_shown()

    def showEvent(self, event):
        super().showEvent(event)
        if self.code is not None:
            self._switch.shown()                # "Always": VS Code without the switch pressed

    def text(self):
        return self.editor.toPlainText()

    def show_text(self, text):
        """Put text in the editor; not an edit, so `edited` is not emitted."""
        self._loading = True
        try:
            self.editor.setPlainText(text)
        finally:
            self._loading = False
        if self.code_shown():
            self.code.put(text, self.editor.isReadOnly())

    def _changed(self):
        if not self._loading:
            self.edited.emit()

    def compile(self, object_id=None):
        """Parse what is in the editor. Returns the Script, errors and all."""
        return parse(self.text(), object_id=object_id)

    def recheck(self, object_id=None, checked=None):
        """List the syntax errors, then what the emote rules make of the
        result; returns the Script. `checked`: this text's (Script, findings)
        already made (`check_text`, on another thread), else made here."""
        self.problems.clear()
        script, found = checked if checked is not None else check_text(self.text(), object_id)
        self.last = script               # what the text read as last: a weenie tab's Problems list its errors
        for err in script.errors:
            item = QListWidgetItem(f"line {err.line}: {err.detail}")
            item.setForeground(QColor(ERROR))
            item.setData(Qt.UserRole, err.line)
            self.problems.addItem(item)
        if not script.errors and script.sets:
            # The script is only half the question; the rules say whether what it
            # compiles to will actually fire.
            for f in found:
                item = QListWidgetItem(f"{f.level} - {'' if f.row is None else f'set {f.row + 1}: '}{f.text}")
                item.setForeground(QColor({"error": ERROR, "warning": WARNING}.get(f.level, NOTE)))
                item.setData(Qt.UserRole, None)
                if f.source:
                    item.setToolTip(f"ACE: {f.source}")
                self.problems.addItem(item)
        return script

    def goto(self, item):
        """Put the cursor on the line a problem names."""
        line = item.data(Qt.UserRole)
        if not isinstance(line, int):
            return
        if self.code_shown():
            return self.code.goto(line)
        cursor = self.editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.Start)
        cursor.movePosition(cursor.MoveOperation.Down, cursor.MoveMode.MoveAnchor, max(0, line - 1))
        cursor.select(cursor.SelectionType.LineUnderCursor)
        self.editor.setTextCursor(cursor)
        self.editor.setFocus()


class _Shadow:
    """Just enough of a weenie for the emote rules to read."""

    def __init__(self, emotes):
        self.emotes = emotes
        self.tables = {}

    def rows(self, table):
        return []
