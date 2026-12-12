"""A panel popped out into a window of its own.

The middle heading's ▢ (`Frame.pop_out`, `shell/frame.py`) takes the panel shown out of
the main window's middle and puts it, whole, in a `PopOut`:

- a menu bar with File and Edit: the rows the main window shows for that panel, made
  the same way by the same code (`shell.window.PanelMenus`), greyed rows keeping their
  tips, with "Save everything not saved" after a line as in the main window;
- a slim bar: the panel's name, the Modified marker and Save, made as the main window's
  top bar makes them (`shell.frame.SaveBar`), Save running what Ctrl+S runs and looking as
  the top bar's does (`shell.frame.save_sheet`); and Put back;
- the panel, scrolling as in the middle (`core.roomy.scrolling`);
- the two lines along the bottom, as the main window's: what was just done (after a save,
  in this window: a panel's `filemenu.say` for a panel popped out comes here, and is kept
  in the main window's Activity too) and what this panel holds unsaved.

**How File, Edit, the keys and Save find their panel.** Each window has its own: the
main window's and this window's File, Edit, Save and keys (Ctrl+S, Ctrl+Shift+S,
Ctrl+Alt+S, Ctrl+N, Ctrl+O, F5, and Edit's while the panel offers their role) are actions
of that window with `Qt.WindowShortcut`, so Qt runs a key only in the window that is
active, and each asks its window's `current_pid()` afresh when pressed: here always this
window's panel, in the main window the tab shown there, never a panel popped out
(`MainWindow.current_pid`). Nothing follows the focus or "the last window used". The
panel's own keys (its `QShortcut`s and actions) are bound to its widgets, whose window is
now this one, so they work here and not in the main window. Ctrl+N alone is not this
panel's: here, as in the main window, it opens the main window's New tab and brings that
window to the front (`PanelMenus.run_key`, `shell/newtab.py`).

Put back, or closing this window, gives the panel back to its tab, nothing asked
(`Frame.put_back`). The window is made whole, the panel in it, before it is first shown:
a panel that draws with OpenGL put into a window already showing makes Qt make that
window again (`Traps.md`). It has no parent, so it is a window of its own on the taskbar. Its place and size are kept under `POPOUT_KEY` + the panel's id when
it is put back and when the main window closes, and which panels were popped out is kept
as the main window closes: at the next start each comes back popped out in its window
(step 3, his "go", Dec 2; `shell/views.py`, `pop_back_kept`).

**A tab that shows its own panes** (`own_panes`, the Appearance editor's): its panes go with it. The frame takes its `left()` and `side()` parts out of the main
window's panes, which go back to what they were, and hands them here: the window shows the left part
under the tab's `left_heading`, the panel, and the right part under the right pane's heading,
side by side with bars he can drag (kept under `POPOUT_KEY` + the panel's id + `PANES_KEY`). Put
back takes them back with the panel (`take_panes`), and the main window lends its panes to the tab
again when it is shown there. A 3D view among them gets a new context in this window, which it
is given its scene again for (`core/view3d.py`).
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMainWindow, QSplitter, QToolButton, QVBoxLayout,
                               QWidget)

from core import settings, theme
from core.roomy import scrolling
from core.sharedpanes import Heading

from . import appicon
from .frame import SaveBar, lines_sheet, modified_sheet, save_sheet
from .window import PanelMenus

WINDOW_TITLE = "{title} - AC Toolkit"
PUT_BACK = "Put back"
PUT_BACK_TIP = "Put {title} back as a tab in the main window"
PANES_KEY = ".panes"                  # + after POPOUT_KEY and the panel's id: where its panes' bars stand
PANE_WIDTH = 300                      # a pane's width at first, as the main window's right pane is


def headed(words, part):
    """A part under a pane's heading bar, as the main window's panes have."""
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)
    head = Heading()
    h = QHBoxLayout(head)
    h.setContentsMargins(6, 3, 6, 3)
    title = QLabel(words)
    f = title.font()
    f.setBold(True)
    title.setFont(f)
    h.addWidget(title, 1)
    head.style_title(title)
    v.addWidget(head)
    v.addWidget(part, 1)
    part.show()
    return box, head


class PopOut(SaveBar, PanelMenus, QMainWindow):
    def __init__(self, main, pid, title, panel, panes=None, key=""):
        """`panes`: (left heading, left part, right heading, right part) of a tab that shows its own
        panes, to show beside it; `key` where the bars between them are kept."""
        super().__init__()                # no parent: a window of its own
        self.main, self.pid, self.title = main, pid, title
        self.panes, self.heads, self.key, self.split = None, [], key, None
        self.services = main.services
        self._done = self._closing = False
        self.setWindowTitle(WINDOW_TITLE.format(title=title))
        self.setWindowIcon(appicon.load())
        self.slim = QWidget()
        h = QHBoxLayout(self.slim)
        h.setContentsMargins(8, 2, 4, 2)
        self.name = QLabel(title)
        f = self.name.font()
        f.setBold(True)
        self.name.setFont(f)
        h.addWidget(self.name, 1)
        self.modified = QLabel()
        h.addWidget(self.modified)
        self.save_button = QToolButton()
        self.save_button.setObjectName("save")
        self.save_button.setText("Save")
        self.save_button.clicked.connect(lambda _c=False: self.run_key("save"))
        h.addWidget(self.save_button)
        self.put_back_button = QToolButton()
        self.put_back_button.setText(PUT_BACK)
        self.put_back_button.setToolTip(PUT_BACK_TIP.format(title=title))
        self.put_back_button.clicked.connect(lambda _c=False: self.main.put_back(self.pid))
        h.addWidget(self.put_back_button)
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self.slim)
        self.area = scrolling(panel)
        if panes:
            left_words, left, right_words, right = panes
            self.panes = (left, right)
            self.split = QSplitter(Qt.Horizontal)
            self.split.setChildrenCollapsible(False)
            lbox, lhead = headed(left_words, left)
            rbox, rhead = headed(right_words, right)
            self.heads = [lhead, rhead]
            for w in (lbox, self.area, rbox):
                self.split.addWidget(w)
            self.split.setStretchFactor(1, 1)
            if not (key and settings.restore_splitter(self.split, key)):
                self.split.setSizes([PANE_WIDTH, max(panel.width(), 480), PANE_WIDTH])
            self.split.splitterMoved.connect(lambda *_a: key and settings.keep_splitter(self.split, key))
            v.addWidget(self.split, 1)
        else:
            v.addWidget(self.area, 1)
        panel.show()
        self.setCentralWidget(body)
        self._build_lines()
        self._build_file()
        self._build_edit()
        self._restyle()
        theme.listen(self._restyle)

    def _restyle(self):
        """Save as the main window's top bar has it, and the lines along the foot the same."""
        c = theme.frame_colours()
        self.save_button.setStyleSheet(save_sheet(c))
        self.modified.setStyleSheet(modified_sheet(self.modified.isEnabled(), c))
        self.statusBar().setStyleSheet(lines_sheet(c))
        for head in self.heads:
            head.restyle()

    def say(self, text):
        """This window's line, kept in the main window's Activity too (the bottom dock)."""
        dock = getattr(self.main, "dock", None)
        if text and dock is not None:
            dock.add_activity(text)
        return super().say(text)

    # ---- what PanelMenus and SaveBar ask of a window ------------------------------------
    @property
    def specs(self):
        return self.main.specs

    def current_pid(self):
        """This window's panel, always."""
        return self.pid

    def _listen_file(self):
        """The main window hears the filemenu service and tells this window (`_file_heard`)."""

    def tab_pending(self, pid):
        return self.main.tab_pending(pid)

    def tell(self, title, text):
        return self.main.tell(title, text)

    def show_frame(self):
        self.show_bar()

    # ---- the window itself -------------------------------------------------------------
    def chrome_height(self):
        """What the menu bar and the slim bar take above the panel."""
        return self.menuBar().sizeHint().height() + self.slim.sizeHint().height()

    def panel(self):
        return self.area.widget()

    def take_panel(self):
        """The panel, out of this window, for its tab."""
        return self.area.takeWidget()

    def take_panes(self):
        """The tab's own left and right parts, for the main window's panes, which take them out of this
        window as they are added there: (left, right), or None for a panel that brought none."""
        if self.panes is None:
            return None
        left, right = self.panes
        self.panes = None
        return left, right

    def let_go(self):
        """Put back: this window closes and goes, the panel already taken."""
        self._done = True
        self._unsaved_timer.stop()
        self._line_timer.stop()
        if not self._closing:
            self.close()
        self.deleteLater()

    def closeEvent(self, event):
        """Closing it puts the panel back as a tab: nothing asked, nothing lost."""
        if not self._done:
            self._closing = True
            self.main.put_back(self.pid)
        super().closeEvent(event)
