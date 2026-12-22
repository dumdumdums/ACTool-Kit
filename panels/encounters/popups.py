"""The small windows the Build page opens at a box: the Add window, the search
for a creature or an item, the menus, and a template's few questions.

The author's board has no side panel: choosing happens at the box. Each of these
is opened by the Builder through an attribute (`ask_add`, `ask_menu`,
`ask_weenie`, `ask_form`), so a test replaces them and never meets a window
that waits; the Add window's own right-click menu is its `row_menu`. Every window here
opens centred on the Encounters panel, put there by `core.windowfit.centre_on`
(wholly inside the screen's available area, its list the part that shrinks); the point a
caller gives is used only when there is no panel. Menus still open at the point clicked;
a double click on a row is read from the mouse's own event (`eventFilter`).

* `run_menu` shows `core.encounter.links` Items as a menu with sub-menus; an
  item with a tick is a signal the weenie has, on or off.
* `AddWindow`: "+ Add" at a box (`run_add`), and the search for a weenie on
  its own (`run_picker`). Plain buttons down the left, one a group of "+ Add"
  (`links.add_rows`); on the right the group's rows under their headings, the
  group's words over them and the row picked out explained under them, on
  screen. A group of one row takes it when clicked (Event, a saved encounter,
  Creature and Item under a generator); the group last opened is shown next
  time, never taken just for being shown. A row that needs a weenie turns the
  right side into the weenie list, with Back: a search line that has the keys
  from the start, a "Library:" drop-down (the Project panel's kinds, then "All
  (by WCID or name)", `core.weenielist`), and the library's rows listed before
  anything is typed - the folders' own first, then base ACE's - in a table
  model with rows of one height, never a widget a row; the placeholder row last
  once a name is typed. A click picks a row out; a double click, Enter, "Use
  this weenie" or a right click's "Use this weenie" takes it; Up and Down in the
  search line move the list, typing in the list goes on in the search line; Esc
  goes back, then shuts. For "From the project folder…" the list is the
  project's own generators or Creatures (`links.made_before`), with what each
  is and how many rows it has, no library and no placeholder. Each kind's
  library last used is remembered. Base ACE's rows are read on the panel's
  reader thread (`view._Reader.shelve`); a window open before they arrive says
  so and fills when they do (`set_base`).
* `FormPopup`: a template's questions as a short form (`templates.Param`): a
  name, a signal or an event (a `PickLine`: this fight's own names first, each with who
  sends or starts it, then the project's; typing allowed), counts, and a
  choice of a few shown as buttons one under another with a short line under
  them (`RadioChoice`, as the deaths counter's "After sending").
* `SavedList`: the saved encounters (`core.encounter.saved`), to pick one to
  make again or, as "Saved encounters…", to rename and delete them.
* `NamesForm`: "New from a saved encounter…"'s one form - first, in one
  list, every node not made by a template with a drop-down of what it holds
  (as saved to begin with, another weenie found in the search window, or a
  placeholder); then find-and-replace pairs for the names, and under them
  every WCID and name it makes, old to new, worked out again as he types (`saved.plan`, a few milliseconds even
  for the largest tree); Make is off, and what is taken is said, while a new
  signal or event is already the project's (a weenie name may stay the same).
* `FreshBox`: a drop-down filled again just before it opens.
"""
from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QKeyEvent, QPalette, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QApplication, QCheckBox, QComboBox, QCompleter, QDialog,
                               QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMenu, QPushButton, QRadioButton, QSpinBox,
                               QStackedWidget, QStyle, QTableView, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
                               QWidgetAction)

from core.counting import counted
from core import projects as PROJ
from core import rightclick
from core import settings
from core import weenielist as wl
from core.encounter import fightsignals as fs
from core.encounter import links as lk
from core.encounter import saved as sv
from core.roomy import button_row, enable_row, loose, narrow, scrolling
from core.windowfit import centre_on

ALWAYS = "always"           # a chance of -1, as a generator row's spin box shows it
ROWS = 12                   # hits in sight without scrolling
NAMES_HINT, NAMES_TIP = "name, name", "Names, separated by commas"
ADD_KEY = "panel.encounters.add."      # the group and each kind's library last used


def _luminance(c):
    """WCAG relative luminance of a QColor."""
    def lin(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c.redF()) + 0.7152 * lin(c.greenF()) + 0.0722 * lin(c.blueF())


def contrast(a, b):
    """WCAG contrast ratio of two QColors, 1 to 21."""
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


MIN_CONTRAST = 4.5


def secondary_colour(palette):
    """A grey for the words under a menu row, from the palette in use: the text colour
    moved toward the window colour as far as it goes while it still reads against the
    window (4.5:1). Light and Night both set a palette (`core.theme`), so it follows."""
    text, window = palette.color(QPalette.Text), palette.color(QPalette.Window)
    best = QColor(text)
    for step in range(1, 21):
        t = step * 0.05
        c = QColor.fromRgbF(*(text.getRgbF()[i] * (1 - t) + window.getRgbF()[i] * t for i in range(3)))
        if contrast(c, window) < MIN_CONTRAST:
            break
        best = c
    return best


def _label_action(menu, text, colour, indent):
    """A line of the menu that is not a choice: a label in a QWidgetAction that is off, so the
    keys and the mouse pass over it, drawn in `colour` in every palette group (an off action's
    own text is the style's pale disabled one)."""
    label = QLabel(text)
    pal = label.palette()
    for group in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
        pal.setColor(group, QPalette.WindowText, colour)
    label.setPalette(pal)
    label.setContentsMargins(menu.style().pixelMetric(QStyle.PM_MenuHMargin) + 8 + indent, 3, 8, 3)
    label.setAttribute(Qt.WA_TransparentForMouseEvents)
    act = QWidgetAction(menu)
    act.setDefaultWidget(label)
    act.setEnabled(False)
    act.label = label
    menu.addAction(act)
    return act


def build_menu(items, parent=None):
    """A QMenu of these Items; each action's data is the item's key. A `heading` row (the
    question a menu asks) is in the palette's text colour and the line under a row (`note`) in
    `secondary_colour`; neither is a choice."""
    menu = QMenu(parent)
    for it in items:
        if it.label == "-":
            menu.addSeparator()
        elif it.sub is not None:
            sub = build_menu(it.sub, menu)
            sub.setTitle(it.label)
            menu.addMenu(sub)
        elif it.heading:
            _label_action(menu, it.label, menu.palette().color(QPalette.Text), 0)
        else:
            act = QAction(it.label, menu)
            act.setData(it.key)
            if it.checked is not None:
                act.setCheckable(True)
                act.setChecked(bool(it.checked))
            if it.tip:
                act.setToolTip(it.tip)
            act.setEnabled(it.enabled)
            menu.addAction(act)
            line = it.note or (it.tip if not it.enabled and it.tip not in it.label else "")     # a greyed row says why under itself too
            if line:                    # one line under it, saying what it does
                _label_action(menu, line, secondary_colour(menu.palette()), 14)
    menu.setToolTipsVisible(True)
    return menu


def panel_of(parent):
    """The Encounters panel a pop-up is centred on: the page's `panel`, else the
    parent itself; None with no parent."""
    return getattr(parent, "panel", None) or parent


def run_menu(parent, items, pos):
    """Show the menu at `pos` and return the key picked, or None."""
    menu = build_menu(items, parent)
    act = menu.exec(pos)
    return act.data() if act is not None else None


class AddWindow(QDialog):
    """"+ Add" at a box, or the search for a weenie on its own (`search`).

    Add: a plain button down the left for each group (`links.add_rows`); on the
    right the group's rows under their headings, and the row picked explained in
    words under them. A group of one row takes it when its button is clicked. A
    row that needs a weenie turns the right side into the weenie list, with Back.
    `result_value` is (step key, the weenie picked or None).

    The weenie list: the search line has the keys from the start; a library
    drop-down (creatures and items: `core.weenielist.LIBRARIES`); the rows in a
    table model (`weenielist.RowsModel`), shown before anything is typed; a
    click picks a row out, a double click, Enter, "Use this weenie" or the right
    click's "Use this weenie" takes it. For one already made (`links.MADE`) the
    list is the project's own, as `links.made_before` gives it, with no library
    and no placeholder. `result_value` is ("wcid", wcid, count) or
    ("placeholder", name, count).

    Esc goes back from the weenie list to the groups, and closes from the groups
    (or from a search opened on its own). The group and each kind's library last
    used are remembered."""

    def __init__(self, enc, box_kind=None, search=None, title="", parent=None, folders=None, new=(), base=None,
                 make=True, planned=None):
        super().__init__(parent)
        self.planned = planned                      # {WCID: library}: the Plan's kinds (`weenielist.Shelf`)
        self.make = make                            # the list ends with "Make a placeholder named …"
        self.enc, self.folders, self.new, self.base = enc, folders, set(new or ()), base
        self.alone = search is not None             # a search on its own: no groups, no Back
        self.result_value = None
        self.key = None                             # the row taken, while its weenie is looked for
        self.kind = search or ""                    # what the weenie list looks for
        self.made = False
        self.shelf = None
        self.groups = [] if self.alone else lk.add_rows(box_kind)
        self.row_menu = lambda items, pos: run_menu(self, items, pos)    # a test replaces it
        self.setWindowTitle(title or ("Find a weenie" if self.alone else "Add"))
        outer = QHBoxLayout(self)
        # the groups, as plain buttons down the left
        self.group_buttons = []
        left = QVBoxLayout()
        for i, g in enumerate(self.groups):
            b = QPushButton(g.label)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setAutoDefault(False)
            b.setToolTip(g.words)
            b.clicked.connect(lambda _c=False, at=i: self.show_group(at, take_one=True))
            left.addWidget(b)
            self.group_buttons.append(b)
        left.addStretch(1)
        if self.groups:
            outer.addLayout(left)
        self.pages = QStackedWidget()
        outer.addWidget(self.pages, 1)
        # the page of a group's rows
        rows_page = QWidget()
        col = QVBoxLayout(rows_page)
        col.setContentsMargins(0, 0, 0, 0)
        self.group_words = loose(QLabel(""))
        self.group_words.setWordWrap(True)
        col.addWidget(self.group_words)
        self.rows = QListWidget()
        self.rows.setUniformItemSizes(True)
        self.rows.currentItemChanged.connect(lambda *_: self._explain())
        self.rows.setContextMenuPolicy(Qt.CustomContextMenu)
        self.rows.customContextMenuRequested.connect(self._row_right_click)
        self.rows.installEventFilter(self)
        self.rows.viewport().installEventFilter(self)       # a double click is read there (`eventFilter`)
        col.addWidget(self.rows, 1)
        self.explain = loose(QLabel(""))
        self.explain.setWordWrap(True)
        self.explain.setMinimumHeight(self.explain.fontMetrics().lineSpacing() * 2 + 4)
        col.addWidget(self.explain)
        self.choose_button = QPushButton("Choose")
        self.choose_button.setAutoDefault(False)
        self.choose_button.clicked.connect(self.choose)
        self.cancel_button = self._cancel()
        col.addLayout(button_row(self.choose_button, self.cancel_button))
        self.pages.addWidget(rows_page)
        # the page of the weenie list
        list_page = QWidget()
        col = QVBoxLayout(list_page)
        col.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.back = QPushButton("‹ Back")
        self.back.setAutoDefault(False)
        self.back.setToolTip("Back to the list of things to add (Esc)")
        self.back.clicked.connect(self.go_back)
        top.addWidget(self.back)
        self.heading = loose(QLabel(""))
        top.addWidget(self.heading, 1)
        col.addLayout(top)
        self.back.setVisible(not self.alone)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Type a WCID or part of a name")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda *_: self.find())
        self.search.returnPressed.connect(self.take)
        self.search.installEventFilter(self)
        col.addWidget(self.search)
        lib_row = QHBoxLayout()
        self.library_label = QLabel("Library:")
        lib_row.addWidget(self.library_label)
        self.library = narrow(QComboBox(), 14)
        self.library.addItems([wl.shown(k) for k in wl.LIBRARIES])
        self.library.setToolTip("Which weenies are listed. \"All\" lists every one, whatever it is.")
        self.library.currentIndexChanged.connect(lambda *_: self._library_picked())
        lib_row.addWidget(self.library)
        lib_row.addStretch(1)
        col.addLayout(lib_row)
        height = self.fontMetrics().height() + 6
        self.model = wl.RowsModel(["WCID", "Name", "What it is", "From"], height, self)
        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SingleSelection)
        self.view.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.view.verticalHeader().hide()
        self.view.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.view.verticalHeader().setDefaultSectionSize(height)
        self.view.horizontalHeader().setStretchLastSection(True)
        self.view.setWordWrap(False)
        self.view.setShowGrid(False)
        self.view.setColumnWidth(0, 80)
        self.view.setColumnWidth(1, 210)
        self.view.setColumnWidth(2, 90)
        self.view.setMinimumHeight(height * (ROWS + 1) + 8)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._weenie_right_click)
        self.view.installEventFilter(self)
        self.view.viewport().installEventFilter(self)
        col.addWidget(self.view, 1)
        bar = QHBoxLayout()
        self.count_label = QLabel("How many")
        bar.addWidget(self.count_label)
        self.count = QSpinBox()
        self.count.setRange(1, 1000)
        self.count.setToolTip("How many it makes at a time, and at most alive; for a drop, how many in the stack")
        bar.addWidget(self.count)
        self.note = loose(QLabel(""))
        bar.addWidget(self.note, 1)
        self.use_button = QPushButton("Use this weenie")
        self.use_button.setAutoDefault(False)
        self.use_button.clicked.connect(self.take)
        bar.addWidget(self.use_button)
        self.list_cancel = self._cancel()
        bar.addWidget(self.list_cancel)
        col.addLayout(bar)
        self.pages.addWidget(list_page)
        self.resize(720, 480)
        if self.alone:
            self.open_list(search, title)
        elif self.groups:
            last = settings.load_value(ADD_KEY + "group", "") or ""
            at = next((i for i, g in enumerate(self.groups) if g.label == last), 0)
            self.show_group(at)

    def _cancel(self):
        """Cancel, last on either page: the window shut with nothing added. (Esc goes back a page first.)"""
        b = QPushButton("Cancel")
        b.setAutoDefault(False)
        b.clicked.connect(lambda _c=False: QDialog.reject(self))
        return b

    # ---- the groups ---------------------------------------------------------------
    def show_group(self, at, take_one=False):
        """Show a group's rows; clicked, a group of one row takes it at once."""
        g = self.groups[at]
        self.group_buttons[at].setChecked(True)
        settings.save_value(ADD_KEY + "group", g.label)
        self.pages.setCurrentIndex(0)
        self.group_words.setText(g.words)
        self.rows.clear()
        first = None
        for heading, items in g.sections:
            if heading:
                h = QListWidgetItem(heading)
                h.setFlags(Qt.NoItemFlags)
                h.setForeground(self.rows.palette().text())     # a heading, not a row greyed out
                f = h.font()
                f.setBold(True)
                h.setFont(f)
                self.rows.addItem(h)
            for it in items:
                row = QListWidgetItem(("    " if heading else "") + it.label)
                row.setData(Qt.UserRole, it.key)
                row.setData(Qt.UserRole + 1, it.tip)
                row.setData(Qt.UserRole + 2, it.enabled)
                row.setToolTip(it.tip)
                if not it.enabled:      # shown, explained, never taken (`choose`)
                    row.setForeground(self.rows.palette().color(QPalette.Disabled, QPalette.Text))
                self.rows.addItem(row)
                if first is None or (not first.data(Qt.UserRole + 2) and it.enabled):
                    first = row
        if first is not None:
            self.rows.setCurrentItem(first)
        self.rows.setFocus()
        if take_one and len(g.rows) == 1:
            return self.choose()
        return None

    def _explain(self):
        it = self.rows.currentItem()
        self.explain.setText(str(it.data(Qt.UserRole + 1) or "") if it is not None else "")

    def _row_right_click(self, pos):
        it = self.rows.itemAt(pos)
        if it is None or it.data(Qt.UserRole) is None:
            return None
        self.rows.setCurrentItem(it)
        if self.row_menu([lk.Item("Choose", "take", enabled=it.data(Qt.UserRole + 2) is not False)], self.rows.viewport().mapToGlobal(pos)) == "take":
            return self.choose()
        return None

    def choose(self):
        """Take the row picked out: a step that needs a weenie opens the list."""
        it = self.rows.currentItem()
        key = it.data(Qt.UserRole) if it is not None else None
        if key is None or it.data(Qt.UserRole + 2) is False:     # a heading, or a row greyed out
            return None
        step = lk.STEPS.get(key)
        if step is None or not step.search:
            self.result_value = (key, None)
            self.accept()
            return self.result_value
        self.key = key
        return self.open_list(step.search, step.title)

    def go_back(self):
        if self.alone or self.pages.currentIndex() == 0:
            return False
        self.key = None
        self.pages.setCurrentIndex(0)
        self.rows.setFocus()
        return True

    def reject(self):
        """Esc: back from the weenie list to the groups, else shut."""
        if not self.go_back():
            super().reject()

    # ---- the weenie list ----------------------------------------------------------
    def open_list(self, kind, title):
        self.kind, self.made = kind, kind in lk.MADE
        self.heading.setText(title)
        self.library_label.setVisible(not self.made)
        self.library.setVisible(not self.made)
        self.model.headers = ["WCID", "Name", "What it is"] if self.made else ["WCID", "Name", "What it is", "From"]
        if not self.made:
            want = settings.load_value(ADD_KEY + "library." + kind, "") or wl.DEFAULT.get(kind, wl.ALL)
            at = self.library.findText(wl.shown(want))
            self.library.blockSignals(True)
            self.library.setCurrentIndex(at if at >= 0 else self.library.count() - 1)
            self.library.blockSignals(False)
        self.pages.setCurrentIndex(1)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.find()
        self.search.setFocus()
        return None

    def set_base(self, rows):
        """Base ACE's weenies arrived from the reader's thread."""
        self.base = rows
        self.shelf = None
        if self.pages.currentIndex() == 1:
            self.find()

    def _library_picked(self):
        if not self.made and self.kind:
            settings.save_value(ADD_KEY + "library." + self.kind, wl.library_of(self.library.currentText()))
        self.find()

    def find(self, text=None):
        """List what is typed (all of the library with nothing typed), and the
        placeholder row last. What each row stands for is returned."""
        text = (self.search.text() if text is None else str(text)).strip()
        if self.made:
            found = lk.made_before(self.enc, self.kind, text, folders=self.folders)
            shown = [(w, n, what) for w, n, what in found]
            values = [("wcid", w) for w, _n, _what in found]
            said = f"{len(found):,} found" + (" (the first %d)" % lk.MOST_FOUND if len(found) >= lk.MOST_FOUND
                                               else "") + "."
        else:
            if self.shelf is None and self.base is not None:
                self.shelf = wl.Shelf(wl.folder_rows(self.enc, self.folders or (), self.new), self.base,
                                     self.planned)
            lib = wl.library_of(self.library.currentText())
            found = self.shelf.find(text, lib) if self.shelf is not None else []
            shown = [(w, n, wl.ONE.get(k, k), src) for w, n, k, src in found]
            values = [("wcid", r[0]) for r in found]
            if self.shelf is None:
                said = "Reading Base ACE's weenies…"
            else:
                said = f"{len(found):,} found."
                if not found and lib != wl.ALL:
                    other = len(self.shelf.find(text, wl.ALL))
                    if other:
                        said = f"None in {lib}; {other:,} in All."
            if self.make and text and not text.isdigit():
                shown.append(("new", f"Make a placeholder named \"{text}\"", f"Placeholder {self.kind}",
                              "made for this project"))
                values.append(("placeholder", text))
        self.model.set_rows(shown, values)
        if values:
            self.view.setCurrentIndex(self.model.index(0, 0))
        self.note.setText(said)
        return values

    def _current(self):
        at = self.view.currentIndex().row()
        return self.model.values[at] if 0 <= at < len(self.model.values) else None

    def take(self):
        """Take the row picked out, with how many."""
        got = self._current()
        if got is None:
            return None
        picked = (got[0], got[1], self.count.value())
        self.result_value = picked if self.alone else (self.key, picked)
        self.accept()
        return self.result_value

    def _rows_double_clicked(self, item):
        if item is not None and item.data(Qt.UserRole) is not None:       # not a heading
            self.rows.setCurrentItem(item)
            self.choose()

    def _double_clicked(self, index):
        if index.isValid():
            self.view.setCurrentIndex(self.model.index(index.row(), 0))
            self.take()

    def _weenie_right_click(self, pos):
        at = self.view.indexAt(pos)
        if not at.isValid():
            return None
        self.view.setCurrentIndex(self.model.index(at.row(), 0))
        what = self._current()
        label = "Make this placeholder" if what[0] == "placeholder" else "Use this weenie"
        if self.row_menu([lk.Item(label, "take")], self.view.viewport().mapToGlobal(pos)) == "take":
            return self.take()
        return None

    def eventFilter(self, obj, event):
        """Enter takes in either list; Up and Down move the list from the search
        line; typing in the weenie list goes to the search line."""
        if event.type() == QEvent.MouseButtonDblClick and event.button() == Qt.LeftButton:
            # Read here, not from the views' doubleClicked: a view signals it only when the row
            # pressed first is still there, and the list being filled again between the two clicks
            # (Base ACE's rows arriving, a search) made a double click do nothing, some times.
            at = event.position().toPoint()
            if obj is self.view.viewport():
                self._double_clicked(self.view.indexAt(at))
                return True
            if obj is self.rows.viewport():
                self._rows_double_clicked(self.rows.itemAt(at))
                return True
        if event.type() == QEvent.KeyPress:
            key = event.key()
            if obj is self.rows and key in (Qt.Key_Return, Qt.Key_Enter):
                self.choose()
                return True
            if obj is self.view and key in (Qt.Key_Return, Qt.Key_Enter):
                self.take()
                return True
            if obj is self.search and key in (Qt.Key_Up, Qt.Key_Down, Qt.Key_PageUp, Qt.Key_PageDown):
                QApplication.sendEvent(self.view, QKeyEvent(event.type(), key, event.modifiers()))
                return True
            if obj is self.view and event.text() and event.text().isprintable() and not event.modifiers() & (
                    Qt.ControlModifier | Qt.AltModifier):
                self.search.setFocus()
                self.search.insert(event.text())
                return True
        return super().eventFilter(obj, event)


def run_add(parent, enc, box_kind, pos, folders=None, new=(), base=None, keep=None):
    """"+ Add" at `pos`: (step key, weenie or None), or None. `keep(window or
    None)` is told the window while it is open, so base ACE's rows can reach it."""
    dlg = AddWindow(enc, box_kind, parent=parent, folders=folders, new=new, base=base)
    centre_on(dlg, panel_of(parent), pos)
    if keep is not None:
        keep(dlg)
    try:
        return dlg.result_value if dlg.exec() == QDialog.Accepted else None
    finally:
        if keep is not None:
            keep(None)


def run_picker(parent, enc, kind, title, pos, folders=None, new=(), base=None, keep=None, counted=True,
               make=True, planned=None):
    """The weenie list on its own: ("wcid", wcid, count), ("placeholder", name,
    count), or None. `counted` False: no "How many" (the count given back is 1)."""
    dlg = AddWindow(enc, search=kind, title=title, parent=parent, folders=folders, new=new, base=base,
                    make=make, planned=planned)
    if not counted:
        dlg.count_label.hide()
        dlg.count.hide()
    centre_on(dlg, panel_of(parent), pos)
    if keep is not None:
        keep(dlg)
    try:
        return dlg.result_value if dlg.exec() == QDialog.Accepted else None
    finally:
        if keep is not None:
            keep(None)


class RadioChoice(QWidget):
    """A `radio` Param: its choices as radio buttons, one under another, and its
    note in a short wrapped line under them. Read and set by the text of the
    button ticked, as a drop-down is."""

    currentTextChanged = Signal(str)

    def __init__(self, choices, value, note="", parent=None):
        super().__init__(parent)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        self.buttons = []
        for c in choices:
            b = QRadioButton(str(c))
            b.setChecked(str(c) == str(value))
            b.toggled.connect(lambda on, t=str(c): on and self.currentTextChanged.emit(t))
            col.addWidget(b)
            self.buttons.append(b)
        if self.buttons and not any(b.isChecked() for b in self.buttons):
            self.buttons[0].setChecked(True)
        self.note = QLabel(note)
        self.note.setWordWrap(True)
        if not note:
            self.note.hide()
        col.addWidget(self.note)

    def currentText(self):
        return next((b.text() for b in self.buttons if b.isChecked()), "")

    def setCurrentText(self, text):
        for b in self.buttons:
            if b.text() == text:
                b.setChecked(True)


class _Named(QStandardItem):
    """A row of a `PickLine`: shown with its words, given back (and typed over) as the bare name."""

    def __init__(self, name, shown):
        super().__init__(shown)
        self.bare = name

    def data(self, role=Qt.UserRole + 1):
        return self.bare if role == Qt.EditRole else super().data(role)


DIVIDER_INK = "#808080"


class _ClickThrough(QObject):
    """On a `PickLine`'s list of suggestions: a click outside it closes it **and** does what it was aimed at,
    when that is a button. The cause is QCompleter's own filter on
    its list, which on every platform hides the list on a press outside it and swallows the press. This filter
    is put on after it, so it runs first: the list is hidden as before, and an enabled button under the press
    (Add, OK, Cancel, × …) is clicked. A press on anything else only closes the list, as before."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.MouseButtonPress and not obj.rect().contains(ev.position().toPoint()):
            at = ev.globalPosition().toPoint()
            obj.hide()
            w = QApplication.widgetAt(at)
            if isinstance(w, QAbstractButton) and w.isEnabled():
                QTimer.singleShot(0, w.click)
            return True
        return False


class _Divider(QStandardItem):
    """The row between a `PickLine`'s two groups: "Elsewhere in the project", greyed and in italics, never
    picked and never offered as a completion (its edit text is empty). Not Qt's own separator: the toolkit's
    style (Fusion, on every platform, `core.theme`) draws that in an editable drop-down as one pixel of
    #d9d9d9 on the list's white, about 1.4:1, which on Windows screen at 3x could not be made out.
    Its words are `DIVIDER_INK`, not the style's disabled grey (#bebebe on white, 1.9:1): 3.9:1 on Light's
    white and 4.9:1 on Night's #0f0a18."""

    def __init__(self, words):
        super().__init__(words)
        self.setFlags(Qt.NoItemFlags)
        self.setToolTip(words)
        self.setForeground(QColor(DIVIDER_INK))
        font = self.font()
        font.setItalic(True)
        self.setFont(font)

    def data(self, role=Qt.UserRole + 1):
        return "" if role == Qt.EditRole else super().data(role)


class PickLine(QComboBox):
    """A field asking a signal or an event: an editable drop-down. This fight's own
    names first, each "Name · sent by …" (`own`: [(name, words[, tip])]), then under a row reading
    "Elsewhere in the project" (`_Divider`, greyed; it cannot be picked) the project's others (`rest`);
    typing stays allowed. Read and set as a line is (`text`,
    `setText`, `textChanged`), and what it gives is the bare name: picking a row puts only its
    name in the line."""

    textChanged = Signal(str)

    def __init__(self, value, own=(), rest=(), parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        narrow(self, 14)
        model = QStandardItemModel(self)
        for name, words, *tip in own:
            item = _Named(name, f"{name} \u00b7 {words}" if words else name)
            item.setToolTip(tip[0] if tip else (words or name))
            model.appendRow(item)
        if own and rest:
            model.appendRow(_Divider(fs.DIVIDER))
        for name in rest:
            model.appendRow(_Named(name, name))
        self.own = len(own)
        self.setModel(model)
        comp = self.completer()
        comp.setCompletionMode(QCompleter.PopupCompletion)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        self.click_through = _ClickThrough(self)
        comp.popup().installEventFilter(self.click_through)       # after QCompleter's own, so it runs first
        self.view().setTextElideMode(Qt.ElideNone)
        self.setEditText(value)
        self.lineEdit().textChanged.connect(self.textChanged)

    def showPopup(self):
        wide = self.view().sizeHintForColumn(0) + 24
        self.view().setMinimumWidth(min(max(wide, self.width()), 720))
        super().showPopup()

    def text(self):
        return self.currentText()

    def setText(self, text):
        self.setEditText(text)

    def names(self):
        """[(shown, bare name)] of every row, the divider left out (a test reads it)."""
        m = self.model()
        return [(m.item(i).text(), m.item(i).data(Qt.EditRole)) for i in range(m.rowCount())
                if isinstance(m.item(i), _Named)]


class _DoubleClickSelects(QObject):
    """A double click in a number field selects the whole value, so typing replaces it. Qt selects
    one word, and a word stops at the point or the minus sign: "0.500" took "500", "-1" took "1"."""

    def __init__(self, spin):
        super().__init__(spin)
        self.spin = spin
        spin.lineEdit().installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonDblClick:
            self.spin.selectAll()
            return True
        return False


class FormPopup(QDialog):
    """A template's few questions. With `explain` (the template's, fn(values) ->
    (sentence, tooltip)), a line under them says in plain words what will happen
    with the answers as they stand, and its tooltip holds the detail. With
    `refuse`, an `explain` that raises ValueError refuses the answers: its
    sentence is shown and the OK button is off until they change. `ok` is the
    OK button's word."""

    def __init__(self, title, blurb, params, defaults=None, names=None, parent=None, explain=None,
                 refuse=False, ok="Add", tip=""):
        super().__init__(parent)
        self.params = list(params)
        self.fields = {}
        self.notes = {}                     # a field's one line under it, where its Param has a note
        self.explain = explain
        self.refuse = refuse
        self.buttons = None
        defaults, names = defaults or {}, names or {}
        self.setWindowTitle(title)
        col = QVBoxLayout(self)
        self.blurb = None
        if blurb:
            note = QLabel(blurb)
            note.setWordWrap(True)
            note.setToolTip(tip)              # the whole of it, where the blurb is the short words
            col.addWidget(note)
            self.blurb = note
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        col.addLayout(form)
        for prm in self.params:
            w = self._field(prm, defaults.get(prm.key, prm.default), names)
            w.setToolTip("\n".join(t for t in (NAMES_TIP if prm.kind == "events" else "", prm.tip) if t))
            self.fields[prm.key] = w
            form.addRow(prm.label, w)
            if prm.note and prm.kind != "radio":      # one line under the field (a radio's is its own)
                line = QLabel(prm.note)
                line.setWordWrap(True)
                self.notes[prm.key] = line
                form.addRow("", line)
        self.said = QLabel("")
        self.said.setWordWrap(True)
        if explain is None:                    # hidden only: shown, it is put in its box below, not made a window
            self.said.hide()
        if explain is not None:
            area = scrolling(self.said)
            area.setFixedHeight(72)               # a wrapped line keeps one height and scrolls
            col.addWidget(area)
            for w in self.fields.values():
                for sig in ("textChanged", "valueChanged", "toggled", "currentTextChanged"):
                    if hasattr(w, sig):
                        getattr(w, sig).connect(lambda *_: self.explain_now())
                        break
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText(ok)
        if explain is not None:
            self.explain_now()
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        col.addWidget(self.buttons)
        self.setMinimumWidth(320)

    def _field(self, prm, value, names):
        if prm.kind in ("signal", "event"):            # a pick list: this fight's own first, then the project's
            own = list(names.get(prm.kind + " own") or ())
            mine = {n for n, *_ in own}
            rest = [n for n in (names.get(prm.kind) or ()) if n not in mine]
            w = PickLine(str(value or ""), own, rest)
        elif prm.kind in ("text", "events"):
            w = QLineEdit(", ".join(value) if isinstance(value, (list, tuple)) else str(value or ""))
            if prm.kind == "events":
                w.setPlaceholderText(NAMES_HINT)
        elif prm.kind == "number":
            w = QSpinBox()
            w.setRange(-1, 100000)
            w.setValue(int(value))
            _DoubleClickSelects(w)
        elif prm.kind == "count":                         # 1 upward: a count of things
            w = QSpinBox()
            w.setRange(1, 100000)
            w.setValue(max(int(value), 1))
            _DoubleClickSelects(w)
        elif prm.kind in ("decimal", "chance"):
            w = QDoubleSpinBox()
            w.setRange(-1, 86400)
            w.setDecimals(3)
            if prm.kind == "chance":                      # -1 is shown as the word; typing a number still works
                w.setSpecialValueText(ALWAYS)
            w.setValue(float(value))
            _DoubleClickSelects(w)
        elif prm.kind == "check":
            w = QCheckBox()
            w.setChecked(bool(value))
        elif prm.kind == "radio":
            w = RadioChoice(prm.choices, value, getattr(prm, "note", ""))
        elif prm.kind == "choice":
            w = narrow(QComboBox(), 14)
            w.addItems([str(c) for c in prm.choices])
            w.setCurrentText(str(value))
        elif prm.kind == "pattern":                           # the project's patterns, by name: never typed
            w = narrow(QComboBox(), 14)
            found = list(names.get("pattern") or ())
            for name, words in found:
                w.addItem(name, name)
                w.setItemData(w.count() - 1, f"{name}: {words}", Qt.ToolTipRole)
            if not found:
                w.addItem("(none in this project yet)", "")
                w.setItemData(0, "Make a pattern on the AoE hot spots tab and write its files: it is "
                                 "listed here then. Added now, the block is flagged until a pattern is picked.",
                              Qt.ToolTipRole)
            at = w.findData(str(value)) if value else -1
            w.setCurrentIndex(at if at >= 0 else 0)
        else:                                                 # pragma: no cover
            raise ValueError(prm.kind)
        return w

    def values(self):
        out = {}
        for prm in self.params:
            w = self.fields[prm.key]
            if prm.kind in ("text", "signal", "event"):
                out[prm.key] = w.text().strip()
            elif prm.kind == "events":
                out[prm.key] = [t.strip() for t in w.text().split(",") if t.strip()]
            elif prm.kind in ("number", "count", "decimal", "chance"):
                out[prm.key] = w.value()
            elif prm.kind == "check":
                out[prm.key] = w.isChecked()
            elif prm.kind == "pattern":
                out[prm.key] = w.currentData() or ""
            else:
                out[prm.key] = w.currentText()
        return out


    def explain_now(self):
        """The plain sentence, and its timeline as the tooltip, for the answers now."""
        refused = False
        try:
            sentence, tip = self.explain(self.values())
        except (ValueError, TypeError) as err:
            sentence, tip, refused = str(err), "", True
        self.said.setText(sentence)
        self.said.setToolTip(tip)
        if self.refuse and self.buttons is not None:
            self.buttons.button(QDialogButtonBox.Ok).setEnabled(not refused)


def run_form(parent, title, blurb, params, defaults, names, pos, explain=None, refuse=False, ok="Add", tip=""):
    dlg = FormPopup(title, blurb, params, defaults, names, parent, explain, refuse, ok, tip)
    centre_on(dlg, panel_of(parent), pos)
    return dlg.values() if dlg.exec() == QDialog.Accepted else None


class SavedList(QDialog):
    """The saved encounters: pick one to make again ("Use"), or, as the manager,
    rename and delete them. `ask_text(question, default)` and `ask_yes(question)`
    are the panel's, so a test answers them."""

    def __init__(self, ask_text, ask_yes, picking=True, parent=None, extra=None):
        super().__init__(parent)
        self.sv = sv
        self.extra = extra            # the templates folder's folder of them, listed after his own
        self.ask_text, self.ask_yes = ask_text, ask_yes
        self.picking = picking
        self.result_path = None
        self.rows = []
        self.setWindowTitle("New from a saved encounter" if picking else "Saved encounters")
        col = QVBoxLayout(self)
        self.list = QTreeWidget()
        self.list.setColumnCount(3)
        self.list.setHeaderLabels(["Name", "Weenies", "Saved"])
        self.list.setRootIsDecorated(False)
        self.list.setUniformRowHeights(True)
        self.list.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.list.setColumnWidth(0, 220)
        self.list.itemActivated.connect(lambda *_: self.use() if self.picking else None)
        col.addWidget(self.list)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        col.addWidget(self.note)
        self.buttons = {}
        for key, label, slot in (("use", "Use", self.use), ("rename", "Rename…", self.rename),
                                 ("delete", "Delete", self.delete), ("close", "Close", self.reject)):
            if key == "use" and not picking:
                continue
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, s=slot: s())
            self.buttons[key] = b
        col.addLayout(button_row(*self.buttons.values()))
        # a right click on a saved encounter: Use (when picking), Rename… and Delete, as their
        # buttons (core/rightclick.py)
        rightclick.attach(self.list, lambda hit: [self.buttons[k] for k in ("use", "rename", "delete")
                                                  if k in self.buttons] if hit is not None else [])
        self.fill()
        self.resize(460, 320)

    def fill(self, select=None):
        self.rows = self.sv.listing(self.extra)
        self.list.clear()
        items = []
        for name, path, when, n in self.rows:
            items.append(QTreeWidgetItem([name, str(n) if isinstance(n, int) else "cannot be read", when]))
            if isinstance(n, str):
                items[-1].setToolTip(0, n)
        self.list.addTopLevelItems(items)
        if items:
            at = next((i for i, r in enumerate(self.rows) if r[1] == select), 0)
            self.list.setCurrentItem(items[at])
        self.note.setText("" if items else "Nothing is saved yet: \"Save this encounter…\" on the Scripted fight tab "
                                           "saves the tree shown.")
        return self.rows

    def current(self):
        at = self.list.indexOfTopLevelItem(self.list.currentItem())
        return self.rows[at] if 0 <= at < len(self.rows) else None

    def use(self):
        row = self.current()
        if row is None:
            return None
        self.result_path = row[1]
        self.accept()
        return self.result_path

    def rename(self):
        row = self.current()
        if row is None:
            return None
        if row[0].endswith(self.sv.TEMPLATE_MARK):
            self.note.setText("That one is a template: rename its file in your templates folder.")
            return None
        new = self.ask_text(f"A new name for the saved encounter \"{row[0]}\"", row[0])
        if not new or new == row[0]:
            return None
        try:
            path = self.sv.rename(row[1], new)
        except FileExistsError:
            self.note.setText(f"There is already a saved encounter named \"{new}\": nothing was renamed.")
            return None
        except (OSError, ValueError) as err:
            self.note.setText(f"Not renamed: {err}")
            return None
        self.fill(path)
        self.note.setText(f"Renamed to \"{new}\".")
        return path

    def delete(self):
        row = self.current()
        if row is None or not self.ask_yes(f"Delete the saved encounter \"{row[0]}\"? Weenies already made "
                                           f"from it are not touched."):
            return False
        try:
            self.sv.delete(row[1])
        except OSError as err:
            self.note.setText(f"Not deleted: {err}")
            return False
        self.fill()
        self.note.setText(f"\"{row[0]}\" is deleted.")
        return True


def run_saved(parent, ask_text, ask_yes, pos, picking=True, extra=None):
    dlg = SavedList(ask_text, ask_yes, picking, parent, extra)
    centre_on(dlg, panel_of(parent), pos)
    return dlg.result_path if dlg.exec() == QDialog.Accepted else None


class NamesForm(QDialog):
    """"New from a saved encounter…"'s one form: what each node not from a
    template holds, then what to find and replace in the names, with the list of
    everything it makes, old to new, refreshed as it is typed. Make is off while
    a new signal or event is already the project's, or a node is left without a
    weenie.

    `pick(asked)` finds another weenie for a node - the Builder's search window
    and, for one of ACE's own, its copy-or-own question - and returns a
    `saved.Choice` or None; `name_stub(asked)` asks a placeholder's name;
    `template(asked, step key)` asks a template's answers for a generator or
    controller node,
    as "+ Add" asks them, and returns a `saved.Choice` or None. All three are
    replaced in tests."""
    PAIRS = 3
    OTHER, STUB_ROW, TEMPLATE_ROW = "other", "placeholder", "template"

    def __init__(self, prepared, parent=None, pick=None, name_stub=None, template=None):
        super().__init__(parent)
        self.sv = sv
        self.prepared = prepared
        self.plan = None
        self.pick = pick
        self.name_stub = name_stub
        self.template = template
        self.choices = {}             # old WCID -> Choice: the rows changed from what was saved
        self.boxes = {}               # old WCID -> its QComboBox
        self.setWindowTitle(f"New from \"{prepared.saved.name}\"")
        col = QVBoxLayout(self)
        asked = prepared.asked
        made = len(prepared.made_by)
        head = QLabel(f"{counted(made, 'node was made by a template and is', 'nodes were made by a template and are')} "
                      f"made again by it. "
                      + (f"{counted(len(asked), 'other node')}: say what each holds - each starts as it was saved, "
                         f"so Make with nothing changed makes the encounter as it was." if asked else
                         "No other node to ask about."))
        head.setWordWrap(True)
        col.addWidget(head)
        self.nodes = QTreeWidget()
        self.nodes.setColumnCount(2)
        self.nodes.setHeaderLabels(["Node", "Holds"])
        self.nodes.setRootIsDecorated(False)
        self.nodes.setColumnWidth(0, 210)
        for a in asked:
            where = f", {a.places} places" if a.places > 1 else ""
            it = QTreeWidgetItem([f"{a.old} {a.name} ({PROJ.shown(a.kind)}{where})", ""])
            it.setToolTip(0, it.text(0))
            self.nodes.addTopLevelItem(it)
            box = narrow(QComboBox(), 16)
            self._fill(box, a, prepared.default(a))
            box.activated.connect(lambda _i, a=a, box=box: self._chosen(a, box))
            self.nodes.setItemWidget(it, 1, box)
            self.boxes[a.old] = box
        col.addWidget(self.nodes, 1)
        self.nodes.setVisible(bool(asked))      # after it has its parent: before, it is a window
        note = QLabel(f"{counted(len(prepared.weenies), 'weenie is', 'weenies are')} made under new WCIDs of the "
                      f"project. Change "
                      f"their names - weenie and class names, signals, quest marks and events - by finding "
                      f"and replacing text (\"Room1\" by \"Room2\"), each pair in turn:")
        note.setWordWrap(True)
        col.addWidget(note)
        form = QFormLayout()
        self.finds, self.repls = [], []
        for i in range(self.PAIRS):
            f, r = QLineEdit(), QLineEdit()
            f.setPlaceholderText("find")
            r.setPlaceholderText("replace with")
            f.textChanged.connect(lambda *_: self.refresh())
            r.textChanged.connect(lambda *_: self.refresh())
            row = QHBoxLayout()
            row.addWidget(f)
            row.addWidget(r)
            form.addRow(f"{i + 1}.", row)
            self.finds.append(f)
            self.repls.append(r)
        col.addLayout(form)
        self.list = QTreeWidget()
        self.list.setColumnCount(3)
        self.list.setHeaderLabels(["What", "Now", "Becomes"])
        self.list.setRootIsDecorated(False)
        self.list.setUniformRowHeights(True)
        self.list.setColumnWidth(0, 90)
        self.list.setColumnWidth(1, 170)
        col.addWidget(self.list, 1)
        self.problem = QLabel("")
        self.problem.setWordWrap(True)
        self.problem.setStyleSheet("color: #d9534f;")
        col.addWidget(self.problem)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Make")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        col.addWidget(self.buttons)
        self.resize(600, 560)
        self.refresh()

    def _fill(self, box, a, current):
        """The rows of a node's drop-down: what it holds now first, what it held
        as saved, then another weenie and a placeholder, and for a generator or
        a controller each template "+ Add" offers one, under a heading for each
        of "+ Add"'s groups that cannot be chosen (`links.node_groups`)."""
        box.clear()
        seen = []
        for c in (current, self.prepared.default(a)):
            if c.words() not in seen:
                seen.append(c.words())
                box.addItem(c.words(), c)
        box.addItem("Another weenie…", self.OTHER)
        box.addItem("A placeholder…", self.STUB_ROW)
        if self.template is not None:
            for words, rows in lk.node_groups(a.kind):
                box.addItem(f"{words}:", None)              # a heading, as "+ Add" groups them: not chosen
                enable_row(box, box.count() - 1, False)
                for label, key in rows:
                    box.addItem(f"A template: {label}…", (self.TEMPLATE_ROW, key))
                    box.setItemData(box.count() - 1, lk.STEPS[key].title, Qt.ToolTipRole)
        box.setCurrentIndex(0)
        box.setToolTip(current.words())

    def set_choice(self, old, choice):
        """Hold `choice` in the node saved as `old`; None puts back what it held."""
        a = next(x for x in self.prepared.asked if x.old == old)
        if choice is None or choice.words() == self.prepared.default(a).words():
            self.choices.pop(old, None)
            choice = self.prepared.default(a)
        else:
            self.choices[old] = choice
        self._fill(self.boxes[old], a, choice)
        self.refresh()

    def _chosen(self, a, box):
        data = box.currentData()
        if data == self.OTHER:
            got = self.pick(a) if self.pick is not None else None
            return self.set_choice(a.old, got) if got is not None else self.set_choice(a.old, self.choice(a.old))
        if isinstance(data, tuple) and data[0] == self.TEMPLATE_ROW:
            got = self.template(a, data[1])
            return self.set_choice(a.old, got) if got is not None else self.set_choice(a.old, self.choice(a.old))
        if data == self.STUB_ROW:
            name = self.name_stub(a) if self.name_stub is not None else None
            if name:
                return self.set_choice(a.old, sv.Choice(sv.STUB, name=name))
            return self.set_choice(a.old, self.choice(a.old))
        return self.set_choice(a.old, data)

    def choice(self, old):
        a = next(x for x in self.prepared.asked if x.old == old)
        return self.choices.get(old) or self.prepared.default(a)

    def rules(self):
        return [(f.text(), r.text()) for f, r in zip(self.finds, self.repls) if f.text()]

    def refresh(self):
        """The plan for what is typed and chosen: every name old to new, and what is taken."""
        self.plan = self.sv.plan(self.prepared, self.rules(), self.choices)
        self.list.clear()
        rows = []
        for old, new in self.plan.wcids.items():
            c = self.plan.choice(old)
            rows.append(QTreeWidgetItem(["WCID", str(old), str(new) if c is None or c.how == sv.AS_SAVED
                                         else c.words()]))
        rows += [QTreeWidgetItem([what, str(old), str(new)]) for what, old, new in self.plan.names]
        self.list.addTopLevelItems(rows)
        self.problem.setText("Cannot be made: " + "; ".join(self.plan.collisions) + "." if self.plan.collisions
                             else "")
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(self.plan.ok)
        return self.plan


def run_names(parent, prepared, pos, pick=None, name_stub=None, template=None):
    dlg = NamesForm(prepared, parent, pick, name_stub, template)
    centre_on(dlg, panel_of(parent), pos)
    return dlg.plan if dlg.exec() == QDialog.Accepted else None
