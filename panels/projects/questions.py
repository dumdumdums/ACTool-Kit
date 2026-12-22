"""The dialogs behind the panel's questions about numbers: a WCID range
(`RangeDialog`, with its explanation that can be turned off), a recipe id or
treasure type range (`RecipeRangeDialog`), the New project window (`NewProjectDialog`) and
its list of the projects found in the content folder (`AdoptDialog`), a treasure type range divided into named bands
(`TreasureBandsDialog`), the Project folders windows: Unassign a folder (`UnassignDialog`),
Move a folder or merge projects (`MoveFolderDialog`), and where a project's folders should go
(`LocationDialog`, Project ▸ Project folders ▸ "Change project location…"), with the lines they show.

Split out of `view.py` with no change in behaviour (`view.py`'s docstring says how
the panel works and which module holds what).
"""
import os
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QRadioButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from core.counting import counted
from core import projectblocks
from core import prompts
from core import projectfolders
from core import projects as pj
from core import windowfit
from core.pathsay import said as native
from core.roomy import Flow, narrow
from core import theme

from .common import DONT_SHOW, RANGE_NOTE


def range_lines(survey):
    """Every range of every project and the gaps between, one line each: what the
    range dialog shows while a range is typed."""
    out = []
    for row in survey.all_ranges():
        if row[0] == "free":
            out.append(f"free: {row[1]:,} to {row[2]:,}")
        else:
            _k, pname, r, used = row
            out.append(f"{r.first:,} to {r.last:,}   {pname}" + (f" ({r.note})" if r.note else "")
                       + f"   {used:,} of {r.size:,} taken")
    return out


def range_note(top):
    """What a WCID is and why a project has a range, at the head of the range window. `top` is the highest WCID ACE's own weenies
    use, read from the built-in library (`stock_top`); with none the sentence about
    it is left out, never guessed. It is a fact about the shipped library's data, not
    a rule of ACE's code, which sets no limit and reserves no numbers."""
    parts = ["A WCID is the number the server knows a weenie by.",
             "A project's new weenies take their numbers from a range of its own."]
    if top:
        parts.append(f"ACE's own weenies use numbers up to {top:,}: pick a block above that.")
    return " ".join(parts)


class RangeDialog(QDialog):
    """First, last and a note. Numbers are typed, since a WCID can be larger than
    a spin box holds; what is wrong with them is said by core.projects. Under
    them, every range of every project, and - as he types - which of them the
    numbers typed would overlap (`check(first, last)` gives the sentence).

    `explain` is the short explanation at the head (`range_note`), given only while
    it is still shown (`core/prompts.py`, `RANGE_NOTE`) and with a tick "Don't show
    this again" under it: ticked, it is turned off when the window is closed with OK;
    Cancel takes back the tick with everything else. The window is made wide enough, from the font's own measure, for it
    to take three lines - and no wider than nine tenths of the screen it opens on, the explanation taking more lines there.

    While the numbers cannot be kept (`core.projects.typed_range_fault`: the end below
    the start, a number that does not read) the reason is said and OK is not offered;
    for an end that seems to have lost a zero, "Use … to …" puts in the range most
    likely meant (`space`: which numbers a range may hold)."""

    def __init__(self, parent=None, start=None, lines=(), check=None, choose=None, explain="", space=pj.WCIDS,
                 limits=None, hold=None):
        super().__init__(parent)
        self.hold = hold             # (first, last) as typed -> why they may not be kept ("" if they may): the floor
        self.setWindowTitle("WCID range")
        self.space, self.box, self.meant = space, None, None
        self.choose = choose                     # asks for a colour: "#rrggbb" or None
        self.colour = start[3] if start and len(start) > 3 else ""
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.explain = self.dont = None
        if explain:
            self.explain = QLabel(explain)
            self.explain.setWordWrap(True)
            self.dont = QCheckBox(DONT_SHOW)
            self.dont.setToolTip("Turn it back on in Help \u25b8 Confirmation prompts")
            form.addRow(self.explain)
            form.addRow(self.dont)
        self.first, self.last, self.note = QLineEdit(), QLineEdit(), QLineEdit()
        self.check = check
        self.verdict = QLabel("")
        self.verdict.setWordWrap(True)
        self.verdict.setMinimumHeight(40)
        self.use = meant_button(self)
        self.taken = QPlainTextEdit("\n".join(lines) or "No project has a range yet.")
        self.taken.setReadOnly(True)
        self.taken.setMinimumHeight(120)
        self.first.textChanged.connect(self._typed)
        self.last.textChanged.connect(self._typed)
        hexed = space == pj.CLOTHING_IDS          # typed in hex, with or without 0x
        if start:
            self.first.setText(_typed_text(space, start[0]))
            self.last.setText(_typed_text(space, start[1]))
            self.note.setText(start[2])
        self.first.setPlaceholderText("for example 10000100 (hex)" if hexed else "for example 12000000")
        self.limit_line = None
        if limits:                  # what ACE accepts less what Base ACE uses (`projectblocks.limits`), as Overall project ranges says it
            (lo, hi), line, tip = limits
            self.first.setPlaceholderText(lo)
            self.last.setPlaceholderText(hi)
            for box in (self.first, self.last):
                box.setToolTip(tip)
            self.limit_line = theme.secondary(QLabel(line))
            self.limit_line.setWordWrap(True)
            self.limit_line.setToolTip(tip)
        self.note.setPlaceholderText("what this range is for: \"Bosses\"")
        form.addRow("First (hex)" if hexed else "First WCID", self.first)
        form.addRow("Last (hex)" if hexed else "Last WCID", self.last)
        if self.limit_line is not None:
            form.addRow(self.limit_line)
        form.addRow("Name (optional)", self.note)
        self.swatch = QPushButton()
        self.swatch.setToolTip("A colour for this range on the Ranges map; none keeps its project's colour")
        self.swatch.clicked.connect(self.pick_colour)
        self.plain = QPushButton("Use the project's colour")
        self.plain.clicked.connect(self.clear_colour)
        # one row whatever the window's width: in a Flow, with the explanation hidden
        # (and the window narrower), "Use the project's colour" fell to a row of its own
        row = QWidget()
        rlay = QHBoxLayout(row)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.addWidget(self.swatch)
        rlay.addWidget(self.plain)
        rlay.addStretch(1)
        form.addRow("Colour (optional)", row)
        self._shown()
        form.addRow(self.verdict)
        form.addRow(self.use)
        form.addRow(QLabel("Ranges every project has, and the gaps between them"))
        form.addRow(self.taken)
        self.box = box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        form.addRow(box)
        windowfit.keep_room(self)
        self._typed()
        if self.explain is not None:
            self._room(form, explain)

    def _room(self, form, text):
        """Wide enough that `text` takes three lines (a third of its length in this font,
        and a tenth over for where the lines break), and tall enough for them: a wrapped
        label's least height would otherwise follow the width the window is given."""
        m = form.contentsMargins()
        across = int(self.fontMetrics().horizontalAdvance(text) * 0.37) + m.left() + m.right()
        across = min(across, int(windowfit.area_at(QPoint(-1, -1), self).width() * 0.9))   # never wider than the screen it opens on: more lines then
        self.setMinimumWidth(max(self.minimumSizeHint().width(), across))
        self.explain.setMinimumHeight(self.explain.heightForWidth(across - m.left() - m.right()))

    def done(self, result):
        if result == QDialog.Accepted and self.dont is not None and self.dont.isChecked():
            prompts.set_asked(RANGE_NOTE, False)
        super().done(result)

    def values(self):
        return self.first.text(), self.last.text(), self.note.text(), self.colour

    def _shown(self):
        self.swatch.setText(f"Colour… ({self.colour})" if self.colour else "Colour…")
        self.swatch.setStyleSheet(f"border-left: 14px solid {self.colour};" if self.colour else "")
        self.plain.setEnabled(bool(self.colour))

    def pick_colour(self):
        got = self.choose(self.colour) if self.choose else None
        if got:
            self.colour = got
            self._shown()

    def clear_colour(self):
        self.colour = ""
        self._shown()

    def _typed(self):
        first, last = self.first.text().strip(), self.last.text().strip()
        fault, self.meant = pj.typed_range_fault(first, last, self.space, ("first number", "last number")
                                                 if self.space == pj.CLOTHING_IDS else ("first WCID", "last WCID"))
        if not fault and self.hold is not None and first and last:
            fault = self.hold(first, last)           # below the floor: said, and OK not offered
        if fault or self.check is None or not first or not last:
            self.verdict.setText(fault)
        else:
            self.verdict.setText(self.check(first, last))
        offer(self, fault, first and last)

    def use_meant(self):
        if self.meant:
            self.first.setText(str(self.meant[0]))
            self.last.setText(str(self.meant[1]))


def _typed_text(space, n):
    """A range's number put back in the box to be changed: ClothingBase ids in hex (read in hex
    again), the rest as they were."""
    try:
        return pj.number_text(space, int(n)) if space == pj.CLOTHING_IDS else str(n)
    except (TypeError, ValueError):
        return str(n)


def meant_button(dlg):
    """"Use 1,500,000 to 15,000,000": under a range window's verdict, shown only while
    there is a range most likely meant (`dlg.meant`), and putting it in when pressed."""
    use = QPushButton()
    use.setToolTip("Put in the range most likely meant: an end that seems to have lost a zero")
    use.clicked.connect(dlg.use_meant)
    use.hide()
    return use


def offer(dlg, fault, filled):
    """OK only for numbers that can be kept (both boxes filled, nothing wrong); the
    "Use …" button only while a range is most likely meant."""
    if dlg.box is not None:
        dlg.box.button(QDialogButtonBox.Ok).setEnabled(bool(filled) and not fault)
    dlg.use.setVisible(dlg.meant is not None)
    if dlg.meant is not None:
        dlg.use.setText(f"Use {dlg.meant[0]:,} to {dlg.meant[1]:,}")


def stock_use_text(stock, first, last, what, noun, space=pj.WCIDS):
    """"ACE's own <what> use 25 of these <noun> (9,000 to 9,024)." for the ids of
    `stock` between the typed numbers, "" when none or when they are not numbers
    (what is wrong with them the window says itself, `typed_range_fault`). Informs only.
    `space` says how the numbers are typed and shown: ClothingBase ids in hex."""
    try:
        a, b = pj.parse_number(space, first), pj.parse_number(space, last)
    except pj.ProjectError:
        return ""
    held = sorted(i for i in stock if a <= i <= b)
    if not held:
        return ""
    span = (pj.number_text(space, held[0]) if len(held) == 1
            else f"{pj.number_text(space, held[0])} to {pj.number_text(space, held[-1])}")
    return f"ACE's own {what} use {len(held):,} of these {noun} ({span})."


def hardcoded_use_text(first, last):
    """"N of these ids are ones ACE's own code loads by number (3,844 to 9,133)." for the recipe ids typed,
    "" when none, when they are not numbers or when the warning is turned off.
    Informs only: the range is added all the same."""
    try:
        a, b = pj.parse_wcid(first), pj.parse_wcid(last)
    except pj.ProjectError:
        return ""
    held = sorted(i for i in pj.recipehardcoded.HARDCODED if a <= i <= b)
    if not held or not pj.recipe_warning_on():
        return ""
    span = " to ".join(f"{i:,}" for i in sorted({held[0], held[-1]}))
    return (f"{len(held):,} of these ids are ones ACE's own code loads by number for a stock dye, salvage or "
            f"tinkering item ({span}); a recipe with one changes what that item does, and the next free id "
            "avoids them.")


class AdoptDialog(QDialog):
    """The New project window's "Find projects in the server content folder…" (once the right click's
    "Adopt the content folder…"): each folder found, a tick box each, all ticked
    to begin. A row shows the folder's own name (the whole path is its tooltip, so
    a long path cannot widen the panel); `ticked()` gives the paths ticked and
    `set_ticked(names)` ticks exactly the folders with those names."""

    def __init__(self, parent, found):
        super().__init__(parent)
        self.setWindowTitle("Find projects in the server content folder")
        lay = QVBoxLayout(self)
        head = QLabel("Make a project of each ticked folder, named for it. Nothing on disk changes.")
        head.setWordWrap(True)
        lay.addWidget(head)
        self.list = QListWidget()
        self.list.setMinimumHeight(120)
        for path in found:
            item = QListWidgetItem(os.path.basename(os.path.normpath(path)))
            item.setToolTip(path)
            item.setData(Qt.UserRole, path)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            self.list.addItem(item)
        lay.addWidget(self.list, 1)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def _items(self):
        return [self.list.item(i) for i in range(self.list.count())]

    def names(self):
        """The folders' names, in the order shown."""
        return [i.text() for i in self._items()]

    def ticked(self):
        return [i.data(Qt.UserRole) for i in self._items() if i.checkState() == Qt.Checked]

    def set_ticked(self, names):
        for i in self._items():
            i.setCheckState(Qt.Checked if i.text() in names else Qt.Unchecked)


LOCATION_TITLE = "Move a project to another location"
LOCATION_SORT = "Also sort the files into AC Toolkit's sub folders (sql\\weenies, sql\\landblocks, \u2026)"
LOCATION_NOTE = ("Nothing moves until you press Move. The project keeps its name, its ranges and its place in "
                 "the list; only where its folders are changes. The emptied old folders go to the bin. Refused "
                 "while there is unsaved work, and for a project kept on GitHub.")
CURRENT_MARK = "  (the current project)"
NO_CONTENT_TIP = "Set the server content folder first (Folders \u25b8 Server content folder)."


class LocationDialog(QDialog):
    """Project \u25b8 Project folders \u25b8 "Change project location…": the project, the folders it is in now, where it should go (a path
    box, Browse… and "Use the server content folder"), what will move and where (each
    folder; "Show every file" opens the whole list, `projectfolders.listing`), the tick
    that sorts the files into the toolkit's sub folders (off), the grey line, and Move
    and Cancel. Nothing here moves anything: `values()` gives (project, target, sort) to the
    panel, which plans again and moves. `plan_for(name, target, sort)` gives the
    `MovePlan`, `folders_of(name)` a project's folders, `content_for(name)` the server
    content folder's place for it ("" with none set), `browse(start)` a folder or None.
    Move is greyed while the plan is refused or there is nothing to do, and the sentence
    stands where the list would be; a refusal for clashes lists every one of them there
    (where the file would land, and what is in the way). A place that holds things
    already adds a line saying how many and that they stay (`projectfolders.folder_lines`). The list is worked out again a moment after typing
    stops (`refresh` does it at once)."""

    def __init__(self, parent, names, current, folders_of, content_for, plan_for, browse):
        super().__init__(parent)
        self.setWindowTitle(LOCATION_TITLE)
        self._names, self._folders_of, self._content_for = list(names), folders_of, content_for
        self._plan_for, self._browse, self._filled = plan_for, browse, ""
        self.plan = None
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.project = narrow(QComboBox(), 30)
        for n in self._names:
            self.project.addItem(n + (CURRENT_MARK if n == current else ""), n)
        form.addRow("Project", self.project)
        self.now = QLabel()
        self.now.setWordWrap(True)
        self.now.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addRow("It is now in", self.now)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        self.target = QLineEdit()
        self.target.setPlaceholderText("The folder the project should be in")
        self.browse_btn = QPushButton("Browse\u2026")
        rl.addWidget(self.target, 1)
        rl.addWidget(self.browse_btn)
        form.addRow("Move it to", row)
        self.use_content = QPushButton("Use the server content folder")
        self.use_content.setFlat(True)
        self.use_content.setCursor(Qt.PointingHandCursor)
        self.use_content.setStyleSheet("QPushButton { color: palette(link); text-decoration: underline; "
                                       "text-align: left; padding: 0; } QPushButton:disabled { color: gray; }")
        form.addRow("", self.use_content)
        lay.addLayout(form)
        self.heading = QLabel()
        self.heading.setWordWrap(True)
        lay.addWidget(self.heading)
        self.list = QListWidget()
        self.list.setMinimumHeight(90)
        lay.addWidget(self.list, 1)
        self.show_files = QPushButton("Show every file")
        self.show_files.setCheckable(True)
        lay.addWidget(self.show_files, 0, Qt.AlignLeft)
        self.files = QPlainTextEdit()
        self.files.setReadOnly(True)
        self.files.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.files.setMinimumHeight(200)
        self.files.setVisible(False)
        lay.addWidget(self.files, 2)
        self.sort = QCheckBox(LOCATION_SORT)
        self.sort.setChecked(False)
        lay.addWidget(self.sort)
        self.note = theme.secondary(QLabel(LOCATION_NOTE))
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.move_btn = self.buttons.button(QDialogButtonBox.Ok)
        self.move_btn.setText("Move")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self.refresh)
        self.project.currentIndexChanged.connect(self._project_changed)
        self.target.textChanged.connect(lambda _t: self._timer.start())
        self.sort.toggled.connect(lambda _on: self.refresh())
        self.browse_btn.clicked.connect(self.pick_folder)
        self.use_content.clicked.connect(self.fill_content)
        self.show_files.toggled.connect(self._show_files)
        windowfit.keep_room(self)
        self._project_changed()

    def name(self):
        return self.project.currentData()

    def values(self):
        """(project, target, sort) as chosen."""
        return self.name(), self.target.text().strip(), self.sort.isChecked()

    def _project_changed(self, *_a):
        name = self.name()
        folders = self._folders_of(name) if name is not None else []
        self.now.setText("\n".join(native(f) for f in folders) or "(no folder)")
        place = self._content_for(name) if name is not None else ""
        self.use_content.setEnabled(bool(place))
        self.use_content.setToolTip(f"Fill the box with {native(place)}" if place else NO_CONTENT_TIP)
        if self._filled and self.target.text().strip() == self._filled:
            self._filled = native(place) if place else ""   # filled by the link: follows the project picked
            self.target.setText(self._filled)
        self.refresh()

    def fill_content(self):
        place = self._content_for(self.name()) if self.name() is not None else ""
        if place:
            self._filled = native(place)
            self.target.setText(self._filled)
            self.refresh()

    def pick_folder(self):
        got = self._browse(self.target.text().strip())
        if got:
            self.target.setText(native(got))
            self.refresh()

    def _show_files(self, on):
        windowfit.turn(self, self.files, on)
        self.show_files.setText("Hide the files" if on else "Show every file")

    def refresh(self):
        """Work out the plan for what is chosen, and show it."""
        self._timer.stop()
        name, target, sort = self.values()
        self.list.clear()
        self.files.clear()
        self.plan = plan = self._plan_for(name, target, sort) if name is not None else None
        if plan is None or plan.refused or plan.done:
            if plan is None:
                said = "There is no project to move."
            elif plan.refused:
                said = plan.refused
            elif sort:
                said = f"\"{name}\" is sorted into AC Toolkit's sub folders already, in {native(plan.target)}."
            else:
                said = f"\"{name}\" is in {native(plan.target)} already: there is nothing to move."
            self.heading.setText(said)
            for where, why in (plan.clashes if plan is not None else []):     # every clash, the sentence names a few
                self.list.addItem(f"{native(where)}  \u2014  {why}")
            self.move_btn.setEnabled(False)
            return
        n, m = projectfolders.moving_count(plan)
        self.heading.setText(f"What will move ({n} folder{'' if n == 1 else 's'}, {m} file{'' if m == 1 else 's'}):")
        for line in projectfolders.folder_lines(plan):
            self.list.addItem(line)
        self.files.setPlainText(projectfolders.listing(plan, plan.root))
        self.move_btn.setEnabled(True)


NEW_TITLE = "New project"
NEW_FRESH = "Start a new, empty project"
NEW_FROM = "Make a new project from a folder I already have (nothing on disk moves)"
NEW_FIND = "Find projects in the server content folder…"
NEW_FIND_TIP = ("Make a project of each folder in the server content folder that holds a sql or json folder, "
                "from a list you tick; nothing on disk changes")
NEW_GREY = ("Filled in from the server content folder and the name. Browse… puts the project anywhere. "
            "For a folder you already have, Browse… picks that folder.")
NEW_TICK = "Make this the current project"
NEW_SHOW, NEW_HIDE = "Show the folders that will be made", "Hide the folders that will be made"
NEW_NO_CONTENT = ("No server content folder is set, so the location is not filled in. Set it, or Browse… to "
                  "put the project anywhere.")
NEW_SET_CONTENT = "Set the server content folder…"
NEW_RANGES = "Ranges it gets"
NEW_RANGES_GREY = ("Project ▸ Overall project ranges… decides them. The WCIDs can be changed here; any "
                   "range afterwards on the Project tab.")
NEW_WCIDS = "WCIDs for this project"
NEW_MORE = "Add a range…"


def _link(text):
    """A flat button drawn as a link, as the Move window's "Use the server content folder"."""
    btn = QPushButton(text)
    btn.setFlat(True)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setStyleSheet("QPushButton { color: palette(link); text-decoration: underline; "
                      "text-align: left; padding: 0; } QPushButton:disabled { color: gray; }")
    return btn


def _wrapped(text="", grey=False):
    label = QLabel(text)
    label.setWordWrap(True)
    if grey:
        theme.secondary(label)
    return label


class NewProjectDialog(QDialog):
    """Project ▸ New project… and the Project tab's "+ New project…": the two
    choices, a new, empty project or one made from a folder already on disk, with "Find projects in
    the server content folder…" under them (today's tick list, `find()`); Name; Location (a path box
    and Browse…) with its grey line; the ranges Overall project ranges would give it, a kind with no
    free block left offering "Add a range…" (`more(i)`, which asks as New project always asked, then
    the rows are shown again); the tick "Make this the current project", on; for a new, empty project
    the link that shows the folders to be made and the server's note (`details(folder)`); Create and
    Cancel. Nothing here makes anything: `values()` gives (how, name, folder, current) to the panel,
    which checks again and makes it.

    For a new, empty project the location follows the name, inside the server content folder
    (`content`), until the box is typed in; Browse… picks an empty folder to be the project's folder,
    or a folder with things in it to hold the project's, named for it and following the name again.
    For a folder already there, Browse… picks it, and the name follows the folder's name until the
    name is typed. Create is greyed while `check(how, name, folder)` gives a reason, said in the line
    above the buttons. With no content folder, the window says so with a button that sets it
    (`set_content()`, giving the folder or ""); a project can be made anywhere all the same.
    `browse(title, start)` gives a folder or None; `hint(content)` a warning about the content folder
    or ""; `planned()` the `projectblocks.Planned` list; `find()` (made something, sentence)."""

    def __init__(self, parent, content, check, planned, more, browse, set_content, find, details, hint,
                 range_check=None):
        super().__init__(parent)
        self.setWindowTitle(NEW_TITLE)
        self._range_check = range_check or (lambda space, first, last: "")
        self._wcid_row, self._wcid_plain = None, ""
        self.content = content or ""
        self._check, self._planned, self._more = check, planned, more
        self._browse, self._set_content, self._find, self._details, self._hint = (browse, set_content, find,
                                                                                    details, hint)
        self.found = False                  # projects made by Find projects…: the window closed for it
        self._follow, self._base = True, self.content      # a new project's location follows the name
        self._name_auto = False                            # the name filled from a folder already there
        self._kept = {"new": "", "folder": ""}             # each choice's location while the other is shown
        lay = QVBoxLayout(self)
        self.fresh = QRadioButton(NEW_FRESH)
        self.from_folder = QRadioButton(NEW_FROM)
        self.fresh.setChecked(True)
        lay.addWidget(self.fresh)
        lay.addWidget(self.from_folder)
        self.find_link = _link(NEW_FIND)
        self.find_link.setToolTip(NEW_FIND_TIP)
        lay.addWidget(self.find_link, 0, Qt.AlignLeft)
        self.found_line = _wrapped()
        self.found_line.hide()
        lay.addWidget(self.found_line)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.name = QLineEdit()
        self.name.setPlaceholderText("The project's name")
        form.addRow("Name", self.name)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        self.location = QLineEdit()
        self.location.setPlaceholderText("The project's folder")
        self.browse_btn = QPushButton("Browse…")
        rl.addWidget(self.location, 1)
        rl.addWidget(self.browse_btn)
        form.addRow("Location", row)
        self.grey = _wrapped(NEW_GREY, grey=True)
        form.addRow("", self.grey)
        lay.addLayout(form)
        self.no_content = _wrapped(NEW_NO_CONTENT)
        self.set_content_btn = QPushButton(NEW_SET_CONTENT)
        lay.addWidget(self.no_content)
        lay.addWidget(self.set_content_btn, 0, Qt.AlignLeft)
        self.hint_line = _wrapped()
        lay.addWidget(self.hint_line)
        lay.addWidget(QLabel(f"<b>{NEW_RANGES}</b>"))
        self.ranges_box = QWidget()
        self.ranges_lay = QVBoxLayout(self.ranges_box)
        self.ranges_lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.ranges_box)
        wrow = QWidget()
        wl = QHBoxLayout(wrow)
        wl.setContentsMargins(0, 0, 0, 0)
        self.wcid_first, self.wcid_last = QLineEdit(), QLineEdit()
        self.wcid_first.setPlaceholderText("First WCID")
        self.wcid_last.setPlaceholderText("Last WCID")
        wl.addWidget(QLabel(NEW_WCIDS))
        wl.addWidget(self.wcid_first, 1)
        wl.addWidget(QLabel("to"))
        wl.addWidget(self.wcid_last, 1)
        lay.addWidget(wrow)
        self.ranges_grey = _wrapped(NEW_RANGES_GREY, grey=True)
        lay.addWidget(self.ranges_grey)
        self.range_rows = []                # (label, button or None) a kind
        self.current = QCheckBox(NEW_TICK)
        self.current.setChecked(True)
        lay.addWidget(self.current)
        self.show_folders = _link(NEW_SHOW)
        self.show_folders.setCheckable(True)
        lay.addWidget(self.show_folders, 0, Qt.AlignLeft)
        self.folders = QPlainTextEdit()
        self.folders.setReadOnly(True)
        self.folders.setMinimumHeight(160)
        self.folders.setVisible(False)
        lay.addWidget(self.folders, 1)
        self.why = _wrapped()
        self.why.setStyleSheet("color: #b00020;")
        # the room for the red line is kept whether it shows or not; the three
        # lines
        self.why.setMinimumHeight(self.why.fontMetrics().lineSpacing() * 3)
        self.why.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lay.addWidget(self.why)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.create_btn = self.buttons.button(QDialogButtonBox.Ok)
        self.create_btn.setText("Create")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.fresh.toggled.connect(self._choice_changed)
        self.find_link.clicked.connect(self.find_projects)
        self.name.textChanged.connect(self._name_changed)
        self.name.textEdited.connect(self._name_typed)
        self.location.textEdited.connect(self._location_typed)
        self.location.textChanged.connect(lambda _t: self.refresh())
        self.browse_btn.clicked.connect(self.pick_folder)
        self.set_content_btn.clicked.connect(self.ask_content)
        self.show_folders.toggled.connect(self._show_folders)
        windowfit.keep_room(self)
        for box in (self.wcid_first, self.wcid_last):
            box.textChanged.connect(self._wcid_edited)
        self.fill_ranges()
        self._content_shown()
        self.refresh()

    # ---- what is chosen ----------------------------------------------------------
    def how(self):
        return "new" if self.fresh.isChecked() else "folder"

    def values(self):
        """(how: "new" or "folder", name, folder, make it current)."""
        return self.how(), self.name.text().strip(), self.location.text().strip(), self.current.isChecked()

    def _followed(self):
        name = self.name.text().strip()
        return native(os.path.join(self._base, name)) if self._base and name else ""

    def _choice_changed(self, *_a):
        """Each choice keeps its own location: a new project's follows the name again."""
        was = "folder" if self.fresh.isChecked() else "new"
        self._kept[was] = self.location.text()
        if self.fresh.isChecked():
            self.location.setText(self._followed() if self._follow else self._kept["new"])
        else:
            self.location.setText(self._kept["folder"])
        self.show_folders.setVisible(self.fresh.isChecked())
        self.folders.setVisible(self.fresh.isChecked() and self.show_folders.isChecked())
        self._content_shown()
        self.refresh()

    def _name_typed(self, _t):
        self._name_auto = False

    def _name_changed(self, _t):
        if self.fresh.isChecked() and self._follow:
            self.location.setText(self._followed())
        self.refresh()

    def _location_typed(self, text):
        if self.fresh.isChecked():
            self._follow = False
        elif self._name_auto or not self.name.text().strip():
            self._name_from(text)

    def _name_from(self, folder):
        base = os.path.basename(os.path.normpath(folder.strip())) if folder.strip() else ""
        self.name.setText(base)
        self._name_auto = True

    def pick_folder(self):
        typed = self.location.text().strip()
        if self.fresh.isChecked():
            start = os.path.dirname(typed) if typed else self.content
            got = self._browse("Where should the project's folder be?", start)
            if not got:
                return
            try:
                empty = os.path.isdir(got) and not os.listdir(got)
            except OSError:
                empty = False
            if empty:                       # an empty folder becomes the project's own
                self._follow = False
                self.location.setText(native(got))
            else:                           # a folder with things in it holds the project's, named for it
                self._follow, self._base = True, got
                self.location.setText(self._followed())
        else:
            got = self._browse("The folder to make a project of", typed or self.content)
            if not got:
                return
            self.location.setText(native(got))
            if self._name_auto or not self.name.text().strip():
                self._name_from(got)
        self.refresh()

    def ask_content(self):
        got = self._set_content()
        if got:
            if self._follow and (not self._base or self._base == self.content):
                self._base = got
            self.content = got
            if self.fresh.isChecked() and self._follow:
                self.location.setText(self._followed())
        self._content_shown()
        self.refresh()

    def _content_shown(self):
        none = not self.content
        self.no_content.setVisible(none)
        self.set_content_btn.setVisible(none)
        self.find_link.setEnabled(not none)
        self.find_link.setToolTip(NO_CONTENT_TIP if none else NEW_FIND_TIP)
        hint = self._hint(self.content) if self.content and self.fresh.isChecked() else ""
        self.hint_line.setText(hint)
        self.hint_line.setVisible(bool(hint))

    def find_projects(self):
        """Today's tick list (`find()`); projects made close the window, nothing made says why here."""
        made, said = self._find()
        if made:
            self.found = True
            self.reject()
            return
        self.found_line.setText(said)
        self.found_line.setVisible(bool(said))

    # ---- the ranges ----------------------------------------------------------------
    def fill_ranges(self):
        """A row a kind, as `projectblocks.plan_line` says it; a kind with no free block left
        offers Add a range…, which asks and shows the rows again."""
        while self.ranges_lay.count():
            item = self.ranges_lay.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.range_rows = []
        planned = list(self._planned() or [])
        if not planned:
            label = _wrapped(projectblocks.SKIPPED)
            self.ranges_lay.addWidget(label)
            self.range_rows.append((label, None))
            self._fill_wcids(None, None)
            return
        for i, p in enumerate(planned):
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            label = _wrapped(projectblocks.plan_line(p))
            rl.addWidget(label, 1)
            btn = None
            if p.block is None:
                btn = QPushButton(NEW_MORE)
                btn.setToolTip(f"Add a new range of {p.space} for new projects to start working in")
                btn.clicked.connect(lambda _c=False, at=i: self.more_range(at))
                rl.addWidget(btn, 0, Qt.AlignTop)
            self.ranges_lay.addWidget(row)
            self.range_rows.append((label, btn))
        at = next((i for i, p in enumerate(planned) if p.space == pj.WCIDS), None)
        self._fill_wcids(at, planned[at] if at is not None else None)

    def _wcids_planned(self):
        return next((p for p in (self._planned() or []) if p.space == pj.WCIDS), None)

    def _fill_wcids(self, at, p):
        """The WCID boxes, filled with the block the toolkit gives by itself (empty when none); the
        line of that kind, at row `at`, then says what the boxes say."""
        self._wcid_row = at
        self._wcid_plain = self.range_rows[at][0].text() if at is not None else ""
        a, b = (p.block if p is not None and p.block else ("", ""))
        for box, n in ((self.wcid_first, a), (self.wcid_last, b)):
            box.blockSignals(True)
            box.setText(f"{n:,}" if n != "" else "")
            box.blockSignals(False)

    def _wcid_edited(self, *_a):
        if self._wcid_row is not None:
            got = self._wcid_text()
            self.range_rows[self._wcid_row][0].setText(
                f"{pj.WCIDS}: {projectblocks.span_text(pj.WCIDS, *got)}" if got and not self._wcid_fault()
                else self._wcid_plain)
        self.refresh()

    def _wcid_text(self):
        """(first, last) the boxes hold, or None when empty or not numbers."""
        try:
            return (projectblocks.parse_number(pj.WCIDS, self.wcid_first.text()),
                    projectblocks.parse_number(pj.WCIDS, self.wcid_last.text()))
        except pj.ProjectError:
            return None

    def _wcid_fault(self):
        """Why the boxes cannot be the project's WCID range, or "": the reason of Add a range…."""
        return self._range_check(pj.WCIDS, self.wcid_first.text(), self.wcid_last.text())

    def apply_ranges(self):
        """Put the WCIDs in the boxes into the plan the panel gives (`_planned()`): the block of the
        WCIDs row, or a row of its own when no kind was answered; both boxes empty: none. Left as
        they came, nothing changes."""
        if self._wcid_fault():
            return
        text = self._wcid_text()
        p = self._wcids_planned()
        if p is not None:
            p.block = text
        elif text is not None and isinstance(self._planned(), list):
            self._planned().append(projectblocks.Planned(pj.WCIDS, [text], projectblocks.SIZES[pj.WCIDS], text))

    def accept(self):
        self.apply_ranges()
        super().accept()

    def range_lines(self):
        return [label.text() for label, _b in self.range_rows]

    def more_range(self, at):
        self._more(at)
        self.fill_ranges()

    # ---- the folders and the reason ------------------------------------------------
    def _show_folders(self, on):
        windowfit.turn(self, self.folders, on and self.fresh.isChecked())
        self.show_folders.setText(NEW_HIDE if on else NEW_SHOW)
        self.refresh()

    def refresh(self):
        """The reason Create is greyed, or none; the folders to be made, for the link."""
        how, name, folder, _c = self.values()
        why = self._check(how, name, folder) or self._wcid_fault()
        self.why.setText(why)
        self.create_btn.setEnabled(not why)
        if self.fresh.isChecked() and self.show_folders.isChecked():
            self.folders.setPlainText(self._details(folder) if folder and not why else
                                      "The folders are listed once the project can be made.")


UNASSIGN_TITLE = "Unassign a folder"
UNASSIGN_TICK = "Also send the folder, with everything in it, to the bin"
UNASSIGN_GREY = ("Unticked, the folder leaves the project and stays on disk. Ticked, it also goes to the system's "
                 "bin, after one more question; it can be put back from there.")


class UnassignDialog(QDialog):
    """Project ▸ Project folders ▸ Unassign folder for current project…, and the panel's Unassign…: "From project" (every project), "Folder"
    (that project's folders, as Folders and ranges shows them, refilled when the project
    changes), the tick to send it to the bin as well, off to begin, and a grey line saying
    what each does. `choices` is [(project, [(text, folder)])]; `values()` gives (project,
    folder, ticked). Unassign is greyed while the project picked has no folder."""

    def __init__(self, parent, choices, project=None):
        super().__init__(parent)
        self.setWindowTitle(UNASSIGN_TITLE)
        self.choices = [(name, list(rows)) for name, rows in choices]
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.project = narrow(QComboBox(), 16)
        self.project.addItems([name for name, _rows in self.choices])
        self.folder = narrow(QComboBox(), 24)
        form.addRow("From project", self.project)
        form.addRow("Folder", self.folder)
        lay.addLayout(form)
        self.tick = QCheckBox(UNASSIGN_TICK)
        lay.addWidget(self.tick)
        self.grey = _wrapped(UNASSIGN_GREY, grey=True)
        lay.addWidget(self.grey)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Unassign")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.project.currentIndexChanged.connect(self._fill_folders)
        names = [name for name, _rows in self.choices]
        self.project.setCurrentIndex(names.index(project) if project in names else 0)
        self._fill_folders()

    def _fill_folders(self, *_):
        at = self.project.currentIndex()
        rows = self.choices[at][1] if 0 <= at < len(self.choices) else []
        self.folder.clear()
        for text, folder in rows:
            self.folder.addItem(text, folder)
            self.folder.setItemData(self.folder.count() - 1, native(folder), Qt.ToolTipRole)
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(bool(rows))

    def values(self):
        return (self.project.currentText(), self.folder.currentData(), self.tick.isChecked())


MOVE_TITLE = "Move a folder or merge projects"
MOVE_ONE = "Move one folder to another project"
MOVE_WHOLE = "Merge a whole project into another (every folder and its ranges)"
MOVE_GREY = "Nothing on disk moves either way: only which project the folders belong to."


class MoveFolderDialog(QDialog):
    """Project ▸ Project folders ▸ Move a folder or merge projects…, and the panel's row: the two choices, then
    "Folder" (every project's folders, each with its project's name) or, merging,
    "Project"; then "Into project" (every project but the source's, refilled as it
    changes); then what goes over, and a grey line that nothing on disk moves.

    `folders` is [(project, folder, text)], in the order offered; `projects` is
    [(name, [folder], [range line])], every project; `start` the project a merge offers
    first. `values()` gives ("move", folder, into) or ("merge", project, into). Move is
    greyed while there is nothing to move or nowhere to move it."""

    def __init__(self, parent, folders, projects, start=None):
        super().__init__(parent)
        self.setWindowTitle(MOVE_TITLE)
        self.folders = list(folders)
        self.projects = [(name, list(fs), list(rs)) for name, fs, rs in projects]
        lay = QVBoxLayout(self)
        self.one = QRadioButton(MOVE_ONE)
        self.whole = QRadioButton(MOVE_WHOLE)
        self.one.setChecked(True)
        lay.addWidget(self.one)
        lay.addWidget(self.whole)
        form = QFormLayout()
        self.what = QLabel("Folder")
        self.source = narrow(QComboBox(), 24)
        self.into = narrow(QComboBox(), 16)
        form.addRow(self.what, self.source)
        form.addRow("Into project", self.into)
        lay.addLayout(form)
        self.over_head = QLabel()
        lay.addWidget(self.over_head)
        self.over = QListWidget()
        self.over.setMinimumHeight(100)
        lay.addWidget(self.over, 1)
        self.leaves = QLabel()
        self.leaves.setWordWrap(True)
        lay.addWidget(self.leaves)
        self.grey = _wrapped(MOVE_GREY, grey=True)
        lay.addWidget(self.grey)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Move")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self._start = start
        self.whole.toggled.connect(self._fill_source)
        self.source.currentIndexChanged.connect(self._fill_into)
        self.into.currentIndexChanged.connect(self._fill_over)
        self._fill_source()

    def merging(self):
        return self.whole.isChecked()

    def _source_project(self):
        at = self.source.currentIndex()
        if at < 0:
            return None
        return self.projects[at][0] if self.merging() else self.folders[at][0]

    def _fill_source(self, *_):
        self.what.setText("Project" if self.merging() else "Folder")
        self.source.blockSignals(True)
        self.source.clear()
        if self.merging():
            names = [name for name, _f, _r in self.projects]
            self.source.addItems(names)
            if self._start in names:
                self.source.setCurrentIndex(names.index(self._start))
        else:
            for name, folder, text in self.folders:
                self.source.addItem(text)
                self.source.setItemData(self.source.count() - 1, native(folder), Qt.ToolTipRole)
        self.source.blockSignals(False)
        self._fill_into()

    def _fill_into(self, *_):
        was = self.into.currentText()
        src = self._source_project()
        others = [name for name, _f, _r in self.projects if name != src] if src is not None else []
        self.into.blockSignals(True)
        self.into.clear()
        self.into.addItems(others)
        if was in others:
            self.into.setCurrentIndex(others.index(was))
        self.into.blockSignals(False)
        self._fill_over()

    def _fill_over(self, *_):
        into = self.into.currentText()
        at = self.source.currentIndex()
        self.over_head.setText(f"What goes over to {into}:" if into else "What goes over:")
        self.over.clear()
        lines, leaves = [], ""
        if at >= 0 and self.merging():
            name, folders, ranges = self.projects[at]
            lines = [f"Folder: {native(f)}" for f in folders] + list(ranges)
            if not lines:
                lines = ["(no folder and no range)"]
            leaves = (f"Emptied, \"{name}\" then leaves the projects list; its folders and files stay where "
                      "they are." + (f" {into} becomes the current project if \"{name}\" was." if into else ""))
        elif at >= 0:
            lines = [f"Folder: {native(self.folders[at][1])}"]
        self.over.addItems(lines)
        self.leaves.setText(leaves)
        self.leaves.setVisible(bool(leaves))
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(at >= 0 and bool(into))

    def lines(self):
        """What goes over, as the list shows it."""
        return [self.over.item(i).text() for i in range(self.over.count())]

    def values(self):
        into = self.into.currentText()
        at = self.source.currentIndex()
        if self.merging():
            return ("merge", self.projects[at][0], into)
        return ("move", self.folders[at][1], into)


class TreasureBandsDialog(QDialog):
    """A treasure range's bands as rows: a name of his own, first and last type.
    There are no kinds of treasure table, so a band is only named numbers ("Town
    criers", "Bosses"). OK is offered only while `core.projects.check_bands`
    (named) accepts the rows; `holding(first, last)` says how many of the
    project's wielded tables a band already holds."""

    def __init__(self, parent, rng, holding=None):
        super().__init__(parent)
        self.setWindowTitle("Treasure bands")
        self.range, self.holding = rng, holding
        lay = QVBoxLayout(self)
        head = QLabel(f"Bands of the treasure types {rng.text()}: {rng.size:,} numbers. Name each "
                      "band for what its tables are for; what no band covers stays unassigned.")
        head.setWordWrap(True)
        head.setFixedHeight(54)
        lay.addWidget(head)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Name", "First type", "Last type"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        self.table.setMinimumHeight(120)
        self.table.itemChanged.connect(lambda *_: self._changed())
        lay.addWidget(self.table, 1)
        bar = QWidget()
        flow = Flow(bar)
        self.add_button, self.remove_button = QPushButton("Add band"), QPushButton("Remove band")
        self.add_button.setToolTip("A new row, over the first numbers no band covers")
        self.remove_button.setToolTip("Take the picked row away; the numbers become unassigned")
        self.add_button.clicked.connect(lambda: self.add_row())
        self.remove_button.clicked.connect(self.remove_row)
        flow.addWidget(self.add_button)
        flow.addWidget(self.remove_button)
        lay.addWidget(bar)
        self.verdict = QLabel("")
        self.verdict.setWordWrap(True)
        self.verdict.setFixedHeight(54)
        lay.addWidget(self.verdict)
        self.box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.box.accepted.connect(self.accept)
        self.box.rejected.connect(self.reject)
        lay.addWidget(self.box)
        for b in rng.bands:
            self._row(b.kind, b.first, b.last)
        self._changed()

    def _row(self, name, first, last):
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, value in ((0, name), (1, first), (2, last)):
            self.table.setItem(r, c, QTableWidgetItem(str(value)))
        return r

    def add_row(self, name="New band"):
        """A new band over the first stretch no row covers (the whole range when
        nothing can be read from the rows)."""
        first, last = self.range.first, self.range.last
        try:
            have = sorted((b.first, b.last) for b in self.read())
            first = next((c for c in [self.range.first] + [b + 1 for _a, b in have]
                          if c <= self.range.last and not any(a <= c <= b for a, b in have)), first)
            last = min([a - 1 for a, _b in have if a > first] + [self.range.last])
        except pj.ProjectError:
            pass
        row = self._row(name, first, last)
        self.table.setCurrentCell(row, 0)
        self._changed()

    def remove_row(self):
        row = self.table.currentRow()
        if row < 0:
            row = self.table.rowCount() - 1
        if row >= 0:
            self.table.removeRow(row)
            self._changed()

    def read(self):
        out = []
        for r in range(self.table.rowCount()):
            cell = [self.table.item(r, c).text() if self.table.item(r, c) is not None else ""
                    for c in (0, 1, 2)]
            out.append(pj.Band(pj.parse_wcid(cell[1], "first type"), pj.parse_wcid(cell[2], "last type"),
                               cell[0]))
        return out

    def values(self):
        """The bands to keep, checked: raises ProjectError with the reason."""
        return pj.check_bands(self.range, self.read(), named=True)

    def _changed(self):
        try:
            bands = self.values()
        except pj.ProjectError as err:
            self.verdict.setText(str(err))
            self.box.button(QDialogButtonBox.Ok).setEnabled(False)
            return
        self.box.button(QDialogButtonBox.Ok).setEnabled(True)
        left = self.range.size - sum(b.size for b in bands)
        held = [f"{b.kind}: {counted(self.holding(b.first, b.last), 'table')}" for b in bands] if self.holding else []
        self.verdict.setText((f"{counted(len(bands), 'band')}; {left:,} of {self.range.size:,} numbers unassigned."
                              if bands else "No bands: the range is undivided.")
                             + (" " + "; ".join(held) + "." if held else ""))
