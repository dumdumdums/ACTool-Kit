"""A record of every window that appears, for finding a small one that flashes.

The user, on Windows, sees a small window flash when some panels open. On Linux
nothing shows (tests/test_windows.py passes), so this is run in the real program,
with his own settings and data: `find stray windows.bat` sets ACTK_WINDOW_LOG to a
file, the shell calls `start` when it is set, and the file names every widget that
is shown as a window of its own, with the code that showed it.

What is recorded, one block per event, appended and flushed at once (the program
may be closed at any moment):
  * Show of a widget that is a window and is not the main window: class, object
    name, title, kind (Window, Dialog, Popup, Tool, ToolTip, ...), size, geometry,
    its parent's class, whether it has a native handle, its text, and the Python
    stack that showed it. Menus, drop-downs and tooltips are logged too, marked
    "(meant)", so a flash that is really one of those is not hidden;
  * Hide and WinIdChange of the same widgets, as one short line;
  * ParentChange of a widget that is a window (after the change);
  * the window level, for a window that never gives a widget a Show: every Expose,
    Show, Hide and PlatformSurface (created / about to be destroyed) of a QWindow that
    is not the main window's, with its flags, geometry, transient parent and the
    widget it belongs to; and a 15 ms look at every window the application has,
    logging "poll" when a visible one is new and "poll gone" when it is not any more;
  * `note("opened panel X")` lines from the shell.
Every event is a line of its own: a window shown five times is five lines.

Off, it costs nothing: nothing is installed until `start` is called. Paths in the
file are relative to the repo; a frame outside it shows its file name alone.
"""
import os
import platform
import sys
import time
import traceback

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QWindow
from PySide6.QtWidgets import QApplication, QWidget

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_HERE = os.path.abspath(__file__)
_KINDS = {Qt.Widget: "Widget", Qt.Window: "Window", Qt.Dialog: "Dialog", Qt.Sheet: "Sheet",
          Qt.Drawer: "Drawer", Qt.Popup: "Popup", Qt.Tool: "Tool", Qt.ToolTip: "ToolTip",
          Qt.SplashScreen: "SplashScreen", Qt.Desktop: "Desktop", Qt.SubWindow: "SubWindow",
          Qt.ForeignWindow: "ForeignWindow", Qt.CoverWindow: "CoverWindow"}
_MEANT = ("Popup", "ToolTip", "SplashScreen")     # menus, drop-downs, tooltips
_WATCHED = (QEvent.Show, QEvent.Hide, QEvent.WinIdChange, QEvent.ParentChange)
_WINDOW_WATCHED = (QEvent.Expose, QEvent.Show, QEvent.Hide, QEvent.PlatformSurface)
POLL_MS = 15

_log = None            # the one running recorder, or None


def _kind(widget):
    t = widget.windowType()
    return _KINDS.get(t, str(t))


def _stack(depth=8):
    """The last frames of the Python stack that is running, oldest first."""
    out = []
    for f in traceback.extract_stack():
        if os.path.abspath(f.filename) == _HERE:
            continue
        name = os.path.abspath(f.filename)
        if name.startswith(ROOT + os.sep):
            shown = os.path.relpath(name, ROOT).replace(os.sep, "/")
        else:
            shown = os.path.basename(name)              # nothing of his own paths
        out.append(f"{shown}:{f.lineno} {f.name}")
    return out[-depth:]


def _text(widget):
    try:
        t = widget.text() if callable(getattr(widget, "text", None)) else ""
        return t[:60].replace("\n", " ") if isinstance(t, str) else ""
    except Exception:
        return ""


class WindowLog(QObject):
    def __init__(self, path):
        super().__init__()
        self.t0 = time.perf_counter()
        self.ignored = []
        self.f = open(path, "a", encoding="utf-8")
        import PySide6
        from PySide6 import QtCore
        self.line("AC Toolkit window log")
        self.line(f"Python {sys.version.split()[0]}, PySide6 {PySide6.__version__}, "
                  f"Qt {QtCore.qVersion()}, {platform.platform()}")
        self.line("Times are milliseconds since this log began.")
        self.seen = {}                       # id of a visible QWindow -> its words
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)

    def line(self, text):
        self.f.write(text + "\n")
        self.f.flush()

    def ms(self):
        return f"{(time.perf_counter() - self.t0) * 1000:9.1f}"

    def eventFilter(self, obj, event):
        try:
            kind = event.type()
            if isinstance(obj, QWindow):
                if kind in _WINDOW_WATCHED:
                    self.record_window(obj, kind, event)
                return False
            if kind in _WATCHED and isinstance(obj, QWidget) and obj.isWindow() \
                    and not any(obj is w for w in self.ignored):
                self.record(obj, kind)
        except Exception as exc:                 # a recorder never breaks the program
            try:
                self.line(f"(window log error: {type(exc).__name__}: {exc})")
            except Exception:
                pass
        return False

    def record(self, w, kind):
        name = type(w).__name__
        if kind == QEvent.Hide:
            self.line(f"{self.ms()}  hide     {name} {w.objectName() or '-'}")
            return
        if kind == QEvent.ParentChange:
            if _kind(w) in _MEANT:          # menus' own widgets change parent all the time
                return
            parent = w.parentWidget()
            self.line(f"{self.ms()}  parent   {name} {w.objectName() or '-'} now "
                      f"{type(parent).__name__ if parent is not None else 'none'}, "
                      f"kind={_kind(w)} visible={w.isVisible()}")
            for frame in _stack(4):
                self.line(f"              {frame}")
            return
        if kind == QEvent.WinIdChange:
            self.line(f"{self.ms()}  winid    {name} {w.objectName() or '-'} "
                      f"handle={'yes' if w.windowHandle() is not None else 'no'}")
            return
        k = _kind(w)
        g = w.geometry()
        parent = w.parentWidget()
        self.line(f"{self.ms()}  SHOW     {name}{' (meant)' if k in _MEANT else ''}")
        self.line(f"            object={w.objectName() or '-'!r} title={w.windowTitle()!r} kind={k}")
        self.line(f"            size={w.width()}x{w.height()} geometry={g.x()},{g.y()},{g.width()},{g.height()} "
                  f"parent={type(parent).__name__ if parent is not None else 'none'} "
                  f"native={w.testAttribute(Qt.WA_NativeWindow)} "
                  f"handle={'yes' if w.windowHandle() is not None else 'no'}")
        text = _text(w)
        if text:
            self.line(f"            text={text!r}")
        for frame in _stack():
            self.line(f"              {frame}")


    def owner(self, win):
        """The widget a QWindow belongs to, if it can be found."""
        for tw in QApplication.topLevelWidgets():
            if tw.windowHandle() is win:
                return tw
        return None

    def is_main(self, win):
        owner = self.owner(win)
        return owner is not None and any(owner is w for w in self.ignored)

    def words(self, win):
        owner = self.owner(win)
        tp = win.transientParent()
        g = win.geometry()
        return (f"{type(win).__name__} object={win.objectName() or '-'!r} title={win.title()!r} "
                f"type={_KINDS.get(win.type(), str(win.type()))} visible={win.isVisible()} "
                f"geometry={g.x()},{g.y()},{g.width()},{g.height()} "
                f"transient={type(tp).__name__ if tp is not None else 'none'} "
                f"widget={type(owner).__name__ + ' ' + repr(owner.objectName()) if owner is not None else 'none'}")

    def record_window(self, win, kind, event):
        if self.is_main(win):
            return
        label = {QEvent.Expose: "expose", QEvent.Show: "wshow", QEvent.Hide: "whide",
                 QEvent.PlatformSurface: "surface"}[kind]
        extra = ""
        if kind == QEvent.PlatformSurface:
            t = event.surfaceEventType()
            extra = " created" if "Created" in str(t) else " about-to-be-destroyed"
        elif kind == QEvent.Expose:
            b = event.region().boundingRect()
            extra = f" region={b.width()}x{b.height()}"
        self.line(f"{self.ms()}  {label:8} {self.words(win)}{extra}")
        if kind == QEvent.Show:
            for frame in _stack(6):
                self.line(f"              {frame}")

    def poll(self):
        """The net: a visible window nobody has been told about, and when it goes."""
        try:
            now = {}
            for win in QGuiApplication.allWindows():
                if win.isVisible() and not self.is_main(win):
                    now[id(win)] = win
            for key, win in now.items():
                if key not in self.seen:
                    self.seen[key] = self.words(win)
                    self.line(f"{self.ms()}  poll     {self.seen[key]}")
            for key in [k for k in self.seen if k not in now]:
                self.line(f"{self.ms()}  poll gone {self.seen.pop(key)}")
        except Exception as exc:
            self.line(f"(window log poll error: {type(exc).__name__}: {exc})")


def start(path):
    """Begin recording to `path` (appended to). Returns the recorder; a second call
    returns the one already running."""
    global _log
    if _log is None:
        _log = WindowLog(path)
        QApplication.instance().installEventFilter(_log)
    return _log


def ignore(widget):
    """A window that is meant to show (the main window): not recorded."""
    if _log is not None:
        _log.ignored.append(widget)


def note(text):
    """A line of the shell's own, such as which panel was opened. Does nothing when off."""
    if _log is not None:
        _log.line(f"{_log.ms()}  note     {text}")


def stop():
    global _log
    if _log is not None:
        _log.timer.stop()
        QApplication.instance().removeEventFilter(_log)
        _log.f.close()
        _log = None


def running():
    return _log is not None
