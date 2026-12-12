"""The switch at the head of a tab that has two views of one thing: a row of buttons, one checked.

A weenie tab's Emotes tab switches "Script" and "Outline" (`panels/weenie/scripttab.py`, step 2 of
the window's rebuild, piece 3) and a landblock tab switches "Map" and "SQL"
(`panels/placement/lbtab.py`, step 14; his "7 A", Dec 5). A panel may import `core` alone, so the
switch both show is made here, once: the buttons, their tips and the colours that make the view
shown stand out as the shown tab does on the top bar. What a press does is the caller's `show(name)`,
which decides whether the view is shown (it may refuse) and checks the button of the one that is.
"""
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QWidget

from core import theme


def sheet():
    """The switch's colours: the view shown stands out, as the shown tab does on the top bar."""
    c = theme.frame_colours()
    return (f"QPushButton {{ padding: 3px 14px; }} QPushButton:checked {{ background: {c['accent']}; "
            f"color: {c['accent_text']}; font-weight: bold; border: 1px solid {c['tab_line']}; }}")


def make(names, tips, show):
    """(head, group, {name: button}): a row of checkable buttons named `names`, the first checked,
    each pressed calling `show(name)`; room after them, so they stand at the start of the row."""
    head = QWidget()
    hl = QHBoxLayout(head)
    hl.setContentsMargins(0, 0, 0, 0)
    hl.setSpacing(0)
    group = QButtonGroup(head)
    group.setExclusive(True)
    buttons = {}
    for name in names:
        b = QPushButton(name, head)
        b.setCheckable(True)
        b.setToolTip(tips.get(name, ""))
        b.clicked.connect(lambda _c=False, n=name: show(n))
        group.addButton(b)
        hl.addWidget(b)
        buttons[name] = b
    hl.addStretch(1)
    head.setStyleSheet(sheet())
    buttons[names[0]].setChecked(True)
    return head, group, buttons
