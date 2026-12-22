"""The SQL editor two panels share: a whole weenie as the SQL a file holds, typed
into, and read back as he types.

The Weenie panel's SQL tab and the Encounters panel's SQL pane (beside the
emote script, on the Complex Encounter page) are the same box: the weenie as
the SQL Save would write it, typed into directly - a block of rows pasted from
another file, a value changed in twenty places with find and replace. A panel
may import `core` alone, so the box is here and each panel keeps only what is
its own, given as callbacks:

* `weenie()` - the weenie shown, or None when there is none. Only None is
  looked at: the Encounters pane, which shows one by its WCID, returns that.
* `write(weenie)` - its text, as `refresh` writes it (the Weenie panel's
  `writer.write`). The Encounters pane produces its text on a thread and gives
  it to `put`, so it never calls `refresh`.
* `apply(weenie)` - the text read as a weenie: it is the weenie now. Returns a
  sentence when it will not take it (the Encounters pane refuses text that
  changes the WCID), which the box says and treats like text that does not
  read; anything else is a yes.
* `unread(why)` - the text does not read (or was refused), so it is work that is
  on no weenie yet: leaving asks about it and Save says why it will not write.
* `rewrite()` - what "From weenie" does, where the panel writes the text itself (the
  Encounters pane does, on a thread); by default `refresh(force=True)`.
* `path()` - what the parser is told the file's name is, for its messages.
* `read_elsewhere(text, path, done)` - where given, the reading after a pause
  happens off the window thread: the panel reads the text on a thread of its own
  and calls `done` with the weenie it made, or the reason it does not read. The
  Weenie panel's tab has one (its reader, `panels/weenie/reader.py`): reading
  Vincadi's 824 KB and showing it again held the window 96ms at every pause in
  typing (container, Nov 20). A reading that comes back after more was typed, or
  after the text was replaced, is not taken; `flush` (Save, another weenie) still
  reads here and now, so nothing typed is left behind. The Encounters pane, whose
  weenies are small, reads here.

What it does, and why:

* The text shown is what the panel would write now - ACE's layout, comments and
  all - not the file as it lies on disk. It is written only when the box is
  looked at: writing the largest weenie costs far more than any other tab's
  refresh, and most weenies are never looked at here.
* Typing applies itself: `WAIT` ms after the last key the text is read by the
  same parser that reads a file, and if it reads, `apply` is called with the
  weenie it made. While it does not read nothing changes, one line says where
  the parser stopped ("Go to the problem" goes there), and the panel is told
  (`unread`) so it can refuse to save. Half a weenie is worse than none.
* What is typed is never laid out again under the cursor.
* `recolour_all` (a theme switch, `core.sqlcolour`) is not an edit: the colours
  are held back from `textChanged` there, and showing text (`_set_text`) is not
  typing either.
* `edited` is emitted for typing alone, at once: a panel that counts bursts of
  typing (one Undo for a burst) hears it.
"""
from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QFontDatabase, QTextCursor
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

from .counting import counted
from core import sqlcolour
from core.roomy import Flow, loose
from core.weenie.sqlread import SqlParseError, parse, say_place

WAIT = 300          # ms after the last key before the text is read
READS = "Reads as a weenie"
FROM_WEENIE = "From weenie"
HINT = ("This is what Save would write. Type here and the other tabs follow once the "
        "text reads as a weenie.")
ON_WEENIE = "on the weenie, not saved"
NOT_READ = "Not on the weenie yet"


class Refused(Exception):
    """Text that reads but that the panel will not take: stands where a parse
    error does, with no line to go to."""
    line = None
    col = None

    def __init__(self, why):
        super().__init__(why)
        self.detail = why


class SqlEditor(QWidget):
    applied = Signal()
    edited = Signal()

    def __init__(self, weenie, write, apply, unread, path=None, hint=HINT, on_weenie=ON_WEENIE,
                 from_label=FROM_WEENIE, compact=False, rewrite=None, parent=None, read_elsewhere=None,
                 not_read=NOT_READ):
        super().__init__(parent)
        self._weenie, self._write, self._apply, self._unread = weenie, write, apply, unread
        self._path = path or (lambda: None)
        self._elsewhere = read_elsewhere
        self._keys = 0              # typing so far: a reading sent off at one count is taken only at it
        self.hint, self.on_weenie, self.from_label = hint, on_weenie, from_label
        self.not_read = not_read    # the words before why the text does not read (the NPC Builder's own)
        self.stale = True          # the weenie changed since the text was written
        self.broken = None         # why the text typed does not read, or None
        self.unread = False        # typed, and not yet read by the parser
        self._setting = False

        self.editor = QPlainTextEdit()
        self.editor.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.editor.setTabChangesFocus(False)
        sqlcolour.attach(self.editor)
        self.editor.textChanged.connect(self._typed)

        self.status = QLabel(self.hint)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.rebuild = QPushButton(self.from_label)
        self.rebuild.setToolTip("Throw away what is typed here and write the SQL again from the weenie "
                                "as the other tabs have it")
        again = rewrite or (lambda: self.refresh(force=True))
        self.rebuild.clicked.connect(lambda _c=False: again())
        self.goto_b = QPushButton("Go to the problem")
        self.goto_b.setVisible(False)
        self.goto_b.clicked.connect(lambda _c=False: self.goto_problem())

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(WAIT)
        self.timer.timeout.connect(self._paused)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        if compact:
            # beside the canvas, in a pane that may be dragged narrow: the buttons wrap, and the
            # line is one line (the whole of it in its tooltip) so no sentence sets the pane's width
            bar = QWidget()
            flow = Flow(bar)
            flow.addWidget(self.rebuild)
            flow.addWidget(self.goto_b)
            lay.addWidget(bar)
            self.status.setWordWrap(False)
            self.status.setFixedHeight(self.status.fontMetrics().height() + 4)
            self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            lay.addWidget(self.status)
        else:
            bar = QHBoxLayout()
            bar.addWidget(self.rebuild)
            bar.addWidget(self.goto_b)
            loose(self.status).setWordWrap(True)      # its sentence never sets how wide the tab is
            bar.addWidget(self.status, 1)
            lay.addLayout(bar)
        self.compact = compact
        self._bar = bar
        self.code = None            # the docked VS Code beside the box (`add_code`), where a panel asks
        self.stack = QStackedWidget()
        self.stack.addWidget(self.editor)
        lay.addWidget(self.stack, 1)

    # ---- the same text in the docked VS Code (core/vscodeview.py) -----------------
    def add_code(self, view, switch):
        """Give the box a second side: `view` (a `core.vscodeview.CodeView`) in the box's
        place when `show_code(True)`, `switch` (a `core.vscodeview.Switch`) put first in
        the bar. What VS Code saves is taken as typing is (`_code_saved`); what the box is
        given, VS Code's file is given too (`_set_text`)."""
        self.code, self._switch = view, switch
        self.stack.addWidget(view)
        if isinstance(self._bar, QHBoxLayout):
            self._bar.insertWidget(0, switch.head)
        view.saved.connect(self._code_saved)
        view.said.connect(lambda text: self.say(text) if self.code_shown() else None)
        view.closed.connect(self._code_closed)

    def _code_closed(self, why):
        """VS Code's window went: the box again, with the text as VS Code last saved it."""
        if self.code_shown():
            self._switch.picked = True          # not started again by "Always" on this box
            self.show_code(False)
            self.editor.viewport().update()
            self.say(f"{why} Back in the toolkit's box.")

    def code_shown(self):
        return self.code is not None and self.stack.currentWidget() is self.code

    def show_code(self, on):
        """Show the docked VS Code in the box's place, or the box again. What is typed and
        unread is read first, so both sides start from one text."""
        if self.code is None:
            return False
        if on:
            self.flush()
            self.stack.setCurrentWidget(self.code)
            self.code.put(self.text(), self.editor.isReadOnly())
        else:
            self.stack.setCurrentWidget(self.editor)
        self._switch.sync(self.code_shown())
        return self.code_shown()

    def _code_saved(self, text):
        """VS Code saved its copy: the box holds that text, and it is read as typing is."""
        if text == self.text():
            return
        self._set_text(text)
        self._typed()                           # counted, announced and read after the pause, as a key is

    def say(self, text):
        self.status.setText(text)
        if self.compact:
            self.status.setToolTip(text)

    # ---- following the weenie ------------------------------------------------
    def set_editable(self, on):
        """Off for ACE's own weenie: read, searched and copied from, not typed into."""
        self.editor.setReadOnly(not on)
        self.rebuild.setEnabled(bool(on))
        if self.code_shown():
            self.code.put(self.text(), not on)

    def reset(self):
        """Another weenie is open (or none): whatever was typed is not about it."""
        self.timer.stop()
        self.broken, self.unread, self.stale = None, False, True
        self.goto_b.setVisible(False)
        if self.isVisible():
            self.refresh(force=True)
        else:
            self._set_text("")
            self.say(self.hint)

    def changed_elsewhere(self):
        """The weenie was edited on another tab or by another panel."""
        self.stale = True
        if self.isVisible():
            self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        if self.stale:
            self.refresh()
        if self.code is not None:
            self._switch.shown()                # "Always": VS Code without the switch pressed

    def blocked(self, force):
        """True, and said, while text typed here is on no weenie and `force`
        (only "From weenie") has not thrown it away."""
        if (self.broken or self.unread) and not force:
            self.say(f"{self.status.text().split('   ')[0]}   The weenie has changed on "
                     f"another tab: \"{self.from_label}\" writes this again from it")
            return True
        return False

    def refresh(self, force=False):
        """Write the text from the weenie - unless text typed here has not been
        read into it, which only "From weenie" (force) throws away."""
        w = self._weenie()
        if self.blocked(force):
            return False
        self.timer.stop()
        was_broken = bool(self.broken)
        self.broken, self.unread, self.stale = None, False, False
        self.goto_b.setVisible(False)
        if w is None:
            self._set_text("")
            self.say(self.hint)
            return False
        try:
            text = self._write(w)
        except Exception as exc:                      # the writer says why; Save would too
            self._set_text("")
            self.say(f"This weenie cannot be written as SQL yet: {exc}")
            return False
        self._set_text(text)
        self.say("Rewritten from the weenie; what was typed is gone" if was_broken and force else self.hint)
        return True

    def put(self, text):
        """Show text a panel wrote itself (the Encounters pane writes it on a thread), as
        `refresh` shows what it writes: whatever was typed is gone. The panel decides
        whether typing not read into the weenie is in the way (the pane keeps it)."""
        self.timer.stop()
        self.broken, self.unread, self.stale = None, False, False
        self.goto_b.setVisible(False)
        if text != self.text():
            self._set_text(text)
        self.say(self.hint)

    def _set_text(self, text):
        self._setting = True
        try:
            self.editor.setPlainText(text)
        finally:
            self._setting = False
        if self.code_shown():
            self.code.put(text, self.editor.isReadOnly())

    def text(self):
        return self.editor.toPlainText()

    # ---- typing --------------------------------------------------------------
    def _typed(self):
        if self._setting or self.editor.isReadOnly() or self._weenie() is None:
            return
        self._keys += 1
        self.unread = True
        self.timer.start()
        self.edited.emit()

    def flush(self):
        """Read what is typed now, without waiting for the pause or for a reading sent
        off the window thread (typing unread with no pause waiting is one away).
        Returns why the text does not read (so nothing typed since it last read is
        on the weenie), or None when the weenie is what the text says."""
        if self.timer.isActive() or self.unread:
            self.timer.stop()
            self.read_now()
        return self.broken

    def _paused(self):
        """The typing has stopped: read it - off the window thread where the panel can."""
        if self._elsewhere is None:
            return self.read_now()
        if not self.unread or self._weenie() is None:
            return False
        sent = self._keys
        self._elsewhere(self.text(), self._path(), lambda got: self._came(sent, got))
        return True

    def _came(self, sent, got):
        """A reading sent off the window thread is back: taken only while it is still of
        the text shown - nothing typed since, and not read already (by `flush`, or put
        aside by text shown in its place, which leaves nothing unread)."""
        if sent != self._keys or not self.unread:
            return False
        return self._take(got)

    def read_now(self):
        """Read the text here and now; where it reads, it becomes the open weenie."""
        if not self.unread or self._weenie() is None:
            return False
        try:
            got = parse(self.text(), self._path())
        except SqlParseError as exc:
            got = exc
        return self._take(got)

    def _take(self, got):
        """The text's reading - the weenie it makes, or why it does not read - taken:
        a weenie is the open weenie now, a reason is said and stops Save."""
        self.unread = False
        if isinstance(got, Exception):
            exc = got if isinstance(got, SqlParseError) else Refused(f"it could not be read: {got}")
            self.broken = exc
            where = say_place(None, exc.line, exc.col)
            self.say(f"{self.not_read} - {where}{getattr(exc, 'detail', None) or exc}")
            self.goto_b.setVisible(bool(exc.line))
            self._unread(exc)
            return False
        weenie = got
        self.broken = None
        self.goto_b.setVisible(False)
        self.stale = False
        refused = self._apply(weenie)
        if isinstance(refused, str):
            self.broken = Refused(refused)
            self.say(f"{self.not_read} - {refused}")
            self._unread(self.broken)
            return False
        said = f"{READS} - {self.on_weenie}"
        if weenie.warnings:
            first = weenie.warnings[0]
            said += f"   ({counted(len(weenie.warnings), 'thing')} ACE's tables do not have, the first: {first})"
        self.say(said)
        self.applied.emit()
        return True

    def goto_problem(self):
        """Put the cursor where the parser says the problem probably is."""
        exc = self.broken
        if exc is None or not exc.line:
            return False
        if self.code_shown():
            self.code.goto(exc.line, exc.col or 1)
            return True
        block = self.editor.document().findBlockByNumber(exc.line - 1)
        if not block.isValid():
            return False
        cursor = QTextCursor(block)
        cursor.movePosition(QTextCursor.Right, QTextCursor.MoveAnchor,
                            max(0, min((exc.col or 1) - 1, block.length() - 1)))
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        self.editor.setFocus()
        return True
