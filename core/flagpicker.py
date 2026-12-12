"""Editing a bitfield by ticking its bits.

A flags value is several choices in one number, and a dropdown cannot offer them:
`PhysicsState` has 25 flags, which is 33 million combinations. So the list holds only
the individual bits, you tick the ones you want, and the number is built for you.

It works the other way round too - type or paste a number and the ticks follow - so a
value copied from somewhere else can be read rather than decoded by hand.

In `core` because the property grid, the generator tab and anything later with a
bitfield all need the same control.
"""
from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QToolButton, QVBoxLayout, QWidget)

from . import flags as F
from .windowfit import place

FILTER_FROM = 12           # show a filter box once a list is longer than this


class FlagList(QWidget):
    """The tick list itself: bits, a live total, and what the total means."""

    changed = Signal(object)

    def __init__(self, enum_name, value=None, parent=None, bits=32, signed=True):
        super().__init__(parent)
        self.enum_name = enum_name
        self.width, self.signed = bits, signed
        self._value = value
        self._loading = False

        self.list = QListWidget()
        self.list.setAlternatingRowColors(True)
        self.bits = F.single_bits(enum_name)
        for bit, name in self.bits:
            item = QListWidgetItem(f"{name}   ({_hex(bit)})")
            item.setData(Qt.UserRole, bit)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.list.addItem(item)
        self.list.itemChanged.connect(self._ticked)

        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter")
        self.filter.textChanged.connect(self._filter)
        self.filter.setVisible(len(self.bits) > FILTER_FROM)

        self.total = QLineEdit()
        self.total.setPlaceholderText("value")
        self.total.editingFinished.connect(self._typed)

        self.readout = QLabel("")
        self.readout.setWordWrap(True)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(self.filter)
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel("="))
        row.addWidget(self.total, 1)
        lay.addLayout(row)
        lay.addWidget(self.readout)

        self.set_value(value)

    # ---- value ---------------------------------------------------------------
    def value(self):
        return self._value

    def set_value(self, value):
        self._value = self._fit(value)
        self._sync()

    def _fit(self, value):
        """The number as the SQL column holds it, which is not always the enum's."""
        return F.to_column(value, self.width, self.signed)

    def _sync(self):
        self._loading = True
        try:
            on = {b for b, _n in F.set_bits(self.enum_name, self._value)}
            for i in range(self.list.count()):
                item = self.list.item(i)
                item.setCheckState(Qt.Checked
                                   if item.data(Qt.UserRole) in on else Qt.Unchecked)
            self.total.setText("" if self._value is None else str(self._value))
        finally:
            self._loading = False
        self._readout()

    def _readout(self):
        if self._value is None:
            self.readout.setText("")
            return
        text = F.describe(self.enum_name, self._value)
        rest = F.leftover(self.enum_name, self._value)
        if rest:
            text += f"   (+ {_hex(rest)} not named by {self.enum_name})"
        self.readout.setText(text)

    # ---- edits ---------------------------------------------------------------
    def _ticked(self, item):
        if self._loading:
            return
        bit = item.data(Qt.UserRole)
        self._value = self._fit(F.toggled(self.enum_name, self._value or 0, bit,
                                          item.checkState() == Qt.Checked))
        self._loading = True
        try:
            self.total.setText(str(self._value))
        finally:
            self._loading = False
        self._readout()
        self.changed.emit(self._value)

    def _typed(self):
        if self._loading:
            return
        got, problem = F.read(self.enum_name, self.total.text())
        if problem:
            self._sync()                     # neither a number nor names: put it back
            return
        self._value = self._fit(got)
        self._sync()
        self.changed.emit(self._value)

    def _filter(self, text):
        t = (text or "").strip().lower()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(bool(t) and t not in item.text().lower())

    def tick(self, name, on=True):
        """Tick a flag by name - the hook tests use instead of clicking."""
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.text().split()[0] == name:
                item.setCheckState(Qt.Checked if on else Qt.Unchecked)
                return True
        return False


class FlagEdit(QWidget):
    """What sits in the cell: the value, and a button that drops the tick list."""

    def __init__(self, enum_name, parent=None, bits=32, signed=True):
        super().__init__(parent)
        self.enum_name = enum_name
        self.width, self.signed = bits, signed
        self.field = QLineEdit()
        self.button = QToolButton()
        self.button.setText("▾")
        self.button.setToolTip("Pick the flags to combine")
        self.button.clicked.connect(self.popup)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.field, 1)
        lay.addWidget(self.button)
        self.setFocusProxy(self.field)
        self._popup = None
        self.problem = ""          # why the last `value()` could not read the field

    def value(self):
        """The number typed, or the enum's names typed (`flags.read`); None when blank.
        Text that reads as neither is None too, with `problem` saying why: the caller
        keeps the value it had (`put`), never takes None for it."""
        got, self.problem = F.read(self.enum_name, self.field.text())
        return None if got is None else F.to_column(got, self.width, self.signed)

    def set_value(self, value):
        self.field.setText("" if value is None
                           else F.describe(self.enum_name, value))

    def popup(self):
        """Open the tick list under the cell."""
        if self._popup is None:
            self._popup = _Popup(self)
        self._popup.list.set_value(self.value())
        self._popup.show_under(self)
        return self._popup


def put(editor, model, index):
    """A delegate's setModelData for a FlagEdit: the value into the cell, "" when the
    field is blank, and nothing at all when the field reads as neither a number nor
    the enum's names. Returns "" or the sentence saying why it was not taken, for the
    caller's status line; the cell then keeps what it had."""
    value = editor.value()
    if editor.problem:
        return editor.problem
    model.setData(index, "" if value is None else str(value), Qt.EditRole)
    return ""


class _Popup(QWidget):
    def __init__(self, owner):
        super().__init__(owner, Qt.Popup)
        self.owner = owner
        self.list = FlagList(owner.enum_name, owner.value(), self,
                             owner.width, owner.signed)
        self.list.changed.connect(self._changed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.list)
        self.resize(300, 360)

    def _changed(self, value):
        self.owner.set_value(value)

    def show_under(self, widget):
        place(self, widget.mapToGlobal(widget.rect().bottomLeft()))
        self.show()

    def event(self, ev):
        if ev.type() == QEvent.Close:
            self.owner.set_value(self.list.value())
        return super().event(ev)


def _hex(value):
    v = int(value) & 0xFFFFFFFF
    return f"0x{v:X}"
