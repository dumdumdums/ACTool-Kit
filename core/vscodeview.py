"""A text the toolkit holds, edited in the docked VS Code: the "VS Code" side of the
switch on the SQL tab and the Emotes tab's Script view. The notes are `docs/VS Code docking.md`.

**A working copy, not his file**. The SQL tab and the Script view
show the open weenie with what is not saved yet, and VS Code can only show a file. So
the text the box would show is written to a file of the toolkit's own (`Session.folder`,
in the toolkit's data folder), VS Code edits that, and each save of it in VS Code comes
back through `saved(text)` exactly as typing in the box does: read, and where it reads
it is the open weenie, not saved. The toolkit's own Save stays the only thing that
writes his files. A read-only weenie's copy is marked read-only on disk, which VS Code shows as locked.

`CodeView` is the widget put beside a box: a `DockPane` that asks the program's one
docked window (`core.vscodedock.session`) for itself whenever it is shown and gives it
up whenever it is hidden. `put(text)` is the toolkit's side changing; the file is
written only when its text differs, and a change of the file that is only our own
write is not a save of his.
"""
import os
import stat

from PySide6.QtCore import QFileSystemWatcher, QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QVBoxLayout, QWidget

from core import settings, viewswitch, vscodedock

TOOLKIT, CODE = "Toolkit", "VS Code"
VIEWS = (TOOLKIT, CODE)
TIPS = {TOOLKIT: "The toolkit's own box",
        CODE: "The same text in your own VS Code, docked here. VS Code saves by itself a moment after you stop typing, and the toolkit "
              "reads it as if typed in its box: it is on the weenie, not saved, until File ▸ Save weenie"}
BAD = '<>:"/\\|?*'


def file_name(name, ext):
    """A file name Windows takes for a working copy."""
    clean = "".join("-" if c in BAD or ord(c) < 32 else c for c in (name or "")).strip(" .")
    return (clean or "weenie") + ext


def same(a, b):
    """Two texts the same but for line endings."""
    return (a or "").replace("\r\n", "\n") == (b or "").replace("\r\n", "\n")


def available():
    return vscodedock.session().available


ALWAYS, ALWAYS_KEY = "Always", "vscode.always"
ALWAYS_TIP = ("Ticked: the SQL tab and the Emotes script open in VS Code every time, on every weenie, "
              "without pressing \"VS Code\". Unticked: they open in the toolkit's own box")


def always():
    """Whether the SQL tab and the script open in VS Code without being asked."""
    return settings.load_value(ALWAYS_KEY, False, cast=bool)


class Switch:
    """"Toolkit" | "VS Code" and the "Always" tick, for one box: `head` goes first in the
    box's bar. `show(on)` is the author's, returning whether VS Code is shown after it.

    The tick is one setting for the whole program. With it on, a box turns to VS Code
    when it is first looked at (`shown`, from the author's show event) - never before, so
    opening a weenie starts nothing - unless he has pressed the switch on this box
    himself, which stands for as long as the box lives."""

    def __init__(self, show):
        self._show = show
        self.picked = False
        self.head, _group, self.buttons = viewswitch.make(VIEWS, TIPS, lambda name: self.pick(name == CODE))
        self.tick = QCheckBox(ALWAYS)
        self.tick.setToolTip(ALWAYS_TIP)
        self.tick.setChecked(always())
        self.tick.toggled.connect(self._ticked)
        lay = self.head.layout()
        lay.insertSpacing(lay.count() - 1, 8)
        lay.insertWidget(lay.count() - 1, self.tick)        # before the row's closing stretch

    def pick(self, on):
        """He pressed a side of the switch."""
        self.picked = True
        return self._show(on)

    def sync(self, shown):
        self.buttons[CODE if shown else TOOLKIT].setChecked(True)

    def _ticked(self, on):
        settings.save_value(ALWAYS_KEY, bool(on))
        if on:
            self._show(True)

    def shown(self):
        """The box is looked at: the tick as the setting is now, and VS Code if it says so."""
        on = always()
        if self.tick.isChecked() != on:
            self.tick.blockSignals(True)
            self.tick.setChecked(on)
            self.tick.blockSignals(False)
        if on and not self.picked:
            self._show(True)


class CodeView(QWidget):
    saved = Signal(str)         # VS Code saved the working copy: its text, line endings as "\n"
    closed = Signal(str)        # the docked window is gone (closed in VS Code, or never docked): why
    said = Signal(str)

    SETTLE = 150                # ms after the file changes before it is read (a save is several writes)

    def __init__(self, ext, name, session=None, parent=None):
        super().__init__(parent)
        self.ext, self._name = ext, name
        self.session = session or vscodedock.session()
        self.path = None
        self._text = None           # the text both sides last agreed on
        self._readonly = False
        self._opened = None         # the path VS Code was last asked to show
        self.pane = vscodedock.DockPane(self.session.api)
        self.pane.waiting.connect(self.said)
        self.pane.gone.connect(self._gone)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.pane)
        self.watch = QFileSystemWatcher(self)
        self.watch.fileChanged.connect(lambda _p: self._timer.start())
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(self.SETTLE)
        self._timer.timeout.connect(self._read)

    # -- the toolkit's side

    def put(self, text, readonly=False):
        """The text to edit is `text` now. Written only where it differs from the file."""
        path = os.path.join(self.session.folder(), file_name(self._name(), self.ext))
        if path != self.path:
            self._forget()
            self.path = path
        self._readonly = bool(readonly)
        self._text = text
        if not (os.path.exists(path) and same(self._on_disk(), text)):
            self._write(text)
        else:
            self._mark()
        if path not in self.watch.files():
            self.watch.addPath(path)
        if self.isVisible():
            self._show_file()

    def _on_disk(self):
        try:
            with open(self.path, encoding="utf-8", newline="") as f:
                return f.read()
        except (OSError, UnicodeDecodeError):
            return None

    def _mark(self):
        try:
            os.chmod(self.path, stat.S_IREAD if self._readonly else stat.S_IREAD | stat.S_IWRITE)
        except OSError:
            pass

    def _write(self, text):
        try:
            if os.path.exists(self.path):
                os.chmod(self.path, stat.S_IREAD | stat.S_IWRITE)
            with open(self.path, "w", encoding="utf-8", newline="") as f:
                f.write(text)
        except OSError as e:
            self.said.emit(f"The working copy could not be written: {e}")
            return False
        self._mark()
        return True

    def _forget(self):
        if self.path:
            if self.path in self.watch.files():
                self.watch.removePath(self.path)
            try:
                os.chmod(self.path, stat.S_IREAD | stat.S_IWRITE)
                os.remove(self.path)                    # the toolkit's own copy, in its own folder
            except OSError:
                pass
        self.path = self._opened = None

    # -- VS Code's side

    def _read(self):
        if not self.path:
            return
        if self.path not in self.watch.files() and os.path.exists(self.path):
            self.watch.addPath(self.path)               # a save that replaced the file dropped the watch
        text = self._on_disk()
        if text is None or same(text, self._text):
            return
        self._text = text.replace("\r\n", "\n")
        self.saved.emit(self._text)

    def _show_file(self):
        def opened():
            if self.path and self._opened != self.path:
                self._opened = self.path
                self.session.open(self.path)
        self.session.show_in(self.pane, opened)

    def _gone(self, why):
        """The window went while this view was the one showing it: its owner shows its own
        box again (seen on the user's pc, Dec 9: VS Code closed, and the SQL "won't come back")."""
        self._opened = None
        if self.isVisible():
            self.closed.emit(why)

    def goto(self, line, col=1):
        if self.path:
            self.session.open(self.path, line or 1, col or 1)

    def showEvent(self, event):
        super().showEvent(event)
        if self.path:
            self._opened = None                         # another tab's file may be the one shown now
            self._show_file()

    def hideEvent(self, event):
        self.session.leaving(self.pane)
        super().hideEvent(event)

    def drop(self):
        """The text's owner is closing: the working copy goes."""
        self.session.leaving(self.pane)
        self._forget()
