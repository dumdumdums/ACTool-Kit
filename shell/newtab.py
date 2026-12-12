"""The New tab: Ctrl+N, on every panel,
opens a tab titled "New", or shows it when it is open, as a browser's new tab is opened.

- **The list**: the same rows as the Explorer's + New, in the same order, greyed the same
  with the same tips - Weenie…, NPC…, Recipe…, Quest…, Quest row…, Event…, Scripted fight…, Treasure table…,
  EmoteScript file… (piece 6), a line, Folder… and Project…. The rows are + New's own actions (`Frame.new_rows`), made
  once; this tab only shows them, so the list is never written twice. Project… runs its
  action, New project… as + New does, and EmoteScript file… its own, the name window.
- **Weenie…** shows the New weenie choices inside the tab: the same widget as the New
  weenie window (`core.weenie.newweenie.NewWeenieForm`), with a way back to the list at
  the top. Create says what to make (`made`); the frame opens the new weenie as a tab and
  closes this one. Cancel closes this tab (`cancelled`).
- It holds no unsaved work: closing it, or the window with it open, asks nothing. It is
  not kept between starts (no tab is), back and forward treat it like any tab, and it is
  never popped out.

In the shell, not a panel: the frame holds it as a tab of one thing (`Frame.part_tabs`,
under `NEW_TAB`), and it imports only `core`.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QLabel, QPushButton, QSizePolicy, QStackedWidget, QToolButton,
                               QVBoxLayout, QWidget)
from core.roomy import widgets_in

TITLE = "New"
ASK = "What do you want to make?"
BACK = "‹ Back to the list"
BACK_TIP = "Back to the list of what you can make"
WEENIE = "weenie"                    # the data of + New's Weenie… row (`Frame.new_rows`)


class NewTab(QWidget):
    made = Signal(object)            # the New weenie form's answer
    cancelled = Signal()

    def __init__(self, rows, projects, parent=None):
        super().__init__(parent)
        self.projects = projects
        self.form = None             # the New weenie form, made when Weenie… is first picked
        self.pages = QStackedWidget()
        self.buttons = []
        self.lines = []
        self._links = []
        lst = self.list_page = QWidget()
        v = QVBoxLayout(lst)
        v.setContentsMargins(24, 18, 24, 18)
        v.setSpacing(4)
        head = QLabel(ASK)
        f = head.font()
        f.setBold(True)
        head.setFont(f)
        v.addWidget(head)
        v.addSpacing(6)
        for act in rows:
            if act.isSeparator():
                line = QFrame()
                line.setFrameShape(QFrame.HLine)
                line.setFrameShadow(QFrame.Plain)
                line.setEnabled(False)            # drawn in the dimmed text colour, as a quiet line
                v.addWidget(line)
                self.lines.append(line)
                continue
            b = QPushButton()
            b.setFlat(True)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.setStyleSheet("QPushButton { text-align: left; padding: 6px 10px; }")
            self._mirror(b, act)
            fn = (lambda b=b, a=act: self._mirror(b, a))
            act.changed.connect(fn)
            self._links.append((act, fn))     # let go with the tab: the actions outlive it
            if act.data() == WEENIE:          # shown here, not the window
                b.clicked.connect(lambda _c=False: self.show_weenie())
            else:                             # the very action + New runs (Project…: New project…)
                b.clicked.connect(lambda _c=False, a=act: a.trigger())
            self.buttons.append(b)
            v.addWidget(b)
        v.addStretch(1)
        self.weenie_page = QWidget()
        w = QVBoxLayout(self.weenie_page)
        w.setContentsMargins(12, 8, 12, 8)
        self.back = QToolButton()
        self.back.setText(BACK)
        self.back.setToolTip(BACK_TIP)
        self.back.setAutoRaise(True)
        self.back.clicked.connect(lambda _c=False: self.show_list())
        w.addWidget(self.back, 0, Qt.AlignLeft)
        self.pages.addWidget(lst)
        self.pages.addWidget(self.weenie_page)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.pages)

    @staticmethod
    def _mirror(b, act):
        """A row as + New shows it: its words, its tip, greyed or not."""
        b.setText(act.text())
        b.setToolTip(act.toolTip())
        b.setEnabled(act.isEnabled())

    # ---- what the frame asks of a tab of one thing -----------------------------------
    def tab_title(self):
        return TITLE

    def holds(self, _path):
        return False

    def holds_base(self, _wcid):
        return False

    def let_go(self):
        for act, fn in self._links:
            try:
                act.changed.disconnect(fn)
            except (RuntimeError, TypeError):
                pass
        self._links = []

    # ---- the two pages ------------------------------------------------------------
    def words(self):
        """The list's rows as shown, a line as "-", for a test."""
        out = []
        for got in widgets_in(self.list_page.layout()):     # no item wrapper left behind
            if got in self.lines:
                out.append("-")
            elif got in self.buttons:
                out.append(got.text())
        return out

    def show_weenie(self):
        """Weenie… picked: the New weenie choices, in this tab."""
        if self.form is None:
            from core.weenie.newweenie import NewWeenieForm
            self.form = NewWeenieForm(self.projects, None, self.weenie_page)
            self.form.made.connect(self.made.emit)
            self.form.cancelled.connect(self.cancelled.emit)
            self.weenie_page.layout().addWidget(self.form, 1)
        self.pages.setCurrentWidget(self.weenie_page)
        self.form.search.setFocus()
        return self.form

    def show_list(self):
        self.pages.setCurrentWidget(self.list_page)

    def showing_weenie(self):
        return self.pages.currentWidget() is self.weenie_page
