"""The Plan's "Other things" sub tab ("Home and Plan", piece 6): the project's things that are not weenies, planned the same way.

Top to bottom, as he drew it: the line "The project's other things, planned the same way: …", the buttons Add ▾
(a menu of the kinds), Open, Group…, Remove, a thin divider, Import CSV…, Export CSV…, and at the right the
count "6 rows · 3 made · 1 completed"; the table Kind, Name or number, Group, Note, Status; and under it the
legend "Planned: a row only", "Made: its file is in the project", "Completed: you ticked Completed".

**Made is worked out, never saved** (`core.planother.made_file`): the project's quest, event, recipe, landblock
or treasure table file of that name or number, from the files the project index read (`core.references`'s
`Kept`: `named_file`, `numbered_file`), so no folder is walked here and the window's thread only looks a
name up. Until the index has read the project every row reads Planned and the tab says "Reading the project…".
Open (and a double click on a made row) opens the file in its own editor through the hand-off, as the Explorer
does (`send_open_quest`, `send_open_event`, `send_open_recipe`, `send_open_landblock_tab`, `send_open_treasure`).

**Rows are not under group headings here**: the Weenies table's headings are part of
its two-level model, which is worked for WCIDs; this table is flat with a Group column, the same groups.
A made row's Kind and Name or number are not typed in the cell (a made row is that file); Note always is;
Completed is ticked in the Inspector. A quest's or an event's name with a space is refused, saying so
(`core.planother.problem`). The plan is saved at once, as on Weenies.
"""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPointF, QRect, Qt
from PySide6.QtGui import QAction, QFontMetrics, QKeySequence, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHeaderView, QLabel, QMenu, QPushButton,
                               QStyle, QStyledItemDelegate, QTableView, QVBoxLayout, QWidget)

from core import planother, rightclick
from core.planfacts import READING
from core.projectplan import OTHER_KINDS, PlanError
from core.roomy import Flow, loose, narrow

from . import rows as R, tablelook
from .lines import Divider

INTRO = ("The project's other things, planned the same way: a row holds the name or number, and you tick it "
         "Completed when it is done. Each opens in its own editor.")
COLUMNS = ("Kind", "Name or number", "Group", "Note", "Status")
KIND_C, NAME_C, GROUP_C, NOTE_C, STATUS_C = range(5)
ADD, OPEN, GROUP, REMOVE = "Add ▾", "Open", "Group…", "Remove"
ADD_MENU, GROUP_MENU, REMOVE_ROW = "Add", "Group", "Remove from the plan"
LEGEND_WORDS = ((planother.PLANNED, "Planned"), (planother.MADE, "Made"), (planother.COMPLETED, "Completed"))
DOT_KEY = {planother.PLANNED: R.PLANNED, planother.MADE: R.PROGRESS, planother.COMPLETED: R.COMPLETED}
ADD_TIP = "Add a row of a kind: a quest row, event, recipe, landblock or treasure table"
OPEN_TIP = "Open the picked rows in their own editors (a row is made once its file is in the project)"
OPEN_NONE_TIP = "Open: none of the picked rows is made yet"
GROUP_TIP = "Put the picked rows in a group"
REMOVE_TIP = "Take the picked rows out of the plan (Delete). No file is touched"
NO_GROUP_ROW, NEW_GROUP = "No group", "New group…"
NEW_GROUP_TITLE, NEW_GROUP_ASK = "New group", "The new group's name:"
ADDED = "Added a row to the plan ({kind}): type its name or number in the Name or number cell."
REMOVED = "Took {rows} out of the plan. No file was touched."
GROUPED = "Put {rows} in {group}."
UNGROUPED = "Put {rows} in no group."
MADE_FIXED = "{kind} {name} is made: its file is {file}. Change the name by taking the row out of the plan and adding it again."
NOT_OPEN = "None of the picked rows is made yet."
NO_OPENER = "No editor can open it in this window."
STATUS_TIPS = {planother.PLANNED: "Planned: a row only", planother.MADE: "Made: its file is in the project",
               planother.COMPLETED: "Completed: you ticked Completed"}


class OtherModel(QAbstractTableModel):
    """The plan's other-things rows, flat; `made` {id(row): the file's path}."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows, self.made, self.reading = [], {}, False
        self.edit = None              # the page's: edit(row, column, value) -> whether it took it

    def fill(self, rows, made, reading=False):
        self.beginResetModel()
        self.rows, self.made, self.reading = list(rows), dict(made), reading
        self.endResetModel()

    def row_at(self, index):
        return self.rows[index.row()] if index.isValid() and index.row() < len(self.rows) else None

    def is_made(self, row):
        return id(row) in self.made

    def state(self, row):
        return planother.status_of(row, self.is_made(row))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole and 0 <= section < len(COLUMNS):
            return COLUMNS[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        row = self.row_at(index)
        if row is None:
            return None
        col = index.column()
        if role in (Qt.DisplayRole, Qt.EditRole):
            return (row.kind, row.name, row.group or "", row.note,
                    planother.STATUS_WORDS[self.state(row)])[col]
        if role == R.STATUS_ROLE:
            return DOT_KEY[self.state(row)]
        if role == Qt.ToolTipRole and col == STATUS_C:
            return READING if self.reading else STATUS_TIPS[self.state(row)]
        if role == Qt.ToolTipRole and col in (KIND_C, NAME_C) and self.is_made(row):
            return f"Made: {self.made[id(row)]}"
        return None

    def flags(self, index):
        row = self.row_at(index)
        if row is None:
            return Qt.NoItemFlags
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if index.column() == NOTE_C or (index.column() in (KIND_C, NAME_C) and not self.is_made(row)):
            f |= Qt.ItemIsEditable
        return f

    def setData(self, index, value, role=Qt.EditRole):
        row = self.row_at(index)
        if row is None or role != Qt.EditRole or not (self.flags(index) & Qt.ItemIsEditable) or self.edit is None:
            return False
        if not self.edit(row, index.column(), "" if value is None else str(value)):
            return False
        self.dataChanged.emit(index, self.index(index.row(), STATUS_C))
        return True


class OtherDelegate(QStyledItemDelegate):
    """Kind a list in its cell; Status a small coloured dot and the word."""

    def createEditor(self, parent, option, index):
        if index.column() == KIND_C:
            combo = narrow(QComboBox(parent))
            combo.addItems(OTHER_KINDS)
            return combo
        return super().createEditor(parent, option, index)

    def setEditorData(self, editor, index):
        if isinstance(editor, QComboBox):
            editor.setCurrentIndex(max(editor.findText(index.data(Qt.EditRole) or ""), 0))
            return
        super().setEditorData(editor, index)

    def setModelData(self, editor, model, index):
        if isinstance(editor, QComboBox):
            model.setData(index, editor.currentText(), Qt.EditRole)
            return
        super().setModelData(editor, model, index)

    def paint(self, painter, option, index):
        if index.column() != STATUS_C:
            super().paint(painter, option, index)
            return tablelook.row_line(painter, option.rect)
        opt = option
        self.initStyleOption(opt, index)
        painter.save()
        selected = bool(opt.state & QStyle.State_Selected)
        if selected:
            painter.fillRect(opt.rect, opt.palette.highlight())
        pal = opt.palette
        rect = opt.rect.adjusted(6, 0, -4, 0)
        height = QFontMetrics(opt.font).height()
        d = max(6, height // 2)
        painter.setRenderHint(painter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(R.dot_colour(index.data(R.STATUS_ROLE), pal))
        painter.drawEllipse(QPointF(rect.left() + d / 2, rect.center().y() + 0.5), d / 2, d / 2)
        painter.setPen(pal.color(QPalette.HighlightedText if selected else QPalette.Text))
        painter.setFont(opt.font)
        painter.drawText(QRect(rect.left() + d + 6, rect.top(), rect.width() - d - 6, rect.height()),
                         Qt.AlignVCenter | Qt.AlignLeft, index.data(Qt.DisplayRole) or "")
        painter.restore()
        tablelook.row_line(painter, option.rect)


def divider():
    """A thin vertical line between the buttons and the CSV pair, in the theme's faint line colour (`lines.py`)."""
    return Divider()


class OthersPage(QWidget):
    """The sub tab. `host` is the Plan tab: it holds the plan, saves it, says things on the status line and
    shares the project index, the hand-off and the Inspector."""

    def __init__(self, host):
        super().__init__()
        self.host = host
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 0)
        self.intro = loose(QLabel(INTRO))
        self.intro.setWordWrap(True)
        lay.addWidget(self.intro)
        row = self.button_row = Flow()
        self.add_b = QPushButton(ADD)
        self.add_b.setToolTip(ADD_TIP)
        self.add_menu = QMenu(ADD_MENU, self)
        for kind in OTHER_KINDS:
            self.add_menu.addAction(kind).triggered.connect(lambda _c=False, k=kind: self.add(k))
        self.add_b.setMenu(self.add_menu)
        self.open_b = self._button(OPEN, OPEN_TIP, self.open_picked)
        self.group_b = QPushButton(GROUP)
        self.group_b.setToolTip(GROUP_TIP)
        self.group_menu = QMenu(GROUP_MENU, self)
        self.group_menu.aboutToShow.connect(self._fill_group_menu)
        self.group_b.setMenu(self.group_menu)
        self.remove_b = self._button(REMOVE, REMOVE_TIP, self.remove_picked)
        self.buttons = (self.add_b, self.open_b, self.group_b, self.remove_b)
        for b in self.buttons:
            row.addWidget(b)
        self.divider = divider()
        row.addWidget(self.divider)
        self.import_b, self.export_b = host.csv_buttons(row, self.import_csv, self.export_csv)
        self.counts = QLabel()
        self.counts.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.add_filling(self.counts)
        lay.addLayout(row)

        fm = QFontMetrics(self.font())
        self.model = OtherModel(self)
        self.model.edit = self._edited
        table = self.table = QTableView()
        table.setHorizontalHeader(tablelook.Header(Qt.Horizontal, table))
        table.setShowGrid(False)
        table.setModel(self.model)
        table.setItemDelegate(OtherDelegate(table))
        table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(fm.height() + 10)
        head = table.horizontalHeader()
        head.setStretchLastSection(True)
        head.setSectionResizeMode(QHeaderView.Interactive)
        for col, letters in ((KIND_C, 14), (NAME_C, 26), (GROUP_C, 18), (NOTE_C, 28)):
            table.setColumnWidth(col, fm.horizontalAdvance("M") * letters // 2 + 16)
        table.setMinimumHeight(fm.height() * 8)
        table.doubleClicked.connect(self._double_clicked)
        table.selectionModel().selectionChanged.connect(lambda *_: host._sync())
        self.delete_act = QAction(REMOVE, table)
        self.delete_act.setShortcut(QKeySequence.Delete)
        self.delete_act.setShortcutContext(Qt.WidgetShortcut)
        self.delete_act.triggered.connect(lambda _c=False: self.remove_b.click())
        table.addAction(self.delete_act)
        rightclick.attach(table, self._right_rows)
        lay.addWidget(table, 1)
        self.legend = QLabel()
        self.legend.setWordWrap(True)
        lay.addWidget(self.legend)

    def _button(self, words, tip, run):
        b = QPushButton(words)
        b.setToolTip(tip)
        b.clicked.connect(lambda _c=False: run())
        return b

    # ---- what is shown ------------------------------------------------------------------
    @property
    def plan(self):
        return self.host.plan

    def usable(self):
        return self.plan is not None and not self.plan.broken

    def made_files(self):
        """({id(row): path} for the rows made, whether the project is still being read)."""
        if not self.usable():
            return {}, False
        folders = self.host.folders()
        kept = self.host.refs.kept
        if not folders or not kept.has_read(folders):
            return {}, bool(folders)
        out = {}
        for r in self.plan.others:
            path = planother.made_file(kept, r.kind, r.name, folders)
            if path:
                out[id(r)] = path
        return out, False

    def refill(self):
        picked = [id(r) for r in self.picked()]
        made, reading = self.made_files()
        self.model.fill(self.plan.others if self.usable() else [], made, reading)
        sm = self.table.selectionModel()
        for i, r in enumerate(self.model.rows):
            if id(r) in picked:
                sm.select(self.model.index(i, 0), sm.SelectionFlag.Select | sm.SelectionFlag.Rows)
        self.sync()

    def sync(self):
        """The count line, the legend and the buttons' greying from what is in hand."""
        rows = self.model.rows
        self.counts.setText(planother.count_words(rows, self.model.is_made))
        pal = self.palette()
        self.legend.setText("   ".join(
            f'<span style="color:{R.dot_colour(DOT_KEY[k], pal).name()}">●</span> {w}: {planother.LEGEND[k]}'
            for k, w in LEGEND_WORDS))
        usable, picked = self.usable(), self.picked()
        self.add_b.setEnabled(usable)
        self.open_b.setEnabled(usable and any(self.model.is_made(r) for r in picked))
        self.open_b.setToolTip(OPEN_TIP if self.open_b.isEnabled() or not picked else OPEN_NONE_TIP)
        self.group_b.setEnabled(usable and bool(picked))
        self.remove_b.setEnabled(usable and bool(picked))
        self.import_b.setEnabled(usable)
        self.export_b.setEnabled(usable and bool(rows))
        self.table.setEnabled(usable)

    def picked(self):
        """The rows picked, in the plan's order."""
        sm = self.table.selectionModel()
        ids = {id(r) for r in (self.model.row_at(i) for i in sm.selectedRows(0)) if r is not None}
        return [r for r in self.model.rows if id(r) in ids]

    def pick(self, rows):
        sm = self.table.selectionModel()
        sm.clearSelection()
        ids = {id(r) for r in rows}
        for i, r in enumerate(self.model.rows):
            if id(r) in ids:
                sm.select(self.model.index(i, 0), sm.SelectionFlag.Select | sm.SelectionFlag.Rows)

    def inspect(self):
        """The Inspector for the rows picked here."""
        ins = self.host.inspector
        ins.show_others(self.picked() if self.usable() else [], self.plan.groups if self.plan is not None else [],
                        self.model.is_made)

    # ---- changing -----------------------------------------------------------------------
    def _saved(self, what="a change"):
        return self.host.save(what)

    def _change(self, rows, change, what="a change"):
        if not rows or not self.usable():
            return False
        try:
            for r in rows:
                change(r)
        except PlanError as exc:
            self.host.say(str(exc))
            self.host.reload()
            return False
        if not self._saved(what):
            return False
        self.host.refill()
        return True

    def add(self, kind):
        """Add ▾: a row of that kind, its name or number to be typed in the cell."""
        if not self.usable():
            return None
        try:
            row = self.plan.add_other(kind)
        except PlanError as exc:
            self.host.say(str(exc))
            return None
        if not self._saved(f"adding a {kind} row to Other things"):
            return None
        self.host.refill()
        self.pick([row])
        self.host.say(ADDED.format(kind=kind))
        return row

    def _file_of(self, row):
        return self.model.made.get(id(row))

    def open_rows(self, rows):
        """Open each made row's file in its own editor through the hand-off. What the opener said."""
        made = [(r, self._file_of(r)) for r in rows if self.model.is_made(r)]
        if not made:
            return ""
        handoff = self.host.handoff
        if handoff is None:
            return self.host.say(NO_OPENER)
        said = ""
        for r, path in made:
            send = {planother.QUEST_ROW: handoff.send_open_quest, planother.EVENT: handoff.send_open_event,
                    planother.RECIPE: handoff.send_open_recipe, planother.LANDBLOCK: handoff.send_open_landblock_tab,
                    planother.TREASURE: handoff.send_open_treasure}[r.kind]
            said = send(path)
        return said

    def open_picked(self):
        return self.open_rows(self.picked())

    def remove_picked(self):
        rows = self.picked()
        if not rows or not self.usable():
            return 0
        for r in rows:
            self.plan.remove(r)
        if self._saved(f"taking {R.plural(len(rows), 'row')} out of Other things"):
            self.host.refill()
            self.host.say(REMOVED.format(rows=R.plural(len(rows), "row")))
        return len(rows)

    def _fill_group_menu(self):
        m = self.group_menu
        m.clear()
        for g in (self.plan.groups if self.plan is not None else []):
            m.addAction(g).triggered.connect(lambda _c=False, g=g: self.set_group(g))
        m.addSeparator()
        m.addAction(NEW_GROUP).triggered.connect(lambda _c=False: self.new_group())
        m.addAction(NO_GROUP_ROW).triggered.connect(lambda _c=False: self.set_group(None))

    def set_group(self, group, rows=None):
        rows = self.picked() if rows is None else rows
        if not rows or not self.usable():
            return False
        if not self._change(rows, lambda r: self.plan.set_other(r, group=group),
                            f"putting {R.plural(len(rows), 'Other things row')} in {group}" if group else
                            f"taking {R.plural(len(rows), 'Other things row')} out of their group"):
            return False
        words = R.plural(len(rows), "row")
        self.host.say(GROUPED.format(rows=words, group=rows[0].group) if group else UNGROUPED.format(rows=words))
        return True

    def new_group(self, rows=None):
        rows = self.picked() if rows is None else rows
        name = self.host.ask_text(self.host, NEW_GROUP_TITLE, NEW_GROUP_ASK)
        return self.set_group(name, rows) if name else False

    def mark_completed(self, on):
        """The Inspector's Completed on the rows picked here."""
        rows = self.picked()
        return self._change(rows, lambda r: self.plan.set_other(r, completed=bool(on)),
                            f"{'ticking' if on else 'unticking'} Completed on {R.plural(len(rows), 'Other things row')}")

    def _edited(self, row, column, value):
        """A cell typed in: the plan's rule applied and saved, or said why not."""
        try:
            if column == NAME_C:
                why = planother.problem(row.kind, value)
                if why:
                    self.host.say(why)
                    return False
                self.plan.set_other(row, name=value.strip())
            elif column == KIND_C:
                why = planother.problem(value, row.name)
                if why:
                    self.host.say(why)
                    return False
                self.plan.set_other(row, kind=value)
            elif column == NOTE_C:
                self.plan.set_other(row, note=value)
            else:
                return False
        except PlanError as exc:
            self.host.say(str(exc))
            return False
        if not self._saved(f"typing the {'Name' if column == NAME_C else 'Kind' if column == KIND_C else 'Note'} of an Other things row"):
            return False
        self._recheck()
        return True

    def _recheck(self):
        """Which rows are made, looked up again after a cell was typed in (the table is not filled again
        under the editor that is closing)."""
        self.model.made, self.model.reading = self.made_files()
        if self.model.rows:
            self.model.dataChanged.emit(self.model.index(0, 0), self.model.index(len(self.model.rows) - 1, STATUS_C))
        self.host._sync()

    # ---- clicks ---------------------------------------------------------------------------
    def _double_clicked(self, index):
        row = self.model.row_at(index)
        if row is not None and self.model.is_made(row) and index.column() != NOTE_C:
            self.open_rows([row])

    def _right_rows(self, hit):
        if hit is None:
            return [self.add_menu]
        return [rightclick.Row(self.open_b, bold=True), None, self.group_menu, None,
                rightclick.Row(self.host.inspector.other_completed, shown=True),
                None, rightclick.Row(self.remove_b, words=REMOVE_ROW)]

    # ---- CSV --------------------------------------------------------------------------------
    def import_csv(self):
        return self.host.import_csv("others")

    def export_csv(self):
        return self.host.export_csv("others")
