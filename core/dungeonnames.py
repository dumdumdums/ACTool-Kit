"""A landblock's name as players know it, worked out from the portals that lead
there. No Qt.

Nothing in the game's data names a landblock. Read in ACEmulator/ACE @ 212e05e
(paths under Source/): the dat's LandblockInfo (ACE.DatLoader/FileTypes/
LandblockInfo.cs) and EnvCell (EnvCell.cs) carry no name, and the one name the
RegionDesc holds is the region's ("Dereth", RegionDesc.cs:36). What does carry a
name is the way in:

* **A portal.** A Portal sends whoever uses it to its Destination position
  (ACE.Server/WorldObjects/Portal.cs:268-279: `new Position(Destination)`), the
  weenie's `weenie_properties_position` row of PositionType Destination; the
  landblock is the top half of that row's cell. The portal's own Name (string 1)
  is nearly always the place's: "Mite Maze Portal", "Zabool Tower Base". A portal is
  a weenie of WeenieType Portal (the generated enum's number, never typed here).
* **A point of interest.** `/telepoi <name>` takes the `points_of_interest` row of
  that name and teleports to its weenie's Destination
  (ACE.Server/Command/Handlers/AdminCommands.cs:881-906). Those names are place
  names chosen by hand, so where one leads into a landblock it is put first.

**How a name is chosen**: a portal's name is trimmed of "Portal to " in front
and " Portal" behind (`trim`), and a name that is then empty or "Portal" alone is
dropped. Only a destination in a cell of 0x0100 or above counts: below that is the
outdoors, where a dungeon's exit portals lead. For each landblock the names are
ranked: a point of interest's first; names that say only how one gets there are
never kept at all (`generic`: "Surface", "Exit", "Gateway", "Portal Space", or a name
with "exit", "template" or "temporary" in it, which lead into many places - his
call: a landblock they would name shows its id alone); then names of portals that stand somewhere other than the landblock they lead to (a way
in) before those that stand only on it (a portal from one part of a dungeon to
another: "Temple North Wing"), when the landblock files say where each stands; then
by how many portals carry the name; then alphabetically, so the order never changes
from run to run.

**Where the names come from.** A table built from ACE-World-16PY and its patches
ships in `core/data/dungeon names.json` (`tools/build dungeon names.py`, the patches
winning), so the names are there with no folder set. When a weenie folder is known,
the portals found there are added on the panel's worker (`read_portals`): a name
the table lacks is listed after the table's, and a landblock the table does not
name takes the folder's. A name the user types for a landblock comes before all of
them (`Names.own`). `core/data/dungeon names by hand.json` holds the author's own
names, checked in game: the build applies them last (`apply_hand`), each replacing
whatever the portals said, generic or not, so a rebuild keeps them.

**GoArrow's names.** `core/data/dungeon names from GoArrow.json` holds 32 names that
are GoArrow's, from its `locations.xml` (the Crossroads of Dereth database,
`<loc type="Dungeon" dungeonId="N">`, N the landblock in decimal), credited there:
17 for landblocks where GoArrow's name is one of the portals' but not the one
ranked first, and 15 where the portals gave none. The build applies
them (`apply_goarrow`) after the ranking and before the by-hand names, so the shipped
table lists GoArrow's name first with the portals' other names after it, and a
by-hand name still wins. A name from a weenie folder or one he types ranks as above.
"""
import json
import os
import re
from collections import Counter, defaultdict

from .propmeta import ENUMS
from .weenie.index import Cache, cache_path_for, index_folder

PORTAL = ENUMS["WeenieType"]["Portal"]
DESTINATION = ENUMS["PositionType"]["Destination"]
FIRST_INDOOR = 0x0100          # a cell below this is the landblock's outdoors
SHIPPED = os.path.join(os.path.dirname(__file__), "data", "dungeon names.json")
BY_HAND = os.path.join(os.path.dirname(__file__), "data", "dungeon names by hand.json")
FROM_GOARROW = os.path.join(os.path.dirname(__file__), "data", "dungeon names from GoArrow.json")
VERSION = 1

_POSITIONS = re.compile(rb"INSERT\s+INTO\s+`weenie_properties_position`.*?;", re.I | re.S)
_DEST_ROW = re.compile(rb"\(\s*\d+\s*,\s*%d\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*," % DESTINATION)
# a landblock_instance row: (guid, wcid, cell, ... - a link row's second value is a GUID
_INSTANCE = re.compile(rb"\(\s*0x[0-9A-Fa-f]{8}\s*,\s*(\d+)\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*,")
_POI = re.compile(r"`points_of_interest`\s*\([^)]*\)\s*VALUES\s*\(\s*'((?:[^']|'')*)'\s*,\s*(\d+)",
                  re.I)


def trim(name):
    """A portal's name as a place's: "Portal to X" and "X Portal" are X; "" when
    nothing is left that names a place."""
    n = (name or "").strip()
    if n.lower().startswith("portal to "):
        n = n[len("portal to "):].strip()
    if n.lower().endswith(" portal"):
        n = n[:-len(" portal")].strip()
    return "" if n.lower() in ("", "portal") else n


GENERIC = frozenset(("surface", "exit", "gateway", "portal space", "entrance", "return"))
_GENERIC_PART = ("exit", "template", "temporary")


def generic(name):
    """Whether a trimmed name says how one gets somewhere rather than where."""
    n = name.lower()
    return n in GENERIC or any(w in n.split() for w in _GENERIC_PART)


def destination(raw):
    """The cell of a weenie file's Destination position (bytes in), or None."""
    block = _POSITIONS.search(raw)
    m = _DEST_ROW.search(block.group(0)) if block else None
    return int(m.group(1), 0) if m else None


def landblock_of(cell):
    """The landblock a destination cell leads into, or None for the outdoors."""
    if not isinstance(cell, int) or (cell & 0xFFFF) < FIRST_INDOOR:
        return None
    return (cell >> 16) & 0xFFFF


def portals_of(entries, should_stop=None):
    """{wcid: (name, destination cell)} of the Portal weenies among index entries,
    the first file of a WCID winning; each portal's file is read for its row."""
    out = {}
    for e in entries:
        if should_stop is not None and should_stop():
            break
        if e.type != PORTAL or e.class_id in out:
            continue
        try:
            with open(e.path, "rb") as fh:
                cell = destination(fh.read())
        except OSError:
            continue
        if cell is not None:
            out[e.class_id] = (e.name, cell)
    return out


def read_portals(folders, cache_root=None, should_stop=None):
    """{wcid: (name, cell)} of every portal in the folders, the first folder that
    has a WCID winning. The index (and its cache) says which files are portals, so
    only those are read again."""
    out = {}
    for folder in folders:
        if (should_stop is not None and should_stop()) or not os.path.isdir(folder):
            continue
        cache = Cache(cache_path_for(folder, cache_root)) if cache_root else None
        entries = []
        index_folder(folder, cache=cache, should_stop=should_stop, entries=entries)
        for w, got in portals_of(entries, should_stop).items():
            out.setdefault(w, got)
    return out


def placed_on(landblock_files):
    """{wcid: {landblock}} where landblock_instance rows stand a weenie."""
    out = defaultdict(set)
    for path in landblock_files:
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError:
            continue
        for m in _INSTANCE.finditer(raw):
            out[int(m.group(1))].add((int(m.group(2), 0) >> 16) & 0xFFFF)
    return out


def points_of_interest(text):
    """[(name, wcid)] of the points_of_interest rows in a SQL text."""
    return [(m.group(1).replace("''", "'"), int(m.group(2))) for m in _POI.finditer(text)]


def rank(portals, placed=None, pois=()):
    """{landblock: [names, best first]} (module docstring, "How a name is chosen").

    portals: {wcid: (name, cell)}; placed: {wcid: {landblock}} or None when not
    known; pois: [(name, wcid)]."""
    score = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))   # poi, way in, count
    for name, wcid in pois:
        got = portals.get(wcid)
        lb = landblock_of(got[1]) if got else None
        n = (name or "").strip()
        if lb is not None and n and not generic(n):
            score[lb][n][0] += 1
    for wcid, (name, cell) in portals.items():
        lb, n = landblock_of(cell), trim(name)
        if lb is None or not n or generic(n):
            continue
        s = score[lb][n]
        s[2] += 1
        where = placed.get(wcid) if placed is not None else None
        if where is None or where - {lb}:
            s[1] += 1          # stands elsewhere (or where is unknown): a way in
    return {lb: [n for n, _s in sorted(names.items(),
                                       key=lambda kv: (-kv[1][0], -kv[1][1],
                                                       -kv[1][2], kv[0]))]
            for lb, names in score.items()}


def load(path=SHIPPED):
    """{landblock: [names]} from the shipped table; {} when it is missing."""
    try:
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError):
        return {}
    if got.get("version") != VERSION:
        return {}
    return {int(k, 16): list(v) for k, v in got.get("names", {}).items()}


def load_hand(path=BY_HAND):
    """{landblock: name} from the hand-kept file: the author's own names, checked in
    game; {} when it is missing. An empty name means the landblock is to have none
    (0x5C5C: the portals say "Nest", and it has no cells to be one)."""
    try:
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError):
        return {}
    if got.get("version") != VERSION:
        return {}
    return {int(k, 16): str(v).strip() for k, v in got.get("names", {}).items()}


def load_goarrow(path=FROM_GOARROW):
    """{landblock: name} from GoArrow's names file; {} when it is missing."""
    return load_hand(path)


def apply_goarrow(names, goarrow, hand=()):
    """names with each GoArrow name put first in that landblock's list, the others
    kept after it (a landblock with none gets just it). Applied before `apply_hand`;
    a landblock named by hand is left alone, so the by-hand name wins either way."""
    out = dict(names)
    for lb, n in goarrow.items():
        if n and lb not in hand:
            out[lb] = [n] + [x for x in out.get(lb, []) if x != n]
    return out


def apply_hand(names, hand):
    """names with each hand name as that landblock's only one: applied after the
    ranking, so it beats every portal's name and is never dropped as generic; an
    empty hand name takes the landblock's names away."""
    out = dict(names)
    for lb, n in hand.items():
        if n:
            out[lb] = [n]
        else:
            out.pop(lb, None)                # named by hand as having no name
    return out


def dump(names):
    """The shipped table's text for {landblock: [names]}."""
    return json.dumps({"version": VERSION,
                       "names": {f"{lb:04X}": names[lb] for lb in sorted(names)}},
                      ensure_ascii=False, separators=(",", ":")) + "\n"


class Names:
    """A landblock's names: the user's own first, then the shipped table's, then
    those found in the user's folders that the table lacks."""

    def __init__(self, shipped=None):
        self.shipped = load() if shipped is None else shipped
        self.found = {}               # {landblock: [names]} from his weenie folders
        self.own = {}                 # {landblock: the name he typed}

    def all(self, lb):
        out = []
        for n in ([self.own[lb]] if self.own.get(lb) else []) + self.shipped.get(lb, []) \
                + self.found.get(lb, []):
            if n not in out:
                out.append(n)
        return out

    def best(self, lb):
        got = self.all(lb)
        return got[0] if got else ""

    def label(self, lb):
        """"0x02D9 Mite Maze", or the id alone."""
        best = self.best(lb)
        return f"0x{lb:04X} {best}" if best else f"0x{lb:04X}"

    def tooltip(self, lb):
        """Where the name shown comes from, and the others found."""
        got = self.all(lb)
        if not got:
            return (f"0x{lb:04X}: no name known for it (a portal that leads here only "
                    f"says how to get there); type a name of your own")
        lines = []
        if self.own.get(lb):
            lines.append(f"Your name for it: {self.own[lb]}")
        found = [n for n in self.shipped.get(lb, []) + self.found.get(lb, []) if n]
        seen = []
        for n in found:
            if n not in seen:
                seen.append(n)
        if seen:
            lines.append("From the portals that lead here: " + "; ".join(seen))
        return "\n".join(lines)
