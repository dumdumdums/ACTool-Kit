"""The NPC Builder's Clothes tab: what the NPC wears, as its create list's Wield rows.

So the tab is three parts, top to bottom:

* **Worn** - a table of the rows: the item (its WCID after its name), where it is worn,
  and what the server does with it (worn, held, not put on and why:
  `core.npcclothes.put_on`). Under it the row picked in full - what the server does with
  it, whole - and its colour (the item's own PaletteTemplates, by name) and shade to
  change, and "Remove". Then, in words, a thing worn that shows nowhere because what is
  put on after it covers every part it draws (`core.npcclothes.hidden`; a partial
  overlap, a shirt over trousers, is ordinary and not said), and a line when the body is
  one on which clothes are not yet tried in game.

No table or list here scrolls sideways (`_Fitting`): its columns share the width it
has, one stretching, and a cell too long is cut with "…", its whole text in its tooltip.
* **Add clothing** - base ACE's wearables, every one shown before anything is typed,
  found by name or WCID as typed (`core.weenielist.Shelf`, `RowsModel`): a click picks
  the row and shows it on the 3D view over what is worn - a preview, nothing added - and a double click, Enter, the right button or
  "Wear this" puts it on the list. The preview goes when another row is picked, the
  picking is cleared, the list is searched again, the item is added, or the tab is left.
* **Copy a stock NPC's outfit** - the stock NPCs, this race's first, found the same way;
  "Copy this outfit" replaces the list with that NPC's Wield rows, after a yes when the
  list is not empty (`ask_replace`, which a test replaces).

While a colour band is split (the Colours step, core.npcsplit) clothes added ask first (`guard`, GK1, his "c" of Nov 28), and the tab is
greyed under one line saying why (`set_blocked`) only for plating textures of its own: the server shows the NPC's own look file only
while it wears no clothing or armour (Creature_Networking.cs:112-127, 239-240; GK1, his).

**Where the work happens.** The wearables and the stock NPCs come from the panel's
worker in one pass over the base ACE library; what each ClothingBase offers (its
colours, the parts it puts on for each body) from the worker's dat reading. Here they
are only looked up. A stock NPC's own weenie is parsed when its outfit is copied (one
weenie, on the window thread, as its stats are).
"""
from types import SimpleNamespace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDoubleSpinBox, QHeaderView, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QStyle, QTableView, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from core import npcclothes as C
from core import weenielist as wl
from core.dat import dress
from core.enums._generated import ENUMS
from core.roomy import Flow, loose, narrow, widgets_in

ROW_HEIGHT = 22
SHADE_TIP = ("Which of the colour's palettes is used, from 0 to 1 (Shade). The server "
             "gives the item this shade, 0 included.")
WORN_HEADERS = ["Item", "Worn on", "What the server does"]
WORN_SHARES = (0.4, 0.25, None)           # of the width, the most a column takes; the last stretches into the rest
WEAR_SHARES = (0.2, None, 0.32)           # WCID, Name, Worn on
NPC_SHARES = (0.2, None, 0.16)            # WCID, Name, Level
TEMPLATE_NAMES = {v: k for k, v in ENUMS["PaletteTemplate"].items()}
READING = "Reading Base ACE's wearables…"
PREVIEW_HELP = "Click a piece to see it on the 3D view; double click it to add it to the worn list."


def _words(name):
    import re
    return " ".join(re.findall(r"[A-Z][a-z]*|[a-z]+|\d+", name or "")) or name


def _and(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def template_name(value):
    name = TEMPLATE_NAMES.get(value)
    return f"{_words(name)} ({value})" if name else f"Colour {value}"


class _Fitting:
    """A table that never scrolls sideways: each column a share of the width, one
    stretching into what is left (and into the room a vertical bar leaves)."""
    shares = ()

    def fit(self, shares):
        self.shares = shares
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.ElideRight)
        h = self.horizontalHeader()
        h.setStretchLastSection(False)
        h.setMinimumSectionSize(24)
        for c, share in enumerate(shares):
            h.setSectionResizeMode(c, QHeaderView.Stretch if share is None else QHeaderView.Fixed)
        self._widths()

    def _widths(self):
        room = self.width() - 2 * self.frameWidth() - self.style().pixelMetric(QStyle.PM_ScrollBarExtent)
        for c, share in enumerate(self.shares):
            if share is not None:
                self.horizontalHeader().resizeSection(c, max(24, int(room * share)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._widths()


class _Worn(_Fitting, QTableWidget):
    """The worn list: the item and its place as wide as their words need (at most their share of the
    width), the server's sentence taking what is left - so on a wide screen the columns sit together."""

    def fit(self, shares):
        self.shares = shares
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.ElideRight)
        h = self.horizontalHeader()
        h.setStretchLastSection(False)
        h.setMinimumSectionSize(24)
        for c in range(len(shares)):
            h.setSectionResizeMode(c, QHeaderView.Stretch if c == len(shares) - 1 else QHeaderView.Fixed)
        self._widths()

    def _widths(self):
        room = self.width() - 2 * self.frameWidth() - self.style().pixelMetric(QStyle.PM_ScrollBarExtent)
        h = self.horizontalHeader()
        for c, share in enumerate(self.shares[:-1]):
            want = max(self.sizeHintForColumn(c), h.sectionSizeHint(c)) + 16
            h.resizeSection(c, max(24, min(want, int(room * (share or 0.4)))))


class _Taking(_Fitting, QTableView):
    """A list to take from: Enter takes the row picked, as a double click does."""
    taken = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.taken.emit()
            return
        super().keyPressEvent(event)


class ClothesPage(QWidget):
    changed = Signal()           # the worn list or a row's colour changed
    previewed = Signal()         # the item previewed changed: the 3D view is to be drawn again

    def __init__(self, stock_weenie, parent=None):
        super().__init__(parent)
        self.stock_weenie = stock_weenie       # WCID -> a parsed stock Weenie, or None
        self.rows = []                         # the worn list: core.npcclothes.row dicts
        self.items = None                      # {WCID: Wearable}, once read
        self.cloths = {}                       # {ClothingBase: (PaletteTemplates, {Setup: [parts]})}
        self.cloth_shades = {}                 # {ClothingBase: {PaletteTemplate: (Shade moves, has ranges)}}
        self.stock = []                        # [(WCID, name, heritage, gender, level)]
        self.race = None
        self.setup = 0
        self.untried = ""                      # why clothes on this body are not yet tried
        self.status, self.worn = [], []
        self.filling = False
        self.ask_replace = self._ask_replace
        self.guard = None                      # the panel's question before rows come in on a split NPC (GK1)
        self.preview = None                    # the WCID shown on the 3D view without being worn, or None
        v = QVBoxLayout(self)
        v.addWidget(QLabel("<b>Worn</b>", self))
        self.table = _Worn(0, len(WORN_HEADERS), self)
        self.table.setHorizontalHeaderLabels(WORN_HEADERS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.table.fit(WORN_SHARES)
        self.table.setMinimumHeight(5 * ROW_HEIGHT)
        self.table.setFixedHeight(8 * ROW_HEIGHT)
        self.table.itemSelectionChanged.connect(self._picked_row)
        v.addWidget(self.table)
        self.picked_line = loose(QLabel("", self))
        self.picked_line.setWordWrap(True)
        v.addWidget(self.picked_line)
        row = QWidget(self)
        f = Flow(row)
        f.addWidget(QLabel("Colour", row))
        self.colour = narrow(QComboBox(row), 26)   # "Its own (Silver (20))" whole, not cut
        self.colour.setToolTip("The item's colours, as its ClothingBase offers them (PaletteTemplate). "
                               "\"Its own\" writes 0: the item keeps the colour it has.")
        self.colour.currentIndexChanged.connect(self._colour_changed)
        f.addWidget(self.colour)
        f.addWidget(QLabel("Shade", row))
        self.shade = QDoubleSpinBox(row)
        self.shade.setRange(0.0, 1.0)
        self.shade.setDecimals(2)
        self.shade.setSingleStep(0.05)
        self.shade.setToolTip(SHADE_TIP)
        self.shade.valueChanged.connect(self._shade_changed)
        f.addWidget(self.shade)
        self.remove_btn = QPushButton("Remove", row)
        self.remove_btn.setToolTip("Take the row picked off the list.")
        self.remove_btn.clicked.connect(self.remove)
        f.addWidget(self.remove_btn)
        v.addWidget(row)
        self.notes = loose(QLabel("", self))
        self.notes.setWordWrap(True)
        v.addWidget(self.notes)

        v.addWidget(QLabel("<b>Add clothing</b>", self))
        self.find = QLineEdit(self)
        self.find.setPlaceholderText("Find by name or WCID")
        self.find.textChanged.connect(self._find_wearables)
        v.addWidget(self.find)
        self.preview_note = loose(QLabel(PREVIEW_HELP, self))
        self.preview_note.setWordWrap(True)
        v.addWidget(self.preview_note)
        self.wear_model = wl.RowsModel(["WCID", "Name", "Worn on"], ROW_HEIGHT, self)
        self.wear_view = self._list(self.wear_model, self.wear_this, WEAR_SHARES)
        self.wear_view.selectionModel().selectionChanged.connect(self._preview_from_picked)
        self.wear_model.modelReset.connect(self._preview_from_picked)
        v.addWidget(self.wear_view)
        row2 = QWidget(self)
        f2 = Flow(row2)
        self.wear_btn = QPushButton("Wear this", row2)
        self.wear_btn.setToolTip("Put the item picked on the worn list (or double click it, or press Enter).")
        self.wear_btn.clicked.connect(self.wear_this)
        f2.addWidget(self.wear_btn)
        self.found = loose(QLabel(READING, row2))
        f2.add_shrinking(self.found)
        v.addWidget(row2)

        v.addWidget(QLabel("<b>Copy a stock NPC's outfit</b>", self))
        self.find_npc = QLineEdit(self)
        self.find_npc.setPlaceholderText("Find a stock NPC by name or WCID")
        self.find_npc.textChanged.connect(self._find_npcs)
        v.addWidget(self.find_npc)
        self.npc_model = wl.RowsModel(["WCID", "Name", "Level"], ROW_HEIGHT, self)
        self.npc_view = self._list(self.npc_model, self.copy_outfit, NPC_SHARES)
        v.addWidget(self.npc_view)
        self.copy_btn = QPushButton("Copy this outfit", self)
        self.copy_btn.setToolTip("Replace the worn list with the Wield rows of the stock NPC picked.")
        self.copy_btn.clicked.connect(self.copy_outfit)
        row3 = QWidget(self)
        f3 = Flow(row3)
        self.copy_btn.setParent(row3)
        f3.addWidget(self.copy_btn)
        self.copied = loose(QLabel("", row3))
        f3.add_shrinking(self.copied)
        v.addWidget(row3)
        v.addStretch(1)
        # while a colour band is split nothing here can be changed (the server reads the
        # NPC's own look file only while it wears no clothing or armour): one line says why
        self.blocked = loose(QLabel("", self))
        self.blocked.setWordWrap(True)
        v.insertWidget(0, self.blocked)
        self.blocked.hide()
        self.asked = loose(QLabel("", self))         # what the question about a split did, in a line (GK1)
        self.asked.setWordWrap(True)
        v.insertWidget(1, self.asked)
        self.asked.hide()
        self.wear_shelf = self.npc_shelf = None
        self._fill()

    def say(self, line):
        """A line at the top of the tab ("" clears it): the split removed, or the clothes taken off."""
        self.asked.setText(line)
        self.asked.setToolTip(line)
        self.asked.setVisible(bool(line))

    def dressing(self, rows):
        """Whether `rows` put clothing or armour on, as the server does (core.npcclothes.put_on:
        what hides an NPC's own look file, whether or not the 3D view can draw it; rows not yet
        worked out, the wearables still being read, count)."""
        if not rows:
            return False
        return bool(rows) if self.items is None else bool(C.put_on(rows, self.items)[1])

    def take_off(self):
        """The rows that dress the body taken off the list (a weapon held stays); the list shown again."""
        if self.items is None:
            kept = []
        else:
            on = set(self.worked_out()[1])
            kept = [r for i, r in enumerate(self.rows) if i not in on]
        self.set_rows(kept)

    def set_blocked(self, why):
        """Grey everything on the tab and say why, or ("") give it back."""
        if self.blocked.text() == why and self.blocked.isHidden() != bool(why):
            return
        self.blocked.setText(why)
        self.blocked.setToolTip(why)
        self.blocked.setVisible(bool(why))
        for w in widgets_in(self.layout()):        # no item wrapper left behind (core/roomy.py)
            if w is not None and w is not self.blocked:
                w.setEnabled(not why)

    def _list(self, model, take, shares):
        view = _Taking(self)
        view.setModel(model)
        view.setSelectionBehavior(QAbstractItemView.SelectRows)
        view.setSelectionMode(QAbstractItemView.SingleSelection)
        view.setEditTriggers(QAbstractItemView.NoEditTriggers)
        view.verticalHeader().setVisible(False)
        view.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        view.fit(shares)
        view.setFixedHeight(7 * ROW_HEIGHT)
        view.doubleClicked.connect(lambda _i: take())
        view.taken.connect(take)
        view.setContextMenuPolicy(Qt.CustomContextMenu)
        view.customContextMenuRequested.connect(lambda pos, v=view: self._right(v, pos, take))
        return view

    def _right(self, view, pos, take):
        index = view.indexAt(pos)
        if index.isValid():
            view.selectRow(index.row())
            take()

    # ---- what the panel gives ---------------------------------------------------------
    def set_wearables(self, items):
        self.items = dict(items or {})
        rows = [(w.wcid, w.name or f"({w.wcid})", "", wl.BASE) for w in sorted(self.items.values(),
                                                                                  key=lambda w: w.wcid)]
        self.wear_shelf = wl.Shelf((), rows)
        self._find_wearables()
        self._fill()

    def set_cloths(self, facts, shades=None):
        self.cloths = dict(facts or {})
        self.cloth_shades = dict(shades or {})
        self._fill()

    def set_stock(self, stock, race_id):
        self.stock, self.race = list(stock or []), race_id
        mine = [r for r in self.stock if r[2] == race_id]
        rest = [r for r in self.stock if r[2] != race_id]
        self.npc_shelf = wl.Shelf((), [(r[0], r[1], "", wl.BASE) for r in mine + rest])
        self.levels = {r[0]: r[4] for r in self.stock}
        self._find_npcs()

    def set_body(self, setup, untried=""):
        self.setup, self.untried = setup, untried
        self._fill()

    # ---- finding ------------------------------------------------------------------------
    def _find_wearables(self, *_a):
        if self.wear_shelf is None:
            self.wear_model.set_rows([], [])
            self.found.setText(READING)
            return
        got = self.wear_shelf.find(self.find.text())
        self.wear_model.set_rows([(r[0], r[1], C.place_words(self.items[r[0]].locations)) for r in got],
                                 [r[0] for r in got])
        said = f"{len(got):,} of {len(self.wear_shelf.rows):,} wearables"
        self.found.setText(said)
        self.found.setToolTip(said)

    def _find_npcs(self, *_a):
        if self.npc_shelf is None:
            self.npc_model.set_rows([], [])
            return
        got = self.npc_shelf.find(self.find_npc.text())
        self.npc_model.set_rows([(r[0], r[1], self.levels.get(r[0], "")) for r in got], [r[0] for r in got])

    def _picked(self, view, model):
        rows = view.selectionModel().selectedRows() if view.selectionModel() else []
        if not rows:
            return None
        return model.values[rows[0].row()]

    # ---- changing the list ----------------------------------------------------------------
    def wear_this(self):
        wcid = self._picked(self.wear_view, self.wear_model)
        if wcid is None:
            return False
        item = self.items.get(wcid)
        shade = item.shade if item is not None and item.shade is not None else 0.0
        new = C.row(wcid, 0, shade)
        if self.guard is not None and not self.guard(self.rows + [new]):
            return False
        self.rows.append(new)
        self.preview = None                    # it is worn now: no longer only a preview
        self._say_preview()
        self._fill(pick=len(self.rows) - 1)
        self.changed.emit()
        return True

    # ---- the preview: one click shows an item on the 3D view, nothing is added ----------------
    def _preview_from_picked(self, *_a):
        """The preview follows the row picked in the wearables list: none picked, none shown."""
        wcid = self._picked(self.wear_view, self.wear_model)
        self.show_preview(wcid if wcid in (self.items or {}) else None)

    def show_preview(self, wcid):
        """Preview this wearable (a WCID), or none (None): said on the tab, and the panel
        told to draw again if it changed."""
        if wcid == self.preview:
            return
        self.preview = wcid
        self._say_preview()
        self.previewed.emit()

    def clear_preview(self):
        """Stop previewing and let go of the row picked (the tab is left)."""
        self.wear_view.clearSelection()
        self.show_preview(None)

    def _say_preview(self):
        if self.preview is None:
            self.preview_note.setText(PREVIEW_HELP)
        else:
            it = self.items[self.preview]
            self.preview_note.setText(f"Preview only: {it.name or self.preview} is shown on the 3D view over what "
                                      f"is worn, and is not added. Double click it to add it to the worn list.")
        self.preview_note.setToolTip(self.preview_note.text())

    def remove(self):
        k = self.table.currentRow()
        if not 0 <= k < len(self.rows):
            return False
        del self.rows[k]
        self._fill(pick=min(k, len(self.rows) - 1))
        self.changed.emit()
        return True

    def _ask_replace(self, name, count):
        return QMessageBox.question(self, "Copy an outfit",
                                    f"Replace the {count} rows worn now with {name}'s outfit?") \
            == QMessageBox.Yes

    def copy_outfit(self):
        wcid = self._picked(self.npc_view, self.npc_model)
        if wcid is None:
            return False
        w = self.stock_weenie(wcid)
        if w is None:
            self.copied.setText(f"{wcid} could not be read from Base ACE.")
            return False
        if self.rows and not self.ask_replace(w.name, len(self.rows)):
            return False
        rows = C.outfit_of(w)
        if self.guard is not None and not self.guard(rows):
            return False
        self.rows = rows
        said = f"Copied {len(self.rows)} rows from {w.name} ({wcid})."
        self.copied.setText(said)
        self.copied.setToolTip(said)
        self._fill(pick=0 if self.rows else -1)
        self.changed.emit()
        return True

    def set_rows(self, rows):
        self.rows = [dict(r) for r in rows]
        self._fill()

    def _picked_row(self):
        if self.filling:
            return
        self._fill_editor()

    def _colour_changed(self, _i):
        k = self.table.currentRow()
        if self.filling or not 0 <= k < len(self.rows):
            return
        self.rows[k]["palette"] = int(self.colour.currentData() or 0)
        self._fill(pick=k)
        self.changed.emit()

    def _shade_changed(self, value):
        k = self.table.currentRow()
        if self.filling or not 0 <= k < len(self.rows):
            return
        self.rows[k]["shade"] = round(float(value), 6)
        self._fill(pick=k)
        self.changed.emit()

    # ---- what the server does with it --------------------------------------------------------
    def cloth_of(self, cid):
        """A ClothingBase as far as the facts go: its colours and, for the bodies a race can
        be, the parts it puts on (what core.dat.dress.effect_for and visual_priority read)."""
        got = self.cloths.get(cid)
        if got is None:
            return None
        options, parts = got
        return SimpleNamespace(subpalettes={o: [] for o in options},
                               effects={s: [(p, 0, ()) for p in ps] for s, ps in parts.items()})

    def worked_out(self, rows=None):
        """(status, the rows worn in dressing order, [(ClothingBase, PaletteTemplate, Shade)]
        to draw, [(a thing that shows nowhere, [what covers it])]) - for the worn list, or
        for `rows`."""
        rows = self.rows if rows is None else rows
        items = self.items or {}
        status, worn = C.put_on(rows, items)
        cl = {cid: self.cloth_of(cid) for cid in {items[rows[i]["weenie_Class_Id"]].cloth for i in worn}}
        cl = {k: v for k, v in cl.items() if v is not None}
        order = C.dress_order(rows, items, worn, cl)
        looks = C.worn_looks(order, rows, items)
        over = C.hidden(order, rows, items, cl, self.setup, dress.effect_for)
        return status, order, looks, over

    def looks(self):
        """What the 3D view puts on the body, in order: the worn list's, what is saved."""
        if not self.rows or self.items is None:
            return []
        return self.worked_out()[2]

    def preview_looks(self):
        """What the 3D view shows: the worn list's, and the item previewed put on after it
        as it would be if added (the list itself is not changed)."""
        if self.preview is None or self.items is None or self.preview not in self.items:
            return self.looks()
        it = self.items[self.preview]
        shade = it.shade if it.shade is not None else 0.0
        return self.worked_out(self.rows + [C.row(self.preview, 0, shade)])[2]

    def _fill(self, pick=None):
        self.filling = True
        try:
            items = self.items or {}
            if self.rows and self.items is not None:
                self.status, order, _looks, over = self.worked_out()
            else:
                self.status, order, over = [(C.UNKNOWN, READING)] * len(self.rows), [], []
            self.table.setRowCount(len(self.rows))
            for k, r in enumerate(self.rows):
                it = items.get(r["weenie_Class_Id"])
                wcid = r["weenie_Class_Id"]
                cells = [self.item_words(k), C.place_words(it.locations) if it else "", self.status[k][1]]
                tips = [f"{it.name if it and it.name else 'Not in Base ACE'}, WCID {wcid}"] + cells[1:]
                for c, text in enumerate(cells):
                    cell = QTableWidgetItem(text)
                    cell.setToolTip(tips[c])
                    self.table.setItem(k, c, cell)
            self.table._widths()                    # the columns as wide as their words, no wider
            if pick is not None and 0 <= pick < len(self.rows):
                self.table.selectRow(pick)
            lines = []
            if self.untried:
                lines.append(self.untried)
            for name, covers in over:
                lines.append(f"{name} does not show: {_and(covers)} {'covers' if len(covers) == 1 else 'cover'} "
                             f"every place it is drawn.")
            self.notes.setText("\n".join(lines))
            self.notes.setToolTip("\n".join(lines))
            self.notes.setVisible(bool(lines))
        finally:
            self.filling = False
        self._fill_editor()

    def item_words(self, k):
        """A row's item as the table shows it: its name, then its WCID."""
        wcid = self.rows[k]["weenie_Class_Id"]
        it = (self.items or {}).get(wcid)
        return f"{it.name} ({wcid})" if it is not None and it.name else f"({wcid})"

    def _fill_editor(self):
        self.filling = True
        try:
            k = self.table.currentRow()
            ok = 0 <= k < len(self.rows)
            for w in (self.colour, self.shade, self.remove_btn):
                w.setEnabled(ok)
            self.colour.clear()
            said = f"{self.item_words(k)}: {self.status[k][1]}" if ok and k < len(self.status) else ""
            self.picked_line.setText(said)
            self.picked_line.setToolTip(said)
            self.picked_line.setVisible(bool(said))
            if not ok:
                return
            r = self.rows[k]
            it = (self.items or {}).get(r["weenie_Class_Id"])
            own = it.template if it is not None else None
            self.colour.addItem(f"Its own ({template_name(own)})" if own is not None else "Its own", 0)
            got = self.cloths.get(it.cloth) if it is not None and it.cloth else None
            for o in (got[0] if got else []):
                self.colour.addItem(template_name(o), o)
            at = self.colour.findData(int(r.get("palette") or 0))
            if at < 0:
                self.colour.addItem(template_name(r["palette"]), r["palette"])
                at = self.colour.count() - 1
            self.colour.setCurrentIndex(at)
            self.shade.setValue(float(r.get("shade") or 0.0))
            moves, ranged = self.shade_moves(it, r)
            self.shade.setEnabled(moves)       # greyed, its value kept in the row (the Appearance editor's rule)
            self.shade.setToolTip(SHADE_TIP if moves else dress.shade_tip(False, ranged))
        finally:
            self.filling = False

    def shade_moves(self, it, row):
        """(whether the row's Shade can change anything, whether its look has a colour range): the
        Appearance editor's rule (core.dat.dress.option_moves) on the ClothingBase's option ACE uses
        for the row's PaletteTemplate, else the item's own. Live while the dat's facts for it are
        not known."""
        facts = self.cloth_shades.get(it.cloth) if it is not None and it.cloth else None
        if facts is None:
            return True, True
        if not facts:
            return False, False
        template = int(row.get("palette") or 0) or it.template
        stub = SimpleNamespace(subpalettes={o: None for o in facts})
        option = dress.option_for(stub, template)
        return facts.get(option, (True, True))
