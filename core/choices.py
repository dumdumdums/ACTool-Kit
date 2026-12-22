"""The choices for a long list: what the window of choices (`core/choicewindow.py`) lists
for a property, and the values he adds himself. No Qt.

Note 41: on a weenie's property row for one of the properties in `SPECS`
the value cell holds a typed number and gains a "…" button, which opens a window of the
choices; for the lists that had a drop-down in the cell, the window replaces it. Every
list takes values of his own ("Add your own…": Number, Name, Note), kept for every
project; a value in no list can still be typed and is kept as typed. ShopTreasureType
(Data ID 34) is not here (his): the server never reads it, so it stays a plain number.

**What each list holds**, read in ACE (ACEmulator/ACE @ 7aab12b, under
`Source/ACE.Server/WorldObjects/`):

* DeathTreasureType (Data ID 35) names a death table (`Creature_Death.cs` 24, 648-659):
  ACE's death rows (`core/data/treasure death.json`, `core.weenie.deathwords`), with
  their tier and what they roll.
* WieldedTreasureType (Data ID 32) names a wielded table (`Creature_Equipment.cs`
  731-754): ACE's wielded tables (`core/data/treasure wielded.json`), with the first
  weenies each gives (`treasuretables.summary`, as + New ▸ Treasure table… lists them).
* InventoryTreasureType (Data ID 33) is looked up as a death type first, else as a
  wielded type (`Creature_Equipment.cs` 777-798): both tables, each row saying which,
  and a number in both listed once, as the death row it is.
* The twelve others are ACE's enums (`core.propmeta.value_choices`). ItemType's four
  (ItemType 1, MerchandiseItemTypes 74, TargetType 94, HookItemType 152) are flags:
  `ACE.Entity/Enum/ItemType.cs` 5-6 is `[Flags]`, a vendor's MerchandiseItemTypes is
  masked with an item's ItemType (`Player_Commerce.cs` 238, 270), as TargetType is
  (`Player_Use.cs` 141), and HookItemType is only sent to the client
  (`WorldObject_Networking.cs` 196). Their window ticks bits and gives the combined
  number, as the tick list in the cell did.

**Yours.** A project's own tables (its treasurewield and treasuredeath folders, read
by the project scan, `core.projectsql.treasure_said`) are listed under "Yours · this
project", and replace Base ACE's row of the same number (a project's file replaces
ACE's table of that number when it is imported). The values he adds are "Yours". Both
come under the pill "Yours".

**The file**: `your choices.json` in the toolkit's data folder
(`core.settings.data_dir()`; never a project's folder, as they are for every project),
written through `core/safewrite`:

    {"version": 1, "lists": {"CreatureType": [{"number": 120, "name": "Gromnie",
                                               "note": "my own"}], ...}}

A list is named by the enum (so FriendType, FoeType, SlayerCreatureType and
CreatureType share one, as do the four ItemType properties and the two sounds), or
"DeathTreasureType" / "WieldedTreasureType" for the treasure tables, which
InventoryTreasureType shows both of. A number added again replaces its name and note.
"""
import json
import os
from dataclasses import dataclass, field

from . import flags as F
from . import keptfile, safewrite, settings
from .propmeta import value_enum_for

FILE = "your choices.json"
DEATH, WIELDED = "DeathTreasureType", "WieldedTreasureType"
YOURS, BASE = "Yours", "Base ACE"
PROJECT = "Yours \u00b7 this project"
ALL = "All"
DEATH_PILL, WIELDED_PILL = "Death", "Wielded"


@dataclass(frozen=True)
class Spec:
    """One property's window: its title and what it lists ("death", "wielded",
    "inventory" or "enum", with the enum's name)."""
    title: str
    kind: str
    enum: str = ""

    @property
    def flags(self):
        return self.kind == "enum" and F.is_flag_enum(self.enum)

    @property
    def lists(self):
        """The names his own values are kept under for this window."""
        if self.kind == "inventory":
            return (DEATH, WIELDED)
        if self.kind == "death":
            return (DEATH,)
        if self.kind == "wielded":
            return (WIELDED,)
        return (self.enum,)


_TITLES = {
    ("PropertyDataId", 35): ("Choose a death treasure type", "death"),
    ("PropertyDataId", 32): ("Choose a wielded treasure type", "wielded"),
    ("PropertyDataId", 33): ("Choose an inventory treasure type", "inventory"),
    ("PropertyDataId", 23): ("Choose a use sound", "enum"),
    ("PropertyDataId", 21): ("Choose an activation sound", "enum"),
    ("PropertyInt", 265): ("Choose an equipment set", "enum"),
    ("PropertyInt", 2): ("Choose a creature type", "enum"),
    ("PropertyInt", 72): ("Choose a friend type", "enum"),
    ("PropertyInt", 73): ("Choose a foe type", "enum"),
    ("PropertyInt", 166): ("Choose a slayer creature type", "enum"),
    ("PropertyInt", 131): ("Choose a material type", "enum"),
    ("PropertyInt", 1): ("Choose item types", "enum"),
    ("PropertyInt", 74): ("Choose merchandise item types", "enum"),
    ("PropertyInt", 94): ("Choose target item types", "enum"),
    ("PropertyInt", 152): ("Choose hook item types", "enum"),
}


def spec_for(owner, type_id):
    """The window for this property, or None where it has none."""
    hit = _TITLES.get((owner, type_id))
    if hit is None:
        return None
    title, kind = hit
    return Spec(title, kind, (value_enum_for(owner, type_id) or "") if kind == "enum" else "")


def columns(spec):
    """The table's headings, the number first and "Where" last."""
    if spec.kind == "death":
        return ("Type", "Tier", "What it rolls", "Where")
    if spec.kind == "wielded":
        return ("Type", "What it rolls", "Where")
    if spec.kind == "inventory":
        return ("Type", "Table", "Tier", "What it rolls", "Where")
    return ("Number", "Name", "Where")


def pills(spec):
    """The filter pills over the table, "All" first."""
    if spec.kind == "death":
        return (ALL, YOURS) + tuple(f"Tier {n}" for n in range(1, 9))
    if spec.kind == "inventory":
        return (ALL, YOURS, DEATH_PILL, WIELDED_PILL)
    return (ALL, YOURS)


@dataclass
class Row:
    """One choice: its number, the cells after the number, where it is from, the pills
    it comes under, and the list his own value is kept in (None for any other)."""
    number: int
    cells: tuple
    where: str
    tags: frozenset = field(default_factory=frozenset)
    custom: str = None

    def text(self):
        """Everything a search matches."""
        return " ".join((str(self.number),) + tuple(self.cells) + (self.where,)).casefold()


# ---- his own values --------------------------------------------------------------------

def path():
    return os.path.join(settings.data_dir(), FILE)


def load(where=None):
    """{list name: [{"number", "name", "note"}]}; {} when there is no file or it does not read."""
    return _good(keptfile.read(where or path(), 1, "lists"))


def _to_save(where=None):
    """The same to change and write back: OSError when the file there does not read, so what it
    holds is never written over (`core/keptfile.py`)."""
    return _good(keptfile.read_to_save(where or path(), 1, "lists"))


def _good(lists):
    out = {}
    for name, items in lists.items():
        good = [dict(number=i["number"], name=str(i.get("name") or ""), note=str(i.get("note") or ""))
                for i in items if isinstance(i, dict) and isinstance(i.get("number"), int)
                and not isinstance(i.get("number"), bool)] if isinstance(items, list) else []
        if good:
            out[str(name)] = good
    return out


def _save(lists, where=None):
    text = json.dumps({"version": 1, "lists": lists}, indent=1, sort_keys=True)
    safewrite.write_text(where or path(), text + "\n")


def add(list_name, number, name, note="", where=None):
    """His own value into a list, for every project; a number already there has its name
    and note replaced. Raises OSError when the file cannot be written."""
    lists = _to_save(where)
    items = [i for i in lists.get(list_name, []) if i["number"] != number]
    items.append({"number": number, "name": name, "note": note})
    items.sort(key=lambda i: i["number"])
    lists[list_name] = items
    _save(lists, where)


def remove(list_name, number, where=None):
    """His own value out of a list. Raises OSError when the file cannot be written."""
    lists = _to_save(where)
    items = [i for i in lists.get(list_name, []) if i["number"] != number]
    if items:
        lists[list_name] = items
    else:
        lists.pop(list_name, None)
    _save(lists, where)


# ---- the rows --------------------------------------------------------------------------

def _said(name, note):
    return f"{name} - {note}" if name and note else name or note


def _death_rows():
    from .weenie import deathwords
    out = {}
    for t, row in deathwords.table().items():
        v = dict(zip(deathwords.fields(), row))
        words = deathwords.words_of_row(row)
        words = words.split(": ", 1)[1] if words.startswith("Tier ") and ": " in words else words
        out[t] = (v.get("tier"), words)
    return out


def _wielded_rows(names):
    from .weenie import treasuretables as tt
    return {t: tt.summary(rows, names) for t, rows in tt.library().items()}


class _NoNames:
    @staticmethod
    def get(_wcid, default=None):
        return default


def rows_of(spec, names=None, project=(), mine=None):
    """[Row] for the window, in number order. `names` is a mapping with `get(wcid)` for a
    wielded table's weenies; `project` is the current project's treasure tables, each
    (kind, type, what it rolls) as `core.projectsql.treasure_said` keeps them; `mine` is
    `load()` (read now when None)."""
    names = names if names is not None else _NoNames()
    mine = load() if mine is None else mine
    if spec.kind == "enum":
        return _enum_rows(spec, mine)
    out = {}
    if spec.kind in ("death", "inventory"):
        for t, (tier, words) in _death_rows().items():
            out[("death", t)] = _treasure_row(spec, "death", t, tier, words, BASE)
    if spec.kind in ("wielded", "inventory"):
        for t, words in _wielded_rows(names).items():
            out[("wielded", t)] = _treasure_row(spec, "wielded", t, None, words, BASE)
    for kind, t, said in project:
        if kind not in _kinds(spec) or not isinstance(t, int):
            continue
        said = said if isinstance(said, dict) else {}
        if kind == "death":
            words = said.get("rolls") or ""
            words = words.split(": ", 1)[1] if words.startswith("Tier ") and ": " in words else words
            row = _treasure_row(spec, kind, t, said.get("tier"), words, PROJECT)
        else:
            from .weenie import treasuretables as tt
            row = _treasure_row(spec, kind, t, None, tt.summary([[w] for w in said.get("wcids") or []], names), PROJECT)
        out[(kind, t)] = row
    rows = list(out.values())
    for list_name in spec.lists:
        kind = "death" if list_name == DEATH else "wielded"
        for item in mine.get(list_name, ()):
            rows.append(_treasure_row(spec, kind, item["number"], None, _said(item["name"], item["note"]),
                                      YOURS, custom=list_name))
    if spec.kind == "inventory":
        # ACE looks the number up as a death type first (Creature_Equipment.cs 777-798):
        # a wielded row whose number is a death row too is never what it rolls
        deaths = {r.number for r in rows if DEATH_PILL in r.tags}
        rows = [r for r in rows if DEATH_PILL in r.tags or r.number not in deaths]
    rows.sort(key=lambda r: (r.number, r.where != PROJECT, r.where != BASE))
    return rows


def _kinds(spec):
    return {"death": ("death",), "wielded": ("wielded",), "inventory": ("death", "wielded")}[spec.kind]


def _treasure_row(spec, kind, t, tier, words, where, custom=None):
    tags = set()
    if where != BASE:
        tags.add(YOURS)
    if tier is not None and spec.kind == "death":
        tags.add(f"Tier {tier}")
    tier_s = "" if tier is None else str(tier)
    if spec.kind == "death":
        cells = (tier_s, words)
    elif spec.kind == "wielded":
        cells = (words,)
    else:
        tags.add(DEATH_PILL if kind == "death" else WIELDED_PILL)
        cells = ("Death" if kind == "death" else "Wielded", tier_s, words)
    return Row(t, cells, where, frozenset(tags), custom)


def _enum_rows(spec, mine):
    rows = []
    if spec.flags:
        base = [(bit, name) for bit, name in F.single_bits(spec.enum)]
    else:
        base = []
        for value, label in enum_labels(spec.enum):
            base.append((value, label))
    for value, name in base:
        rows.append(Row(value, (name,), BASE))
    for item in mine.get(spec.enum, ()):
        rows.append(Row(item["number"], (_said(item["name"], item["note"]),), YOURS,
                        frozenset({YOURS}), spec.enum))
    rows.sort(key=lambda r: (r.number, r.where != BASE))
    return rows


def own_words(owner, type_id, value, said, property_name, mine=None):
    """The Description cell's words for a row of one of the fifteen properties, with his own
    values named. `said` is what the cell said without them, as
    `core.weenie.comments` writes it ("CreatureType - Lugian", or just "CreatureType" for a
    number it has no name for) - returned as it is when nothing of his applies. Mine, not yet
    his: Base ACE's name always wins, so a number of his own is named only where the enum names
    none; the note follows the name ("Name - Note", as the window shows it); a flags list names
    the bits of his own the value holds, after the stock ones; the treasure types are left
    alone (their cells say what the table rolls). Only the cell: nothing here is written to
    a file."""
    spec = spec_for(owner, type_id)
    if spec is None or spec.kind != "enum" or not isinstance(value, int) or isinstance(value, bool):
        return said
    mine = load() if mine is None else mine
    items = mine.get(spec.enum, ())
    if not items:
        return said
    head = f"{property_name} - "
    if spec.flags:
        stock = {bit for bit, _n in F.single_bits(spec.enum)}
        names = [_said(i["name"], "") or i["note"] for i in items
                 if i["number"] not in stock and i["number"] and i["number"] & value == i["number"]]
        names = [n for n in names if n]
        if not names:
            return said
        stock_names = [n for _b, n in F.set_bits(spec.enum, value)]    # the cell's own do not name a list with a stray bit
        return head + ", ".join(stock_names + names)
    if said.startswith(head) and said != property_name:
        return said                         # Base ACE names it
    for i in items:
        if i["number"] == value and _said(i["name"], i["note"]):
            return head + _said(i["name"], i["note"])
    return said


def enum_labels(enum_name):
    """[(value, member name)] of a plain enum, each value once, by value."""
    from .propmeta import enum_choices
    return [(v, lab.split("  ", 1)[1] if "  " in lab else lab) for v, lab in enum_choices(enum_name)]


def project_tables(survey, project_name):
    """[(kind, type, what it rolls)] of a project's own treasure tables, from the scan
    the Project service keeps (`Survey.rows`): reference files and files that only
    delete a table left out. Nothing is read from disk."""
    if survey is None or not project_name or not hasattr(survey, "rows"):
        return []
    from . import projectsql as psql
    out = []
    for row, o in survey.rows(psql.TREASURE):
        if o.project != project_name or o.reference or (len(row) > 3 and row[3]):
            continue
        out.append((row[0], row[1], row[4] if len(row) > 4 else {}))
    return out

