"""The Plan's Inspector: the window's right pane while the Plan tab is shown ("Home and Plan", piece 4).

The pane has its own heading ("Inspector"), so none is drawn here. For the row picked, top to bottom: "<WCID>
<name>", one line of what it is (Kind, what it starts from, made or not), the heading "In the plan" with Group
(a list: the groups, New group…, No group), Where (typed) and Level (typed, a whole number, greyed unless the
row's Kind is Creatures) and under them what those are; "Its own" (Look, Icon, Emotes), "Around it" (Generator,
Placed, Loot, Recipe, Quest, Event) and "Done" (Tested in game, Completed), each tick with lighter words, and
a last line saying the last two are his own marks. With several rows picked the name line says how many, a tick
or a field set goes on all of them, and a box whose rows differ shows partly ticked (`Mark`: a click on it ticks
every row). With none picked it says to pick a row.

Piece 5 adds what the tab works out from the files (`show_facts`): under the name, the Seen eye and "Players can
see it" or "Hidden from players" (nothing for a row not made, or while it is read); and after "In the plan" the
block "Where it ended up": the generators that make it ("Made by 26000020 Gate Guard Generator", a link that
opens it), where each is placed, where it is placed itself, and the lighter line "Worked out from this project's
files, never typed." With several rows picked neither is shown.

**It draws and reports; it changes nothing.** The tab hands it the rows (`show`) and answers its edits through
the callbacks it is given (`on_need`, `on_flag`, `on_field`, `on_group`), which save the plan. Every tick box
is a real `QCheckBox`, so the tab's right click shows the same boxes (`core.rightclick`) and clicking one there
is clicking it here. Where the work happens: all on the window's thread, a few widgets.
"""
import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QVBoxLayout, QWidget)

from core import theme
from core.planfacts import READING
from core.sharedpanes import eye_pixmap
from core.projectplan import BLANK, NEEDS
from core.projectmodel import CREATURES, shown
from core.roomy import loose, narrow, scrolling

EMPTY = "Pick a row in the table to mark it here."
HEAD_PLAN, HEAD_OWN, HEAD_AROUND, HEAD_DONE = "In the plan", "Its own", "Around it", "Done"
GROUP, WHERE, LEVEL = "Group", "Where", "Level"
PLAN_NOTE = "Typed by you and kept in the plan only. Level is for creatures."
NEW_GROUP, NO_GROUP = "New group…", "No group"
SEVERAL = "several"
# the need's lighter words
OWN = (("Look", "a model of its own"), ("Icon", "an icon of its own"), ("Emotes", "something to say or do"))
AROUND = (("Generator", "something spawns it"), ("Placed", "a place on a landblock"), ("Loot", "a treasure table"),
          ("Recipe", "a recipe uses or makes it"), ("Quest", "a quest row it uses"),
          ("Event", "an event it belongs to"))
DONE = (("Tested in game", "seen working on the server"), ("Completed", "moves it to the Completed tab"))
FOOT = "Both are your own marks. With several rows picked, a tick is set on all of them."
TESTED, COMPLETED = "Tested in game", "Completed"
ROWS_PICKED = "{n} rows picked"
LEVEL_NOT = "Level is for creatures: this row's Kind is not Creatures."
LEVEL_TIP = "A whole number, typed here and kept in the plan only"
HEAD_ENDED = "Where it ended up"
ENDED_FOOT = "Worked out from this project's files, never typed."
SEEN_WORDS, HIDDEN_WORDS = "Players can see it", "Hidden from players"
# the Other things tab's rows (piece 6; the layout) and the Notes tab
OTHER_DONE = "Your own mark: it is done."
OTHER_STATE = "{kind} · {state}"
OTHER_MADE, OTHER_NOT_MADE = "its file is in the project", "not made yet"
NOTES_EMPTY = "Nothing to show here: the notes are one text box that changes no weenie."


class Mark(QCheckBox):
    """A tick box whose rows may differ (partly ticked): a click ticks every row, or, when every row is
    ticked, unticks every row."""

    def __init__(self, words, parent=None):
        super().__init__(words, parent)
        self.setTristate(True)

    def nextCheckState(self):
        self.setCheckState(Qt.Unchecked if self.checkState() == Qt.Checked else Qt.Checked)


def starts_line(row, name_of, made):
    """'started from 1629 Tusker Guard · made' for one row (the Kind goes before it, when there is one)."""
    if row.starts_from is None:
        start = "not picked yet"
    elif row.starts_from == BLANK:
        start = "a blank placeholder"
    else:
        name = name_of(row.starts_from) if name_of is not None else ""
        start = f"started from {row.starts_from} {name}".rstrip()
    return f"{start} · made" if made else f"{start} · not made yet"


class PlanInspector(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.on_need = self.on_flag = self.on_field = self.on_group = None     # the tab's, set after
        self._dirty = {}                  # the field typed in and not yet taken: "where" / "level"
        self._groups = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.empty = loose(QLabel(EMPTY))
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        theme.secondary(self.empty)
        self.body = QWidget()
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(8, 6, 8, 8)
        self.name = loose(QLabel())
        self.name.setWordWrap(True)
        f = self.name.font()
        f.setBold(True)
        self.name.setFont(f)
        lay.addWidget(self.name)
        self.seen_row = QWidget()
        seen = QHBoxLayout(self.seen_row)
        seen.setContentsMargins(0, 0, 0, 0)
        self.seen_eye = QLabel()
        self.seen_words = loose(QLabel())
        seen.addWidget(self.seen_eye)
        seen.addWidget(self.seen_words, 1)
        self.seen_row.hide()
        self.seen_state = None
        lay.addWidget(self.seen_row)
        self.what = loose(QLabel())
        self.what.setWordWrap(True)
        theme.secondary(self.what)
        lay.addWidget(self.what)
        lay.addSpacing(6)
        lay.addWidget(self._heading(HEAD_PLAN))
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        self.group = narrow(QComboBox())
        self.group.setPlaceholderText(SEVERAL)
        self.group.activated.connect(self._group_picked)
        self.where = QLineEdit()
        self.where.textEdited.connect(lambda _t: self._dirty.__setitem__("where", True))
        self.where.editingFinished.connect(lambda: self._field("where"))
        self.level = QLineEdit()
        self.level.setToolTip(LEVEL_TIP)
        self.level.textEdited.connect(lambda _t: self._dirty.__setitem__("level", True))
        self.level.editingFinished.connect(lambda: self._field("level"))
        form.addRow(GROUP, self.group)
        form.addRow(WHERE, self.where)
        form.addRow(LEVEL, self.level)
        lay.addLayout(form)
        self.plan_note = loose(QLabel(PLAN_NOTE))
        self.plan_note.setWordWrap(True)
        theme.secondary(self.plan_note)
        lay.addWidget(self.plan_note)
        self.ended_box = QWidget()
        ended = QVBoxLayout(self.ended_box)
        ended.setContentsMargins(0, 6, 0, 0)
        ended.addWidget(self._heading(HEAD_ENDED))
        self.ended_lines = loose(QLabel())
        self.ended_lines.setWordWrap(True)
        self.ended_lines.setTextFormat(Qt.RichText)
        self.ended_lines.linkActivated.connect(self._opened)
        ended.addWidget(self.ended_lines)
        self.ended_foot = loose(QLabel(ENDED_FOOT))
        self.ended_foot.setWordWrap(True)
        theme.secondary(self.ended_foot)
        ended.addWidget(self.ended_foot)
        self.ended_box.hide()
        self.ended = []                   # [(words, path or None)] shown
        self.on_open = None               # the tab's: open(path)
        lay.addWidget(self.ended_box)
        self.boxes = {}                   # a need's, or TESTED / COMPLETED's, tick box
        for head, group in ((HEAD_OWN, OWN), (HEAD_AROUND, AROUND), (HEAD_DONE, DONE)):
            lay.addSpacing(6)
            lay.addWidget(self._heading(head))
            lay.addLayout(self._ticks(group))
        lay.addSpacing(6)
        self.foot = loose(QLabel(FOOT))
        self.foot.setWordWrap(True)
        theme.secondary(self.foot)
        lay.addWidget(self.foot)
        lay.addStretch(1)
        outer.addWidget(self.empty)
        self.scroll = scrolling(self.body)
        outer.addWidget(self.scroll, 1)
        self.on_other_group = self.on_other_completed = None
        self._build_other(outer)
        self.show_rows([], None, None, [], None)

    # ---- building -----------------------------------------------------------------
    def _build_other(self, outer):
        """The part shown for an other-things row, and the line the Notes sub tab shows."""
        self.other_body = QWidget()
        lay = QVBoxLayout(self.other_body)
        lay.setContentsMargins(8, 6, 8, 8)
        self.other_name = loose(QLabel())
        self.other_name.setWordWrap(True)
        f = self.other_name.font()
        f.setBold(True)
        self.other_name.setFont(f)
        lay.addWidget(self.other_name)
        self.other_what = loose(QLabel())
        self.other_what.setWordWrap(True)
        theme.secondary(self.other_what)
        lay.addWidget(self.other_what)
        lay.addSpacing(6)
        lay.addWidget(self._heading(HEAD_PLAN))
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        self.other_group = narrow(QComboBox())
        self.other_group.setPlaceholderText(SEVERAL)
        self.other_group.activated.connect(self._other_group_picked)
        form.addRow(GROUP, self.other_group)
        lay.addLayout(form)
        lay.addSpacing(6)
        lay.addWidget(self._heading(HEAD_DONE))
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setColumnStretch(1, 1)
        self.other_completed = Mark(COMPLETED)
        self.other_completed.clicked.connect(self._other_ticked)
        light = loose(QLabel(OTHER_DONE))
        light.setWordWrap(True)
        theme.secondary(light)
        grid.addWidget(self.other_completed, 0, 0)
        grid.addWidget(light, 0, 1)
        lay.addLayout(grid)
        lay.addStretch(1)
        self.other_scroll = scrolling(self.other_body)
        self.other_scroll.hide()
        outer.addWidget(self.other_scroll, 1)
        self.other_rows = []
        self.notes_line = loose(QLabel(NOTES_EMPTY))
        self.notes_line.setWordWrap(True)
        self.notes_line.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        theme.secondary(self.notes_line)
        self.notes_line.hide()
        outer.addWidget(self.notes_line)

    def _other_group_picked(self, i):
        text = self.other_group.itemText(i)
        if self.on_other_group is not None:
            self.on_other_group(None if text == NO_GROUP else (NEW_GROUP if text == NEW_GROUP else text))

    def _other_ticked(self):
        if self.on_other_completed is not None:
            self.on_other_completed(self.other_completed.checkState() == Qt.Checked)

    def _only(self, which):
        """Show one of the Inspector's four parts: "weenie" (empty line or body), "other", "notes"."""
        weenie = which == "weenie"
        self.empty.setVisible(weenie and not self.rows)
        self.scroll.setVisible(weenie and bool(self.rows))
        self.other_scroll.setVisible(which == "other")
        self.notes_line.setVisible(which == "notes")

    def show_others(self, rows, groups, made, kind_words=None):
        """Show the other-things rows picked (the Other things sub tab): the kind and name, Group, Completed.
        `made(row)` whether a row's file is in the project. Nothing picked: the line that says to pick one."""
        self.rows = []
        self.other_rows = list(rows)
        if not rows:
            self._only("weenie")
            return
        self._only("other")
        first = rows[0]
        if len(rows) > 1:
            self.other_name.setText(ROWS_PICKED.format(n=len(rows)))
            self.other_what.hide()
        else:
            self.other_name.setText(f"{first.kind} {first.name}".rstrip())
            self.other_what.setText(OTHER_STATE.format(kind=first.kind, state=OTHER_MADE if made(first) else OTHER_NOT_MADE))
            self.other_what.show()
        self.other_group.blockSignals(True)
        self.other_group.clear()
        self.other_group.addItems(list(groups) + [NEW_GROUP, NO_GROUP])
        names = {r.group if r.group in groups else None for r in rows}
        if len(names) == 1:
            only = names.pop()
            self.other_group.setCurrentIndex(self.other_group.findText(only if only is not None else NO_GROUP))
        else:
            self.other_group.setCurrentIndex(-1)
        self.other_group.blockSignals(False)
        self._set_state(self.other_completed, self._state(rows, lambda r: r.completed))

    def show_notes(self):
        """The Notes sub tab: the Inspector has nothing to show."""
        self.rows, self.other_rows = [], []
        self.ended_box.hide()
        self._only("notes")

    @staticmethod
    def _set_state(box, state):
        box.blockSignals(True)
        box.setCheckState(state)
        box.blockSignals(False)

    def _heading(self, words):
        label = QLabel(words)
        f = label.font()
        f.setBold(True)
        label.setFont(f)
        return label

    def _ticks(self, group):
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setColumnStretch(1, 1)
        for i, (words, light) in enumerate(group):
            box = Mark(words)
            lab = loose(QLabel(light))
            lab.setWordWrap(True)
            theme.secondary(lab)
            grid.addWidget(box, i, 0)
            grid.addWidget(lab, i, 1)
            self.boxes[words] = box
            box.clicked.connect(lambda _c=False, w=words: self._ticked(w))
        return grid

    @property
    def tested_box(self):
        return self.boxes[TESTED]

    @property
    def completed_box(self):
        return self.boxes[COMPLETED]

    # ---- what the user did ----------------------------------------------------------
    def _ticked(self, words):
        on = self.boxes[words].checkState() == Qt.Checked
        if words in NEEDS:
            if self.on_need is not None:
                self.on_need(words, on)
        elif self.on_flag is not None:
            self.on_flag("tested" if words == TESTED else "completed", on)

    def _field(self, key):
        if not self._dirty.pop(key, False):
            return
        text = (self.where if key == "where" else self.level).text()
        if self.on_field is not None:
            self.on_field(key, text)

    def _group_picked(self, i):
        text = self.group.itemText(i)
        if self.on_group is not None:
            self.on_group(None if text == NO_GROUP else (NEW_GROUP if text == NEW_GROUP else text))

    # ---- showing ---------------------------------------------------------------------
    @staticmethod
    def _state(rows, test):
        n = sum(1 for r in rows if test(r))
        return Qt.Unchecked if n == 0 else (Qt.Checked if n == len(rows) else Qt.PartiallyChecked)

    def show_rows(self, rows, kind_of, name_of, groups, made, row_name=None):
        """Show the rows picked. `kind_of(row)` the Kind the table shows, `name_of(wcid)` a weenie's name,
        `groups` the plan's groups in order, `made(row)` whether a row is made, `row_name(row)` the name the
        table shows. Nothing picked: the line
        that says to pick one."""
        self.rows = list(rows)
        self.other_rows = []
        self.body.setEnabled(bool(rows))
        self._only("weenie")
        if not rows:
            return
        first = rows[0]
        many = len(rows) > 1
        if many:
            self.name.setText(ROWS_PICKED.format(n=len(rows)))
            self.what.hide()
        else:
            self.name.setText(f"{first.wcid} {row_name(first) if row_name else first.name}".rstrip())
            kind = kind_of(first) if kind_of is not None else ""
            words = starts_line(first, name_of, made(first))
            self.what.setText(f"{kind} · {words}" if kind else words)
            self.what.show()
        self._groups = list(groups)
        self.group.blockSignals(True)
        self.group.clear()
        self.group.addItems(list(groups) + [NEW_GROUP, NO_GROUP])
        names = {r.group if r.group in groups else None for r in rows}
        if len(names) == 1:
            only = names.pop()
            self.group.setCurrentIndex(self.group.findText(only if only is not None else NO_GROUP))
        else:
            self.group.setCurrentIndex(-1)
        self.group.blockSignals(False)
        for key, edit, text in (("where", self.where, {r.where for r in rows}),
                                ("level", self.level, {"" if r.level is None else str(r.level) for r in rows})):
            if self._dirty.get(key):
                continue                  # being typed in: not overwritten
            edit.blockSignals(True)
            edit.setText(next(iter(text)) if len(text) == 1 else "")
            edit.setPlaceholderText(SEVERAL if len(text) > 1 else "")
            edit.blockSignals(False)
        creatures = bool(kind_of) and all(kind_of(r) == shown(CREATURES) for r in rows)
        self.level.setEnabled(creatures)
        self.level.setToolTip(LEVEL_TIP if creatures else LEVEL_NOT)
        for need in NEEDS:
            self._set_box(need, self._state(rows, lambda r, n=need: r.needs_tick(n)))
        self._set_box(TESTED, self._state(rows, lambda r: r.tested))
        self._set_box(COMPLETED, self._state(rows, lambda r: r.completed))

    def show_facts(self, seen, ended):
        """What the tab worked out for the one row picked: `seen` SEEN_WORDS's or HIDDEN_WORDS's state ("seen",
        "hidden") or None (not made, being read, several rows); `ended` None (not shown), "reading", or
        [(words, path to open or None)]."""
        self.seen_state = seen if len(self.rows) == 1 else None
        if self.seen_state in ("seen", "hidden"):
            size = max(12, self.seen_words.fontMetrics().height())
            self.seen_eye.setPixmap(eye_pixmap(self.palette().color(self.foregroundRole()), size,
                                               seen=self.seen_state == "seen"))
            self.seen_words.setText(SEEN_WORDS if self.seen_state == "seen" else HIDDEN_WORDS)
            self.seen_row.show()
        else:
            self.seen_row.hide()
        if ended is None or len(self.rows) != 1:
            self.ended = []
            self.ended_box.hide()
            return
        if ended == "reading":
            self.ended = []
            self.ended_lines.setText(html.escape(READING))
        else:
            self.ended = list(ended)
            self.ended_lines.setText("<br>".join(
                f'<a href="{n}">{html.escape(w)}</a>' if p else html.escape(w) for n, (w, p) in enumerate(self.ended)))
        self.ended_box.show()

    def _opened(self, link):
        try:
            path = self.ended[int(link)][1]
        except (ValueError, IndexError):
            return
        if path and self.on_open is not None:
            self.on_open(path)

    def _set_box(self, words, state):
        box = self.boxes[words]
        box.blockSignals(True)
        box.setCheckState(state)
        box.blockSignals(False)
