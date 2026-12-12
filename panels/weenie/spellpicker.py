"""The spell library: find a spell by name, not by remembering its id.

A spell book row is two numbers, and neither of them is memorable. The enum has
6,360 spells in it and retail assigned the ids by spell level across every family
at once, so FlameBolt1 and FlameBolt7 are a thousand apart. This lists them grouped
by family, searchable by either name - the enum name a script would use, or the
display name a player reads - and adds the ones you pick at a chance you set.

The chance box is a percentage because that is what it means. See
core/weenie/spellmeta.py for why a 5% chance is stored as 2.05.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDoubleSpinBox,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout)

from core.search import Haystack
from core import theme
from core.theme import DIM
from core.weenie import spellmeta

IN_BOOK = "   - already in this spell book"


class SpellPicker(QDialog):
    """Search, pick several, give them a chance, add them."""

    def __init__(self, parent, display_names=None, already=None, on_add=None):
        super().__init__(parent)
        self.setWindowTitle("Spell library")
        self.resize(640, 520)
        self._already = already or (lambda: set())
        self._on_add = on_add
        self.rows = spellmeta.spells(display_names or {})

        self.filter = QLineEdit()
        self.filter.setPlaceholderText(
            "Search by name, display name or id - \"flame bolt\", \"StrengthOther\", 171")
        self.filter.textChanged.connect(self.set_filter)
        self.filter.returnPressed.connect(lambda: self.enter())

        self.list = QListWidget()
        self.list.setAlternatingRowColors(True)
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.setUniformItemSizes(True)
        theme.mono(self.list)
        self.list.itemDoubleClicked.connect(lambda _i: self.add_selected())

        self.chance = QDoubleSpinBox()
        self.chance.setRange(0.0, 100.0)
        self.chance.setDecimals(2)
        self.chance.setValue(5.0)
        self.chance.setSuffix(" %")

        self.status = QLabel("")
        add = QPushButton("Add selected")
        add.clicked.connect(lambda _c=False: self.add_selected())
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        # No button is the dialog's default (a QPushButton in a QDialog is one by itself):
        # Return in the search box with nothing matching added the spells picked before
        # the search hid them. Enter
        # is `enter`'s.
        for b in (add, close):
            b.setAutoDefault(False)
            b.setDefault(False)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Chance to cast"))
        bar.addWidget(self.chance)
        bar.addWidget(self.status, 1)
        bar.addWidget(add)
        bar.addWidget(close)

        lay = QVBoxLayout(self)
        lay.addWidget(self.filter)
        lay.addWidget(self.list, 1)
        lay.addWidget(QLabel(
            "Each row is rolled on its own, in spell-book order, and the first one "
            "to pass is cast - so the chances are not shares of a whole."))
        lay.addLayout(bar)

        self._build()
        self.filter.setFocus()

    # ---- the list ------------------------------------------------------------
    def _label(self, spell_id, name, shown):
        text = f"{spell_id:>6}  {name}"
        return text + (f"   {shown}" if shown else "")

    def _build(self):
        """Every spell, once. Filtering hides rows rather than rebuilding them."""
        self.list.clear()
        self._labels = []
        for spell_id, name, shown in self.rows:
            label = self._label(spell_id, name, shown)
            self._labels.append(label)
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, spell_id)
            self.list.addItem(item)
        self._hay = Haystack(self._labels)
        self.mark_present()

    def mark_present(self):
        """Grey out and label the spells this weenie already knows.

        Clearing the colour is `setData(ForegroundRole, None)`, not
        `setForeground(QColor())`: a default-constructed QColor is *invalid*, which
        paints black rather than restoring the default - fine on a light background
        and unreadable on a dark one. None removes the role and lets the palette
        decide, which is what a theme is for.
        """
        have = set(self._already() or ())
        for i in range(self.list.count()):
            item = self.list.item(i)
            here = item.data(Qt.UserRole) in have
            base = self._labels[i]
            item.setText(base + IN_BOOK if here else base)
            if here:
                item.setForeground(QColor(DIM))
            else:
                item.setData(Qt.ForegroundRole, None)

    def set_filter(self, text):
        t = (text or "").strip()
        # Same trick as the weenie library: 6,359 labels normalised once instead
        # of on every keypress.
        keep = self._hay.matching(t) if t else None
        shown = 0
        for i in range(self.list.count()):
            hide = keep is not None and i not in keep
            self.list.setRowHidden(i, hide)
            shown += 0 if hide else 1
        self.status.setText("" if not t else f"{shown} of {len(self._labels)}")
        return shown

    def visible_ids(self):
        return [self.list.item(i).data(Qt.UserRole)
                for i in range(self.list.count())
                if not self.list.isRowHidden(i)]

    def select_ids(self, ids):
        want = set(ids)
        self.list.clearSelection()
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) in want:
                self.list.item(i).setSelected(True)
        return len(self.list.selectedItems())

    def chosen(self):
        return [i.data(Qt.UserRole) for i in self.list.selectedItems()]

    # ---- adding --------------------------------------------------------------
    def enter(self):
        """Return in the search box: add what is picked, as "Add selected" does; with no
        spell matching the search, say so here and add nothing."""
        t = self.filter.text().strip()
        if t and not self.visible_ids():
            self.status.setText(f"No spell matches \"{t}\" - nothing added")
            return (0, 0)
        return self.add_selected()

    def add_selected(self):
        ids = self.chosen()
        if not ids:
            self.status.setText("Nothing picked")
            return (0, 0)
        added, skipped = (self._on_add(ids, self.chance.value())
                          if self._on_add else (0, 0))
        self.mark_present()
        bits = [f"Added {added}"] if added else []
        if skipped:
            bits.append(f"{skipped} already there")
        self.status.setText(", ".join(bits) or "Nothing added")
        return (added, skipped)


def append_spells(grid, ids, pct):
    """Put the picked spells in the open weenie's spell book. (added, skipped)."""
    w = grid.panel.weenie
    if w is None:
        return (0, 0)
    rows = w.tables.setdefault(grid.spec.table, [])
    have = {r.get("spell") for r in rows}
    value = spellmeta.to_value(pct)
    added = 0
    for spell_id in ids:
        if spell_id in have:
            continue
        rows.append(dict(grid.spec.new_row, object_Id=w.class_id,
                         spell=spell_id, probability=value))
        have.add(spell_id)
        added += 1
    if added:
        grid.panel._touch()
        grid.refresh()
    return (added, len(ids) - added)


def open_library(grid):
    """The Spells tab's button: the picker, wired to that grid."""
    if grid.panel.weenie is None:
        return None
    lk = getattr(grid.panel, "lookups", None)
    names = getattr(lk, "spell_names", None) or {}
    dlg = SpellPicker(grid, names,
                      already=lambda: {r.get("spell") for r in grid.rows()},
                      on_add=lambda ids, pct: append_spells(grid, ids, pct))
    dlg.exec()
    return dlg
