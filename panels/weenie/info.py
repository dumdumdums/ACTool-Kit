"""The "what does this mean" pane, per table.

Some of these tables carry numbers whose meaning is nowhere on the screen and
nowhere in the file: a spell at 2.05 is not a 5% chance of being cast, and a body
part's twelve hit columns have to add up. Rather than a help file that goes stale,
each of these is written against the open weenie - it reads the rows that are
actually there and says what they come to.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QPlainTextEdit, QPushButton,
                               QVBoxLayout)

from core import theme
from core.weenie import bodyinfo, createmeta, spellmeta


class InfoDialog(QDialog):
    """Read-only text, monospaced because most of it is a little table."""

    def __init__(self, parent, title, text):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 560)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        theme.mono(self.text)
        self.text.setPlainText(text)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        bar = QHBoxLayout()
        bar.addStretch(1)
        bar.addWidget(close)
        lay = QVBoxLayout(self)
        lay.addWidget(self.text, 1)
        lay.addLayout(bar)
        self.text.setFocus()


def show(grid, title, text):
    dlg = InfoDialog(grid, title, text)
    dlg.setWindowModality(Qt.WindowModal)
    dlg.exec()
    return dlg


def _pct(x):
    return f"{x * 100:.2f}%"


# ---- the spell book ---------------------------------------------------------
def spell_text(rows, names=None):
    """Why six spells at 2.05 are not six 5% chances."""
    out = [
        "How a spell book is read",
        "=" * 70,
        "",
        "The number stored against a spell is not a chance. ACE reads it as",
        "",
        "    probability = value > 2.0 ? value - 2.0 : value / 100",
        "",
        "so 2.05 is 5%, 3.0 is certain, and a bare 2.0 - the commonest value in",
        "retail data - is 2%, not \"always\".",
        "",
        "Then it rolls them one at a time, in this order, and casts the first one",
        "that passes:",
        "",
        "    foreach (var spell in Biota.PropertiesSpellBook)",
        "        if (ThreadSafeRandom.Next(0.0f, 1.0f) < probability) -> cast it",
        "",
        "A row therefore only gets its turn if every row above it has missed. Six",
        "spells all set to 2.05 come to 5.00, 4.75, 4.51, 4.29, 4.07 and 3.87 per",
        "attack, not 5% each. Order is a setting: move a spell up and it casts more.",
        "",
        "Only creatures roll this. An item's spell book is read for its ids alone,",
        "so the number does nothing on a weapon or a piece of armour.",
        "",
    ]
    if not rows:
        out.append("This weenie has no spells, so there is nothing to work out.")
        return "\n".join(out)

    values = [r.get("probability") for r in rows]
    eff = spellmeta.effective(values)
    out += ["This spell book, as it stands", "-" * 70,
            f"{'#':>3}  {'Spell':>7}  {'Stored':>8}  {'Own':>8}  {'Actual':>8}  Name",
            ""]
    look = names or {}
    for i, (r, e) in enumerate(zip(rows, eff), start=1):
        v = r.get("probability")
        out.append(f"{i:>3}  {r.get('spell'):>7}  {v:>8}  "
                   f"{_pct(spellmeta.chance(v)):>8}  {_pct(e):>8}  "
                   f"{look.get(r.get('spell')) or ''}")
    out += ["",
            f"Chance of casting anything at all: "
            f"{_pct(spellmeta.cast_anything(values))}",
            "",
            "\"Own\" is what the row says on its own. \"Actual\" is what it comes to",
            "once the rows above it have had their turn."]
    return "\n".join(out)


# ---- body parts -------------------------------------------------------------
def body_text(rows):
    """What the twelve columns are, and whether this creature's add up."""
    out = [
        "How body parts work",
        "=" * 70,
        "",
        "Each row is one part of the creature. It does two jobs at once.",
        "",
        "Attacking: a monster picks at random among the parts whose Damage is not",
        "zero, leaving out Breath, and that part's Damage and Variance are the",
        "attack. A creature with no such part cannot melee at all.",
        "",
        "Being attacked: the twelve lettered columns are hit chances, one per",
        "direction the blow comes from (the lower table of the Body parts tab). The",
        "letters are the SQL columns' own, and read height, side, facing:",
        "",
    ]
    for _col, head, meaning in bodyinfo.QUADRANTS:
        out.append(f"    {head:<5} {meaning}")
    out += [
        "",
        "The blow's quadrant picks the column, the column picks the part, and that",
        "part's own armour and Damage split decide what the hit does.",
        "",
        "Each column adds up to 100% across the creature's parts. ACE is more",
        "forgiving than that - it normalises by whatever the column totals, so",
        "half-sized numbers still pick parts in the same proportions - but a column",
        "that totals *nothing* returns Undefined, and ACE counts the attack as",
        "evaded. A creature with an empty column cannot be hit from that side at",
        "all, which looks like luck rather than like a broken weenie.",
        "",
        "Attack height (BH) is 1 high, 2 medium, 3 low (0 on Breath). ACE stores it and never",
        "reads it; both places that would are commented out.",
        "",
    ]
    if not rows:
        out.append("This weenie has no body parts, so there is nothing to total.")
        return "\n".join(out)

    sums = bodyinfo.totals(rows)
    out += ["This creature, as it stands", "-" * 70, ""]
    for _col, head, _m in bodyinfo.QUADRANTS:
        total = sums[_col]
        mark = "" if abs(total - 1.0) <= bodyinfo.SLACK else (
            "   <- nothing can hit it from here" if total <= 0
            else "   <- does not add up")
        out.append(f"    {head:<5} {_pct(total):>8}{mark}")
    parts = bodyinfo.attack_parts(rows)
    out += ["",
            f"Parts it can attack with: {len(parts)} of {len(rows)}"
            + ("" if parts else "   <- it cannot melee at all")]
    return "\n".join(out)


# ---- create lists -----------------------------------------------------------
def create_text(rows, names=None):
    """Which rows are rolled against which, and what each one really comes to."""
    out = [
        "How a create list is read",
        "=" * 70,
        "",
        "On a row whose destination carries the Treasure bit, the Shade column is",
        "not a shade. ACE says so itself:",
        "",
        "    // if treasure, this is probability instead of shade",
        "    if (!isTreasure)",
        "        wo.Shade = item.Shade;",
        "",
        "And those rows are not independent chances. CreateListSelect rolls once,",
        "walks the list adding the numbers up, and takes the row the roll lands",
        "in - so they are bands. When the running total reaches 100% the set ends",
        "and the next row starts a new set with a fresh roll, which is how two",
        "separate drops are written as 5 / 95 / 5 / 95.",
        "",
        "A row with a chance of exactly 0, and every row without the Treasure bit,",
        "is not rolled at all: it is always created.",
        "",
        "A set that stops short of 100% is not a fault - the remainder is the",
        "chance nothing in that set is taken. A WCID 0 row says the same thing out",
        "loud: picked or not, it creates nothing.",
        "",
    ]
    if not rows:
        out.append("This weenie creates nothing, so there is nothing to work out.")
        return "\n".join(out)

    got, leftovers = createmeta.chances(rows)
    look = names or {}
    out += ["This create list, as it stands", "-" * 70, ""]
    last = object()
    for i, r in enumerate(rows):
        which = createmeta.set_of(rows, i)
        if which != last:
            if which is None:
                out.append("  always created:")
            else:
                out.append(f"  set {which + 1}   (one roll, one winner)")
            last = which
        wcid = r.get("weenie_Class_Id")
        name = look.get(wcid) or ("nothing" if not wcid else f"wcid {wcid}")
        out.append(f"      {createmeta.show(got.get(i)):>6}%   {name}")
        if which is not None and i == createmeta.sets(rows)[which][-1]:
            spare = leftovers.get(which, 0.0)
            if spare > 0.00005:
                out.append(f"      {createmeta.show(spare):>6}%   nothing "
                           f"(the set stops short of 100%)")
    return "\n".join(out)


def create_info(grid):
    lib = getattr(grid.panel, "name_library", None)
    names = {}
    if callable(lib):
        names = {w: n for w, n, _s in lib().entries()}
    return show(grid, "How a create list is read",
                create_text(grid.rows(), names))


def spell_info(grid):
    lk = getattr(grid.panel, "lookups", None)
    names = dict(getattr(lk, "spell_names", None) or {})
    # the enum name where ACE's data has no display name, so no row is nameless
    for spell_id, enum_name, _shown in spellmeta.spells():
        names.setdefault(spell_id, enum_name)
    return show(grid, "How a spell book is read", spell_text(grid.rows(), names))


def body_info(grid):
    return show(grid, "How body parts work", body_text(grid.rows()))
