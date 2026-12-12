"""One mod group: when it runs, what it does to the player, and its rows.

Every group's settings are here, including the three ACE never reads and the
vitals: the old tool dropped a group's health, stamina and mana whenever the
group had no rows. Nothing about a group is hidden by what it holds.
"""
from PySide6.QtWidgets import (QCheckBox, QGroupBox, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from core.recipe import meaning
from core.roomy import Flow

from .rows import ModTable
from core.recipe.recipewidgets import NumEdit


def labelled(text, widget, tip=""):
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    label = QLabel(text)
    lay.addWidget(label)
    lay.addWidget(widget)
    if tip:
        label.setToolTip(tip)
        widget.setToolTip(tip)
    return box


class GroupBox(QGroupBox):
    def __init__(self, panel, group, number):
        super().__init__()
        self.panel, self.group, self.number = panel, group, number
        lay = QVBoxLayout(self)

        top = QWidget()
        flow = Flow(top)
        self.runs = QCheckBox("Runs when the craft succeeds (off: when it fails)")
        self.runs.setToolTip(meaning.EXECUTES_HELP)
        self.runs.setChecked(bool(group.executes_on_success))
        self.runs.toggled.connect(self._runs)
        flow.addWidget(self.runs)
        self.remove_button = QPushButton("Remove this group")
        self.remove_button.clicked.connect(lambda: panel.remove_group(group))
        flow.addWidget(self.remove_button)
        lay.addWidget(top)

        vitals = QWidget()
        vflow = Flow(vitals)
        self.edits = {}
        for attr, label, tip, kind in (
                ("health", "Player's health", meaning.HEALTH_HELP, "int"),
                ("stamina", "Player's stamina", meaning.STAMINA_HELP, "int"),
                ("mana", "Player's mana", meaning.MANA_HELP, "int"),
                ("data_id", "Mutation script (data_Id)", meaning.MOD_DATA_HELP, "hex")):
            e = NumEdit(kind, width=8)
            e.show_value(getattr(group, attr))
            e.changed.connect(lambda v, a=attr: self._set(a, v))
            self.edits[attr] = e
            vflow.addWidget(labelled(label, e, tip))
        lay.addWidget(vitals)

        unread = QWidget()
        uflow = Flow(unread)
        uflow.addWidget(QLabel("The server ignores these; kept so the file saves as it was:"))
        self.unknown_7 = QCheckBox("unknown_7")
        self.unknown_7.setChecked(bool(group.unknown_7))
        self.unknown_7.setToolTip(meaning.UNREAD)
        self.unknown_7.toggled.connect(lambda v: self._set("unknown_7", bool(v)))
        uflow.addWidget(self.unknown_7)
        for attr, label in (("unknown_9", "unknown_9"), ("instance_id", "instance_Id")):
            e = NumEdit("int", width=8)
            e.show_value(getattr(group, attr))
            e.changed.connect(lambda v, a=attr: self._set(a, v))
            self.edits[attr] = e
            uflow.addWidget(labelled(label, e, meaning.UNREAD))
        lay.addWidget(unread)

        self.table = ModTable(panel, group)
        lay.addWidget(self.table)
        self.retitle()

    def retitle(self):
        self.setTitle(f"Mod group {self.number}: runs on "
                      f"{'success' if self.group.executes_on_success else 'failure'}")

    def _runs(self, on):
        self.group.executes_on_success = bool(on)
        self.retitle()
        self.panel.changed()

    def _set(self, attr, value):
        setattr(self.group, attr, value)
        self.panel.changed()
