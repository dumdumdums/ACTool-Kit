"""Test levers as a tool pane (step 6 of the window's rebuild, piece 4; S of Nov 30 and his
answers of Dec 2 to step 6's list).

The Encounters panel offers it as a `core.panes.TOOL_PANE` part (`meta.py`): a heading "Test levers" of
the Projects tab's right pane, a row of Tools, and
shown by a right click on a row of the Events and signals tab (set for that row, `lever_for`) or on a top
generator under Explorer ▸ Scripted fights. The window's part is `shell/toolpanes.py`. It works on the
current project's folders, so it is never greyed for want of a tab. This module is imported the first
time it is shown.

**Today's page, not a new one.** The pane is an `EncountersPanel` made with a tab id (`view.py`), shown
as its Test levers page alone: the form ("One lever for", "When used, it will", Names, First WCID, "Name
starts with", the admin-vision tick), Preview, "Another folder…" and its two lines (the stop-all line and
the note), with the same code behind each. The current project's folders are read on the panel's reader
thread when the pane is first shown and again when the Project picker changes (`follow_project`), as
the panel's own page follows it; a right click's row waits for that read (`lever_for`).

**Elsewhere in the window**: what would be written - the page's list of files, and the SQL of the file
picked - is the bottom dock's Files to write (WCID, File, What it does; the skipped rows with it) and
SQL Preview, while this pane's heading is the one shown (`files_offered`, `files_to_write`,
`pick_file`, `sql_preview`). "Generate the test levers" is File's row under the heading "Test levers",
after the open tab's rows: it lists every file and asks first, as today, and with no key (the top
bar's Save and Ctrl+S stay the open tab's own). After it, one line on the window's status bar says what
was written and where (`filemenu.say`).
"""
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QApplication, QFormLayout

from core import fileact
from core.encounter import levers as lv
from core.fileact import FileRow

from .view import LEVERS_TAB, EncountersPanel

TITLE = LEVERS_TAB                         # "Test levers"
FILE_COLUMNS = ("WCID", "File", "What it does")
NO_SQL = "Test levers: Preview to see the SQL of each lever here."
WAITING_FIGHT = "The project's folders are being read: the Test levers form is filled from the fight once they are."
WAITING = "The project's folders are being read: the Test levers form is set for \"{name}\" once they are."


class LeverTool(EncountersPanel):
    """The Test levers pane: the panel's page, and the dock's rows for it."""
    dock_changed = Signal()
    files_columns = FILE_COLUMNS

    def __init__(self, services, tab_id):
        services = services or {}
        self.file_at = None                # the row of Files to write picked (SQL Preview's file)
        super().__init__(services, tab_id=tab_id)
        self.services = services
        self.closed = False
        self._want = None                  # (is_signal, name) a right click asked for, until the read
        self._want_fight = None            # a top generator's WCID a right click asked for, until the read
        self.pages.setCurrentWidget(self.lever_page)
        for w in (self.lview, self.lsql):  # the dock's Files to write and SQL Preview now
            w.hide()
        lay = self.lever_page.layout()
        for i in range(lay.count()):       # the right pane is narrow: each label over its field
            form = lay.itemAt(i).layout()
            if isinstance(form, QFormLayout):
                form.setRowWrapPolicy(QFormLayout.WrapAllRows)
        lay.addStretch(1)                  # the list and SQL gone, the page keeps to its top
        self.layout().setContentsMargins(0, 0, 0, 0)    # the right pane's own margins are enough
        self.lever_page.layout().setContentsMargins(2, 2, 2, 2)
        self.heading_row = FileRow(TITLE, self, heading=True, layout=True)
        self.lwrite.layout = True
        fileact.offer(services, tab_id, self.file_rows)
        self.follow_due = True             # the current project's folders are read when first shown

    def file_rows(self):
        """File's rows under its own heading: Generate the test levers, its tip what it needs."""
        if not self.lwrite.isEnabled():
            self.lwrite.setToolTip("Nothing to write yet: Preview the levers first")
        else:
            self.lwrite.setToolTip("Write the levers previewed into their folder (\"Another folder…\" picks another)")
        return [self.heading_row, self.lwrite]

    def say(self, text):
        super().say(text)
        fm = self.services.get("filemenu")
        if fm is not None and text and not self.closed:
            fm.say(self.tab_id, text)

    def let_go(self):
        self.closed = True
        self.stop()

    # ---- a right click's row --------------------------------------------------------------
    def lever_for(self, is_signal, name):
        """Set the form for that signal or event, as today's right click does (asking before names
        typed are lost), and preview; once the project's folders are read when they are not yet."""
        if self.enc is None or self._busy or self.follow_due:
            self._want = (is_signal, name)
            if self.follow_due:
                self.catch_up()
            self._lever_say(WAITING.format(name=name))
            return False
        if not self.show_thing(is_signal, name):
            return False
        self.pages.setCurrentWidget(self.lever_page)
        return self.lever_for_row(self.sview if is_signal else self.eview, lv.SIGNAL if is_signal else lv.START)

    def lever_for_fight(self, wcid):
        """A top generator's right click: the form holding that fight's names (`view.py`), once the
        project's folders are read when they are not yet."""
        if self.enc is None or self._busy or self.follow_due:
            self._want_fight = wcid
            if self.follow_due:
                self.catch_up()
            self._lever_say(WAITING_FIGHT)
            return False
        self._want_fight = None
        return super().lever_for_fight(wcid)

    def lever_fight_end(self):
        super().lever_fight_end()
        self._want_fight = None

    def show_encounter(self, enc):
        super().show_encounter(enc)
        self.dock_changed.emit()
        if self._want_fight is not None:
            self.lever_for_fight(self._want_fight)
        if self._want is not None:
            want, self._want = self._want, None
            self.lever_for(*want)

    # ---- the bottom dock: Files to write and SQL Preview ----------------------------------
    def _forget_plan(self):
        super()._forget_plan()
        self.file_at = None
        self.dock_changed.emit()

    def preview_levers(self):
        got = super().preview_levers()
        self.file_at = None
        self.dock_changed.emit()
        return got

    def write_levers(self):
        got = super().write_levers()
        self.dock_changed.emit()
        return got

    def files_offered(self):
        return self.plan is not None

    def files_to_write(self):
        """(rows of WCID, File, What it does - the files, then what is skipped and why -, why not)."""
        return [tuple(r) for r in self.lmodel.rows], ""

    def pick_file(self, index):
        if 0 <= index < len(self.lmodel.rows):
            self.file_at = index
            self.lview.setCurrentIndex(self.lmodel.index(index, 0))

    def open_file_row(self, index):
        self.pick_file(index)
        return True

    def sql_preview(self):
        """The SQL of the lever picked in Files to write (the first until one is), or None."""
        if self.plan is None or not self.plan.levers:
            return None
        at = self.file_at if self.file_at is not None else 0
        key = self.lmodel.keys[at] if 0 <= at < len(self.lmodel.keys) else None
        return self.plan.levers[key].sql if key is not None else None

    @staticmethod
    def sql_none(_title):
        return NO_SQL


def build(services, tab_id):
    tool = LeverTool(services, tab_id)
    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(tool.stop)
    QTimer.singleShot(0, tool.catch_up)    # read once shown
    return tool
