"""Overall project ranges: the numbers every new project is given by itself.


**The answer** is kept in the toolkit's settings (`core/settings.py`, `KEY`), never in a
project: for each number space the Project panel has ranges for (`core.projects.SPACES`:
WCIDs, Recipe ids, Treasure types (wielded), ClothingBase ids) the ranges all new
projects live in, searched in order, and the size of one project's block. A kind left
empty is not kept, and gets no range. No answer saved at all (`answer()` is None) is
what makes the start-up ask (`shell/window.py`, `first_blocks`); "Not now" saves an
answer with no kinds, so it is not asked again by itself, and new projects get no range,
as before. A WCID range starts at `core.projects.WCID_FLOOR` (100,000) or above; the other kinds have no
floor.

**A free block** (`first_free`): blocks are counted from a range's first number in
steps of the block size (first, first + size, ...), so projects line up; the first
whose numbers overlap no range of that kind held by any project the registry knows,
and (`AVOID_STOCK`, `stock_ids`) hold no number of that kind ACE's own content uses as
far as the toolkit knows it: WCIDs, the shipped index's weenies (the same numbers "Next
free" never offers); Recipe ids, the shipped library's recipes and Base ACE's once read;
Treasure types, the shipped index's wielded tables. ClothingBase ids: the client portal dat's own (`core.clothingstock`), once the
Project panel has read it with a dat set. A blocker is jumped past in one step, so a range of millions costs a few
lookups.

**No free block left**: the Project panel's New project asks, and Yes
asks for that kind's further range (`MoreRangeDialog`), kept here after the others
(`add_range`); the block is then found in it. No gives the project no range of that kind.

**Giving them** (`plan`, then the Project panel's New project): the blocks are worked
out as the New project window opens, shown in it a kind a row (`plan_line`; `plan_text` says them
as one paragraph), and added after the project is made
through the registry's own `add_range`, the one store of ranges. Changing the answer
never moves a range a project already has.

The window (`BlocksDialog`) is the shell's to open (start-up, Project \u25b8 New project
ranges\u2026); no panel opens it, so no panel imports the shell or another panel.
"""
import bisect
import json
from dataclasses import dataclass

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QGridLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout)
from core.theme import secondary
from core import windowfit

from . import projects as pj
from . import settings

KEY = "projects.blocks"
# his defaults: "1000 id range for wcids and 50 for recipes, wield tables, and clothing base"
SIZES = {pj.WCIDS: 1000, pj.RECIPE_IDS: 50, pj.TREASURE_TYPES: 50, pj.CLOTHING_IDS: 50}
TITLE = "Overall project ranges"
MENU_ROW = "Overall project ranges…"
INTRO = ("Each new project is given a block of numbers of each kind: the first free block of the "
         "size below inside the range you give. Leave a kind's range empty and new projects get none "
         "of it. Changing this later never moves a range a project already has.")
SKIPPED = ("New projects get no ranges by themselves. Project ▸ Overall project ranges… sets them "
           "whenever you like.")
# the kinds whose stock numbers the toolkit knows, in words (the window's tips and the docs)
KNOWN = {pj.WCIDS: "ACE's own weenies (the shipped index)",
         pj.RECIPE_IDS: "ACE's own recipes (the shipped library, and Base ACE once read)",
         pj.TREASURE_TYPES: "ACE's own wielded treasure tables and death treasure types (the shipped index)",
         pj.CLOTHING_IDS: ""}      # the dat's own ClothingBase ids, when one is set, are in `stock_ids` all the same


def answer():
    """{space: {"ranges": [[first, last], ...], "size": n}} as saved, or None when never
    answered. A kind's ranges are searched in the order given (the first from the window,
    each further one added when a kind had no free block left). A range whose numbers do
    not hold together is left out, and a kind left with none."""
    raw = settings.load_value(KEY, None)
    if raw is None:
        return None
    try:
        got = json.loads(str(raw))
    except ValueError:
        return {}
    out = {}
    for space in pj.SPACES:
        row = got.get(space) if isinstance(got, dict) else None
        try:
            n = int(row["size"])
            ranges = [[int(a), int(b)] for a, b in row["ranges"] if 0 < n <= int(b) - int(a) + 1]
        except (TypeError, KeyError, ValueError):
            continue
        if ranges:
            out[space] = {"ranges": ranges, "size": n}
    return out


def save(got):
    """Keep the answer ({} for "Not now": asked, and nothing given)."""
    settings.save_value(KEY, json.dumps({s: got[s] for s in pj.SPACES if s in got}))


def forget():
    """No answer saved: the next start asks again (the suites use it)."""
    try:
        settings._store().remove(KEY)
    except Exception:
        pass


def add_range(space, first, last):
    """A further range of one kind for new projects, searched after the
    ranges it already has; the kind's block size stays."""
    got = answer() or {}
    row = got.setdefault(space, {"ranges": [], "size": SIZES[space]})
    row["ranges"].append([int(first), int(last)])
    save(got)


def first_free(first, last, size, spans, used=()):
    """The first block (a, a + size - 1), a = first + k * size, inside first..last that
    overlaps none of `spans` ((first, last) pairs: the projects' ranges of the kind) and
    holds no number of `used` (sorted: `stock_ids`, or nothing); None when none is left."""
    used = sorted(used)
    spans = [(a, b) for a, b in spans if a <= b]
    start = first
    while start + size - 1 <= last:
        end = start + size - 1
        past = None
        for a, b in spans:
            if a <= end and start <= b:
                past = b if past is None else max(past, b)
        i = bisect.bisect_right(used, end) - 1
        if i >= 0 and used[i] >= start:
            past = used[i] if past is None else max(past, used[i])
        if past is None:
            return start, end
        start = first + -(-(past + 1 - first) // size) * size     # the next block wholly past it
    return None


def stock_ids(projects, space):
    """The numbers of this kind ACE's own content uses, as far as the toolkit knows them
    (`KNOWN`); for ClothingBase ids, the portal dat's once the Project panel has read it, else empty. Kept apart (he said only
    "block shouldn't overlap any other projects"): `AVOID_STOCK` drops it in one line."""
    if space == pj.WCIDS:
        return set(projects.stock)
    if space == pj.TREASURE_TYPES:
        # a wielded type equal to a death type is shadowed: both are kept clear
        return set(projects.stock_treasure.get("wielded", ())) | set(projects.stock_treasure.get("death", ()))
    if space == pj.RECIPE_IDS:
        out = set(projects.stock_recipes) | set(pj.recipehardcoded.HARDCODED)     # ACE loads these by number
        try:
            from . import baselib
            out |= {k for k, _n in baselib.open().list("recipes")}
        except Exception:          # no library: what Base ACE gave, if anything
            pass
        return out
    if space == pj.CLOTHING_IDS:
        return set(projects.stock_clothing)       # the portal dat's own, once read
    return set()


AVOID_STOCK = True     # False: a block need only miss the other projects' ranges


@dataclass
class Planned:
    space: str
    ranges: list                 # [(first, last), ...] searched in order
    size: int
    block: tuple = None          # (first, last) it gets, or None: no free block left


def find_block(projects, space, ranges, size):
    """The first free block of `size` in the ranges, in order, or None."""
    spans = [(r.first, r.last) for p in projects.registry.projects for r in p.ranges_of(space)]
    used = stock_ids(projects, space) if AVOID_STOCK else ()
    for first, last in ranges:
        got = first_free(first, last, size, spans, used)
        if got is not None:
            return got
    return None


def plan(projects, got=None):
    """What a project made now would be given: a Planned for each kind answered."""
    got = answer() if got is None else got
    out = []
    for space in pj.SPACES:
        row = (got or {}).get(space)
        if not row:
            continue
        ranges = [tuple(r) for r in row["ranges"]]
        out.append(Planned(space, ranges, row["size"], find_block(projects, space, ranges, row["size"])))
    return out


def ranges_words(space, ranges):
    return ", then ".join(span_text(space, a, b) for a, b in ranges)


def no_block_text(p):
    """The question when a kind has no free block left for a new project."""
    return (f"No free block of {p.size:,} {p.space} is left in {ranges_words(p.space, p.ranges)}, where "
            f"new projects' {p.space} go.\n\nAdd a new range of {p.space} to start working in? "
            "Otherwise this project gets no range of them.")


def number(space, n):
    """A number as the kind is written (`pj.number_text`): ClothingBase ids in hex alone."""
    return pj.number_text(space, n)


def parse_number(space, text, what="number"):
    """A number typed in a kind's box: ClothingBase ids are hex with or without 0x
    (`pj.parse_number`), the other kinds decimal."""
    return pj.parse_number(space, text, what)


# What ACE accepts of each kind's numbers, and what Base ACE leaves free. The words
# are ACE's column and C# types, fork 7aab12b: `recipe.id`, `treasure_wielded.
# treasure_Type` and `weenie.class_Id` are `int unsigned` (Database/Base/WorldBase.sql:201, :696,
# :744) read as `uint` (ACE.Database/Models/World/Recipe.cs:14, TreasureWielded.cs:19, Weenie.cs:14).
UINT = pj.MAX_WCID
_TABLES = {pj.WCIDS: ("weenie.class_Id", "WorldBase.sql:744; Weenie.cs:14", "weenies"),
           pj.RECIPE_IDS: ("recipe.id", "WorldBase.sql:201; Recipe.cs:14", "recipes"),
           pj.TREASURE_TYPES: ("treasure_wielded.treasure_Type", "WorldBase.sql:696; TreasureWielded.cs:19",
                               "wielded treasure tables")}


class Top(int):
    """The highest number of ACE's own of a kind; for Treasure types `parts` names the two it
    is the higher of, [(words, highest)], so the hint can say both."""
    parts = ()


def stock_tops(projects):
    """{space: the highest number of ACE's own in the kind} for the kinds the toolkit knows
    (WCIDs, Recipe ids, Treasure types): `stock_ids`, so the shipped index and library (ClothingBase ids' top is left out:). A
    Treasure types top is the higher of the wielded tables' and the death types' (a `Top`)."""
    out = {}
    for space in (pj.WCIDS, pj.RECIPE_IDS, pj.TREASURE_TYPES):
        try:
            ids = stock_ids(projects, space)
        except Exception:
            ids = ()
        if ids:
            out[space] = Top(max(ids))
    if pj.TREASURE_TYPES in out:
        parts = [(words, max(got)) for words, got in
                 (("wielded treasure tables", projects.stock_treasure.get("wielded", ())),
                  ("death treasure types", projects.stock_treasure.get("death", ()))) if got]
        out[pj.TREASURE_TYPES].parts = tuple(parts)
    return out


def limits(space, top=None):
    """(the boxes' two greyed hints, the one line under the row, the tooltip) for a kind: the
    range its numbers may live in, what ACE accepts less what Base ACE uses. `top` is the
    highest number of ACE's own of the kind, when known."""
    if space == pj.CLOTHING_IDS:
        a, b = number(space, pj.CLOTHING_FIRST), number(space, pj.CLOTHING_LAST)
        return ((a, b), f"Write them in hex, with or without 0x: from {a} to {b}, the ids the mod adds.",
                f"The CustomClothingBase mod adds ids from {a} to {b} (its PatchClass.cs:82-104, 249-280, "
                "read at 122145d); below, the ids are the client dat's own, which the toolkit does not "
                "read. So the boxes read hex, with or without 0x.")
    col, where, what = _TABLES[space]
    low = pj.WCID_FLOOR if space == pj.WCIDS else 0
    own = f" ACE's own {what} end at {top:,}." if top else ""
    parts = getattr(top, "parts", ())
    if len(parts) > 1:                       # wielded and death: say both, the higher is the top
        own = (f" ACE's own {parts[0][0]} end at {parts[0][1]:,} and its {parts[1][0]} at {parts[1][1]:,}: "
               f"the higher, {top:,}, ends what to keep clear of.")
    high = pj.WCID_TOP if space == pj.WCIDS else UINT
    above = (f"from {low:,}" if space == pj.WCIDS else f"above {top:,}" if top else "from 0", f"to {high:,}")
    line = (f"Start at {low:,} or above, up to {high:,}." if space == pj.WCIDS else f"0 to {high:,}.") + own
    if top and space != pj.WCIDS:
        line += f" Above {top:,} none is ACE's."
    tip = (f"ACE keeps {col} as an unsigned 32-bit number (`int unsigned`, then a C# `uint`: {where}, fork "
           f"7aab12b), so it takes 0 to {UINT:,}.")
    if space == pj.WCIDS:
        tip += (f" But a WCID is sent to the game client as a packed number whose top bit is a flag "
                f"(WorldObject_Networking.cs:80 writes it with WritePackedDword; Network/Extensions.cs:23-35 "
                f"sends a value over 32,767 as (value << 16) | ((value >> 16) | 0x8000)), so a WCID and the "
                f"same plus {pj.WCID_TOP + 1:,} go out as the same bytes: {pj.WCID_TOP:,} is the highest safe "
                f"one. A range for new projects starts at {pj.WCID_FLOOR:,} or above (decided).")
    if top:
        tip += (f" The shipped library holds ACE's own {what} up to {top:,}: a block above that overlaps "
                "none of them.")
        if len(parts) > 1:
            tip += (" A wielded treasure type equal to a death treasure type is shadowed where ACE looks the "
                    "number up in death treasure first (GeneratorProfile.cs:464-494, Creature_Equipment.cs:"
                    "776-796, fork 7aab12b), so a block keeps clear of both.")
    return above, line, tip


def span_text(space, a, b):
    return f"{number(space, a)} to {number(space, b)}"


def plan_line(p):
    """One kind's line of what a new project gets: "WCIDs: 1,000 to 1,999", or why none."""
    if p.block is None:
        return f"{p.space}: none - no free block of {p.size:,} is left in {ranges_words(p.space, p.ranges)}."
    return f"{p.space}: {span_text(p.space, *p.block)}"


def plan_text(planned):
    """The ranges a new project will get, as one paragraph, for reading;
    "" when there is nothing to say (no kind answered)."""
    if not planned:
        return ""
    lines = [plan_line(p) for p in planned]
    return ("It gets these ranges (Project ▸ Overall project ranges…; change them afterwards "
            "on the Project tab):\n" + "\n".join(lines))


def given_text(given):
    """The line after the project is made: "Its ranges: WCIDs 1,000 to 1,999; ..." or ""."""
    if not given:
        return ""
    return "Its ranges: " + "; ".join(f"{p.space} {span_text(p.space, *p.block)}" for p in given) + "."


def give(registry, name, planned):
    """Add each planned block to the project through the registry's own store. Returns
    those given (a block refused there is left out, never forced)."""
    out = []
    for p in planned:
        if p.block is None:
            continue
        try:
            registry.add_range(name, p.block[0], p.block[1], space=p.space)
        except pj.ProjectError:
            continue
        out.append(p)
    return out


def row_fault(space, first, last, size):
    """Why one kind's three boxes cannot be kept, or "" (both range boxes empty is fine:
    the kind gets no range)."""
    said = _boxes_fault(space, first, last)
    if said or not str(first).strip():
        return said
    size = str(size).strip()
    try:
        n = int(size.replace(",", "").replace(" ", ""))
    except ValueError:
        return f"The block size \"{size}\" is not a whole number." if size else "Give the size of one project's block."
    if n < 1:
        return "A block holds at least one number."
    a, b = parse_number(space, first), parse_number(space, last)
    if b - a + 1 < n:
        return f"The range holds {b - a + 1:,} numbers, fewer than one block of {n:,}."
    return ""


def new_range_fault(registry, space, first, last):
    """Why a first and last number typed in the New project window cannot be the new project's
    range, or "" (both empty: no range): what a range may be (`_boxes_fault`: both boxes, in order,
    within the limits) and, of another project's, the same overlap sentence Add a range… gives
    (`Registry.overlap_faults`)."""
    said = _boxes_fault(space, first, last)
    if said or not str(first).strip():
        return said
    return registry.overlap_faults(parse_number(space, first), parse_number(space, last), space)


def _boxes_fault(space, first, last):
    """Why a first and last number cannot be a range of the kind, or "" (both empty too)."""
    first, last = str(first).strip(), str(last).strip()
    if not first and not last:
        return ""
    if not first or not last:
        return "Give both the first and the last number, or leave both empty."
    try:
        a = parse_number(space, first, "first number")
        b = parse_number(space, last, "last number")
        pj.check_range(a, b, space)
    except pj.ProjectError as err:
        return str(err)
    return pj.floor_fault(space, a, b)


def _shown(space, n):
    return f"0x{n:08X}" if space == pj.CLOTHING_IDS else str(n)


class BlocksDialog(QDialog):
    """Project \u25b8 Overall project ranges\u2026 and the first start's question: a row a kind,
    its first and last number and its block size, the reason a row cannot be kept said
    under it; Save is offered only when every row can be kept. "Not now" closes it. The
    boxes hold a kind's first range; any further ones (added when a kind ran out) are
    listed under the row and kept, unless the row is emptied, which drops the kind."""

    def __init__(self, parent=None, start=None, tops=None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        tops = tops or {}
        start = start or {}
        self.more, self.hints = {}, {}
        lay = QVBoxLayout(self)
        intro = QLabel(INTRO)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        grid = QGridLayout()
        for col, words in enumerate(("", "First", "Last", "Block size")):
            grid.addWidget(QLabel(words), 0, col)
        self.boxes, self.faults = {}, {}
        for i, space in enumerate(pj.SPACES):
            row = start.get(space) or {}
            ranges = [tuple(r) for r in row.get("ranges", ())]
            self.more[space] = ranges[1:]
            r = 1 + 4 * i
            label = QLabel(space)
            known = KNOWN[space]
            hints, line, tip = limits(space, tops.get(space))
            label.setToolTip((f"A block holding none of {known} is free." if known else
                              "The toolkit knows ACE's own ClothingBase ids only once a client portal dat is set: "
                              "a block holding none of them is free, and projects' ranges are kept out.")
                             + "\n" + tip)
            grid.addWidget(label, r, 0)
            texts = (_shown(space, ranges[0][0]) if ranges else "", _shown(space, ranges[0][1]) if ranges else "",
                     str(row.get("size", SIZES[space])))
            boxes = []
            for col, text in enumerate(texts):
                box = QLineEdit(text)
                if col < 2:
                    box.setPlaceholderText(hints[col])
                    box.setToolTip(tip)
                box.textChanged.connect(self._check)
                grid.addWidget(box, r, col + 1)
                boxes.append(box)
            self.boxes[space] = boxes
            hint = secondary(QLabel(line))
            hint.setWordWrap(True)
            hint.setToolTip(tip)
            grid.addWidget(hint, r + 1, 1, 1, 3)
            self.hints[space] = hint
            if self.more[space]:
                extra = QLabel("Then: " + "; ".join(span_text(space, a, b) for a, b in self.more[space]))
                extra.setWordWrap(True)
                grid.addWidget(extra, r + 2, 1, 1, 3)
            fault = QLabel("")
            fault.setWordWrap(True)
            fault.hide()
            grid.addWidget(fault, r + 3, 1, 1, 3)
            self.faults[space] = fault
        lay.addLayout(grid)
        buttons = self.buttons = QDialogButtonBox()
        self.save_btn = buttons.addButton("Save", QDialogButtonBox.AcceptRole)
        self.later_btn = QPushButton("Not now")
        buttons.addButton(self.later_btn, QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        windowfit.keep_room(self)
        self._check()

    def _check(self):
        ok = True
        for space, boxes in self.boxes.items():
            said = row_fault(space, *(b.text() for b in boxes))
            self.faults[space].setText(said)
            self.faults[space].setVisible(bool(said))
            ok = ok and not said
        self.save_btn.setEnabled(ok)
        return ok

    def values(self):
        """{space: {"ranges", "size"}} of the rows filled in."""
        out = {}
        for space, (a, b, n) in self.boxes.items():
            if row_fault(space, a.text(), b.text(), n.text()) or not a.text().strip():
                continue
            size = int(n.text().replace(",", "").replace(" ", ""))
            ranges = [[parse_number(space, a.text()), parse_number(space, b.text())]]
            ranges += [[x, y] for x, y in self.more[space] if y - x + 1 >= size]
            out[space] = {"ranges": ranges, "size": size}
        return out


class MoreRangeDialog(QDialog):
    """A further range of one kind, asked for when a new project finds no free block
    left: its first and last number, refused in words under the boxes while they cannot
    be kept, or hold no free block (`has_block(first, last)`)."""

    def __init__(self, parent, space, size, has_block):
        super().__init__(parent)
        self.space, self.size, self.has_block = space, size, has_block
        self.setWindowTitle(f"{TITLE}: {space}")
        lay = QVBoxLayout(self)
        intro = QLabel(f"A range of {space} for new projects to start working in: each gets a block of "
                       f"{size:,} from it. Project \u25b8 Overall project ranges\u2026 keeps it.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        grid = QGridLayout()
        grid.addWidget(QLabel("First"), 0, 0)
        grid.addWidget(QLabel("Last"), 0, 1)
        self.first, self.last = QLineEdit(), QLineEdit()
        grid.addWidget(self.first, 1, 0)
        grid.addWidget(self.last, 1, 1)
        lay.addLayout(grid)
        self.fault = QLabel("")
        self.fault.setWordWrap(True)
        lay.addWidget(self.fault)
        buttons = QDialogButtonBox()
        self.ok_btn = buttons.addButton("Add the range", QDialogButtonBox.AcceptRole)
        buttons.addButton(QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        for box in (self.first, self.last):
            box.textChanged.connect(self._check)
        windowfit.keep_room(self)
        self._check()

    def fault_text(self):
        """Why the two numbers cannot be added, or ""; empty boxes cannot either."""
        a, b = self.first.text(), self.last.text()
        if not a.strip() and not b.strip():
            return "Give the first and the last number."
        said = row_fault(self.space, a, b, self.size)
        if said:
            return said
        first, last = parse_number(self.space, a), parse_number(self.space, b)
        if not self.has_block(first, last):
            return f"No free block of {self.size:,} is left in {span_text(self.space, first, last)} either."
        return ""

    def _check(self):
        said = self.fault_text()
        self.fault.setText(said)
        self.fault.setVisible(bool(said))
        self.ok_btn.setEnabled(not said)

    def value(self):
        return parse_number(self.space, self.first.text()), parse_number(self.space, self.last.text())


def said(got):
    """The line under the panels after the window is saved."""
    if not got:
        return "New projects get no ranges by themselves: every kind's range was left empty."
    return "New projects get: " + "; ".join(
        f"{s} blocks of {got[s]['size']:,} in {ranges_words(s, got[s]['ranges'])}"
        for s in pj.SPACES if s in got) + "."
