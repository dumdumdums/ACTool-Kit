"""The Landblock editor's lists and the small windows that choose a weenie or a
generator: the weenie names' model, the picker by Place,
the linkable generator question and the new generator form (`view.py`'s docstring
says how the editor works).

Split out of `view.py` with no change. `build_template_page` is the
template page both the generator-alone window and the How placed pane make.
"""
from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QFrame, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

from core import newgen, settings
from core.projects import NO_PROJECT
from core.roomy import narrow

from .common import K, LINK_ALL, LINK_LABEL, NAMES_SHOWN, PICKER_SHOWN, ROW


def build_template_page(host, add_tip):
    """The Shape / How many / Rows / Radius page of a generator's template (a ring, a
    line or a grid of rows), made on `host`: its `tpl_*` widgets, wired to the host's
    `_update_template` and `add_template`. `add_tip` is the Add button's tooltip, which
    differs between the two editors."""
    page = QWidget()
    form = QFormLayout(page)
    form.setRowWrapPolicy(QFormLayout.WrapLongRows)
    host.tpl_kind = narrow(QComboBox(), 6)
    host.tpl_kind.addItems(["Ring", "Line", "Grid"])
    host.tpl_count = QSpinBox()
    host.tpl_count.setRange(1, 200)
    host.tpl_count.setValue(6)
    host.tpl_rows = QSpinBox()
    host.tpl_rows.setRange(1, 50)
    host.tpl_rows.setValue(2)
    host.tpl_size = QDoubleSpinBox()
    host.tpl_size.setRange(0.1, 200.0)
    host.tpl_size.setDecimals(2)
    host.tpl_size.setValue(3.0)
    host.tpl_size.setSuffix(" m")
    host.tpl_facing = narrow(QComboBox(), 6)
    host.tpl_facing.addItems(["Outward", "Inward", "As the generator"])
    host.tpl_heading = QDoubleSpinBox()
    host.tpl_heading.setRange(0.0, 360.0)
    host.tpl_heading.setWrapping(True)
    host.tpl_heading.setSuffix("°")
    host.tpl_add = QPushButton("Add these rows")
    host.tpl_add.setToolTip(add_tip)
    host.tpl_note = QLabel()
    host.tpl_note.setWordWrap(True)
    form.addRow("Shape", host.tpl_kind)
    form.addRow("How many (columns)", host.tpl_count)
    form.addRow("Rows (a grid)", host.tpl_rows)
    form.addRow("Radius or spacing", host.tpl_size)
    form.addRow("A ring faces", host.tpl_facing)
    form.addRow("Line or grid turned to", host.tpl_heading)
    form.addRow(host.tpl_add)
    form.addRow(host.tpl_note)
    for w in (host.tpl_kind, host.tpl_facing):
        w.currentIndexChanged.connect(lambda *_a: host._update_template())
    for w in (host.tpl_count, host.tpl_rows, host.tpl_size, host.tpl_heading):
        w.valueChanged.connect(lambda *_a: host._update_template())
    host.tpl_add.clicked.connect(host.add_template)
    return page


def name_rows(names):
    """A weenie list's rows, (WCID, name, the text searched), by WCID."""
    return [(w, n, f"{w} {n}".lower()) for w, n in sorted(names.items())]


class NameModel(QAbstractListModel):
    """Weenies to place: the stock names and the weenie folders', searched on
    their WCID and name; at most NAMES_SHOWN rows shown for one search."""

    def __init__(self, shown=NAMES_SHOWN):
        super().__init__()
        self.all, self.rows, self.query = [], [], ""
        self.shown = shown

    def set_names(self, names, rows=None):
        """`rows`: `name_rows(names)` made once for the page's three weenie lists, which
        hold the same names (each never changes the list it is given)."""
        self.beginResetModel()
        self.all = name_rows(names) if rows is None else rows
        self._filter()
        self.endResetModel()

    def set_filter(self, query):
        self.beginResetModel()
        self.query = query.strip().lower()
        self._filter()
        self.endResetModel()

    def _filter(self):
        q = self.query
        self.rows = [r for r in self.all if not q or q in r[2]][:self.shown]

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        wcid, name, _t = self.rows[index.row()]
        if role == Qt.DisplayRole:
            return f"{wcid}  {name}"
        if role == Qt.UserRole:
            return wcid
        if role == Qt.SizeHintRole:
            return ROW
        return None


class WeeniePicker(QFrame):
    """The small search the weenie-to-place button on the row opens: a WCID or part of a name, the
    first PICKER_SHOWN weenies that match; Enter or a click picks one."""
    chosen = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Popup)
        self.setFrameShape(QFrame.StyledPanel)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.search = QLineEdit()
        self.search.setPlaceholderText("WCID or part of a name")
        self.model = NameModel(PICKER_SHOWN)
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setUniformItemSizes(True)
        self.list.setFixedHeight(ROW.height() * PICKER_SHOWN + 6)
        v.addWidget(self.search)
        v.addWidget(self.list)
        self.resize(280, self.sizeHint().height())
        self.search.textChanged.connect(self.model.set_filter)
        self.search.returnPressed.connect(lambda: self.choose(0))
        self.list.activated.connect(lambda index: self.choose(index.row()))
        self.list.clicked.connect(lambda index: self.choose(index.row()))

    def choose(self, row):
        """Pick the weenie on that row of what the search shows."""
        if not 0 <= row < self.model.rowCount():
            return
        wcid = self.model.data(self.model.index(row, 0), Qt.UserRole)
        self.hide()
        self.chosen.emit(wcid)


def basic_boxes():
    """A number box for each of a generator's basics (`newgen.BASICS`), by key, at
    its default: asked wherever a generator is made."""
    out = {}
    for key, _label, most, suffix, tip in newgen.BASICS:
        box = QDoubleSpinBox()
        box.setRange(0.0, most)
        box.setDecimals(1 if suffix else 0)
        box.setSuffix(suffix)
        box.setValue(float(newgen.BASIC_DEFAULTS[key]))
        box.setToolTip(tip)
        if not suffix:
            box.setSpecialValueText("as its rows want")
        out[key] = box
    return out


def basic_values(boxes):
    """What the boxes hold: {key: seconds, or a whole number}."""
    return {key: (boxes[key].value() if suffix else int(boxes[key].value()))
            for key, _label, _most, suffix, _tip in newgen.BASICS}


class LinkableAsk(QDialog):
    """"A new one..." under the linkable way: the short list of linkable generators by their timer,
    and a tick, "Show all of Base ACE's" (off by default, remembered), for the whole of ACE's."""

    def __init__(self, parent, choices_for):
        super().__init__(parent)
        self.setWindowTitle(LINK_LABEL.rstrip("\u2026"))
        self.choices_for = choices_for
        lay = QVBoxLayout(self)
        ask = QLabel("Which generator? Every weenie placed after it is linked to it, and comes back as it says:")
        ask.setWordWrap(True)
        lay.addWidget(ask)
        self.listing = QListWidget()
        self.listing.itemDoubleClicked.connect(lambda _i: self.accept() if self.chosen() is not None else None)
        lay.addWidget(self.listing)
        self.all_box = QCheckBox(LINK_ALL)
        self.all_box.setChecked(settings.load_value(K + "linkall", False, bool))
        self.all_box.toggled.connect(self._toggled)
        lay.addWidget(self.all_box)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.fill()

    def fill(self):
        self.listing.clear()
        for wcid, line, why in self.choices_for(self.all_box.isChecked()):
            it = QListWidgetItem(f"{line}  [{why}]" if why else line)
            it.setData(Qt.UserRole, wcid)
            if why:                                  # not now: greyed, with the reason on hover
                it.setFlags(Qt.NoItemFlags)
                it.setToolTip(why)
            elif wcid is None:                       # a heading: not a choice
                it.setFlags(Qt.NoItemFlags)
                f = it.font()
                f.setBold(True)
                it.setFont(f)
            self.listing.addItem(it)
        for k in range(self.listing.count()):
            if self.listing.item(k).data(Qt.UserRole) is not None and self.listing.item(k).flags() & Qt.ItemIsSelectable:
                self.listing.setCurrentRow(k)
                break

    def _toggled(self, on):
        settings.save_value(K + "linkall", on)
        self.fill()

    def chosen(self):
        it = self.listing.currentItem()
        return it.data(Qt.UserRole) if it is not None else None


class NewGenForm(QDialog):
    """The one small form "New generator…" asks: a name, and whether the generator
    itself stands in the landblock. It is saved into the current project (the
    Project menu's; the form names it and has no choice of its own), in its
    Weenies/Generators folder, under the WCID shown. The sums are `core.newgen`'s,
    shared with the Relative placement generator page."""

    def __init__(self, projects, taken, parent=None, dungeon=True):
        super().__init__(parent)
        self.projects, self.taken = projects, taken
        self.setWindowTitle("New generator")
        self.name = QLineEdit(newgen.DEFAULT_NAME)
        self.name.setToolTip("The generator's Name; its class name is made from it")
        self.project, self.folder, self.message = newgen.current(projects)
        self.project_line = QLabel(f"{self.project} (the Project menu's)" if self.project else NO_PROJECT)
        self.project_line.setWordWrap(True)
        self.where = QLabel()
        self.where.setWordWrap(True)
        self.instance = QCheckBox("Also place the generator itself in this landblock "
                                  "(a landblock instance)")
        self.instance.setChecked(True)
        self.say = QLabel(
            "A generator spawns things only where it stands. Ticked, the generator is "
            f"written as a new landblock instance, so it is made {'in this dungeon' if dungeon else 'here, on the open land'}. Unticked, "
            "its spot is only where its rows are worked out from, and no instance row is "
            "written.")
        self.say.setWordWrap(True)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.addRow("Name", self.name)
        form.addRow("Project", self.project_line)
        form.addRow(self.where)
        form.addRow(self.instance)
        form.addRow(self.say)
        self.basics = basic_boxes()         # regen time, delay, how many: his "basic functions"
        for key, label, _most, _suffix, _tip in newgen.BASICS:
            form.addRow(label, self.basics[key])
        form.addRow(self.buttons)
        self._shown()

    def wcid(self):
        return newgen.next_wcid(self.projects, self.project, self.folder, self.taken)

    def _shown(self):
        free, why = self.wcid()
        if free is not None:
            self.where.setText(f"Saved as WCID {free} in {self.folder}")
        else:
            self.where.setText(why or self.message or NO_PROJECT)
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(free is not None)

    def request(self):
        """The newgen.Request the form holds, or None while no WCID can be given."""
        free, _why = self.wcid()
        if free is None:
            return None
        return newgen.Request(self.name.text().strip() or newgen.DEFAULT_NAME,
                              self.project, self.folder, free, self.instance.isChecked(),
                              **basic_values(self.basics))
