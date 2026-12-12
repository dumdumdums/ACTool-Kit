"""The list of landblocks: which there are, what each is called, and how a find box narrows them. No Qt.

It was the Landblock editor's left list (`panels/placement/pickers.py`, `LandblockModel`, and the worker's
reading of the cell dat); it is here because the Library's Base ACE ▸ Landblocks lists the same landblocks
the same way (step 14 of the window's rebuild, his "your pick" of Dec 5, items 5 and 6), and a panel
imports `core` only.

**A row** is `(landblock, kind, n, text)`: `kind` what it was listed from - a cell dat's own `cells.DUNGEON`
(ACE's HasDungeon: cells and no buildings), `cells.BUILDINGS` or `cells.NO_INFO` (the insides of buildings,
or no LandblockInfo), `BASE_ONLY` (a landblock Base ACE's files place something on: `n` its rows),
`OWN_ONLY` (a project has a file for it: the editor's) or `LAND_ONLY` (a full id typed that has no cells) -
and `text` what the find box looks through: "0x01D9 01d9 <kind> <every name>" (`row_text`).

**Which are listed** (`filter_rows`): the dungeons, Base ACE's and the project's own always; the others
(`BUILDINGS`, `NO_INFO`) only with "Buildings too". The find box's words are one text, whole, looked for
anywhere in a row's text, "0x" left off, so a landblock is found by its id or by any of its names
(`core/dungeonnames.py`). A full id typed (4 hex digits, or 8: a cell's or file's, its top four) is always
offered when the dat knows it, even one the box hides.

**The cell dat's list** (`make_rows`, `dat_rows`): every landblock with cells and its kind, from the dat's
directory and each landblock's LandblockInfo, kept on disk with what it was made from
(`core/placelist.py`). The Landblock editor's worker and the Library's pane read it so.
"""
import re

from core import placelist
from core.dat import cells
from core.dat.container import CELL, DatError, SearchedDat

BASE_ONLY = "Base ACE"         # a landblock listed from base ACE's files: no cell dat read
OWN_ONLY = "project file"      # a landblock listed because the current project has a file for it
LAND_ONLY = "open land"        # a landblock typed in full that has no cells: opened as open ground
FULL_ID = re.compile(r"[0-9a-f]{4}|[0-9a-f]{8}")
ALWAYS = (cells.DUNGEON, BASE_ONLY, OWN_ONLY)       # the kinds listed without "Buildings too"
PROGRESS_EVERY = 200


def row_text(lb, kind, names):
    """What the find box looks through for one landblock: its id both ways, its kind and every name."""
    return f"0x{lb:04X} {lb:04x} {kind} " + " ".join(names.all(lb))


def full_rows(given, names, own=()):
    """[(landblock, kind, n, text)] of `given` ([(landblock, kind, n)]) and, after them, a row for every
    landblock of `own` that `given` lacks."""
    have = {g[0] for g in given}
    return [(lb, kind, n, row_text(lb, kind, names))
            for lb, kind, n in list(given) + [(lb, OWN_ONLY, 0) for lb in sorted(own) if lb not in have]]


def clean(query):
    """The find box's words as they are looked for: trimmed, lower case, "0x" left off."""
    return str(query or "").strip().lower().replace("0x", "")


def filter_rows(all_rows, query, buildings, own=(), land=None):
    """(the rows listed, the landblock a full id typed names or None): `query` as `clean` makes it, `own`
    the landblocks a project has a file for (always listed), `land` the landblocks the cell dat knows (a
    full id of one of them is offered though no row holds it), or None when no dat is read."""
    rows = [r for r in all_rows
            if (buildings or r[1] in ALWAYS or r[0] in own)
            and (not query or query in r[3].lower())]
    exact = None
    if FULL_ID.fullmatch(query):
        # a landblock id typed in full (4 digits, or 8 as a cell or file id: its top four) is always
        # offered when the dat knows it: a landblock with cells that the Buildings box hides, or open
        # land, which no list holds
        lb = int(query[:4], 16)
        exact = lb
        if not any(r[0] == lb for r in rows):
            hit = next((r for r in all_rows if r[0] == lb), None)
            if hit is None and land is not None and lb in land:
                hit = (lb, LAND_ONLY, 0, f"0x{lb:04X}")
            if hit is not None:
                rows.insert(0, hit)
    return rows, exact


def make_rows(cell, stop=lambda: False, progress=None):
    """([(landblock, kind, cells)] in id order, the landblocks the dat knows with ground or cells) from an
    open cell dat: the directory alone, then each landblock's LandblockInfo for its kind. `progress(done,
    total)` every PROGRESS_EVERY landblocks; `stop()` ends it early with what it had."""
    found = cells.landblocks_with_cells(cell)
    land = cells.landblocks_with_land(cell)
    rows = []
    for i, (lb, ids) in enumerate(sorted(found.items())):
        if stop():
            break
        rows.append((lb, cells.kind_of(cell, lb), len(ids)))
        if progress is not None and (i + 1) % PROGRESS_EVERY == 0:
            progress(i + 1, len(found))
    return rows, land


def dat_rows(cell_path, cache_root, stop=lambda: False):
    """[(landblock, kind, cells)] of a cell dat, from the list kept for it when the dat is as it was, else
    made from the dat and kept (`core/placelist.py`); [] when the file is not a cell dat or cannot be read.
    The Library's thread calls it."""
    if not cell_path:
        return []
    key = placelist.key_of(cell_path)
    kept = placelist.load(cache_root, cell_path, key)
    if kept is not None:
        return list(kept.rows)
    try:
        cell = SearchedDat(cell_path, walk=True)
    except (DatError, OSError):
        return []
    try:
        if cell.header.data_set != CELL:
            return []
        rows, land = make_rows(cell, stop)
        if not stop():
            placelist.save(cache_root, cell_path, key, rows, land, cell.ordered)
        return rows
    finally:
        cell.close()
