"""Treasure tables: `treasure_wielded` and `treasure_death`, read and written as ACE
writes them, laid out as ACE rolls them, and checked against the code that rolls
them. No Qt here; the Treasure panel is the screen over it.

Everything below was read in ACEmulator/ACE @ 212e05e; paths are under Source/.

**Writing.** `TreasureWieldedSQLWriter.cs:27-64` and `TreasureDeathSQLWriter.cs:22-53`:
a DELETE of the type, a blank line, the INSERT with every column - the `unknown_*`
ones and `last_Modified` included - and, for a wielded table, ACE's breakdown of its
sets as a closing comment (`SQLWriter.GetValuesForTreasureDID`, ported line for line
in `core/weenie/treasure.py`), with its 35-space indent turned into 4. Each row's
comment is the weenie's name; with none, ACE's FixNullFields drops the empty
comment (`SQLWriter.cs:93-105`). Numbers are .NET's: floats in their shortest
round-trip form, the WCID padded to 5, the palette to 2, shade to 4, probability
to 7, each True/False to 5. The file is named `TreasureType.ToString("00000")`
+ ".sql" (`GetDefaultFileName`), as ACE-World's folders are ("00093.sql"); a new file here is
"00093 Name.sql" instead (`file_name`), and a file already named either way is read as it is.
A table read and saved unchanged comes back byte for byte; `last_Modified` is each
row's own, and a row added here takes the time it was made, as the schema's
`ON UPDATE CURRENT_TIMESTAMP` would (`Database/Base/WorldBase.sql:591-612, 694-717`).

**How ACE rolls a wielded table** (`ACE.Server/WorldObjects/WorldObject_Equipment.cs`
`GenerateWieldedTreasureSets`, 42-110, called from `Creature_Equipment.cs:746-752`
for WieldedTreasureType). The rows are read in the order they were inserted
(`ACE.Database/WorldDatabaseWithEntityCache.cs:1097-1111`, no ORDER BY).

* A *set* is one roll: one random number in [0, 1), and the rows' probabilities
  added up in order, as floats; the first row whose running total passes the number
  is given, and no other row of that set (`:52, 76-99`). So the chances in a set are
  **exclusive and cumulative, not independent**: a set gives at most one thing, and
  what is left below 100% is the chance of nothing. A row's real chance is the part
  of [0, 1) its running total adds.
* `set_Start` starts a new roll (`:76`). So does any row reached once the running
  total is already 100% or more, set_Start or not (`:76`): a set whose chances add up
  past 100% has its last row cut to what is left, and the rows after it are rolled
  as a set of their own.
* `has_Sub_Set`: the rows after this one are its sub-items, rolled with their own
  number (a new call, `:103-108`), and only if this row was given (`skipNext`); they
  may hold sets of their own (`set_Start` inside them). A row marked
  `continues_Previous_Set` ends the sub-items and goes back to the level above
  (`:61-69`), where it is rolled as that level's next row (a set start too, if
  marked). One such row climbs one level only.
* A `continues_Previous_Set` row that does not follow sub-items ends the level it is
  on (`:63-66`) - at the top level, the whole table: ACE never reads the rows from
  there on. Six of ACE-World's 300 tables end so (168, 285, 429, 433, 435, 5920).
* What is given: `CreateWieldedTreasure`, `:158-182`. No weenie of that WCID and
  nothing is given (`:160-161`). `palette_Id` above 0 sets PaletteTemplate, `shade`
  above 0 sets Shade. `stack_Size` above 0 sets the stack, only on a stackable weenie
  (`WorldObject_Properties.cs:3124-3134`); with `stack_Size_Variance` above 0 the
  stack is a whole number from max(1, round(stack x (1 - variance))) to stack, each
  end included (`:173-179`; `FloatExtensions.cs:7-10` rounds half away from zero;
  `ThreadSafeRandom.cs:28-31` includes the top).
* The `unknown_*` columns: nothing in ACE.Server reads them (only the model and the
  writer name them). Kept as read; never set here.

**How ACE rolls a death table** (`ACE.Server/Factories/LootGenerationFactory.cs:37-104`,
for DeathTreasureType, `Creature_Death.cs:646-653`). Three categories, each its own
roll: a whole number 1-100, and the category is given when it is at or under its
`*_Chance` (`:48-49, 62-63, 76-77`), so the chances are percentages; then a count
from `*_Min_Amount` to `*_Max_Amount`, both included (`:51, 65, 79`;
`ThreadSafeRandom.cs:28-31`: .NET's Random.Next(min, max + 1), which throws when
min is more than max + 1), and for each one an item type from the category's
*selection chances* profile: item 1-11 (`Tables/TreasureProfile_Item.cs:115-121`),
magic 1-24 (`TreasureProfile_MagicItem.cs:220-226`), mundane 1-8
(`TreasureProfile_Mundane.cs:84-90`); outside that ACE logs an error and the item
is not made (`LootGenerationFactory.cs:117-126`). A mundane drop also tries for
coalesced mana (tier 1-4) or aetheria (5 and up) (`:89-95, 374-383`).
`tier` picks from tables of eight (`Tables/QualityChance.cs:14-24, 187`,
`LootGenerationFactory.cs:783`, and others indexed `Tier - 1`): 1-8.
`loot_Quality_Mod` is taken off the quality rolls (`ThreadSafeRandom.NextInterval`,
`ThreadSafeRandom.cs:33-36`; `QualityChance.cs:184-217`): higher is better loot.
`unknown_Chances` is the heritage profile weapons, armour and clothing are made for
(`Tables/HeritageChance.cs:11-13, 164-210`; `Wcids/WeaponWcids.cs:101`,
`ArmorWcids.cs:460`, `ClothingWcids.cs:108`, `SocietyArmorWcids.cs:85`): 1-24
(`HERITAGE`), anything else a random one of Aluvian, Gharundim and Sho (`:196-200`).
"""
import datetime
import math
import re
from dataclasses import dataclass, field, fields as dc_fields

from . import treasure
from .csfmt import enum_get_name
from .sqlread import SqlParseError, detect_newline, iter_statements
from .treasure import _f, _hash00, _plain

WIELDED_COLUMNS = (
    "treasure_Type", "weenie_Class_Id", "palette_Id", "unknown_1", "shade", "stack_Size",
    "stack_Size_Variance", "probability", "unknown_3", "unknown_4", "unknown_5", "set_Start",
    "has_Sub_Set", "continues_Previous_Set", "unknown_9", "unknown_10", "unknown_11",
    "unknown_12", "last_Modified")
DEATH_COLUMNS = (
    "treasure_Type", "tier", "loot_Quality_Mod", "unknown_Chances", "item_Chance",
    "item_Min_Amount", "item_Max_Amount", "item_Treasure_Type_Selection_Chances",
    "magic_Item_Chance", "magic_Item_Min_Amount", "magic_Item_Max_Amount",
    "magic_Item_Treasure_Type_Selection_Chances", "mundane_Item_Chance",
    "mundane_Item_Min_Amount", "mundane_Item_Max_Amount", "mundane_Item_Type_Selection_Chances",
    "last_Modified")
FLOATS = {"shade", "stack_Size_Variance", "probability", "loot_Quality_Mod"}
BITS = {"set_Start", "has_Sub_Set", "continues_Previous_Set"}
UNKNOWN = ("unknown_1", "unknown_3", "unknown_4", "unknown_5", "unknown_9", "unknown_10",
           "unknown_11", "unknown_12")
TIERS = range(1, 9)
# How many profiles each selection column may name (the lists' lengths in ACE).
PROFILES = {"item": 11, "magic": 24, "mundane": 8}
# Tables/HeritageChance.cs:15-160, profile: what each gives. 19 becomes 21 for armour
# and clothing (:202-204).
HERITAGE = {
    1: "Aluvian", 2: "Gharundim", 3: "Sho", 4: "Aluvian 75%, Gharundim 25%",
    5: "Aluvian 75%, Sho 25%", 6: "Aluvian 25%, Gharundim 75%", 7: "Gharundim 75%, Sho 25%",
    8: "Aluvian 25%, Sho 75%", 9: "Gharundim 25%, Sho 75%", 10: "Aluvian and Gharundim, even",
    11: "Aluvian and Sho, even", 12: "Gharundim and Sho, even",
    13: "Aluvian 80%, Gharundim 10%, Sho 10%", 14: "Aluvian 10%, Gharundim 80%, Sho 10%",
    15: "Aluvian 10%, Gharundim 10%, Sho 80%", 16: "Aluvian 50%, Gharundim 25%, Sho 25%",
    17: "Aluvian 25%, Gharundim 50%, Sho 25%", 18: "Aluvian 25%, Gharundim 25%, Sho 50%",
    19: "Aluvian, Gharundim and Sho, about even (Viamontian too, for armour and clothing)",
    20: "Viamontian", 21: "Aluvian, Gharundim, Sho and Viamontian, even",
    22: "Celestial Hand", 23: "Eldrytch Web", 24: "Radiant Blood",
}
NO_NAME = "(not in the name index)"
_INDENT = " " * 35


class TreasureError(Exception):
    """A file this will not read, in a sentence."""


def now():
    """A new row's last_Modified: this moment, as ACE writes a DateTime."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---- the rows ----------------------------------------------------------------------

@dataclass(eq=False)
class WieldedRow:
    """One row of `treasure_wielded`. Identity is the object: the panel keeps its
    selection on it across edits. Floats are held as C# floats (`_f`)."""
    wcid: int = 0
    palette: int = 0
    unknown_1: int = 0
    shade: float = 0.0
    stack: int = 0
    variance: float = 0.0
    probability: float = 1.0
    unknown_3: int = 0
    unknown_4: int = 0
    unknown_5: int = 0
    set_start: bool = False
    has_sub: bool = False
    continues: bool = False
    unknown_9: int = 0
    unknown_10: int = 0
    unknown_11: int = 0
    unknown_12: int = 0
    last_modified: str = ""
    label: str = ""                 # the weenie's name, as the file's comment gave it

    def stack_range(self):
        """(low, high) the stack ACE gives, or None when it sets no stack."""
        return stack_range(self.stack, self.variance)


_W_KEYS = {"weenie_Class_Id": "wcid", "palette_Id": "palette", "shade": "shade",
           "stack_Size": "stack", "stack_Size_Variance": "variance",
           "probability": "probability", "set_Start": "set_start", "has_Sub_Set": "has_sub",
           "continues_Previous_Set": "continues", "last_Modified": "last_modified",
           **{u: u for u in UNKNOWN}}


@dataclass(eq=False)
class DeathRow:
    """The one row of `treasure_death` a treasure type has."""
    treasure_type: int = 0
    tier: int = 1
    loot_quality_mod: float = 0.0
    unknown_chances: int = 19
    item_chance: int = 0
    item_min: int = 0
    item_max: int = 0
    item_profile: int = 0
    magic_chance: int = 0
    magic_min: int = 0
    magic_max: int = 0
    magic_profile: int = 0
    mundane_chance: int = 0
    mundane_min: int = 0
    mundane_max: int = 0
    mundane_profile: int = 0
    last_modified: str = ""


_D_ATTRS = [f.name for f in dc_fields(DeathRow)]          # in DEATH_COLUMNS' order


def stack_range(stack, variance):
    """CreateWieldedTreasure's stack: (low, high), or None when stack_Size is not
    above 0 and ACE leaves the weenie's own (WorldObject_Equipment.cs:169-181)."""
    if stack <= 0:
        return None
    variance = _f(variance)
    if variance > 0:
        low = _f(stack * _f(1.0 - variance))
        low = int(math.floor(abs(low) + 0.5)) * (1 if low >= 0 else -1)
        return max(1, low), stack
    return stack, stack


# ---- the tables ----------------------------------------------------------------------

@dataclass(eq=False)
class WieldedTable:
    treasure_type: int
    rows: list = field(default_factory=list)
    comment: str = None             # the closing comment as read, kept when unwritable
    edited: bool = False            # rows changed since read: the comment is ACE's again

    kind = "wielded"


@dataclass(eq=False)
class DeathTable:
    row: DeathRow
    kind = "death"

    @property
    def treasure_type(self):
        return self.row.treasure_type


def _num(v, col, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise TreasureError(f"{where}: `{col}` is {v!r}, not a number")
    return v


def _bit(v, col, where):
    if isinstance(v, bool):
        return v
    if v in (0, 1):
        return bool(v)
    raise TreasureError(f"{where}: `{col}` is {v!r}, not True or False")


def read(text, path=None):
    """[WieldedTable | DeathTable] in a .sql file's text, in the order they appear.
    Raises TreasureError (or SqlParseError) when the file is not treasure as ACE has it."""
    tables, seen = [], {}
    comment = _closing_comment(text)
    try:
        statements = list(iter_statements(text, path))
    except SqlParseError:
        raise
    for kind, table, cols, rows in statements:
        if kind != "insert":
            continue
        if table not in ("treasure_wielded", "treasure_death"):
            raise TreasureError(f"`{table}` is not a treasure table")
        known = WIELDED_COLUMNS if table == "treasure_wielded" else DEATH_COLUMNS
        stray = [c for c in cols if c not in known]
        if stray:
            raise TreasureError(f"`{table}` has no column `{stray[0]}` in ACE's schema")
        if "treasure_Type" not in cols:
            raise TreasureError(f"`{table}`: no `treasure_Type` column")
        for n, r in enumerate(rows, 1):
            where = f"`{table}` row {n}"
            t = int(_num(r["treasure_Type"], "treasure_Type", where))
            if table == "treasure_death":
                d = DeathRow(last_modified="")
                for col, attr in zip(DEATH_COLUMNS, _D_ATTRS):
                    if col not in r or col == "last_Modified":
                        continue
                    v = _num(r[col], col, where)
                    setattr(d, attr, _f(float(v)) if col in FLOATS else int(v))
                d.last_modified = str(r.get("last_Modified") or "")
                if ("death", t) in seen:
                    raise TreasureError(f"treasure_death {t} has more than one row; ACE keeps one")
                seen[("death", t)] = d
                tables.append(DeathTable(d))
                continue
            w = WieldedRow()
            for col, attr in _W_KEYS.items():
                if col not in r:
                    continue
                v = r[col]
                if col == "last_Modified":
                    w.last_modified = "" if v is None else str(v)
                elif col in BITS:
                    setattr(w, attr, _bit(v, col, where))
                elif col in FLOATS:
                    setattr(w, attr, _f(float(_num(v, col, where))))
                else:
                    setattr(w, attr, int(_num(v, col, where)))
            w.label = r.get("_comment") or ""      # a name's own trailing space kept
            tab = seen.get(("wielded", t))
            if tab is None:
                tab = seen[("wielded", t)] = WieldedTable(t)
                tables.append(tab)
            tab.rows.append(w)
    if not tables:
        raise TreasureError("no treasure_wielded or treasure_death rows in it")
    wielded = [t for t in tables if t.kind == "wielded"]
    if len(wielded) == 1:
        wielded[0].comment = comment
    return tables


def _closing_comment(text):
    m = re.search(r"\n/\*( .*?)\n\*/\s*\Z", text, re.S)
    return m.group(1) if m else None


def read_file(path):
    """(tables, newline) from a file."""
    with open(path, "rb") as fh:
        raw = fh.read()
    if len(raw) > 8_000_000:
        raise TreasureError("over 8 MB: not a treasure table")
    text = raw.decode("utf-8-sig", errors="replace")
    newline = detect_newline(text)
    return read(text.replace("\r\n", "\n"), path), newline


# ---- writing ------------------------------------------------------------------------

def fix_null_fields(s):
    """SQLWriter.FixNullFields (SQLWriter.cs:93-105)."""
    s = s.replace(", ,", ", NULL,").replace(", ,", ", NULL,")
    s = s.replace(", )", ", NULL)")
    return s.replace(" /*  */", "")


def _tf(b):
    return "True" if b else "False"


def names_for(table, names=None):
    """{wcid: name} for a table's comments: each row's own label first (what the file
    said), then the index's."""
    got = dict(names or {})
    for r in table.rows:
        if r.label:
            got[r.wcid] = r.label
    return got


def wielded_text(table, names=None, stamp=None):
    """The table as ACE's TreasureWieldedSQLWriter writes it, "\\n" line ends."""
    rows = table.rows
    if not rows:
        return f"DELETE FROM `treasure_wielded` WHERE `treasure_Type` = {table.treasure_type};\n"
    stamp = stamp or now()
    lookup = names_for(table, names)
    out = [f"DELETE FROM `treasure_wielded` WHERE `treasure_Type` = {table.treasure_type};", "",
           "INSERT INTO `treasure_wielded` (" + ", ".join(f"`{c}`" for c in WIELDED_COLUMNS) + ")"]
    for i, r in enumerate(rows):
        label = r.label or (names or {}).get(r.wcid) or ""
        line = ("VALUES (" if i == 0 else "     , (") + (
            f"{table.treasure_type}, {str(r.wcid).rjust(5)}, {str(r.palette).rjust(2)}, "
            f"{r.unknown_1}, {_plain(_f(r.shade)).rjust(4)}, {r.stack}, {_plain(_f(r.variance))}, "
            f"{_plain(_f(r.probability)).rjust(7)}, {r.unknown_3}, {r.unknown_4}, {r.unknown_5}, "
            f"{_tf(r.set_start).rjust(5)}, {_tf(r.has_sub).rjust(5)}, {_tf(r.continues).rjust(5)}, "
            f"{r.unknown_9}, {r.unknown_10}, {r.unknown_11}, {r.unknown_12}, "
            f"'{r.last_modified or stamp}') /* {label} */")
        if i == len(rows) - 1:
            line += ";"
        out.append(fix_null_fields(line))
    comment = None
    if table.comment is not None and not table.edited:
        comment = table.comment          # as read, while the rows are as read
        try:
            made = _breakdown(rows, lookup, strict=True)
        except treasure.Missing:
            made = None
        if made is not None:
            comment = made
    else:
        comment = _breakdown(rows, lookup, strict=False)
    out.append("/*" + comment)
    out.append("*/")
    return "\n".join(out) + "\n"


def _breakdown(rows, lookup, strict):
    plain = [[r.wcid, r.palette, r.shade, r.stack, r.variance, r.probability,
              r.set_start, r.has_sub, r.continues] for r in rows]
    if not strict:
        lookup = dict(lookup)
        for r in rows:
            lookup.setdefault(r.wcid, NO_NAME)
    try:
        text = treasure.breakdown(plain, lookup)
    except treasure.Missing:
        if strict:
            raise
        return " " + "(ACE could not write its breakdown of this table: a sub-item level is never opened)"
    return " " + text.replace(_INDENT, "    ")


def death_text(table, stamp=None):
    """The row as ACE's TreasureDeathSQLWriter writes it, "\\n" line ends."""
    d = table.row
    values = []
    for col, attr in zip(DEATH_COLUMNS, _D_ATTRS):
        v = getattr(d, attr)
        if col == "last_Modified":
            values.append(f"'{v or stamp or now()}'")
        elif col in FLOATS:
            values.append(_plain(_f(v)))
        else:
            values.append(str(v))
    return (f"DELETE FROM `treasure_death` WHERE `treasure_Type` = {d.treasure_type};\n\n"
            "INSERT INTO `treasure_death` (" + ", ".join(f"`{c}`" for c in DEATH_COLUMNS) + ")\n"
            + fix_null_fields("VALUES (" + ", ".join(values) + ");") + "\n")


def text_of(table, names=None, stamp=None):
    return wielded_text(table, names, stamp) if table.kind == "wielded" else death_text(table, stamp)


def file_name(table, names=None):
    """"NNNNN Name.sql": the type in five digits, a space, then a name for the table.

    ACE's own default is the type alone ("00093.sql", `GetDefaultFileName`), but
    `/import-sql` has no treasure type: a table goes through the weenie importer, which
    globs `wcid.PadLeft(5,'0') + " " + "*.sql"` (`DeveloperContentCommands.cs:292`), so a
    bare "00093.sql" is not found. The
    name is the table's first few weenies by name (`summary`, as the template save names
    its file) cut to words and commas, never an underscore; a death table, which has no
    weenies, is "Death Treasure", and a wielded table with none, "Wielded Treasure". A
    file already saved keeps its own name: this is only what is offered for a new one."""
    words = ""
    if table.kind == "wielded":
        words = re.sub(r"[^A-Za-z0-9 ,'\-]+", " ", summary(table.rows, names or {}))
        words = " ".join(words.split())[:60].strip(" ,")
    name = words or ("Wielded Treasure" if table.kind == "wielded" else "Death Treasure")
    return f"{table.treasure_type:05d} {name}.sql"


# ---- the layout ACE rolls -----------------------------------------------------------

@dataclass(eq=False)
class Item:
    row: WieldedRow
    sub: list = None                # [Set] when the row has sub-items (has_Sub_Set)
    chance: float = 0.0             # its share of its set's roll
    absolute: float = 0.0           # times its parents' chances: how often it is given
    cut: bool = False               # the set passes 100% with it: chance cut down
    index: int = 0                  # its position among the table's rows


@dataclass(eq=False)
class Set:
    items: list = field(default_factory=list)
    started: bool = True            # its first row is marked set_Start (else a level's
                                    # first roll, or a roll started by a full set)
    total: float = 0.0              # the running total, as ACE adds it (float)

    @property
    def nothing(self):
        return max(0.0, 1.0 - min(1.0, self.total))


@dataclass(eq=False)
class Layout:
    sets: list
    tail: list                      # rows ACE never reads: from a stray continues on

    def items(self):
        """Every Item, depth first, with its depth."""
        def go(sets, depth):
            for s in sets:
                for it in s.items:
                    yield it, depth
                    if it.sub:
                        yield from go(it.sub, depth + 1)
        return go(self.sets, 0)


def layout(rows):
    """GenerateWieldedTreasureSets walked without dice (WorldObject_Equipment.cs:50-110):
    the sets each level rolls, which rows are sub-items of which, each row's chance,
    and the rows never read."""
    pos = [0]

    def call(parent_abs):
        sets, total, peak, continued, cur = [], 0.0, 0.0, False, None
        while pos[0] < len(rows):
            r = rows[pos[0]]
            if r.continues:
                if not continued:
                    pos[0] -= 1
                    return sets
                continued = False
            if cur is None or r.set_start or total >= 1.0:
                cur = Set(started=r.set_start)
                sets.append(cur)
                total = peak = 0.0
            total = _f(total + _f(r.probability))
            it = Item(r, index=pos[0])
            # given when the number is under the running total and at or over every
            # total before it in the set (the first row it is under wins, :85)
            it.chance = max(0.0, min(total, 1.0) - peak)
            peak = max(peak, min(total, 1.0))
            it.cut = (_f(r.probability) > 0 and total > 1.0
                      and _hash00(_f(it.chance * 100)) != _hash00(_f(_f(r.probability) * 100)))
            it.absolute = it.chance * parent_abs
            cur.items.append(it)
            cur.total = total
            if r.has_sub:
                pos[0] += 1
                it.sub = call(it.absolute)
                continued = True
            pos[0] += 1
        return sets

    sets = call(1.0)
    return Layout(sets, list(rows[pos[0] + 1:]) if pos[0] + 1 < len(rows) else [])


def emit(sets, tail=()):
    """The rows for a layout, their three flags set so that ACE rolls it as laid out:
    each set's first row starts it (as it did, for a roll a full set started), a row
    with sub-items says so, and the row after sub-items returns to its level. The
    rows are the same objects, flags changed in place; the tail is kept as it is."""
    out = []

    def go(level):
        after_sub = False
        for s in level:
            for n, it in enumerate(s.items):
                r = it.row
                r.set_start = s.started if n == 0 else False
                r.continues = after_sub
                r.has_sub = it.sub is not None
                out.append(r)
                if it.sub is not None:
                    go(it.sub)
                    after_sub = True
                else:
                    after_sub = False
    go(sets)
    return out + list(tail)


def shape(lay):
    """Which row is under which, and the rows never read: what an edit must keep."""
    got = []

    def go(level, parent):
        for s in level:
            for it in s.items:
                got.append((id(it.row), parent))
                if it.sub:
                    go(it.sub, id(it.row))
    go(lay.sets, None)
    return got, [id(r) for r in lay.tail]


def relayout(table, sets, tail):
    """Put a layout the editor changed back into the table's rows; ACE's own reading
    of them is returned. Raises TreasureError, the rows left as they were, when the
    rows cannot say it: a row's sub-items that end where a level above also ends
    (one returning row climbs one level, WorldObject_Equipment.cs:61-69)."""
    wanted = Layout(sets, list(tail))
    old = [(r, r.set_start, r.has_sub, r.continues) for r in table.rows]
    rows = emit(sets, tail)
    got = layout(rows)
    if shape(got) != shape(wanted):
        for r, a, b, c in old:
            r.set_start, r.has_sub, r.continues = a, b, c
        raise TreasureError(
            "ACE could not read that back: the rows after sub-items return one level at a "
            "time, so sub-items cannot end both their own list and the one above it. "
            "Add an item after the one with sub-items first")
    table.rows = rows
    table.edited = True
    return got


# ---- editing, in terms of the layout ------------------------------------------------

def new_row(wcid=0, probability=1.0, label=""):
    return WieldedRow(wcid=wcid, probability=_f(probability), last_modified=now(), label=label)


def find(lay, row):
    """(the list of sets holding the row, its set, its Item, its parent Item or None)."""
    def go(level, parent):
        for s in level:
            for it in s.items:
                if it.row is row:
                    return level, s, it, parent
                if it.sub:
                    got = go(it.sub, it)
                    if got:
                        return got
        return None
    return go(lay.sets, None)


def add_item(table, row_in_set, new):
    """A row added at the end of the set holding `row_in_set` (no row: a new set at the
    top): after the set's last row and that row's sub-items, at the set's level, its
    flags as `emit` writes them (a return from sub-items when it follows some). Returns
    ACE's layout after."""
    lay = layout(table.rows)
    hit = find(lay, row_in_set) if row_in_set is not None else None
    if hit is None:
        lay.sets.append(Set([Item(new)], started=True))
    else:
        hit[1].items.append(Item(new))
    return relayout(table, lay.sets, lay.tail)


def add_set(table, row_in_level, new):
    """A new set, holding `new`, after the last set of the level holding
    `row_in_level` (no row: the top level)."""
    lay = layout(table.rows)
    hit = find(lay, row_in_level) if row_in_level is not None else None
    level = lay.sets if hit is None else hit[0]
    level.append(Set([Item(new)], started=True))
    return relayout(table, lay.sets, lay.tail)


def add_sub(table, parent_row, new):
    """A sub-item under `parent_row`, at the end of its last sub-set (a new one when
    it has none)."""
    lay = layout(table.rows)
    hit = find(lay, parent_row)
    if hit is None:
        raise TreasureError("that row is not one ACE reads")
    it = hit[2]
    if not it.sub:
        it.sub = [Set([Item(new)], started=True)]
    else:
        it.sub[-1].items.append(Item(new))
    return relayout(table, lay.sets, lay.tail)


def remove(table, row):
    """A row taken out, with its sub-items; an empty set or sub-list goes with it."""
    lay = layout(table.rows)
    if row in lay.tail:
        lay.tail.remove(row)
        return relayout(table, lay.sets, lay.tail)
    hit = find(lay, row)
    if hit is None:
        raise TreasureError("no such row")
    level, s, it, parent = hit
    s.items.remove(it)
    if not s.items:
        level.remove(s)
    if parent is not None and not parent.sub:
        parent.sub = None
    return relayout(table, lay.sets, lay.tail)


def rows_in(s):
    """How many rows a set holds, its rows' sub-items (and theirs) included."""
    return sum(1 + sum(rows_in(x) for x in (it.sub or [])) for it in s.items)


def remove_set(table, row_in_set):
    """The set holding `row_in_set` taken out with all its rows and their sub-items; an emptied
    sub-list goes with it. The rows left are written again from the layout (`emit`), so each
    keeps its place: a row that came back up from the removed set's sub-items no longer says
    so, and a set the removed one ended by reaching 100% still follows a set at 100% or is a
    level's first. Returns the number of rows taken out."""
    lay = layout(table.rows)
    hit = find(lay, row_in_set)
    if hit is None:
        raise TreasureError("that set is not one ACE reads")
    level, s, _it, parent = hit
    gone = rows_in(s)
    level.remove(s)
    if parent is not None and not parent.sub:
        parent.sub = None
    relayout(table, lay.sets, lay.tail)
    return gone


def move(table, row, step):
    """A row moved up (-1) or down (+1) within its set; returns whether it moved."""
    lay = layout(table.rows)
    hit = find(lay, row)
    if hit is None:
        return False
    items = hit[1].items
    i = items.index(hit[2])
    j = i + step
    if not 0 <= j < len(items):
        return False
    items[i], items[j] = items[j], items[i]
    relayout(table, lay.sets, lay.tail)
    return True


def move_set(table, row, step):
    """The set holding `row` moved up or down among its level's sets."""
    lay = layout(table.rows)
    hit = find(lay, row)
    if hit is None:
        return False
    level, s = hit[0], hit[1]
    i = level.index(s)
    j = i + step
    if not 0 <= j < len(level):
        return False
    level[i], level[j] = level[j], level[i]
    for x in level:                 # a moved set is a roll of its own wherever it goes
        x.started = True
    relayout(table, lay.sets, lay.tail)
    return True


def split_evenly(table, row):
    """Every row of the set holding `row` given the same probability: the set's
    total shared out (100% when it is 0 or past 100%)."""
    lay = layout(table.rows)
    hit = find(lay, row)
    if hit is None:
        return False
    items = hit[1].items
    total = sum(_f(it.row.probability) for it in items)
    if not 0 < total <= 1.0:
        total = 1.0
    each = _f(total / len(items))
    for it in items:
        it.row.probability = each
    table.edited = True
    return True


def set_value(table, row, attr, value):
    """One field of one row; the floats kept as C# floats."""
    if attr in ("shade", "variance", "probability"):
        value = _f(float(value))
    setattr(row, attr, value)
    table.edited = True


# ---- the library --------------------------------------------------------------------

def library():
    """{type: [shipped row]} - ACE-World's tables (core/data/treasure wielded.json)."""
    return treasure.table()


def ace_death_types():
    """The death treasure types ACE's own tables hold (core/data/treasure death.json)."""
    from core.weenie import deathwords
    return set(deathwords.table())


NO_WEENIE = "(pick a weenie)"


def from_library(t, names=None):
    """A shipped table as a WieldedTable. The file keeps only what the breakdown reads:
    the `unknown_*` columns come back 0 (as every one of ACE-World's rows has them)
    and last_Modified as this moment."""
    rows = library().get(t)
    if rows is None:
        return None
    stamp = now()
    tab = WieldedTable(t, edited=True)
    for wcid, pal, shade, stack, var, prob, ss, hs, cont in rows:
        tab.rows.append(WieldedRow(wcid=wcid, palette=pal, shade=_f(shade), stack=stack,
                                   variance=_f(var), probability=_f(prob), set_start=ss,
                                   has_sub=hs, continues=cont, last_modified=stamp,
                                   label=(names or {}).get(wcid, "")))
    return tab


def summary(rows, names):
    """A short line of what a table gives: its first few weenies by name."""
    seen, out = set(), []
    for r in rows:
        w = r[0] if isinstance(r, (list, tuple)) else r.wcid
        if w in seen:
            continue
        seen.add(w)
        out.append(names.get(w) or str(w))
    more = f", +{len(out) - 4} more" if len(out) > 4 else ""
    return ", ".join(out[:4]) + more


# ---- checks -------------------------------------------------------------------------

@dataclass
class Finding:
    level: str                      # "error": ACE fails or gives nothing; "warn": works,
                                    # probably not as meant; "note": worth knowing
    text: str
    row: object = None              # the WieldedRow it is about, when one


def pct(x):
    """A chance for the screen: 0.25 -> "25%", 0.0064 -> "0.64%"."""
    v = round(x * 100, 2)
    return f"{v:.2f}".rstrip("0").rstrip(".") + "%"


def _who(r, names):
    n = r.label or (names or {}).get(r.wcid) or ""
    if not n and not r.wcid:
        return NO_WEENIE
    return f"{n} ({r.wcid})" if n else f"WCID {r.wcid}"


def check_wielded(table, names=None):
    """What ACE will do with the table that is probably not meant, in sentences."""
    got = []
    rows = table.rows
    if not rows:
        return [Finding("error", "The table has no rows: ACE gives nothing from it.")]
    lay = layout(rows)
    pos = {id(r): i + 1 for i, r in enumerate(rows)}
    if lay.tail:
        a, b = pos[id(lay.tail[0])], pos[id(lay.tail[-1])]
        span = f"Row {a} is" if a == b else f"Rows {a}-{b} are"
        got.append(Finding(
            "error", f"{span} never rolled: row {a} returns to the level above "
            "(continues_Previous_Set) without following a row's sub-items, and ACE stops "
            "reading the table there (WorldObject_Equipment.cs:61-67).", lay.tail[0]))

    def level(sets, parent):
        for n, s in enumerate(sets):
            first = s.items[0].row
            if n > 0 and s.started and first.continues and sets[n - 1].total < 1.0:
                got.append(Finding(
                    "note", f"Row {pos[id(first)]} ({_who(first, names)}) follows sub-items and "
                    "is marked as a set start, so the server rolls it on its own "
                    "(WorldObject_Equipment.cs:61-81). The comment ACE's SQL writer puts at the "
                    "end of the file lists it in the set before, as one choice among those "
                    "(SQLWriter.cs:313-352): the comment does not say what the server does.",
                    first))
            if n > 0 and parent is not None:
                got.append(Finding(
                    "warn", f"Row {pos[id(first)]} ({_who(first, names)}) and the rest of its set "
                    f"are sub-items of row {pos[id(parent.row)]} ({_who(parent.row, names)}), "
                    "rolled only when it is given: after sub-items, only a row marked "
                    "continues_Previous_Set goes back to the level above "
                    "(WorldObject_Equipment.cs:61-69, 103-108). The comment ACE's SQL writer "
                    "puts at the end of the file lists them a level up (SQLWriter.cs:313-340).",
                    first))
            if n > 0 and not s.started:
                got.append(Finding(
                    "warn", f"Row {pos[id(first)]} ({_who(first, names)}) starts a roll of its "
                    "own though it is not marked as a set start: the set before it already "
                    "adds up to 100% (WorldObject_Equipment.cs:76).", first))
            for it in s.items:
                r = it.row
                tag = f"Row {pos[id(r)]} ({_who(r, names)})"
                if _f(r.probability) < 0:
                    got.append(Finding("warn", f"{tag} has a probability below 0, which takes "
                                       "chance away from the rows after it in its set.", r))
                if it.cut:
                    got.append(Finding(
                        "warn", f"{tag}: its chance is cut from {pct(_f(r.probability))} to "
                        f"{pct(it.chance)}, because its set reaches 100% with it.", r))
                elif it.chance <= 0 and (parent is None or parent.absolute > 0):
                    got.append(Finding(
                        "warn", f"{tag} is never given: its chance in its set is 0%"
                        + (", so its sub-items are never rolled either." if it.sub else "."), r))
                if not r.wcid:
                    got.append(Finding(
                        "warn", f"Row {pos[id(r)]} has no weenie picked (WCID 0): the server "
                        "gives nothing for it.", r))
                elif names is not None and r.wcid not in names and not r.label:
                    got.append(Finding(
                        "warn", f"{tag}: no weenie {r.wcid} in the name index (ACE-World). If "
                        "your server has none either, ACE gives nothing for this row "
                        "(WorldObject_Equipment.cs:160-161).", r))
                if r.stack <= 0 and _f(r.variance) > 0:
                    got.append(Finding(
                        "note", f"{tag}: stack_Size_Variance does nothing while stack_Size is "
                        "not above 0 (WorldObject_Equipment.cs:169).", r))
                odd = [u for u in UNKNOWN if getattr(r, u)]
                if odd:
                    got.append(Finding(
                        "note", f"{tag}: {', '.join(odd)} not 0. ACE reads none of the unknown_* "
                        "columns; kept as it is.", r))
                if it.sub:
                    level(it.sub, it)
    level(lay.sets, None)
    return got


def _count_problem(name, chance, low, high, profile, limit):
    if chance <= 0:
        return []
    got = []
    if low > high + 1:
        got.append(Finding(
            "error", f"{name}: the least ({low}) is more than the most ({high}): ACE's "
            "Random.Next throws and the creature drops none of its loot "
            "(LootGenerationFactory.cs:51; ThreadSafeRandom.cs:28-31)."))
    elif low == high + 1:
        got.append(Finding(
            "warn", f"{name}: the least ({low}) is one more than the most ({high}); ACE gives "
            f"{low} every time (ThreadSafeRandom.cs:28-31)."))
    if max(low, high) > 0 and not 1 <= profile <= limit:
        got.append(Finding(
            "error", f"{name}: selection chances {profile} is not a profile ACE has (1-{limit}): "
            "ACE logs an error and makes nothing for each item (LootGenerationFactory.cs:117-126)."))
    return got


def check_death(table):
    d = table.row
    got = []
    if d.tier not in TIERS:
        got.append(Finding(
            "error", f"Tier {d.tier}: ACE's loot tables have tiers 1-8 and look this one up as "
            "entry tier - 1, so the loot roll fails when the creature dies "
            "(QualityChance.cs:14-24, 187)."))
    for name, ch in (("Items", d.item_chance), ("Magic items", d.magic_chance),
                     ("Mundane items", d.mundane_chance)):
        if ch > 100:
            got.append(Finding("note", f"{name}: a chance of {ch} is over 100: ACE rolls 1-100, "
                               "so it is the same as 100 (LootGenerationFactory.cs:48-49)."))
        elif ch < 0:
            got.append(Finding("note", f"{name}: a chance below 0 is the same as 0: never."))
    got += _count_problem("Items", d.item_chance, d.item_min, d.item_max, d.item_profile, PROFILES["item"])
    got += _count_problem("Magic items", d.magic_chance, d.magic_min, d.magic_max,
                          d.magic_profile, PROFILES["magic"])
    got += _count_problem("Mundane items", d.mundane_chance, d.mundane_min, d.mundane_max,
                          d.mundane_profile, PROFILES["mundane"])
    if d.unknown_chances not in HERITAGE:
        got.append(Finding(
            "note", f"unknown_Chances {d.unknown_chances} is not a heritage profile (1-24): "
            "weapons, armour and clothing are made for Aluvian, Gharundim or Sho at random "
            "(HeritageChance.cs:196-200)."))
    return got


def check(table, names=None):
    return check_wielded(table, names) if table.kind == "wielded" else check_death(table)


def profile_name(kind, n):
    """What a selection-chances profile gives, from ACE's tables."""
    return PROFILE_TEXT.get(kind, {}).get(n, "")


# Tables/TreasureProfile_Item.cs, _MagicItem.cs, _Mundane.cs: each profile's chances.
PROFILE_TEXT = {
    "item": {
        1: "weapon", 2: "armour", 3: "scroll", 4: "clothing", 5: "jewelry", 6: "gem",
        7: "art object", 8: "weapon, armour, scroll, clothing, jewelry, gem, art object, pet device: 12.5% each",
        9: "weapon, armour, scroll, pet device 20% each; clothing, jewelry, gem, art object 5% each",
        10: "weapon 30%, armour 30%, scroll 20%, pet device 20%",
        11: "clothing, jewelry, gem, art object: 25% each",
    },
    "magic": {
        1: "weapon", 2: "armour", 3: "scroll", 4: "clothing", 5: "jewelry", 6: "gem",
        7: "art object",
        8: "weapon 15%, armour 15%, scroll, clothing, jewelry, gem 14% each, art object 12.5%, cloak 1%, encapsulated spirit 0.5%",
        9: "weapon 30%, armour 30%, scroll, clothing, jewelry 10% each, gem 5%, art object 3.5%, cloak 1%, encapsulated spirit 0.5%",
        10: "weapon 30%, armour 30%, scroll 18.5%, clothing 10%, jewelry 10%, cloak 1%, encapsulated spirit 0.5%",
        11: "jewelry 33%, gem 34%, art object 31.5%, cloak 1%, encapsulated spirit 0.5%",
        12: "scroll 40%, jewelry 20%, gem 20%, art object 18.5%, cloak 1%, encapsulated spirit 0.5%",
        13: "society breastplate", 14: "society gauntlets", 15: "society girth",
        16: "society greaves", 17: "society helm", 18: "society pauldrons",
        19: "society tassets", 20: "society vambraces", 21: "society sollerets",
        22: "weapon 35%, armour 35%, clothing 10%, jewelry 10%, cloak 5%, pet device 5%",
        23: "clothing 30%, jewelry 20%, cloak 20%, pet device 30%",
        24: "weapon 20%, armour 20%, clothing 30%, jewelry 30%",
    },
    "mundane": {
        1: "consumable", 2: "healing kit", 3: "lockpick", 4: "spell component",
        5: "mana stone", 6: "pyreals",
        7: "pyreals, consumable, spell component, mana stone 17% each; healing kit, lockpick 16% each",
        8: "pyreals 34%, spell component 33%, mana stone 33%",
    },
}


def palette_name(n):
    return enum_get_name("PaletteTemplate", n) or ""
