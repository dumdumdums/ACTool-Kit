"""A panel popped out into a window of its own, the main window's side of it: `pop_out`, the panes
that travel with a tab that has its own (`_panes_out`, `_panes_back`), bringing it to the front, its
greyed tab (`_mark_popped`), `put_back` and `put_back_all`. The window itself is `shell/popout.py`.

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QLabel, QStackedWidget

from core import panes as P
from core import settings

from .framewords import NEW_TAB, POPPED_TAB_TIP, POPPED_HERE, POPOUT_KEY


class FramePopped:
    """A panel popped out: the frame's part."""

    # ---- a panel popped out into a window of its own -----------------------------------
    def _area_of(self, pid):
        """The scroll area holding the panel's page in the middle (`core.roomy.Stack`)."""
        return QStackedWidget.widget(self.stack, self._pages[pid])

    def pop_out(self, pid):
        """The middle heading's ▢: the panel in a window of its own (`shell/popout.py`),
        its tab kept here, greyed. The tab shown before it is shown here. Whether it was."""
        if pid is None or pid == NEW_TAB or pid not in self._pages or pid in self.popped \
                or pid not in self.tabs_open.ids:
            return False
        from .popout import PANES_KEY as POP_PANES, PopOut   # the shell's own; no panel's code
        title = self.tab_title(pid)
        area = self._area_of(pid)
        size = area.size()
        panel = area.takeWidget()
        holder = QLabel(POPPED_HERE.format(title=title))
        holder.setAlignment(Qt.AlignCenter)
        holder.setWordWrap(True)
        area.setWidget(holder)
        shown = self.stack.currentIndex() == self._pages[pid]
        panes = self._panes_out(pid)      # a tab that shows its own panes takes them with it
        # made whole before it is shown, so a panel drawing with OpenGL is in it from the start
        pop = PopOut(self, pid, title, panel, panes, POPOUT_KEY + self._owner(pid) + POP_PANES)
        self.popped[pid] = pop
        self.view_moved()
        if not settings.restore_geometry(pop, POPOUT_KEY + self._owner(pid)):
            pop.resize(max(size.width(), 480), max(size.height(), 320) + pop.chrome_height())
        self._mark_popped(pid, True)
        if shown:
            nxt = next((h for h in reversed(self.tabs_open.history[:self.tabs_open.at + 1])
                        if h not in self.popped), None) \
                or next((t for t in reversed(self.tabs_open.ids) if t not in self.popped), None)
            if nxt is not None:
                self.show_tab(nxt)
            else:
                self.middle_heading.hide()
                self.fill_file()
        pop.show()
        self._front(pid)
        return True

    def _panes_out(self, pid):
        """A tab that says `own_panes` popped out takes its panes with it: its `left()` and `side()` parts out of the main window's panes, which go back
        to what they were. (left heading, left, right heading, right) for its window, or None."""
        if not self._owns_panes(pid):
            return None
        w = self.part_tabs[pid][1]
        left = w.left() if hasattr(w, "left") else None
        side = w.side() if hasattr(w, "side") else None
        if left is None or side is None:
            return None
        if self._lent == pid:             # shown with its panes: every pane back as it was first
            self._lend_panes(None)
        for stack, part in ((self.left_stack, left), (self.side_stack, side)):
            if stack.indexOf(part) >= 0:
                stack.removeWidget(part)
        if self.side_stack.currentWidget() is None:
            self.side_stack.setCurrentWidget(self.side_empty)
        return (getattr(w, "left_heading", "") or P.BY_ID[P.CONTENT].heading, left,
                P.BY_ID[P.INSPECTOR].heading, side)

    def _panes_back(self, pop):
        """Put back: the tab's own panes back in the main window's, unseen until it is shown there."""
        got = pop.take_panes()
        if got is None:
            return
        left, side = got
        self.left_stack.addWidget(left)
        self.side_stack.addWidget(side)

    def _front(self, pid):
        """A popped-out panel's window to the front; the tab shown here stays the tab
        shown in the bar."""
        pop = self.popped[pid]
        if pop.isMinimized():
            pop.showNormal()
        pop.raise_()
        pop.activateWindow()
        cur = self.current_pid()
        self.tab_bar.blockSignals(True)
        if cur is not None:
            self.tab_bar.setCurrentIndex(self._tab_index(cur))
        self.tab_bar.blockSignals(False)
        self._nav()
        return True

    def _mark_popped(self, pid, popped):
        """The tab of a popped-out panel greyed, its tip saying where it is."""
        i = self._tab_index(pid)
        if i < 0:
            return
        title = self.tab_title(pid)
        self.tab_bar.setTabTextColor(i, self.tab_bar.palette().color(QPalette.Disabled, QPalette.WindowText)
                                     if popped else QColor())   # an invalid colour: the bar's own again
        self.tab_bar.setTabToolTip(i, POPPED_TAB_TIP.format(title=title) if popped else "")

    def put_back(self, pid, show=True):
        """Put back, or the popped-out window closed: the panel goes back in its tab,
        nothing asked and nothing lost; shown there unless `show` is False. Whether it was
        popped out."""
        pop = self.popped.pop(pid, None)
        if pop is None:
            return False
        settings.keep_geometry(pop, POPOUT_KEY + self._owner(pid))
        self.view_moved()
        panel = pop.take_panel()
        self._panes_back(pop)
        area = self._area_of(pid)
        holder = area.takeWidget()
        area.setWidget(panel)
        panel.show()
        if holder is not None:
            holder.deleteLater()
        pop.let_go()
        self._mark_popped(pid, False)
        if show:
            self.show_tab(pid)
            self.raise_()                 # where the panel now is
            self.activateWindow()
        else:
            self.show_unsaved()
        return True

    def put_back_all(self):
        """Every popped-out panel back in its tab, as the main window closes."""
        for pid in list(self.popped):
            self.put_back(pid, show=False)
