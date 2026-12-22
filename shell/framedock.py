"""The bottom dock: Problems, SQL Preview, Activity, Files to write and a tab's own headings
(`_follow_dock`), the status bar's line kept in Activity (`say`), and History on GitHub…'s row
(`history_row`).

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
from core import dock as D
from core import panes as P

from .framewords import HISTORY


class FrameDock:
    """The bottom dock: the frame's part."""

    # ---- the bottom dock: Problems, SQL Preview and Activity (step 2, piece 2) ------------
    def _follow_dock(self, pid):
        """The tab shown is another: the dock and the count follow it, and the tab before
        is no longer listened to."""
        old = self._dock_tab
        if old is not None:
            try:
                old.dock_changed.disconnect(self._dock_timer.start)
            except (RuntimeError, TypeError, AttributeError):
                pass
        self._dock_for = pid
        entry = self.part_tabs.get(pid)
        w = entry[1] if entry is not None else None
        if entry is None and pid in self._pages:     # a whole panel that offers its problems (the Projects tab)
            whole = self.stack.widget(self._pages[pid])
            w = whole if hasattr(whole, "problems") and hasattr(whole, "dock_changed") else None
        self._dock_tab = w if w is not None and (hasattr(w, "problems") or hasattr(w, "sql_preview")) else None
        if self._dock_tab is not None and hasattr(self._dock_tab, "dock_changed"):
            self._dock_tab.dock_changed.connect(self._dock_timer.start)
        self._dock_timer.stop()
        self._fill_dock()

    def _fill_dock(self):
        """The dock and the count from the tab shown now: its problems always (the count
        needs them), its SQL only while the dock is open on SQL Preview."""
        self._dock_timer.stop()
        pid, w = self._dock_for, self._dock_tab
        title = self.tab_title(pid) if pid else ""
        problems = None
        if w is not None:
            try:
                problems = list(w.problems())
            except Exception:              # a broken check, not a broken window
                problems = None
        mine = self.window_problems()      # a panel that failed to load, on every tab (step 14, item 27)
        if mine:
            from core.problems import in_order
            problems = in_order(mine + (problems or []))
        waiting = getattr(w, "problems_wait", None)       # a weenie still being read
        self.dock.show_problems(problems, title, waiting() if waiting is not None else "")
        if self.dock.shown == D.SQL_PREVIEW and not self.pane_states[P.DOCK].folded:
            text, failed = None, ""
            sw, stitle = self.files_source()   # a tool pane's heading shown: the SQL of its file picked
            sw, stitle = (sw, stitle) if sw is not None else (w, title)
            none = getattr(sw, "sql_none", None)
            if sw is not None and hasattr(sw, "sql_preview"):
                try:
                    text = sw.sql_preview()
                except Exception as exc:
                    failed = f"{type(exc).__name__}: {exc}"
            self.dock.show_sql(text, stitle, failed, none(stitle) if none is not None and stitle else "")
        offered = False
        fw, ftitle = self.files_source()   # a tool pane's heading shown: its files (step 6, piece 4)
        fw, ftitle = (fw, ftitle) if fw is not None else (w, title)
        if fw is not None and hasattr(fw, "files_offered"):
            try:
                offered = bool(fw.files_offered())
            except Exception:
                offered = False
        pages = []
        if w is not None and hasattr(w, "dock_pages"):
            try:
                pages = list(w.dock_pages())
            except Exception:              # a broken heading, not a broken window
                pages = []
        self.dock.offer_pages(pages)       # the tab's own headings (step 6: AoE hot spots' Timeline)
        self.dock.offer_files(offered)
        if offered and self.dock.shown == D.FILES and not self.pane_states[P.DOCK].folded:
            lines, failed = None, ""
            try:
                lines, failed = fw.files_to_write()
            except Exception as exc:
                failed = f"{type(exc).__name__}: {exc}"
            self.dock.show_files(lines, ftitle, failed, getattr(fw, "files_columns", None),
                                 getattr(fw, "file_at", None))
        return problems

    def open_dock(self, heading=D.PROBLEMS):
        """His click on the dock's strip, a heading of it or its count: the
        dock open on that heading. Nothing else opens it."""
        self.dock.show_heading(heading)
        if self.pane_states[P.DOCK].folded:
            self.fold_pane(P.DOCK, False)       # which fills it
        else:
            self._fill_dock()
        return True

    def _dock_file(self, index, what):
        """A row of a tab's own Files to write table picked or double-clicked: told to the tab (or to
        the tool pane whose list it is)."""
        fw, _t = self.files_source()
        fn = getattr(fw if fw is not None else self._dock_tab, what, None)
        if fn is None:
            return False
        fn(index)
        self._dock_timer.start()          # SQL Preview follows the file picked
        return True

    def _dock_goto(self, where):
        """A problem double-clicked: the tab shown goes to it."""
        w = self._dock_tab
        if w is None or not hasattr(w, "go_to_problem"):
            return False
        return bool(w.go_to_problem(where))

    def say(self, text):
        """The status bar's line, kept in Activity with its time."""
        if text:
            self.dock.add_activity(text)
        return super().say(text)

    def history_row(self, path):
        """The row History on GitHub\u2026 for this file (the GitHub pane's, through the
        hand-off), or None while it cannot be shown."""
        handoff = self.services.get("handoff")
        if handoff is None or not handoff.file_history_offered():
            return None
        act = getattr(self, "_history_action", None)
        if act is None:
            from PySide6.QtGui import QAction
            act = self._history_action = QAction(HISTORY, self)
            act.setToolTip("Every version of this weenie's file on GitHub, from the GitHub pane")
            act.triggered.connect(lambda _c=False: self.say(
                handoff.send_file_history(self._history_path) or ""))
        self._history_path = path
        return act
