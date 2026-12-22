"""`Survey`: every question about the projects, answered from one pass over their scans.

No Qt. Moved whole out of `core/projects.py` (code review 3.2), which re-exports every
name here, so `projects.Survey` and `from core.projects import Problem` answer as before.
`Projects` (`core/projects.py`) builds a `Survey` from the registry and the scans in hand
and rebuilds it only when one of them changed; each question afterwards is a dictionary
lookup or a binary search. What a duplicate, an overlap or a note means, and the ACE
facts behind each, is in `core/projects.py`'s docstring, where it always was.

Here too are the shapes its answers come in (`RangeRow`, `Fill`, `BandFill`, `Problem`,
`OtherItem`), the problems' words, and what only `Survey` uses (`Refs`, `other_kind`,
`backwards_in`). It imports `core/projectmodel.py` and never `core/projects.py`.
"""
import bisect
import os
from dataclasses import dataclass

from . import projectsql as psql
from . import recipehardcoded
from .projectmodel import (recipe_alias, recipe_hardcoded, CLOTHING_IDS, RECIPE_IDS, TREASURE_TYPES, WCIDS,
                           SPACES, ProjectError, norm, number_text, CONTROLS, LEVERS, OTHER, PLACEHOLDERS,
                           KINDS, shown, kind_name, has_levers_band, Range, Project, ref_key,
                           _ref_match, space_bounds, backwards_text, Found, Item, REFERENCE, REPLACES)


def other_kind(band_kind, kind, has_levers=False):
    """Whether a weenie of `kind` (a kind, or the tuple a weenie `fits`) is of
    another kind than its band's. Only a band of one of the listed kinds says
    what belongs in it: "Other" and a kind he named himself take anything. A
    lever fits a Controllers band, as levers and controllers shared a band
    before they were two kinds - unless the project `has_levers`, a Levers
    band of its own (`has_levers_band`)."""
    kinds = (kind,) if isinstance(kind, str) else tuple(kind)
    if band_kind not in KINDS or band_kind == OTHER or band_kind in kinds:
        return False
    return has_levers or not (band_kind == CONTROLS and LEVERS in kinds)


class Refs:
    """A project's marks, ready to ask: is this file a reference?"""

    def __init__(self, keys):
        keys = [_ref_match(k) for k in keys]
        self.files = {k for k in keys if not k.endswith("/")}
        self.dirs = tuple(k for k in keys if k.endswith("/") and k != "/")
        self.all = "/" in keys
        self.any = bool(keys)

    def holds(self, folder, path):
        if not self.any:
            return False
        if self.all:
            return True
        rel = _ref_match(path[len(folder.rstrip("/" + os.sep)) + 1:].replace(os.sep, "/"))
        return rel in self.files or (bool(self.dirs) and rel.startswith(self.dirs))


def backwards_in(project):
    """A sentence for each range or band of the project that ends below its start - one
    the toolkit never makes, so one read from the project list as written elsewhere (by
    hand, or a GitHub project's file). Kept as it is and said, never turned round: it is
    his (the Problems list shows these)."""
    out = []
    for space in SPACES:
        word = {WCIDS: "range", RECIPE_IDS: "recipe id range", TREASURE_TYPES: "treasure type range",
                CLOTHING_IDS: "ClothingBase id range"}[space]
        for r in project.ranges_of(space):
            if r.first > r.last:
                low, high = space_bounds(space)
                out.append(backwards_text(f"The {word} of \"{project.name}\"", r.first, r.last, low, high, space)
                           + " It holds no number until it is changed (Change… beside the ranges).")
            for b in r.bands:
                if b.first > b.last:
                    out.append(backwards_text(f"The band {b.kind} of \"{project.name}\"", b.first, b.last,
                                              min(r.first, r.last), max(r.first, r.last)))
    return out


# ---- the questions ---------------------------------------------------------

@dataclass
class OtherItem:
    """A `.sql` with no weenie in it (a `projectsql.Other`), and whose it is."""
    other: object
    project: str
    folder: str
    reference: bool = False


@dataclass
class Fill:
    range: Range
    size: int
    used: int                 # numbers in the range taken by some file, anywhere, or held by a plan
    elsewhere: int            # of those, taken only by files (or plans) outside this project
    next_free: object         # the lowest number in this range nobody has, or None
    planned: int = 0          # of `used`, those a plan holds that no file has yet (`Survey.planned`)


@dataclass
class BandFill:
    """How full one band of a range is; `band` None is the range's unassigned numbers."""
    range: Range
    band: object
    size: int
    used: int                 # numbers in it taken by some file, anywhere, or held by a plan
    other_kind: int           # of the project's own weenies in it, those of another kind than the band's
    next_free: object
    planned: int = 0          # of `used`, those a plan holds that no file has yet

    @property
    def kind(self):
        return self.band.kind if self.band is not None else UNASSIGNED


UNASSIGNED, OUTSIDE_RANGES = "unassigned", "outside ranges"


@dataclass
class RangeRow:
    """One row of the Ranges page's table: a range, a band of one, a range's
    unassigned numbers, or the free numbers between two ranges."""
    what: str                 # "range", "band", "unassigned" or "free"
    project: str = ""
    index: object = None      # which of the project's ranges
    band: object = None       # which of the range's bands
    name: str = ""            # the range's or the band's own name (its note)
    kind: str = ""
    first: object = None
    last: object = None
    used: object = None
    size: int = 0
    next_free: object = None  # a number, "full", or None for a free row
    other_kind: object = None
    colour: str = ""          # a range's own colour, "#rrggbb"

    @property
    def key(self):
        """What the map and the table both pick by."""
        if self.what == "free":
            return (None, self.first, self.last)       # no project: a project may be called anything
        return (self.project, self.index, self.band)


@dataclass
class Problem:
    kind: str
    project: str
    text: str
    paths: list


DUPLICATE = "Same WCID in two files"
CLASS_NAME = "Same class name in two files"
OUTSIDE = "Outside the project's ranges"
OVERLAP = "Overlapping ranges"
NO_FOLDER = "Folder not found"
BACKWARDS = "Range ends below its start"
EMPTY_FILE = "Nothing readable in file"
STOCK = "A stock weenie's number"
BAD_FILE = "File could not be read"
EVENT_DUP = "Same event in two files"
QUEST_DUP = "Same quest in two files"
RECIPE_DUP = "Same recipe id in two files"
TREASURE_DUP = "Same treasure table in two files"
STOCK_TABLE = "A stock treasure table's id"
NAME_NOTE = "Note: name is not CamelCase"
ACCOUNT_NOTE = "Note: account-wide prefix in another case"
RECIPE_OTHER = "Recipe id in another project's range"
RECIPE_OVERLAP = "Overlapping recipe id ranges"
RECIPE_NOTE = "Note: recipe outside the project's recipe ids"
TREASURE_OTHER = "Treasure type in another project's range"
TREASURE_OVERLAP = "Overlapping treasure type ranges"
TREASURE_NOTE = "Note: wielded table outside the project's treasure types"
KIND_NOTE = "Note: another kind in a band"
FILLED_NOTE = "Note: placeholder filled in"
FILLED_WORD = "filled in: it keeps its number"


class Survey:
    """The answers, from the registry's projects and the scans in hand.

    Built once; the projects are copied, so a later change to the registry
    does not alter an answer already given (`Projects` builds a new one).

    `plans` is {project name: {WCID: row name}}, the WCIDs each project's Plan holds
    (`core/projectplan.py`). One no file has yet is taken (`planned`): every next free
    passes it over and every count of a range's used numbers counts it."""

    def __init__(self, projects, scans, stock=None, stock_treasure=None, stock_recipes=None, stock_clothing=None,
                 plans=None):
        self.stock = stock or {}       # WCID -> name of the weenies ACE-World ships: the built-in reference
        # the recipe ids base ACE has (its folder's, or the shipped library's), once read: taken
        self.stock_recipes = frozenset(stock_recipes or ())
        # the ClothingBase ids of the client's portal dat, once read (`core.clothingstock`): taken in that space
        self.stock_clothing = frozenset(stock_clothing or ())
        # {"wielded": ids, "death": ids} of the treasure tables ACE-World ships
        self.stock_treasure = stock_treasure or {}
        self.projects = [Project(p.name, list(p.folders), [r.copy() for r in p.ranges],
                                 list(p.references), [r.copy() for r in p.recipe_ranges],
                                 [list(m) for m in p.meant], [r.copy() for r in p.treasure_ranges],
                                 [r.copy() for r in p.clothing_ranges])
                         for p in projects]
        self.scans = scans
        self.items = []                # every weenie that counts: reference files are not among them
        self.by_wcid = {}
        self.by_project = {p.name: [] for p in self.projects}
        self.refs = {p.name: [] for p in self.projects}     # the reference weenies, shown and not counted
        self._ref_wcids = None         # their WCIDs, worked out when asked (`ref_wcids`)
        self.others = []               # OtherItem for every .sql with no weenie, reference or not
        self.missing = []              # (project, folder) no longer on disk
        self.unscanned = []            # (project, folder) with no scan yet
        assigned = [(norm(f), p.name, f) for p in self.projects for f in p.folders]
        marks = {p.name: Refs(p.references) for p in self.projects}
        self._deeper = {}              # norm(folder) -> the assigned folders inside it that were read
        seen = set()
        for key, pname, folder in assigned:
            scan = scans.get(key)
            if scan is None:
                self.unscanned.append((pname, folder))
                continue
            if not scan.exists:
                self.missing.append((pname, folder))
                continue
            deeper = [k for k, _p, _f in assigned
                      if k != key and k.startswith(key.rstrip(os.sep) + os.sep) and k in scans]
            self._deeper[key] = deeper
            deeper = tuple(d.rstrip(os.sep) + os.sep for d in deeper)
            mine = marks[pname]
            for found in scan.weenies:
                pkey = norm(found.path)
                if pkey in seen or (deeper and pkey.startswith(deeper)):
                    continue
                seen.add(pkey)
                if mine.holds(folder, found.path):
                    self.refs[pname].append(Item(found, pname, folder, True))
                    continue
                item = Item(found, pname, folder)
                self.items.append(item)
                self.by_wcid.setdefault(found.wcid, []).append(item)
                self.by_project[pname].append(item)
            for other in scan.others:
                pkey = norm(other.path)
                if pkey in seen or (deeper and pkey.startswith(deeper)):
                    continue
                seen.add(pkey)
                self.others.append(OtherItem(other, pname, folder, mine.holds(folder, other.path)))
        self.taken = sorted(self.by_wcid)
        # WCID -> (project, row name): held by a plan, no file has it yet (a reference file is not one)
        self.planned = {w: (pname, row) for pname, rows in (plans or {}).items() for w, row in rows.items()
                        if w not in self.by_wcid}
        self.planned_sorted = sorted(self.planned)
        self._filled = None            # the placeholders filled in, worked out when first asked (`filled`)
        self._marks = None             # path -> (project, reference), worked out when first asked (`reference_of`)
        self._of_project = {name: {i.found.wcid for i in items}
                            for name, items in self.by_project.items()}

    def project(self, name):
        want = str(name).strip().lower()
        for p in self.projects:
            if p.name.lower() == want:
                return p
        raise ProjectError(f"There is no project called \"{name}\".")

    def who_has(self, wcid):
        """Every file that defines this WCID, across all projects, as Items."""
        return list(self.by_wcid.get(wcid, ()))

    def reference_of(self, path):
        """(project, is a reference file) for a file a project can mark as reference: a
        weenie, or a file holding an event, quest, recipe or treasure table (the kinds the old
        pages listed), inside an assigned folder that was read; None for any other path - a
        landblock, a spell, a file no folder holds. Built once a survey, from what it holds."""
        if self._marks is None:
            marks = {}
            for pname, items in self.refs.items():
                for i in items:
                    marks[norm(i.found.path)] = (pname, True)
            for i in self.items:
                marks[norm(i.found.path)] = (i.project, False)
            for o in self.others:
                if o.other.rows:
                    marks[norm(o.other.path)] = (o.project, o.reference)
            self._marks = marks
        return self._marks.get(norm(path))

    def in_ranges(self, name, wcid):
        """Whether the WCID is inside one of the project's ranges."""
        return self.project(name).holds(wcid)

    def range_of(self, wcid):
        """[(project name, Range)] for every range, in any project, holding the WCID."""
        return [(p.name, r) for p in self.projects for r in p.ranges if wcid in r]

    def duplicates(self):
        """[(wcid, [Item])] for each WCID that more than one file defines."""
        return [(w, list(items)) for w, items in sorted(self.by_wcid.items())
                if len(items) > 1]

    def name_clashes(self):
        """[(class name, [Item])] for a class name used by files with different WCIDs
        (the same WCID twice is a duplicate, reported by `duplicates`)."""
        names = {}
        for item in self.items:
            if item.found.class_name:
                names.setdefault(item.found.class_name, []).append(item)
        return [(n, items) for n, items in sorted(names.items())
                if len({i.found.wcid for i in items}) > 1]

    def outside_ranges(self, name):
        """The project's weenies lying outside all its ranges. A project with no
        ranges has claimed nothing, so nothing of it is outside; and a stock
        weenie replaced under its own name (`replaces_stock`) is where it has to
        be, so it is not outside either."""
        project = self.project(name)
        if not project.ranges:
            return []
        return [i for i in self.by_project[project.name]
                if not project.holds(i.found.wcid) and not self.replaces_stock(i)]

    def replaces_stock(self, item):
        """Whether the weenie carries a stock WCID and the stock weenie's own name:
        a replacement made on purpose."""
        was = self.stock.get(item.found.wcid)
        return was is not None and (item.found.name or "").strip().lower() == was.strip().lower()

    def status(self, item):
        """The word in the table's Status column: "reference", "replaces stock" or ""."""
        if item.reference:
            return REFERENCE
        return REPLACES if isinstance(item, Item) and self.replaces_stock(item) else ""

    def listed(self, name):
        """Every weenie file of the project: those that count, then its reference files."""
        pname = self.project(name).name
        return self.by_project[pname] + self.refs[pname]

    def conflicts(self, name, first, last, own=True):
        """[(first, last, why)] in number order: the parts of first..last that are
        spoken for - inside a range of another project or of this one, or the WCID
        of another project's weenie. What a new range of `name` would walk into; the
        panel warns with these and offers to leave them out (`without`). `own` False
        leaves out the
        ranges of `name` itself; Add range asks that way."""
        pname = self.project(name).name
        out = []
        for p in self.projects:
            for r in p.ranges:
                if r.first <= last and first <= r.last and (own or p.name != pname):
                    whose = "this project's own range" if p.name == pname else f"{p.name}'s range"
                    out.append((max(first, r.first), min(last, r.last), f"inside {whose} {r.text()}"))
        covered = [(a, b) for a, b, _w in out]
        for item, _own in self.intruders(name, first, last):
            w = item.found.wcid
            if not any(a <= w <= b for a, b in covered):
                out.append((w, w, f"the WCID of {item.found.name or item.found.class_name}, a weenie of "
                                  f"project {item.project} ({os.path.basename(item.found.path)})"))
        return sorted(out)

    def in_space(self, space, held=()):
        """This survey as one number space (SPACES) sees it, for the Ranges page's
        "Numbers:" choice: a Survey whose projects hold
        that space's ranges and whose "weenies" are the ids of that space their
        files take - recipe ids, wielded treasure types (reference files aside), or
        for ClothingBase ids `held`, [(id, path, project, folder)] the caller read -
        and whose stock is base ACE's ids of that kind. Every range question asked
        of it (conflicts, next free, the map, a dragged end) is then answered as for
        WCIDs, and one space's ranges never meet another's. WCIDS: this survey."""
        if space == WCIDS:
            return self
        cache = self.__dict__.setdefault("_spaces", {})
        key = (space, tuple(held))
        if key in cache:
            return cache[key]
        out = Survey([], {})
        out.space = space
        out.projects = [Project(p.name, list(p.folders), [r.copy() for r in p.ranges_of(space)],
                                list(p.references)) for p in self.projects]
        out.by_project = {p.name: [] for p in out.projects}
        out.refs = {p.name: [] for p in out.projects}
        if space == RECIPE_IDS:
            ids = [(r[0], o.other.path, o.project, o.folder) for r, o in self.rows(psql.RECIPE)
                   if not o.reference and r[0] is not None]
            out.stock = {i: f"recipe {i}" for i in self.stock_recipes}
            out.stock.update({i: f"recipe {i}" for i in recipehardcoded.HARDCODED})   # kept clear as ACE's
            word = "recipe"
        elif space == TREASURE_TYPES:
            ids = [(r[1], o.other.path, o.project, o.folder) for r, o in self.rows(psql.TREASURE)
                   if not o.reference and r[0] == "wielded"]
            # a wielded type equal to a death type is shadowed where ACE looks the number up in
            # death treasure first, so ACE's
            # death types are kept clear too
            out.stock = {t: f"death treasure type {t}" for t in self.stock_treasure.get("death", ())}
            out.stock.update({t: f"wielded table {t}" for t in self.stock_treasure.get("wielded", ())})
            word = "wielded table"
        else:
            ids, word = list(held), "ClothingBase"
            out.stock = {i: f"ClothingBase 0x{i:08X}" for i in self.stock_clothing}    # the dat's own (K132)
        for n, path, pname, folder in ids:
            if pname not in out.by_project:
                continue
            label = f"0x{n:08X}" if space == CLOTHING_IDS else f"{n}"
            item = Item(Found(n, f"{word} {label}", "", 0, path), pname, folder)
            out.items.append(item)
            out.by_wcid.setdefault(n, []).append(item)
            out.by_project[pname].append(item)
        out.taken = sorted(out.by_wcid)
        out._of_project = {name: {i.found.wcid for i in items} for name, items in out.by_project.items()}
        cache[key] = out
        return out

    def edge_room(self, name, index, end, want):
        """(the number one end of a range may be dragged to, why it stops there or
        ""): `end` is "first" or "last", `want` the number the pointer is at. Growing,
        it stops before anything taken - a range of another project or one of its
        own (one it touches is joined after, `join_ranges`), another project's
        weenie, ACE-World's own WCIDs; shrinking, it stops at the last of the
        project's weenies or bands the range would leave outside."""
        project = self.project(name)
        r = project.ranges[index]
        pname, up = project.name, end == "last"
        edge = r.last if up else r.first
        least, most = space_bounds(getattr(self, "space", WCIDS))
        want, said = int(want), ""
        if not least <= want <= most:          # ClothingBase ids: only what the mod adds
            want = max(least, min(most, want))
            said = (f"the numbers end at {want:,}" if getattr(self, "space", WCIDS) != CLOTHING_IDS
                    else f"the mod adds ClothingBase ids from 0x{least:08X} to 0x{most:08X} only")
        if up and want < r.first or not up and want > r.last:
            want = r.first if up else r.last              # never past the other end
        grows = want > edge if up else want < edge
        if grows:
            near, why = want, said
            for p in self.projects:
                for i, q in enumerate(p.ranges):
                    if p is project and i == index:
                        continue
                    if up and q.last > r.last and q.first <= near:
                        at = max(q.first, r.last + 1)
                        if at <= near:
                            near, why = at - 1, f"{p.name}'s range {q.text()} " + (
                                "begins" if at == q.first else "holds") + f" {at:,}"
                    elif not up and q.first < r.first and q.last >= near:
                        at = min(q.last, r.first - 1)
                        if at >= near:
                            near, why = at + 1, f"{p.name}'s range {q.text()} " + (
                                "ends" if at == q.last else "holds") + f" {at:,}"
            if up:
                walk = self.taken[bisect.bisect_right(self.taken, r.last):bisect.bisect_right(self.taken, near)]
            else:
                walk = reversed(self.taken[bisect.bisect_left(self.taken, near):bisect.bisect_left(self.taken, r.first)])
            for w in walk:
                other = next((i for i in self.by_wcid[w] if i.project != pname), None)
                if other is not None:
                    near, why = (w - 1 if up else w + 1), (f"{w:,} {other.found.name or other.found.class_name}, "
                                                            f"a weenie of {other.project}")
                    break
            stock = self._stock_sorted()
            at = (bisect.bisect_right(stock, r.last) if up else bisect.bisect_left(stock, r.first) - 1)
            if 0 <= at < len(stock) and (stock[at] <= near if up else stock[at] >= near):
                w = stock[at]
                near, why = (w - 1 if up else w + 1), (
                    f"{number_text(CLOTHING_IDS, w)} is one of ACE's own ClothingBase ids"
                    if getattr(self, "space", WCIDS) == CLOTHING_IDS else f"{w:,} is ACE's own WCID ({self.stock[w]})")
            return near, why
        # shrinking: never past the last weenie or band the range would leave outside
        rest = [q for i, q in enumerate(project.ranges) if i != index]
        near, why = want, ""
        lo, hi = (want + 1, r.last) if up else (r.first, want - 1)
        mine = [i.found.wcid for i in self.by_project.get(pname, ())
                if lo <= i.found.wcid <= hi and not any(i.found.wcid in q for q in rest)]
        if mine:
            w = max(mine) if up else min(mine)
            item = next(i for i in self.by_project[pname] if i.found.wcid == w)
            near, why = w, f"{w:,} {item.found.name or item.found.class_name} would be left outside {pname}'s ranges"
        for b in r.bands:
            if up and b.last > near:
                near, why = b.last, f"its band {b.text()} ends at {b.last:,}"
            elif not up and b.first < near:
                near, why = b.first, f"its band {b.text()} begins at {b.first:,}"
        return near, why

    def _stock_sorted(self):
        if getattr(self, "_stock_list", None) is None:
            self._stock_list = sorted(self.stock)
        return self._stock_list

    def intruders(self, name, first, last):
        """[(Item, Range or None)]: the weenies of *other* projects whose WCID lies
        in first..last, each with the range of its own project it falls in (None:
        outside its own project's ranges). What a range given to `name` walks into."""
        pname = self.project(name).name
        own = {p.name: p for p in self.projects}
        out = []
        for w in self.taken[bisect.bisect_left(self.taken, first):bisect.bisect_right(self.taken, last)]:
            for i in self.by_wcid[w]:
                if i.project != pname:
                    out.append((i, own[i.project].range_of(w)))
        return out

    def all_ranges(self):
        """Every range of every project in number order, with the gaps between
        them: [("range", project, Range, taken)] and [("free", first, last)].
        `taken` counts the numbers in the range some file has, in any project."""
        every = sorted(((r.first, r.last, p.name, r) for p in self.projects for r in p.ranges),
                       key=lambda t: t[:3])
        out, top = [], None
        for first, last, pname, r in every:
            if top is not None and first > top + 1:
                out.append(("free", top + 1, first - 1))
            used = bisect.bisect_right(self.taken, last) - bisect.bisect_left(self.taken, first)
            out.append(("range", pname, r, used))
            top = last if top is None else max(top, last)
        return out

    def tree(self, name):
        """The project's folders as a tree, from the scans in hand (no disk):
        [(assigned folder, files in and below it, [(subfolder, files in and below
        it)])], a subfolder being relative with "/" between its parts. A file is any
        `.sql` the scan read - a weenie, or a quest, event, landblock, recipe or
        treasure file. Every subfolder the scan saw is there,
        empty or not, but for those of an assigned folder nested inside (they are
        that folder's)."""
        project = self.project(name)
        counts = {}
        files = [(i.folder, i.found.path) for i in self.listed(project.name)]
        files += [(o.folder, o.other.path) for o in self.others if o.project == project.name]
        for folder, path in files:
            root = folder.rstrip("/" + os.sep)
            rel = os.path.dirname(path)[len(root) + 1:].replace(os.sep, "/")
            counts[(folder, rel)] = counts.get((folder, rel), 0) + 1
        out = []
        for folder in project.folders:
            scan = self.scans.get(norm(folder))
            if scan is None or not scan.exists:
                out.append((folder, 0, []))
                continue
            inner = [d[len(norm(folder).rstrip(os.sep)) + 1:].replace(os.sep, "/")
                     for d in self._deeper.get(norm(folder), ())]
            below, total = {d: 0 for d in scan.dirs}, 0
            for (f, rel), n in counts.items():
                if f != folder:
                    continue
                total += n
                while rel:
                    below[rel] = below.get(rel, 0) + n
                    rel = rel.rpartition("/")[0]
            subs = [(d, n) for d, n in sorted(below.items())
                    if not any(_ref_match(d) == x or _ref_match(d).startswith(x + "/") for x in inner)]
            out.append((folder, total, subs))
        return out

    def overlapping_ranges(self):
        """[(project, Range, project, Range)] for each pair of ranges that share a
        number - within one project or between two."""
        every = [(p.name, r) for p in self.projects for r in p.ranges]
        return [(a[0], a[1], b[0], b[1])
                for i, a in enumerate(every) for b in every[i + 1:] if a[1].overlaps(b[1])]

    def stock_name(self, wcid):
        """The name of the stock weenie with this WCID, or None: ACE-World's own
        numbers, shipped with the toolkit, are taken whatever folders are assigned."""
        return self.stock.get(wcid)

    def _first_free(self, project, r, taken=(), skip=()):
        """The lowest WCID in `r` (a range of `project`, or a band of one) that is
        free to use: no file in any assigned folder has it, no project's plan holds
        it (`planned`), no stock weenie has it, no number in `taken` (what the caller has in hand that no scan has
        read), and it is not inside a range of another project (reserved, used
        yet or not) nor inside one of the bands in `skip`, and ACE's recipes do not read
        it as a stock dye or tinkering item (`recipe_alias`)."""
        others = [o for p in self.projects if p.name != project.name for o in p.ranges]
        others += list(skip)
        c = r.first
        while c <= r.last:
            held = next((o for o in others if c in o), None)
            if held is not None:
                c = held.last + 1          # past the whole of the other project's range
            elif c in self.by_wcid or c in self.stock or c in taken or c in self.ref_wcids():
                c += 1
            elif c in self.planned:            # a project's plan holds it: no file yet
                c += 1
            elif recipe_alias(c) is not None:      # ACE's recipes read it as a stock item
                c += 1
            else:
                return c
        return None

    def ref_wcids(self):
        """The WCIDs of the reference weenies of every project: they raise no problem and
        count nowhere, but "next free" passes them by. """
        if self._ref_wcids is None:
            self._ref_wcids = frozenset(i.found.wcid for v in self.refs.values() for i in v)
        return self._ref_wcids

    def next_free(self, name, taken=(), kind=None):
        """The lowest WCID inside the project's ranges that is free to use (see
        `_first_free`): a gap left by a deleted weenie is found before the end
        is. None if full. `taken` is a set of numbers the caller knows are used
        that no scan has read (a panel's open list).

        With a `kind` (one of KINDS, or a band's own name) and a band of that
        kind in the project: the lowest free number of those bands, then of the
        ranges' unassigned numbers, never another kind's band. A project with no
        band of the kind answers as if none were named, but a lever with no
        Levers band takes a Controllers band's number (module docstring).

        `kind` may also be a list of kinds, the first that has a band winning:
        a new placeholder asks for (Placeholders, Creatures) - the Placeholders
        band where the project has one, else the band of what it stands in for."""
        project = self.project(name)
        ranges = sorted(project.ranges, key=lambda r: (r.first, r.last))
        if kind:
            have = {b.kind.casefold() for r in ranges for b in r.bands}
            want = None
            for k in ((kind,) if isinstance(kind, str) else tuple(kind)):
                k = kind_name(k).casefold()
                if k == LEVERS.casefold() and k not in have:
                    k = CONTROLS.casefold()
                if k in have:
                    want = k
                    break
            if want is not None:
                for r in ranges:
                    for b in r.bands:
                        if b.kind.casefold() == want:
                            c = self._first_free(project, b, taken)
                            if c is not None:
                                return c
                for r in ranges:
                    c = self._first_free(project, r, taken, skip=r.bands)
                    if c is not None:
                        return c
                return None
        for r in ranges:
            c = self._first_free(project, r, taken)
            if c is not None:
                return c
        return None

    # ---- bands ------------------------------------------------------------------
    def place(self, name, wcid):
        """(index of the project's range holding the WCID, the Range, its Band or
        None), or None when the WCID is outside every range of the project."""
        for i, r in enumerate(self.project(name).ranges):
            if wcid in r:
                return i, r, r.band_of(wcid)
        return None

    def band_word(self, item):
        """The Weenies table's Band column for one weenie: the band's kind, with
        "(it is a Creature)" when the weenie is of another kind; "unassigned" in
        a range that has bands but in none of them; "outside ranges"; nothing in
        a range with no bands, for a reference file, for a project without
        ranges, or for a stock weenie replaced on purpose."""
        if item.reference:
            return ""
        project = self.project(item.project)
        if not project.ranges:
            return ""
        at = self.place(project.name, item.found.wcid)
        if at is None:
            return "" if self.replaces_stock(item) else OUTSIDE_RANGES
        band = at[2]
        if band is None:
            return UNASSIGNED if at[1].bands else ""
        f = item.found
        if other_kind(band.kind, f.fits, has_levers_band(project)):
            return f"{shown(band.kind)} (it is {f.one})"
        if band.kind == PLACEHOLDERS and self.filled(item):
            return f"{shown(band.kind)} ({FILLED_WORD})"
        if band.kind == PLACEHOLDERS and f.finer == "placeholder":
            return shown(band.kind)
        return f"{shown(band.kind)} ({f.finer})" if f.finer else shown(band.kind)

    def band_fill(self, name):
        """[(Fill, [BandFill])] for each of the project's ranges, in the order
        they were given: the range, then its bands in number order and, when
        the bands leave some of it over, its unassigned numbers last. A range
        with no bands has an empty list."""
        project = self.project(name)
        mine = self.by_project[project.name]
        levers = has_levers_band(project)
        out = []
        for fill in self.fill(project.name):
            r, rows, in_bands, size_bands, held_bands = fill.range, [], 0, 0, 0
            for b in r.bands:
                held = self._planned_in(b.first, b.last)
                used = bisect.bisect_right(self.taken, b.last) - bisect.bisect_left(self.taken, b.first) + held
                odd = sum(1 for i in mine if i.found.wcid in b and other_kind(b.kind, i.found.fits, levers))
                rows.append(BandFill(r, b, b.size, used, odd, self._first_free(project, b), held))
                in_bands += used
                held_bands += held
                size_bands += b.size
            if r.bands and size_bands < r.size:
                rows.append(BandFill(r, None, r.size - size_bands, fill.used - in_bands, 0,
                                     self._first_free(project, r, skip=r.bands)))
                rows[-1].planned = fill.planned - held_bands
            out.append((fill, rows))
        return out

    def holding(self, name, first, last, kind):
        """(the project's own weenies with a WCID in first..last, how many of them
        are of another kind than `kind`): what a band drawn there would hold."""
        project = self.project(name)
        mine = [i for i in self.by_project[project.name] if first <= i.found.wcid <= last]
        levers = has_levers_band(project)
        return len(mine), sum(1 for i in mine if other_kind(kind_name(kind), i.found.fits, levers))

    def range_table(self):
        """[RangeRow]: every project in the registry's order, each range (in number
        order) followed by its bands and its unassigned numbers; then the free
        stretches between all the ranges, in number order."""
        out = []
        for p in self.projects:
            rows = sorted(enumerate(self.band_fill(p.name)), key=lambda t: (t[1][0].range.first,
                                                                            t[1][0].range.last))
            for index, (fill, bands) in rows:
                r = fill.range
                out.append(RangeRow("range", p.name, index, None, r.note, "", r.first, r.last, fill.used,
                                    fill.size, "full" if fill.next_free is None else fill.next_free,
                                    None, r.colour))
                for bf in bands:
                    b = bf.band
                    out.append(RangeRow(
                        "band" if b is not None else UNASSIGNED, p.name, index,
                        r.bands.index(b) if b is not None else None, b.note if b is not None else "",
                        bf.kind if b is not None else "", b.first if b is not None else None,
                        b.last if b is not None else None, bf.used, bf.size,
                        "full" if bf.next_free is None else bf.next_free,
                        bf.other_kind if b is not None else None))
        out += [RangeRow("free", first=row[1], last=row[2], size=row[2] - row[1] + 1)
                for row in self.all_ranges() if row[0] == "free"]
        return out

    def ranges_line(self, name):
        """The project's ranges in one short line, each "900000-900999 Bosses:
        Creatures 37/200 · Items 12/300 · free 451" (taken/size a band, then the
        numbers of the range no file takes)."""
        project = self.project(name)
        if not project.ranges:
            return (f"{project.name} has no WCID ranges yet: new weenies take their numbers from a range. "
                    "Add a range… under Ranges on the Project tab gives it one, and a project can have several.")
        out = []
        for fill, bands in self.band_fill(project.name):
            r = fill.range
            parts = ([f"{shown(bf.band.kind)} {bf.used:,}/{bf.size:,}" for bf in bands if bf.band is not None]
                     or [f"{fill.used:,}/{fill.size:,}"])
            out.append(f"{r.first}-{r.last}" + (f" {r.note}" if r.note else "") + ": "
                       + " · ".join(parts + [f"free {fill.size - fill.used:,}"]))
        return f"{project.name}: " + ";  ".join(out)

    def next_free_said(self, name, taken=(), kind=None):
        """(next free WCID or None, a sentence saying where it came from): which band
        or range it is the next free number of, and so when that kind's band is full
        or a range is broken (a tester's note 14: "Next free Items WCID in augs" read
        as a label whose number was missing - "makes me think i should be seeing like
        15000001"). Kinds and numbers as `next_free`."""
        project = self.project(name)
        if not project.ranges:
            return None, f"Project {project.name} has no WCID ranges"
        what = shown(kind_name(kind)) if isinstance(kind, str) and kind else ""
        n = self.next_free(project.name, taken, kind)
        broken = [r for r in project.ranges if r.first > r.last]
        tail = "".join(f" The range {r.first:,} to {r.last:,} ends below its start and holds no number "
                       "(Problems lists it)." for r in broken)
        bands = [b for r in project.ranges for b in r.bands
                 if what and b.kind.casefold() == kind_name(kind).casefold()]
        full = "".join(f" The {shown(b.kind)} band ({b.first:,} to {b.last:,}) is full." for b in bands)
        if n is None:
            return None, f"Project {project.name} has no free WCID left{f' for {what}' if what else ''}.{tail}"
        at = self.place(project.name, n)
        r, band = (at[1], at[2]) if at else (None, None)
        of = project.name + ("'" if project.name.endswith("s") else "'s")
        none_of = (f" The project has no {what} band, so this is its lowest free number."
                   if what and not bands and any(r2.bands for r2 in project.ranges) else "")
        if band is not None:
            said = (f"{n:,} is the next free WCID in {of} {shown(band.kind)} band "
                    f"({band.first:,} to {band.last:,}).{none_of}")
        else:
            where = f"range {r.first:,} to {r.last:,}" if r is not None else "ranges"
            said = (f"{full.strip()} " if bands else "") + f"{n:,} is the next free WCID in {of} {where}" \
                + (", outside its bands." if bands else ".") + none_of
        return n, said + tail

    def next_free_lines(self, name, taken=()):
        """What "Next free" says for a project: its next free number, then each
        band kind's ("Creatures: 900037")."""
        project = self.project(name)
        if not project.ranges:
            return [f"{project.name} has no WCID ranges yet."]
        def said(n):
            return "none left" if n is None else str(n)
        out = [f"Next free in {project.name}: {said(self.next_free(project.name, taken))}"]
        kinds = []
        for r in sorted(project.ranges, key=lambda r: (r.first, r.last)):
            kinds += [b.kind for b in r.bands if b.kind not in kinds]
        out += [f"{k}: {said(self.next_free(project.name, taken, k))}" for k in kinds]
        return out

    def kind_notes(self):
        """Worth a word and not a fault, as [Problem]: a weenie of one kind in
        another kind's band."""
        out = []
        for p in self.projects:
            if not any(r.bands for r in p.ranges):
                continue
            levers = has_levers_band(p)
            for i in sorted(self.by_project[p.name], key=lambda i: (i.found.wcid, i.found.path)):
                at = self.place(p.name, i.found.wcid)
                if at is not None and at[2] is not None and other_kind(at[2].kind, i.found.fits, levers):
                    out.append(Problem(KIND_NOTE, p.name,
                                       f"WCID {i.found.wcid} {i.found.name or i.found.class_name} is "
                                       f"{i.found.one} in the band {at[2].text()} of \"{p.name}\".",
                                       [i.found.path]))
        return out

    def filled(self, item):
        """Whether a weenie labelled Placeholder is no longer the stub the
        encounter builder wrote (`core.encounter.stubs.filled_in`, read only):
        saved over or edited. One the record never held - labelled by hand -
        is not filled in. The record and the files are read once a survey, and
        only for weenies so labelled."""
        if self._filled is None:
            from .encounter.stubs import filled_in, recorded
            rec = recorded()
            self._filled = {norm(i.found.path) for i in self.items
                            if i.found.kind == PLACEHOLDERS and filled_in(i.found.path, rec)}
        return norm(item.found.path) in self._filled

    def filled_notes(self):
        """Worth a word and not a fault, as [Problem]: a weenie that still says
        Template "Placeholder" though its file is no longer the stub (`filled`).
        The label changes nothing the server does (module docstring), and the
        row is his to change or remove: the toolkit never does."""
        out = []
        for p in self.projects:
            for i in sorted(self.by_project[p.name], key=lambda i: (i.found.wcid, i.found.path)):
                if not self.filled(i):
                    continue
                f = i.found
                text = (f"{f.wcid} {f.name or f.class_name} still says Template \"Placeholder\" but has been "
                        f"filled in: change or remove the Template row.")
                at = self.place(p.name, f.wcid) if p.ranges else None
                if at is not None and at[2] is not None and at[2].kind == PLACEHOLDERS:
                    text += f" It is in the band {at[2].text()} of \"{p.name}\": {FILLED_WORD}."
                out.append(Problem(FILLED_NOTE, p.name, text, [f.path]))
        return out

    def stock_clashes(self, name):
        """The project's weenies that carry a stock weenie's number under
        another name: [(Item, the stock name)]. One with the stock weenie's own
        name is a deliberate replacement of it, and is not listed."""
        out = []
        for i in self.by_project[self.project(name).name]:
            was = self.stock.get(i.found.wcid)
            if was is not None and not self.replaces_stock(i):
                out.append((i, was))
        return sorted(out, key=lambda t: (t[0].found.wcid, t[0].found.path))

    def fill(self, name):
        """[Fill] for each of the project's ranges, in the order they were given."""
        project = self.project(name)
        mine = self._of_project[project.name]
        out = []
        for r in project.ranges:
            lo = bisect.bisect_left(self.taken, r.first)
            hi = bisect.bisect_right(self.taken, r.last)
            inside = self.taken[lo:hi]
            lo = bisect.bisect_left(self.planned_sorted, r.first)
            held = self.planned_sorted[lo:bisect.bisect_right(self.planned_sorted, r.last)]
            theirs = sum(1 for w in held if self.planned[w][0] != project.name)
            out.append(Fill(r, r.size, len(inside) + len(held),
                            theirs + sum(1 for w in inside if w not in mine), self._first_free(project, r)))
            out[-1].planned = len(held)
        return out

    def _planned_in(self, first, last):
        """How many planned WCIDs no file has yet lie in first..last."""
        return (bisect.bisect_right(self.planned_sorted, last)
                - bisect.bisect_left(self.planned_sorted, first))

    def unread_files(self, name=None):
        """.sql files in the project's folders (all projects when no name) with
        nothing readable in them: empty, unreadable or too large. An event, a
        quest or any other SQL is not one of them; nor is a reference file."""
        want = None if name is None else self.project(name).name
        return [o.other.path for o in self.others
                if o.other.kind in psql.BROKEN and not o.reference
                and (want is None or o.project == want)]

    # ---- events, quests, recipes and treasure tables ---------------------------
    def rows(self, kind):
        """[(row, OtherItem)] of one kind (`projectsql.EVENT`, `QUEST`, `RECIPE`,
        `TREASURE`) over every project, reference files included (their OtherItem
        says so). The row is as `projectsql.Other` documents it."""
        return [(r, o) for o in self.others for r in o.other.of(kind)]

    @staticmethod
    def _key(kind, row):
        if kind in (psql.EVENT, psql.QUEST):
            return row[0].casefold()               # see projectsql: names differing in case are one
        if kind == psql.RECIPE:
            return None if row[3] else row[0]      # a file that only deletes defines nothing
        if len(row) > 3 and row[3]:
            return None                            # a treasure file that only deletes: likewise
        return (row[0], row[1])                    # wielded 5 and death 5 are different tables

    def id_clashes(self, kind):
        """[(what it is called, [OtherItem])] for each event name, quest name,
        recipe id or treasure table that more than one file defines. Reference
        files are not counted."""
        seen = {}
        for row, o in self.rows(kind):
            key = self._key(kind, row)
            if key is not None and not o.reference:
                seen.setdefault(key, (row, []))[1].append(o)
        said = {psql.EVENT: lambda r: f"The event {r[0]}", psql.QUEST: lambda r: f"The quest {r[0]}",
                psql.RECIPE: lambda r: f"Recipe {r[0]}",
                psql.TREASURE: lambda r: f"The {r[0]} treasure table {r[1]}"}[kind]
        return [(said(row), items) for _k, (row, items) in sorted(seen.items(), key=lambda t: str(t[0]))
                if len({norm(o.other.path) for o in items}) > 1]

    def _stock_table_rows(self):
        return [(o, row[0], row[1]) for row, o in self.rows(psql.TREASURE)
                if not o.reference and not row[3:4] == [True]
                and row[1] in self.stock_treasure.get(row[0], ())]

    def is_meant(self, o, kind, ttype):
        """Whether the project marked this stock treasure table in this file as
        edited on purpose (`Registry.mark_meant`)."""
        p = self.project(o.project)
        if not p.meant:
            return False
        key = (kind, ttype, _ref_match(ref_key(o.folder, o.other.path)))
        return any((m[0], m[1], _ref_match(m[2])) == key for m in p.meant)

    def stock_tables(self):
        """[(OtherItem, kind, treasure_Type)] for each treasure table in the
        projects whose type is one ACE-World ships, and which its project has not
        marked as edited on purpose (`meant_tables` has those). Only the types are
        shipped with the toolkit (300 wielded, 275 death), so only they can be told."""
        return [t for t in self._stock_table_rows() if not self.is_meant(*t)]

    def meant_tables(self):
        """[(OtherItem, kind, treasure_Type)]: the stock treasure tables marked as
        edited on purpose. Not a problem; the Treasure page notes them."""
        return [t for t in self._stock_table_rows() if self.is_meant(*t)]

    # ---- recipe ids ---------------------------------------------------------
    def recipe_ids(self):
        """Every recipe id taken: by a project's file (reference files aside; a
        file that only deletes a recipe takes its id too) or by base ACE."""
        used = {r[0] for r, o in self.rows(psql.RECIPE) if not o.reference and r[0] is not None}
        return used | self.stock_recipes

    def recipe_range_of(self, rid):
        """[(project name, Range)] for every recipe id range holding the id."""
        return [(p.name, r) for p in self.projects for r in p.recipe_ranges if rid in r]

    def recipe_intruders(self):
        """[(recipe id, OtherItem, project name, Range)]: a project's recipe whose
        id lies in another project's recipe id range."""
        out = []
        for row, o in self.rows(psql.RECIPE):
            if o.reference or row[0] is None:
                continue
            for pname, r in self.recipe_range_of(row[0]):
                if pname != o.project:
                    out.append((row[0], o, pname, r))
        return out

    def recipe_outside(self):
        """[(recipe id, OtherItem)]: a recipe of a project that has recipe id
        ranges, outside all of them. A note, not a problem: the ranges are his
        own marking-out."""
        have = {p.name: p.recipe_ranges for p in self.projects}
        return [(row[0], o) for row, o in self.rows(psql.RECIPE)
                if not o.reference and row[0] is not None and not row[3] and have.get(o.project)
                and not any(row[0] in r for r in have[o.project])]

    def overlapping_recipe_ranges(self):
        every = [(p.name, r) for p in self.projects for r in p.recipe_ranges]
        return [(a[0], a[1], b[0], b[1])
                for j, a in enumerate(every) for b in every[j + 1:] if a[1].overlaps(b[1])]

    def next_recipe_id(self, name, taken=()):
        """The lowest recipe id in the project's recipe id ranges that no project's
        file and no base ACE recipe has, and that is not inside another project's
        recipe id range. None when the project has no recipe id ranges, or they
        are full. `taken` is ids the caller knows are used that no scan has read
        (a panel's open folder, the stock library). An id ACE's own code loads by number
        (`recipe_hardcoded`) is passed over as well."""
        project = self.project(name)
        used = self.recipe_ids() | set(taken)
        others = [r for p in self.projects if p.name != project.name for r in p.recipe_ranges]
        for r in sorted(project.recipe_ranges, key=lambda r: (r.first, r.last)):
            c = r.first
            while c <= r.last:
                held = next((r2 for r2 in others if c in r2), None)
                if held is not None:
                    c = held.last + 1
                elif c in used or recipe_hardcoded(c):
                    c += 1
                else:
                    return c
        return None

    # ---- wielded treasure types ---------------------------------------------------
    def treasure_ids(self):
        """Every wielded treasure type taken: by a project's file (reference files
        aside; a file that only deletes the table takes its type too, his) or by
        the shipped table of ACE-World's, or a death type of ACE's (shadowing:, "R4 yes")."""
        used = {r[1] for r, o in self.rows(psql.TREASURE) if not o.reference and r[0] == "wielded"}
        return used | set(self.stock_treasure.get("wielded", ())) | set(self.stock_treasure.get("death", ()))

    def death_ids(self):
        """Every death treasure type a project's file holds (reference files aside).
        Death types have no ranges: ACE's own are the caller's to add."""
        return {r[1] for r, o in self.rows(psql.TREASURE) if not o.reference and r[0] == "death"}

    def treasure_range_of(self, ttype):
        """[(project name, Range)] for every treasure type range holding the type."""
        return [(p.name, r) for p in self.projects for r in p.treasure_ranges if ttype in r]

    def treasure_intruders(self):
        """[(treasure type, OtherItem, project name, Range)]: a project's wielded
        table whose type lies in another project's treasure range."""
        out = []
        for row, o in self.rows(psql.TREASURE):
            if o.reference or row[0] != "wielded" or row[3:4] == [True]:
                continue                           # a file that only deletes defines no table
            for pname, r in self.treasure_range_of(row[1]):
                if pname != o.project:
                    out.append((row[1], o, pname, r))
        return out

    def treasure_outside(self):
        """[(treasure type, OtherItem)]: a wielded table of a project that has
        treasure ranges, outside all of them. A note: the ranges are his own."""
        have = {p.name: p.treasure_ranges for p in self.projects}
        return [(row[1], o) for row, o in self.rows(psql.TREASURE)
                if not o.reference and row[0] == "wielded" and row[3:4] != [True]
                and have.get(o.project) and not any(row[1] in r for r in have[o.project])]

    def overlapping_treasure_ranges(self):
        every = [(p.name, r) for p in self.projects for r in p.treasure_ranges]
        return [(a[0], a[1], b[0], b[1])
                for j, a in enumerate(every) for b in every[j + 1:] if a[1].overlaps(b[1])]

    def _first_treasure(self, span, used, others):
        c = span.first
        while c <= span.last:
            held = next((r for r in others if c in r), None)
            if held is not None:
                c = held.last + 1
            elif c in used:
                c += 1
            else:
                return c
        return None

    def next_treasure_id(self, name, taken=(), band=None):
        """The lowest wielded treasure type in the project's treasure ranges that
        no project's file and no shipped table has, and that is not inside another
        project's treasure range; with `band` (a band's name, case ignored), the
        lowest in the bands of that name alone. None when there is no such range
        or band, or it is full. `taken` is types the caller has in hand that no
        scan has read."""
        project = self.project(name)
        used = self.treasure_ids() | set(taken)
        others = [r for p in self.projects if p.name != project.name for r in p.treasure_ranges]
        spans = sorted(project.treasure_ranges, key=lambda r: (r.first, r.last))
        if band is not None:
            want = " ".join(str(band).split()).casefold()
            spans = [b for r in spans for b in r.bands if b.kind.casefold() == want]
        for span in spans:
            c = self._first_treasure(span, used, others)
            if c is not None:
                return c
        return None

    def next_treasure_lines(self, name, taken=()):
        """The Treasure page's answer, a line each: the project's next free
        wielded treasure type, then each band's."""
        project = self.project(name)

        def said(n):
            return "none free" if n is None else f"{n}"
        out = [f"Next free wielded treasure type: {said(self.next_treasure_id(project.name, taken))}"]
        names = []
        for r in sorted(project.treasure_ranges, key=lambda r: (r.first, r.last)):
            names += [b.kind for b in r.bands if b.kind not in names]
        out += [f"{n}: {said(self.next_treasure_id(project.name, taken, n))}" for n in names]
        return out

    def next_id(self, what):
        """One past the highest id in use, for `what` in "recipe", "wielded" and
        "death": over the projects' files (reference files aside) and the stock
        ones - the treasure types shipped, and base ACE's recipe ids once read
        (`stock_recipes`)."""
        if what == "recipe":
            used = list(self.recipe_ids())
        else:
            used = [r[1] for r, o in self.rows(psql.TREASURE) if not o.reference and r[0] == what]
            used += list(self.stock_treasure.get(what, ()))
        return max(used) + 1 if used else 1

    def other_counts(self):
        """{kind: files} of the SQL that is neither a weenie nor listed on a page of
        its own (landblock instances, spells, ...): counted, never a problem."""
        out = {}
        for o in self.others:
            k = o.other.kind
            if k not in psql.LISTED and k not in psql.BROKEN:
                out[k] = out.get(k, 0) + 1
        return out

    def notes(self):
        """Worth a word and not a fault, as [Problem]: an event or quest whose name
        has a space (CamelCase server strings are the
        toolkit's own convention (CLAUDE.md), not a rule of ACE's; an underscore in a
        quest's or an event's name is no fault) - the prefix of a server's mod's account-wide
        quest written in another case is noted (`projectsql.account_note`) -
        then each placeholder filled in that still says so (`filled_notes`),
        then each weenie of one kind in another kind's band (`kind_notes`)."""
        out = []
        for kind, word in ((psql.EVENT, "event"), (psql.QUEST, "quest")):
            for row, o in self.rows(kind):
                if o.reference:
                    continue
                why = psql.camel_note(row[0])
                if why:
                    out.append(Problem(NAME_NOTE, o.project, f"The {word} name \"{row[0]}\" has {why}.",
                                       [o.other.path]))
                case = psql.account_note(row[0]) if kind == psql.QUEST else ""
                if case:
                    out.append(Problem(ACCOUNT_NOTE, o.project, f"The quest name \"{row[0]}\" {case}.",
                                       [o.other.path]))
        for rid, o in self.recipe_outside():
            out.append(Problem(RECIPE_NOTE, o.project, f"Recipe {rid} in {o.other.path} is outside "
                               f"every recipe id range of \"{o.project}\".", [o.other.path]))
        for ttype, o in self.treasure_outside():
            out.append(Problem(TREASURE_NOTE, o.project, f"The wielded treasure table {ttype} in "
                               f"{o.other.path} is outside every treasure range of \"{o.project}\".",
                               [o.other.path]))
        return out + self.filled_notes() + self.kind_notes()

    def problems(self):
        """Everything worth a look, as [Problem], in a fixed order. Nothing is fixed."""
        out = []
        for pname, folder in self.missing:
            out.append(Problem(NO_FOLDER, pname, f"{folder} is assigned but is not on disk.",
                               [folder]))
        for w, items in self.duplicates():
            names = "; ".join(f"{i.found.path} ({i.project})" for i in items)
            out.append(Problem(DUPLICATE, items[0].project,
                               f"WCID {w} is defined by {len(items)} files: {names}. "
                               "The one the server loads last replaces the others.",
                               [i.found.path for i in items]))
        for n, items in self.name_clashes():
            names = "; ".join(f"{i.found.path} (WCID {i.found.wcid})" for i in items)
            out.append(Problem(CLASS_NAME, items[0].project,
                               f"The class name {n} is used by files with different WCIDs: "
                               f"{names}. ACE keeps class names unique.",
                               [i.found.path for i in items]))
        for p in self.projects:
            for i in self.outside_ranges(p.name):
                held = [f"{r.text()} of \"{pn}\"" for pn, r in self.range_of(i.found.wcid)]
                out.append(Problem(OUTSIDE, p.name,
                                   f"WCID {i.found.wcid} {i.found.name or i.found.class_name} "
                                   f"is in {i.found.path}, outside every range of \"{p.name}\""
                                   + (f" and inside {'; '.join(held)}." if held else "."),
                                   [i.found.path]))
        for p in self.projects:
            for i, was in self.stock_clashes(p.name):
                out.append(Problem(STOCK, p.name,
                                   f"WCID {i.found.wcid} {i.found.name or i.found.class_name} in "
                                   f"{i.found.path} has the number of the stock weenie \"{was}\": "
                                   "on the server it replaces that weenie.", [i.found.path]))
        for p in self.projects:
            out += [Problem(BACKWARDS, p.name, text, []) for text in backwards_in(p)]
        for pa, ra, pb, rb in self.overlapping_ranges():
            out.append(Problem(OVERLAP, pa, f"{ra.text()} of \"{pa}\" overlaps {rb.text()} "
                               f"of \"{pb}\".", []))
        for kind, label, why in (
                (psql.EVENT, EVENT_DUP, "ACE keeps one event a name, whatever its case"),
                (psql.QUEST, QUEST_DUP, "ACE's quest table keeps one row a name"),
                (psql.RECIPE, RECIPE_DUP, "each file begins by deleting that recipe"),
                (psql.TREASURE, TREASURE_DUP, "each file begins by deleting that table")):
            for what, items in self.id_clashes(kind):
                names = "; ".join(f"{o.other.path} ({o.project})" for o in items)
                out.append(Problem(label, items[0].project,
                                   f"{what} is defined by {len(items)} files: {names}. {why[0].upper()}"
                                   f"{why[1:]}: the one the server loads last replaces the others.",
                                   [o.other.path for o in items]))
        for rid, o, pname, r in self.recipe_intruders():
            out.append(Problem(RECIPE_OTHER, o.project,
                               f"Recipe {rid} in {o.other.path} lies in the recipe id range "
                               f"{r.first:,} to {r.last:,} of \"{pname}\".", [o.other.path]))
        for pa, ra, pb, rb in self.overlapping_recipe_ranges():
            out.append(Problem(RECIPE_OVERLAP, pa, f"Recipe ids {ra.first:,} to {ra.last:,} of \"{pa}\" "
                               f"overlap {rb.first:,} to {rb.last:,} of \"{pb}\".", []))
        for ttype, o, pname, r in self.treasure_intruders():
            out.append(Problem(TREASURE_OTHER, o.project,
                               f"The wielded treasure table {ttype} in {o.other.path} lies in the "
                               f"treasure range {r.first:,} to {r.last:,} of \"{pname}\".", [o.other.path]))
        for pa, ra, pb, rb in self.overlapping_treasure_ranges():
            out.append(Problem(TREASURE_OVERLAP, pa, f"Treasure types {ra.first:,} to {ra.last:,} of "
                               f"\"{pa}\" overlap {rb.first:,} to {rb.last:,} of \"{pb}\".", []))
        for o, kind, ttype in self.stock_tables():
            out.append(Problem(STOCK_TABLE, o.project,
                               f"The {kind} treasure table {ttype} in {o.other.path} has the id of "
                               "one of ACE-World's own: on the server it replaces that table.",
                               [o.other.path]))
        for o in self.others:
            if o.reference:
                continue
            if o.other.kind in psql.BROKEN:
                out.append(Problem(EMPTY_FILE, o.project,
                                   f"{o.other.path}: {o.other.why or o.other.kind}.", [o.other.path]))
            elif o.other.why:
                out.append(Problem(BAD_FILE, o.project,
                                   f"{o.other.path} holds `{o.other.table}` rows and could not be "
                                   f"read: {o.other.why}", [o.other.path]))
        return out
