"""The landblock tab's tidier boxes (step 5 of the window's rebuild, of the mock-ups
"Landblock", "Placement" and "View": "placement box good to build, and cleaner landblock inspector
pane is good to build", and "updated view pane looks good"). **What is shown, not what it does**:
every control here is the editor's own (`maptools.py`, `howplaced.py`, `view.py`), moved, renamed or
shown at another moment, and does what it did. The stand-in Landblock editor in the Panels list
builds none of this: `lbtab.LandblockTab` calls these once, after the editor is made.

**How a weenie is placed** (`tidy_how`): a plain bold label with "How this works" at its right (the
filled banner hidden); the line of meaning and the numbered steps only while "How this works" is
open (folded at first, kept per tab); ONE line under the drop-downs saying what the next click does
(`next_line`, from the editor's own `next_click`); the line under the weenie lists ("Nothing picked to
place") hidden - the next-click line says it.

**The Placement box** (`tidy_placement`, the map's floating "Edit tools" box, its own fold kept): at
its top always a framed line saying where the next thing goes (`WhereBox`: "The landblock", or, while
a generator is open for editing, amber, the generator named with its spawn count and an × that does
what "Back to the landblock" does; that generator ringed on the map in the same amber, `MapView.ringed`);
Move, Place and Rotate one row, the one in use filled; one muted line for what is selected, saying what
a click will do when nothing is; Heading and Height only while something is selected, Snap always;
Duplicate and Delete always there, greyed with a tip until something is selected; and a folded row
"This generator" (shown only while a generator is open) holding "Set the generator's spot", "New rows
relative", "Make it relative" and "Offsets turn with the generator" (moved from View: it changes
placing, not what is shown - the coordinator's).

**The View box** (`tidy_view`): Fit beside the box's title; the Level row; the four ticks two by two
with shorter names (their tips start with today's whole words); a folded row "Reach rings" with the
three reach ticks, saying how many are on, or "none here" (and not opening) when the landblock has no
hot spot, pressure plate or signal; a folded row "Checks" with the closeness flag, saying its distance.
The rows' open states are kept per tab, folded at first. The shorter names and the words of the folded
rows are the coordinator's, each a constant below.
"""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QToolButton, QVBoxLayout,
                               QWidget)

from core import theme

# ---- How a weenie is placed ------------------------------------------------------------------
HOW_HEAD = "How a weenie is placed"
HOW_SHUT, HOW_OPEN = "How this works ▸", "How this works ▾"
HOW_TIP = "Show or hide what each way means and the steps to place with it"
NEXT = "Next click on the map: {what}"
NEXT_THEN = "Then choose a weenie below."       # after a generator is stood (the mock-up's)
# ---- the Placement box ------------------------------------------------------------------------
GOES_ON, THE_LANDBLOCK = "WHAT YOU PLACE GOES ON", "The landblock"
ATTACHED = "WHAT YOU PLACE IS ATTACHED TO"
GEN_NAMED = "Generator {wcid} {name}"
SPAWNS = "{n} spawn{s} · ringed on the map"
GOES_ON_TIP = "What you place now is a thing of the landblock itself (a landblock instance)"
ATTACHED_TIP = "What you place now is a row of this generator: it makes it, not the landblock"
CLOSE_TIP = "Back to the landblock: stop editing this generator's spawns"
NOTHING_MOVE = "Nothing selected. Click a thing on the map to move, turn or delete it."
NOTHING_ROTATE = "Nothing selected. Click a thing on the map to turn it."
NOTHING_LOOK = "Nothing selected. Click a thing on the map to see what it is."
NOTHING = "Nothing selected. {next}"
SELECTED = "{what} selected"
NEED_PICK = "Pick a thing on the map first"
THIS_GEN = "This generator"
THIS_GEN_TIP = "The generator open for editing: where it stands and how its new rows are placed"
AMBER = "#f0b429"                               # the line, the words and the ring (the mock-up's)
AMBER_FILL = {theme.DARK: "#3a2a10", theme.LIGHT: "#fdf1d6"}   # Night's the mock-up's, Light's mine
AMBER_WORDS = {theme.DARK: AMBER, theme.LIGHT: "#7a4f00"}      # Light's dark enough to read on its fill
# ---- the View box -----------------------------------------------------------------------------
BASE_SHORT = "Base ACE's spawns"                # today "Show Base ACE's spawns"
LINKS_SHORT = "Generator lines"                 # today "Lines to generators"
REACH_ROW = "Reach rings"
REACH_ON = "{n} on"
NONE_HERE = "none here"
NONE_HERE_TIP = "This landblock has no hot spot, pressure plate or signal: there is nothing to ring"
REACH_TIP = "Circles round hot spots and pressure plates, and how far signals are heard"
CHECKS_ROW = "Checks"
FLAG_LONG = "Flag things closer than"           # today "Flag closer than"
FLAG_UNDER, FLAG_OFF = "flag under {d:.2f} m", "flag off"
CHECKS_TIP = "The ring drawn round things standing closer together than a distance"


WRAP_CAP = 220                                  # pixels: a wrapped line in a floating box asks no wider


def muted(label):
    return theme.secondary(label)


class Wrapped(QLabel):
    """A label that wraps and asks for no more than WRAP_CAP pixels across, so a long sentence makes a
    floating box taller, not wider (a wrapped QLabel's own hint is as wide as the sentence)."""

    def __init__(self, text=""):
        super().__init__(text)
        self.setWordWrap(True)

    def sizeHint(self):
        h = super().sizeHint()
        w = min(h.width(), WRAP_CAP)
        return QSize(w, self.heightForWidth(w))


class Fold(QWidget):
    """A folded row: its title at the left, its state and ▸ or ▾ at the right, a click on either
    opening or folding what it holds. A row that cannot open (`set_openable`) stays folded and says why."""

    toggled = Signal(bool)

    def __init__(self, title, tip="", say_open=True):
        super().__init__()
        self.say_open = say_open              # open, the state still said (Reach rings' "3 on ▾"), or the arrow alone
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        self.head = QToolButton()
        self.head.setAutoRaise(True)
        self.head.setText(title)
        self.head.setToolTip(tip)
        self.head.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.state = QToolButton()
        self.state.setAutoRaise(True)
        self.state.setToolTip(tip)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.head)
        row.addStretch(1)
        row.addWidget(self.state)
        v.addLayout(row)
        self.body = QWidget()
        self.rows = QVBoxLayout(self.body)
        self.rows.setContentsMargins(10, 0, 0, 0)
        self.rows.setSpacing(2)
        v.addWidget(self.body)
        self.title, self.tip, self.said, self.openable, self.opened = title, tip, "", True, False
        self.head.clicked.connect(lambda *_a: self.set_open(not self.opened))
        self.state.clicked.connect(lambda *_a: self.set_open(not self.opened))
        self._show()

    def add(self, widget):
        self.rows.addWidget(widget)
        return widget

    def set_open(self, on):
        on = bool(on) and self.openable
        if on != self.opened:
            self.opened = on
            self._show()
            self.toggled.emit(on)

    def set_state(self, text):
        self.said = text
        self._show()

    def set_openable(self, ok, why=""):
        self.openable = bool(ok)
        for w in (self.head, self.state):
            w.setToolTip(self.tip if ok else why)
        if not ok:
            self.set_open(False)
        self._show()

    def _show(self):
        self.body.setVisible(self.opened)
        arrow = "▾" if self.opened else "▸"
        # folded it says its state; open, the ticks say it themselves (the mock-up's "3 on ▾" kept)
        said = self.said if (self.say_open or not self.opened) else ""
        self.state.setText(f"{said} {arrow}".strip())


class WhereBox(QFrame):
    """The framed line at the Placement box's top: where the next thing placed goes."""

    closed = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("whereBox")
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 4)
        v.setSpacing(1)
        self.caption = QLabel(GOES_ON)
        f = self.caption.font()
        f.setPointSizeF(f.pointSizeF() * 0.85)
        self.caption.setFont(f)
        self.name = Wrapped(THE_LANDBLOCK)
        b = self.name.font()
        b.setBold(True)
        self.name.setFont(b)
        self.x = QToolButton()
        self.x.setText("×")
        self.x.setAutoRaise(True)
        self.x.setToolTip(CLOSE_TIP)
        self.x.clicked.connect(lambda *_a: self.closed.emit())
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.name, 1)
        row.addWidget(self.x, 0, Qt.AlignTop)
        self.sub = Wrapped("")
        v.addWidget(self.caption)
        v.addLayout(row)
        v.addWidget(self.sub)
        self.generator = None
        self.show_landblock()
        theme.listen(self.restyle)

    def show_landblock(self):
        self.generator = None
        self.caption.setText(GOES_ON)
        self.name.setText(THE_LANDBLOCK)
        self.setToolTip(GOES_ON_TIP)
        self.x.hide()
        self.sub.hide()
        self.restyle()

    def show_generator(self, wcid, name, n):
        self.generator = wcid
        self.caption.setText(ATTACHED)
        self.name.setText(GEN_NAMED.format(wcid=wcid, name=name or "").strip())
        self.sub.setText(SPAWNS.format(n=n, s="" if n == 1 else "s"))
        self.setToolTip(ATTACHED_TIP)
        self.x.show()
        self.sub.show()
        self.restyle()

    def is_amber(self):
        return self.generator is not None

    def restyle(self):
        c = theme.frame_colours()
        name = theme.DARK if c == theme.frame_colours(theme.DARK) else theme.LIGHT
        if self.is_amber():
            self.setStyleSheet(f"QFrame#whereBox {{ border: 2px solid {AMBER}; border-radius: 5px; "
                               f"background: {AMBER_FILL[name]}; }}")
            self.caption.setStyleSheet(f"color: {AMBER_WORDS[name]};")
        else:
            self.setStyleSheet(f"QFrame#whereBox {{ border: 1px solid {c['edge']}; border-radius: 5px; }}")
            self.caption.setStyleSheet(f"color: {c['dim']};")


def filled_sheet():
    """Move, Place and Rotate: the one in use filled in the frame's accent."""
    c = theme.frame_colours()
    return (f"QToolButton:checked {{ background: {c['accent']}; color: {c['accent_text']}; "
            f"border: 1px solid {c['accent']}; border-radius: 3px; }}")


def next_line(sentence):
    """The editor's "The next click …" as the tab's one line: "Next click on the map: …"."""
    s = str(sentence or "")
    for lead in ("The next click places nothing: ", "The next click "):
        if s.startswith(lead):
            s = s[len(lead):]
            break
    s = s.replace("No weenie is placed yet.", NEXT_THEN)
    return NEXT.format(what=s)


# ---- the three tidy-ups, each called once by the tab ------------------------------------------
def tidy_how(tab):
    """"How a weenie is placed" on a tab: the label and its "How this works" link over the box."""
    tab.gen_header.hide()
    head = QWidget()
    h = QHBoxLayout(head)
    h.setContentsMargins(2, 2, 2, 0)
    tab.how_title = QLabel(HOW_HEAD)
    tab.how_title.setWordWrap(True)          # in a narrow pane it wraps; the pane is never pushed wider
    f = tab.how_title.font()
    f.setBold(True)
    tab.how_title.setFont(f)
    tab.how_link = QToolButton()
    tab.how_link.setAutoRaise(True)
    tab.how_link.setCheckable(True)
    tab.how_link.setText(HOW_SHUT)
    tab.how_link.setToolTip(HOW_TIP)
    tab.how_link.setStyleSheet("QToolButton { color: palette(link); border: none; }")
    tab.how_link.toggled.connect(lambda on: (tab.how_link.setText(HOW_OPEN if on else HOW_SHUT), tab._show_how()))
    h.addWidget(tab.how_title, 1)
    h.addWidget(tab.how_link)
    tab.template_box.layout().insertWidget(0, head)
    tab.how_head = head
    iv = tab.how.parentWidget().layout()     # the box's rows: packed at the top while Settings and Row are hidden
    iv.addStretch(0)
    tab.how_rows = iv
    tab.placing_label.hide()          # "Nothing picked to place": the next-click line says it


def tidy_placement(tab):
    """The Placement box's rows, in the mock-up's order (the editor's own controls, moved)."""
    ef = tab.edit_float
    while ef.rows.count():
        item = ef.rows.takeAt(0)
        w = item.widget()
        if w is not None:
            w.hide()
    tab.where_box = WhereBox()
    tab.where_box.closed.connect(lambda: tab.back_to_instances())
    ef.add(tab.where_box)
    tools = QWidget()
    th = QHBoxLayout(tools)
    th.setContentsMargins(0, 0, 0, 0)
    th.setSpacing(0)
    for b in (tab.move_tool, tab.place_tool, tab.rotate_tool):
        th.addWidget(b)
        b.show()
    th.addStretch(1)
    tools.setStyleSheet(filled_sheet())
    theme.listen(tab._restyle_tools)
    tab.tools_line = ef.add(tools)
    tab.sel_said = Wrapped(NOTHING_MOVE)
    muted(tab.sel_said)
    ef.add(tab.sel_said)
    ef.add(tab.head_box)
    ef.add(tab.snap_row)
    tab.snap_row.show()
    edits = QWidget()
    eh = QHBoxLayout(edits)
    eh.setContentsMargins(0, 0, 0, 0)
    eh.setSpacing(2)
    tab.dup_always, tab.delete_always = QToolButton(), QToolButton()
    for b, words, item in ((tab.dup_always, "Duplicate", tab.dup_button),
                           (tab.delete_always, "Delete", tab.delete_button)):
        b.setText(words)
        b.clicked.connect(lambda *_a, item=item: item.trigger())
        eh.addWidget(b)
    eh.addStretch(1)
    ef.add(edits)
    tab.this_gen = Fold(THIS_GEN, THIS_GEN_TIP)
    for w in (tab.spot_tool, tab.relative_tool, tab.switch_tool, tab.turned):
        tab.this_gen.add(w)
    tab.turned.show()
    ef.add(tab.this_gen)
    tab.this_gen.toggled.connect(lambda *_a: ef.place())
    ef.place()


def tidy_view(tab):
    """The View box's rows: Fit by its title, Level, four ticks two by two, two folded rows."""
    vf = tab.view_float
    level_row = None
    while vf.rows.count():
        item = vf.rows.takeAt(0)
        w = item.widget()
        if w is not None and level_row is None:
            level_row = w                       # the first row: Level
    vf.beside_head(tab.fit_tool)
    vf.add(level_row)
    for box, short in ((tab.show_base, BASE_SHORT), (tab.links_box, LINKS_SHORT)):
        full = box.text()
        box.setText(short)
        box.setToolTip(f"{full}. {box.toolTip()}")
    for box in (tab.wire_box, tab.open_land_box):
        box.setToolTip(f"{box.text()}. {box.toolTip()}")
    grid = QWidget()
    g = QGridLayout(grid)
    g.setContentsMargins(0, 0, 0, 0)
    g.setHorizontalSpacing(8)
    g.setVerticalSpacing(2)
    for k, box in enumerate((tab.show_base, tab.wire_box, tab.links_box, tab.open_land_box)):
        g.addWidget(box, k // 2, k % 2)
    tab.view_grid = vf.add(grid)
    tab.reach_fold = Fold(REACH_ROW, REACH_TIP)
    for box in (tab.reach_box, tab.plate_box, tab.hear_box):
        tab.reach_fold.add(box)
        box.toggled.connect(lambda *_a: tab._follow_view())
    vf.add(tab.reach_fold)
    tab.checks_fold = Fold(CHECKS_ROW, CHECKS_TIP, say_open=False)
    flag = tab.close_row.findChildren(QLabel)[0]
    flag.setText(FLAG_LONG)
    tab.checks_fold.add(tab.close_row)
    tab.close_row.show()
    tab.closeness.valueChanged.connect(lambda *_a: tab._follow_view())
    vf.add(tab.checks_fold)
    tab.reach_fold.toggled.connect(lambda *_a: vf.place())
    tab.checks_fold.toggled.connect(lambda *_a: vf.place())
    vf.place()


def reach_state(boxes):
    """(the Reach rings row's words, whether it opens): "none here" when every tick is greyed."""
    here = [b for b in boxes if b.isEnabled()]
    if not here:
        return NONE_HERE, False
    return REACH_ON.format(n=sum(b.isChecked() for b in here)), True


def flag_state(distance):
    return FLAG_UNDER.format(d=distance) if distance > 0 else FLAG_OFF


def ring_colour():
    return QColor(AMBER)

