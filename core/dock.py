"""The bottom dock's three headings: Problems, SQL Preview and Activity (step 2 of the
window's rebuild, piece 2).

The bottom dock (`core/panes.py`, `DOCK`) is a shared pane, so what it shows lives here,
in `core`, and the shell puts it in the pane (`shell/frame.py`). Nothing here knows a
panel: the tab shown offers what it has, and the frame hands it to the dock.

- **Problems**: the problems of the tab shown only, a row each - its level,
  where it is, what is wrong - worst first (`core/problems.py`). A double click hands the
  row's `where` back (`goto`), and the frame gives it to the tab, which goes to that
  property or row. Nothing in it blocks Save.
- **SQL Preview**: read-only, what Save would write for the tab shown, made by the same
  writer Save uses (the tab's `sql_preview()`), kept current as the tab is edited.
- **Files to write** (step 5, piece 2; the canvas board's "Files to write"): offered only by a tab
  that has a plan of files waiting to be written (a landblock tab while a trap stands on its map),
  and only while it has one (`offer_files`); a tree of what would be made and changed, each with
  where it goes (`show_files`); or, for a tab that names its own columns (a Scripted fight tab's What,
  File, Note), one table, a row a file, whose row picked or double-clicked is told back
  (`file_picked`, `file_opened`). Its heading is hidden while nothing is offered, and if it was the
  heading shown the dock shows Problems instead - without opening (the dock's rule below).
- **Search results** (step 13): the Search pane's property search's rows, a widget the pane keeps
  (`core/searchpane.py`, `Results`), shown after Files to write while there are any, whatever tab is
  shown (`offer_search`), until the next search replaces them or their Close takes them away.
- **Activity**: every line the window's status bar has shown this session, with
  its time, oldest first; kept for the session only.
- **A tab's own headings** (step 6, the AoE hot spots tab: Graphics and Timeline): a tab may offer
  headings of its own, each a widget it made and keeps (`offer_pages`, asked of the tab's
  `dock_pages()` whenever the dock is filled), shown after SQL Preview and before Files to write,
  in the dock's heading and on its strip, only while that tab is shown. Withdrawn while one was the
  heading shown, the dock shows Problems, open or folded as it was. The tab owns the widgets: the
  dock only shows them, and lets them go (out of its pages, not deleted) when they are withdrawn.

A tab that offers none of it (a whole old panel) shows a plain line saying so, and with no
tab open the dock says that. The headings are shown twice: in the dock's heading while it
is open (`heads`, checkable, the one shown marked), and on its strip while it is folded
(`strip_heads`), where a click asks the frame to open it on that heading (`open_asked`).
**The dock never opens by itself** (his): only a click on the strip, a heading of it, or the
status bar's count opens it, and nothing here unfolds it.

Where the work happens: the dock draws what it is given and makes nothing; the frame asks
the tab for its problems a moment after an edit, and for its SQL only while SQL Preview is
the heading shown with the dock open, since writing a large weenie is the costly part.
"""
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QLabel, QPlainTextEdit, QStackedWidget,
                               QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import sqlcolour, theme
from .problems import ERROR, NOTE, WARNING, count_words, figure_words

PROBLEMS, SQL_PREVIEW, FILES, ACTIVITY = "Problems", "SQL Preview", "Files to write", "Activity"
SEARCH = "Search results"                             # the Search pane's property search (step 13)
HEADINGS = (PROBLEMS, SQL_PREVIEW, ACTIVITY)          # always offered
# in the order shown; Files to write and Search results only while offered
ALL_HEADINGS = (PROBLEMS, SQL_PREVIEW, FILES, SEARCH, ACTIVITY)
HEADING_TIPS = {
    PROBLEMS: "Problems: what the toolkit finds wrong in the tab shown. Double-click a row to go to it",
    SQL_PREVIEW: "SQL Preview: what Save would write for the tab shown, read-only",
    FILES: "Files to write: what the tab shown has waiting to be written, and where; nothing is written by looking",
    SEARCH: "Search results: the last property search's rows; double-click one to open its weenie",
    ACTIVITY: "Activity: every line the status bar has shown this session, with its time",
}
FILE_COLUMNS = ("What", "Where")
NO_FILES = "{title} has nothing waiting to be written."
FILES_FAILED = "{title}'s files to write cannot be listed: {why}"
OPEN_TIP = "Open the bottom dock on {heading}"
COUNT_TIP = "Problems in the tab shown: click to open the bottom dock on Problems"
FIGURE_TIP = "Issues · notes in the tab shown: click to open the bottom dock on Problems"
COLUMNS = ("Level", "Where", "Problem")
LEVEL_WORDS = {ERROR: "Error", WARNING: "Warning", NOTE: "Note"}
LEVEL_COLOURS = {ERROR: "#d9534f", WARNING: "#d8973c", NOTE: "#6c8ebf"}    # the Emotes tab's
NO_TAB = "No tab is open."
NO_PROBLEMS_OFFERED = "{title} lists no problems here."
NO_SQL_OFFERED = "{title} has no SQL Preview here."
NONE_FOUND = "No problems found in {title}."
SQL_FAILED = "Save could not write {title}: {why}"
NO_ACTIVITY = "Nothing has been said on the status bar yet this session."
TIME_FORMAT = "%H:%M:%S"


def heading_sheet(c=None):
    """A dock heading's button: plain words; the one shown bold, the tab line under it."""
    c = c or theme.frame_colours()
    return (f"QToolButton {{ border:0; border-bottom:2px solid transparent; padding:3px 8px;"
            f" background:transparent; color:{c['text']}; border-radius:0; }}"
            f" QToolButton:checked {{ font-weight:bold; border-bottom:2px solid {c['tab_line']}; }}"
            f" QToolButton:hover {{ background:{c['lit']}; }}")


class Dock(QWidget):
    goto = Signal(object)           # a problem's row double-clicked: its `where`
    open_asked = Signal(str)        # a heading on the strip clicked: open the dock on it
    heading_shown = Signal(str)     # the heading shown now (a click on the dock's heading)
    file_picked = Signal(int)       # a flat Files to write row picked: its index (a Scripted fight tab's)
    file_opened = Signal(int)       # a flat Files to write row double-clicked: its index

    def __init__(self, parent=None):
        super().__init__(parent)
        self.shown = PROBLEMS
        self.tab_pages = []         # [(heading, widget, tip)]: the tab shown's own headings (`offer_pages`)
        self.tab_head_buttons, self.tab_strip_buttons = {}, {}
        self.problems = None        # the list shown, or None while the tab offers none
        self.lines = []             # Activity: (time, line), oldest first

        # the headings in the dock's heading, while it is open
        self.heads = QWidget()
        hl = QHBoxLayout(self.heads)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(2)
        self.head_buttons = {}
        group = QButtonGroup(self.heads)
        group.setExclusive(True)
        for h in ALL_HEADINGS:
            b = QToolButton()
            b.setText(h)
            b.setCheckable(True)
            b.setToolTip(HEADING_TIPS[h])
            b.clicked.connect(lambda _c=False, h=h: self.show_heading(h, asked=True))
            group.addButton(b)
            hl.addWidget(b)
            self.head_buttons[h] = b
        self._group = group
        # and on its strip, while it is folded: a click opens it on that heading
        self.strip_heads = QWidget()
        sl = QHBoxLayout(self.strip_heads)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(6)
        self.strip_buttons = {}
        for h in ALL_HEADINGS:
            b = QToolButton()
            b.setText(h)
            b.setToolTip(OPEN_TIP.format(heading=h))
            b.clicked.connect(lambda _c=False, h=h: self.open_asked.emit(h))
            sl.addWidget(b)
            self.strip_buttons[h] = b
            if h == PROBLEMS:
                self.figure = QToolButton()
                self.figure.setToolTip(FIGURE_TIP)
                self.figure.setCursor(Qt.PointingHandCursor)
                self.figure.clicked.connect(lambda _c=False: self.open_asked.emit(PROBLEMS))
                self.figure.hide()
                sl.addWidget(self.figure)
        # the count, once on the strip and once on the heading row
        self.count_strip, self.count_head = QToolButton(self.strip_heads), QToolButton(self.heads)
        for b in (self.count_strip, self.count_head):
            b.setToolTip(COUNT_TIP)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c=False: self.open_asked.emit(PROBLEMS))

        # Problems
        self.problem_line = QLabel()
        self.problem_line.setWordWrap(True)
        self.problem_list = QTreeWidget()
        self.problem_list.setColumnCount(len(COLUMNS))
        self.problem_list.setHeaderLabels(list(COLUMNS))
        self.problem_list.setRootIsDecorated(False)
        self.problem_list.setAlternatingRowColors(True)
        self.problem_list.setWordWrap(True)
        self.problem_list.itemDoubleClicked.connect(self._double_clicked)
        # SQL Preview
        self.sql_line = QLabel()
        self.sql_line.setWordWrap(True)
        self.sql = QPlainTextEdit()
        self.sql.setReadOnly(True)
        self.sql.setLineWrapMode(QPlainTextEdit.NoWrap)
        sqlcolour.attach(self.sql)
        # Files to write
        self.files_offered = False
        self.files_line = QLabel()
        self.files_line.setWordWrap(True)
        self.files = QTreeWidget()
        self.files.setColumnCount(len(FILE_COLUMNS))
        self.files.setHeaderLabels(list(FILE_COLUMNS))
        self.files.setWordWrap(True)
        self._flat = False               # the rows are one table of the tab's own columns (`show_files`)
        self._filling_files = False
        self.files.currentItemChanged.connect(lambda cur, _p: self._file_row(cur, self.file_picked))
        self.files.itemDoubleClicked.connect(lambda it, _c: self._file_row(it, self.file_opened))
        # Search results: the Search pane's widget while it has results (`offer_search`)
        self.search_page = QWidget()
        QVBoxLayout(self.search_page).setContentsMargins(0, 0, 0, 0)
        self.search_widget = None
        # Activity
        self.activity_line = QLabel(NO_ACTIVITY)
        self.activity = QPlainTextEdit()
        self.activity.setReadOnly(True)
        self.activity.hide()

        self.pages = QStackedWidget()
        for line, view in ((self.problem_line, self.problem_list), (self.sql_line, self.sql),
                           (self.files_line, self.files), (None, None), (self.activity_line, self.activity)):
            if line is None:                # Search results, in ALL_HEADINGS' order
                self.pages.addWidget(self.search_page)
                continue
            page = QWidget()
            v = QVBoxLayout(page)
            v.setContentsMargins(0, 0, 0, 0)
            v.addWidget(line)
            v.addWidget(view, 1)
            self.pages.addWidget(page)
        # a tab's own headings (`offer_pages`): in a box of their own, one shown at a time; a widget added to a
        # stack once it is laid out would keep its own size until the stack is resized
        self.tab_holder = QWidget()
        QVBoxLayout(self.tab_holder).setContentsMargins(0, 0, 0, 0)
        self.pages.addWidget(self.tab_holder)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.pages)
        self.show_problems(None, "")
        self.show_sql(None, "")
        self.offer_files(False)
        self.offer_search(None)
        self.show_heading(PROBLEMS)
        self.restyle()

    # ---- which heading -------------------------------------------------------------
    def show_heading(self, heading, asked=False):
        """Show this heading's page (Problems, SQL Preview, Files to write while offered, or
        Activity); `asked`: his click on the dock's own heading, said through `heading_shown`."""
        own = next((w for h, w, _t in self.tab_pages if h == heading), None)
        if own is None and (heading not in ALL_HEADINGS or (heading == FILES and not self.files_offered)
                            or (heading == SEARCH and self.search_widget is None)):
            return False
        self.shown = heading
        if own is not None:
            self.tab_head_buttons[heading].setChecked(True)
            for _h, w, _t in self.tab_pages:   # one at a time in the holder's box, which lays it out
                w.setVisible(w is own)
            self.pages.setCurrentWidget(self.tab_holder)
        else:
            self.head_buttons[heading].setChecked(True)
            self.pages.setCurrentIndex(ALL_HEADINGS.index(heading))
        if asked:
            self.heading_shown.emit(heading)
        return True

    # ---- Problems ------------------------------------------------------------------
    def show_problems(self, problems, title, waiting=""):
        """The tab shown's problems (a list, worst first), or None when it offers none;
        `title` names the tab ("" with no tab open). `waiting` is why the tab has nothing to look
        at yet (a weenie still being read), said in place of "No problems found"."""
        self.problems = None if problems is None else list(problems)
        self.problem_list.clear()
        if self.problems:                  # the window's own warnings with no tab shown (step 14, item 27)
            words = ""
        elif not title:
            words = NO_TAB
        elif self.problems is None:
            words = NO_PROBLEMS_OFFERED.format(title=title)
        elif not self.problems:
            words = waiting or NONE_FOUND.format(title=title)
        else:
            words = ""
        self.problem_line.setText(words)
        self.problem_line.setVisible(bool(words))
        self.show_count()
        self.problem_list.setVisible(bool(self.problems))
        for p in self.problems or ():
            item = QTreeWidgetItem([LEVEL_WORDS.get(p.level, p.level), p.place, p.text])
            item.setForeground(0, QColor(LEVEL_COLOURS.get(p.level, "#888888")))
            item.setData(0, Qt.UserRole, p.where)
            tip = p.text + (f"\nACE: {p.source}" if p.source else "")
            for col in range(len(COLUMNS)):
                item.setToolTip(col, tip)
            self.problem_list.addTopLevelItem(item)
        for col in (0, 1):
            self.problem_list.resizeColumnToContents(col)

    def show_count(self):
        """The count and the figure from the problems shown: none while the tab offers none (the
        frame calls it again once the widgets are in their places)."""
        offered = self.problems is not None
        words = count_words(self.problems) if offered else ""
        figure = figure_words(self.problems) if offered else ""
        for b in (self.count_strip, self.count_head):
            b.setText(words)
            b.setVisible(bool(words))
        self.figure.setText(figure)
        self.figure.setVisible(bool(figure))

    def _double_clicked(self, item, _column=0):
        where = item.data(0, Qt.UserRole)
        if where is not None:
            self.goto.emit(where)

    def problem_rows(self):
        """The rows as shown: [(level, where, problem)], for a test."""
        return [tuple(self.problem_list.topLevelItem(i).text(c) for c in range(len(COLUMNS)))
                for i in range(self.problem_list.topLevelItemCount())]

    # ---- SQL Preview ---------------------------------------------------------------
    def show_sql(self, text, title, failed="", none=""):
        """What Save would write for the tab shown, or None when it offers none; `failed`:
        why the writer could not write it; `none`: the tab's own words for having none (an
        EmoteScript file tab's, `core/estab.py`)."""
        if not title:
            words = NO_TAB
        elif failed:
            words = SQL_FAILED.format(title=title, why=failed)
        elif text is None:
            words = none or NO_SQL_OFFERED.format(title=title)
        else:
            words = ""
        self.sql_line.setText(words)
        self.sql_line.setVisible(bool(words))
        shown = text is not None and not failed and bool(title)
        self.sql.setVisible(shown)
        want = text if shown else ""
        if self.sql.toPlainText() != want:
            bar = self.sql.verticalScrollBar()
            at = bar.value()
            self.sql.setPlainText(want)
            bar.setValue(min(at, bar.maximum()))       # an edit keeps the place he was reading

    # ---- Files to write --------------------------------------------------------------
    def offer_files(self, offered):
        """Whether the tab shown has files waiting to be written: the heading is shown, in the
        dock's heading and on its strip, only while it has. Withdrawn while it was the heading
        shown, Problems is shown instead; the dock is never opened or folded here."""
        offered = bool(offered)
        self.files_offered = offered
        self.head_buttons[FILES].setVisible(offered)
        self.strip_buttons[FILES].setVisible(offered)
        if not offered:
            self.files.clear()
            if self.shown == FILES:
                self.show_heading(PROBLEMS)
        return offered

    # ---- Search results ----------------------------------------------------------------
    def offer_search(self, widget):
        """The Search pane's results (`core/searchpane.py`, `Results`), or None once closed: the heading
        is shown, in the dock's heading and on its strip, only while there are results, whatever tab is
        shown. The widget stays the pane's; taken away, it is let go from the page, not deleted. Withdrawn
        while it was the heading shown, Problems is shown instead; nothing here opens or folds the dock."""
        if widget is not self.search_widget:
            if self.search_widget is not None:
                self.search_page.layout().removeWidget(self.search_widget)
                self.search_widget.hide()
                self.search_widget.setParent(None)
            self.search_widget = widget
            if widget is not None:
                self.search_page.layout().addWidget(widget, 1)
                widget.show()
        offered = widget is not None
        self.head_buttons[SEARCH].setVisible(offered)
        self.strip_buttons[SEARCH].setVisible(offered)
        if not offered and self.shown == SEARCH:
            self.show_heading(PROBLEMS)
        return offered

    def _file_row(self, item, signal):
        if self._flat and not self._filling_files and item is not None:
            signal.emit(self.files.indexOfTopLevelItem(item))

    def show_files(self, lines, title, failed="", columns=None, picked=None):
        """The plan: [(head, where, [(what, note)])], each head a row with its files under it;
        `failed`: why it cannot be listed now. With `columns` (a Scripted fight tab's What, File,
        Note), the plan is one table instead: a row of cells a file, `picked` the row shown picked,
        and picking or double-clicking a row says its index (`file_picked`, `file_opened`)."""
        self._filling_files = True
        try:
            self._show_files(lines, title, failed, columns, picked)
        finally:
            self._filling_files = False

    def _show_files(self, lines, title, failed, columns, picked):
        self._flat = columns is not None
        self.files.setRootIsDecorated(not self._flat)     # a table has nothing to open
        cols = list(columns) if columns is not None else list(FILE_COLUMNS)
        if [self.files.headerItem().text(i) for i in range(self.files.columnCount())] != cols:
            self.files.setColumnCount(len(cols))
            self.files.setHeaderLabels(cols)
        self.files.clear()
        if failed:
            words = FILES_FAILED.format(title=title, why=failed)
        elif not lines:
            words = NO_FILES.format(title=title)
        else:
            words = ""
        self.files_line.setText(words)
        self.files_line.setVisible(bool(words))
        self.files.setVisible(bool(lines) and not failed)
        if self._flat:
            for i, cells in enumerate((lines or ()) if not failed else ()):
                row = QTreeWidgetItem(self.files, [str(c) for c in cells])
                for c, text in enumerate(cells):
                    row.setToolTip(c, str(text))
                if i == picked:
                    self.files.setCurrentItem(row)
            for c in range(len(cols) - 1):
                self.files.resizeColumnToContents(c)      # each whole; the last takes the rest
            return
        for head, where, items in (lines or ()) if not failed else ():
            top = QTreeWidgetItem(self.files, [head, where])
            for text, note in items:
                QTreeWidgetItem(top, [text, note]).setToolTip(0, text)
        self.files.expandAll()
        self.files.resizeColumnToContents(0)

    def file_rows(self):
        """The rows as shown: [(head, where, [(what, note)])], for a test."""
        out = []
        if self._flat:
            return [tuple(self.files.topLevelItem(i).text(c) for c in range(self.files.columnCount()))
                    for i in range(self.files.topLevelItemCount())]
        for i in range(self.files.topLevelItemCount()):
            top = self.files.topLevelItem(i)
            out.append((top.text(0), top.text(1), [(top.child(j).text(0), top.child(j).text(1))
                                                   for j in range(top.childCount())]))
        return out

    # ---- a tab's own headings --------------------------------------------------------
    def offer_pages(self, pages):
        """The tab shown's own headings: [(heading, widget, tip)], each widget the tab's, shown after
        SQL Preview and before Files to write while it is offered. The same widgets offered again
        change nothing; those no longer offered are taken out of the dock (not deleted), and if one
        was the heading shown Problems is shown instead. Whether anything changed."""
        pages = [(str(h), w, str(t or "")) for h, w, t in (pages or ())]
        if [(h, id(w)) for h, w, _t in pages] == [(h, id(w)) for h, w, _t in self.tab_pages]:
            return False
        was = self.shown
        for h, w, _t in self.tab_pages:
            try:
                self.tab_holder.layout().removeWidget(w)
                w.hide()
            except RuntimeError:            # the tab has let it go already
                pass
            self._group.removeButton(self.tab_head_buttons[h])
            for b in (self.tab_head_buttons.pop(h), self.tab_strip_buttons.pop(h)):
                b.setParent(None)
                b.deleteLater()
        self.tab_pages = pages
        head_at = self.heads.layout().indexOf(self.head_buttons[FILES])
        strip_at = self.strip_heads.layout().indexOf(self.strip_buttons[FILES])
        for i, (h, w, tip) in enumerate(pages):
            w.hide()
            self.tab_holder.layout().addWidget(w, 1)
            b = QToolButton()
            b.setText(h)
            b.setCheckable(True)
            b.setToolTip(tip or h)
            b.clicked.connect(lambda _c=False, h=h: self.show_heading(h, asked=True))
            self._group.addButton(b)
            self.heads.layout().insertWidget(head_at + i, b)
            self.tab_head_buttons[h] = b
            s = QToolButton()
            s.setText(h)
            s.setToolTip(OPEN_TIP.format(heading=h))
            s.clicked.connect(lambda _c=False, h=h: self.open_asked.emit(h))
            self.strip_heads.layout().insertWidget(strip_at + i, s)
            self.tab_strip_buttons[h] = s
        self.restyle()
        if was in self.tab_head_buttons:
            self.show_heading(was)          # the same heading offered again by another widget
        elif was not in ALL_HEADINGS:
            self.show_heading(PROBLEMS)
        return True

    # ---- Activity ------------------------------------------------------------------
    def add_activity(self, line, when=None):
        """A line the status bar showed, kept with its time. Returns what was added."""
        if not line:
            return ""
        stamp = time.strftime(TIME_FORMAT, time.localtime(when if when is not None else time.time()))
        self.lines.append((stamp, line))
        self.activity_line.hide()
        self.activity.show()
        self.activity.appendPlainText(f"{stamp}  {line}")
        return f"{stamp}  {line}"

    # ---- how it looks --------------------------------------------------------------
    def restyle(self):
        c = theme.frame_colours()
        for b in list(self.head_buttons.values()) + list(self.tab_head_buttons.values()):
            b.setStyleSheet(heading_sheet(c))
        for b in list(self.strip_buttons.values()) + list(self.tab_strip_buttons.values()):
            b.setStyleSheet(f"QToolButton {{ border:0; padding:2px 6px; background:transparent;"
                            f" color:{c['text']}; border-radius:5px; }}"
                            f" QToolButton:hover {{ background:{c['lit']}; }}")
        for b in (self.count_strip, self.count_head):
            b.setStyleSheet(f"QToolButton {{ border:0; padding:2px 6px; background:transparent;"
                            f" color:{c['dim']}; border-radius:5px; }}"
                            f" QToolButton:hover {{ background:{c['lit']}; }}")
        self.figure.setStyleSheet(f"QToolButton {{ border:1px solid {c['tab_line']}; padding:0 4px;"
                                  f" background:transparent; color:{c['text']}; border-radius:4px; }}"
                                  f" QToolButton:hover {{ background:{c['lit']}; }}")
        for w in (self.problem_line, self.sql_line, self.files_line, self.activity_line):
            w.setStyleSheet(f"color:{c['dim']};")
