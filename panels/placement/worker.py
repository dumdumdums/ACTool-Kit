"""The Landblock editor's worker: everything that reads a dat or a folder, on a
thread of its own. It touches no widget; what it finds crosses to the window as
queued signals. The window asks for work through signals of its own, each
connected to one named slot here - queued, since the worker lives on another
thread (a plain call would run on the window's) - and each carrying what its job
needs, so no job reads what the window has since set for the next one.

Both dats are opened here and read only here: `core.dat.container.Dat` keeps one
file handle per thread, so they are never read from the window's thread. The server's
placement check (core/placephysics.py, core/placeworld.py) runs here too: the window
sends every thing of the landblock in the server's order whenever one changes, this
side keeps the last answer (`_last`) and works out again only what the change could
reach, and the answers go back with the plan they were for.
"""
import os
import time

from PySide6.QtCore import QObject, Signal, Slot

from core.counting import counted
from core import baseace, dungeonnames, placeedit, placeguids, placeland, placelist, placement, placeworld
from core.landblock import landblocklist
from core.dat import cells, models, spelltable
from core.dat.container import CELL, PORTAL, Dat, DatError, SearchedDat
from core.dat.footprint import Footprints
from core.weenie.index import Cache, cache_path_for, index_folder

from . import keptdats


class Worker(QObject):
    progress = Signal(str, int, int)           # what, done, of how many
    opened = Signal(object)                    # {"cell", "portal", "landblocks", "land", "error"}
    plan_ready = Signal(object)                # a cells.Plan
    footprints_ready = Signal(object)          # {setup id: (outline, height, wire) or None}
    bodies_ready = Signal(object)              # {setup id: its spheres, or None}
    touches_ready = Signal(object)             # {setup id: (its touch shape, False or None; its parts' own physics shape)}
    weenies_ready = Signal(object)             # (facts, Reading of their generator rows, said, wanted)
    checked = Signal(object)                   # (plan, {key: (pose, Verdict)}, seconds, worked)
    names_ready = Signal(object)               # {wcid: name} of every weenie in the folders
    server_ready = Signal(object)              # a placeguids.ServerGuids
    base_ready = Signal(object)                # a placeguids.BaseIndex
    base_file_ready = Signal(object)           # (landblock, a BaseFile, a Reading of its file)
    dungeon_names_ready = Signal(object)       # {landblock: [names]} from the folders' portals
    spells_ready = Signal(object)              # ({spell id: Spell} of the portal dat's spell table, "" or why not)

    def __init__(self, cache_root=None, guid_cache_root=None, base_cache_root=None,
                 list_cache_root=None):
        super().__init__()
        self.cache_root = cache_root
        self.list_cache_root = list_cache_root   # the landblock list, kept (core/placelist.py)
        self.guid_cache_root = guid_cache_root
        self.base_cache_root = base_cache_root
        self.cell_dat = self.portal_dat = None
        self.footprints = None
        self.shapes = None                       # placeworld.Shapes of the portal dat
        self.land_defs = None                    # the region's height table, or why not
        self._last = None                        # the last placeworld.Result
        self.environments = {}
        self.cell_path = self.portal_path = ""
        self.cancel = False
        self._lib_rows = (None, [])              # (library identity, its weenies' rows)
        self._plan = None                        # the last floor plan built
        self._spots = {}                         # {landblock: [spot]} of Base ACE's file, read

    def _stop(self):
        return self.cancel

    def _yield(self):
        """`_stop` between two things of the placement check, letting the window's
        thread have the interpreter first: a generator's rows are hundreds of things,
        and without it an edit made while they were worked out waited for most of them
        (200 rows: 150-200 ms an edit, 10-15 ms without; container)."""
        time.sleep(0)
        return self.cancel

    @Slot(str, str)
    def open_dats(self, cell_path, portal_path):
        self.cell_path, self.portal_path = cell_path, portal_path
        out = {"cell": self.cell_path, "portal": self.portal_path, "landblocks": [],
               "error": ""}
        self.let_go_here()                 # this thread's handles on the dats it held, before letting them go
        self.close()
        # the list kept from the last opening of this same dat, if any: its directory is
        # then searched, not walked (core/placelist.py, SearchedDat)
        key = placelist.key_of(self.cell_path)
        kept = placelist.load(self.list_cache_root, self.cell_path, key)
        cell = portal = None
        try:
            # kept for every landblock tab's worker (keptdats.py): opened here only by the first
            cell = keptdats.take("cell", self.cell_path, lambda p: SearchedDat(
                p, walk=kept is None or not kept.ordered), self)
            if cell.header.data_set != CELL:
                raise DatError(f"{os.path.basename(self.cell_path)} is not a cell dat")
            portal = keptdats.take("portal", self.portal_path, Dat, self)
            if portal.header.data_set != PORTAL:
                raise DatError(f"{os.path.basename(self.portal_path)} is not a portal dat")
        except DatError as err:
            keptdats.give_back(cell, self)
            keptdats.give_back(portal, self)
            out["error"] = str(err)
            self.opened.emit(out)
            return
        self.cell_dat, self.portal_dat = cell, portal
        self.footprints = Footprints(portal)
        self.shapes = placeworld.Shapes(portal.read)
        self.land_defs = placeland.read_heights(portal)
        self._last = None
        self.environments = {}
        if kept is not None:
            out["landblocks"], out["land"] = kept.rows, kept.land
            self.opened.emit(out)
            return
        rows, out["land"] = landblocklist.make_rows(
            cell, lambda: self.cancel, lambda done, total: self.progress.emit("Sorting landblocks", done, total))
        out["landblocks"] = rows
        if not self.cancel:
            placelist.save(self.list_cache_root, self.cell_path, key, rows, out["land"], cell.ordered)
        self.opened.emit(out)

    @Slot(int, object)
    def build_plan(self, lb, spots=()):
        """The landblock's floor plan, with the cells of the spots the window knows of
        (`spots`, its file's instances) and of Base ACE's file for it, if read, worked out
        on it here (`placeedit.warm`), so the window's first layout does not."""
        if self.cell_dat is None:
            return
        plan = cells.build_plan(
            self.cell_dat, self.portal_dat, lb,
            on_progress=lambda d, t: self.progress.emit(f"Reading 0x{lb:04X}'s cells", d, t),
            should_stop=self._yield, environments=self.environments)
        placeedit.mark_shells(plan)        # which levels nothing can stand on
        placeland.attach(plan, self.cell_dat, self.land_defs, self.shapes)   # the open ground, its buildings
        plan.building_outlines = placeland.building_outlines(plan, self._corners)
        placeedit.warm(plan, list(spots) + self._spots.get(lb, []), self._yield)
        self._plan = plan
        self.plan_ready.emit(plan)

    def _corners(self, model):
        """A building model's points [(x, y, z)] for its outline: a 0x01 model's
        vertices, a 0x02 Setup's outline; None when the dat lacks it."""
        blob = self.portal_dat.read(model) if self.portal_dat is not None else None
        if blob is None:
            return None
        try:
            if model >> 24 == models.GFXOBJ:
                return [v[0] for v in models.read_gfxobj(blob).vertices.values()]
            got = self.footprints.of(model) if model >> 24 == models.SETUP else None
        except models.ModelError:
            return None
        return [(x, y, 0.0) for x, y in got[0]] if got else None

    @Slot()
    def read_spells(self):
        """The portal dat's spell table, for the Traps tab's spell lists (`core.traps.offered`):
        read once for the dat open, never on the window's thread."""
        if self.portal_dat is None:
            self.spells_ready.emit(({}, "No portal dat is open."))
            return
        try:
            blob = self.portal_dat.read(spelltable.FILE_ID)
            got = spelltable.read(blob) if blob else {}
        except (DatError, spelltable.SpellTableError) as err:
            self.spells_ready.emit(({}, f"The spell table could not be read: {err}"))
            return
        self.spells_ready.emit((got, "" if got else "Your portal dat holds no spell table."))

    @Slot(object)
    def read_footprints(self, setups):
        if self.footprints is None:
            return
        out, bodies, touches = {}, {}, {}
        for sid in setups:
            if self.cancel:
                break
            out[sid] = self.footprints.of(sid)
            bodies[sid] = self.footprints.body(sid)
            touches[sid] = (self.footprints.touch(sid), self.footprints.own_shape(sid))
        self.touches_ready.emit(touches)
        self.bodies_ready.emit(bodies)
        self.footprints_ready.emit(out)

    @Slot(object, object)
    def check_placement(self, plan, jobs):
        """The server's placement check (core/placeworld.py) for every thing of a
        landblock, in the order the window gives ([placeworld.Job]) - never on the
        window's thread. The last answer is kept, and with the same plan only what a
        change could reach is worked out again. Answered with the plan it was for."""
        start = time.perf_counter()
        if self.shapes is None:
            return
        got = placeworld.check_all(plan, jobs, self.shapes, self._last, self._yield)
        self._last = got
        out = {j.key: (got.poses[j.key] + (j.wcid,), got.verdicts[j.key])
               for j in jobs if j.key in got.verdicts}      # a generator's row: where it was tried
        self.checked.emit((plan, out, time.perf_counter() - start, got.checked))

    def _index(self, folders):
        """[(path, wcid, name)] of every weenie in the folders, from the index; for
        `baseace.LIBRARY`, every weenie of the base ACE library, by its entry table."""
        out = []
        for folder in folders:
            if folder == baseace.LIBRARY and not self.cancel:
                lib = baseace.library()
                if lib is not None:
                    ident = lib.identity()       # 44k entries listed in about 80ms: kept
                    if self._lib_rows[0] != ident:
                        paths = lib.paths(baseace.WEENIES)
                        self._lib_rows = (ident, [
                            (baseace.LibPath(baseace.WEENIES, w, paths[w]), w, name)
                            for w, name in lib.list(baseace.WEENIES)])
                    out += self._lib_rows[1]
                continue
            if self.cancel or not os.path.isdir(folder):
                continue
            cache = None
            if self.cache_root:
                cache = Cache(cache_path_for(folder, self.cache_root))
            rows, _total = index_folder(
                folder, cache=cache, should_stop=self._stop,
                on_batch=lambda _r, d, t, f=folder: self.progress.emit(
                    f"Indexing {os.path.basename(f) or f}", d, t))
            out += rows
        return out

    @Slot(object)
    def read_names(self, folders):
        """For the list of weenies to place: every weenie the folders hold."""
        names = {}
        for _path, wcid, name in self._index(folders):
            names.setdefault(wcid, name)
        self.names_ready.emit(names)

    @Slot(object)
    def read_dungeon_names(self, folders):
        """{landblock: [names]} from the portals in the folders
        (core/dungeonnames.py): the index says which files are portals, and only
        those are read again."""
        portals = dungeonnames.read_portals(folders, self.cache_root, self._stop)
        self.dungeon_names_ready.emit(dungeonnames.rank(portals))

    @Slot(object, object)
    def read_weenies(self, folders, wanted):
        paths = {}
        for path, wcid, _name in self._index(folders):
            paths.setdefault(wcid, []).append(path)
        facts, gens = placement.facts_from_files(paths, wanted)
        missing = len(set(wanted) - set(facts))
        real = [f for f in folders if f != baseace.LIBRARY]
        where = f"{counted(len(real), 'folder')}" + (" and the Base ACE library"
                                             if len(real) != len(folders) else "")
        said = (f"{len(facts):,} of the {len(wanted):,} weenies placed found in {where}"
                + (f"; {missing:,} not found" if missing else ""))
        self.weenies_ready.emit((facts, gens, said, set(wanted)))

    @Slot(object)
    def read_server(self, folders):
        """The GUIDs the server's landblock folders use (core/placeguids.py)."""
        got = placeguids.read_folders(
            folders, self.guid_cache_root, should_stop=self._stop,
            on_progress=lambda d, t: self.progress.emit("Reading the server folders", d, t))
        self.server_ready.emit(got)

    @Slot(object)
    def read_base(self, folders):
        """Which file of base ACE's landblock folders holds each landblock
        (core/placeguids.py, read_base); `[baseace.LIBRARY]` is the base ACE
        library's landblock entries, read from its entry table alone."""
        lib = baseace.library() if list(folders) == [baseace.LIBRARY] else None
        if lib is not None:
            got = placeguids.read_base_library(lib, folders)
        else:
            got = placeguids.read_base(
                folders, self.base_cache_root, should_stop=self._stop,
                on_progress=lambda d, t: self.progress.emit(
                    "Reading Base ACE's landblock folders", d, t))
        self.base_ready.emit(got)

    @Slot(int, object)
    def read_base_file(self, lb, found):
        """One landblock's base file, read as "Load SQL…" reads one; its instances' cells
        worked out on the plan of the landblock, if built (`placeedit.warm`), and kept for
        the plan if it is built after."""
        reading = placement.read_files([found.path])
        self._spots[lb] = [placeedit.origin_of(r) for r in reading.instances]
        if self._plan is not None and self._plan.landblock == lb:
            placeedit.warm(self._plan, self._spots[lb], self._yield)
        self.base_file_ready.emit((lb, found, reading))

    def close(self):
        """The dats given back to the kept ones (`keptdats.py`): closed only when replaced and
        held by no other worker. Called on this worker's thread (a new opening) or on the window's
        once this thread is over (`view.py`'s `shutdown`)."""
        for dat in (self.cell_dat, self.portal_dat):
            keptdats.give_back(dat, self)
        self.cell_dat = self.portal_dat = self.footprints = None

    @Slot()
    def let_go_here(self):
        """This thread's own file handles on the kept dats shut, run on this thread as it ends
        (`view.py` connects it to the thread's `finished`): the dats stay open for other tabs, and
        a thread gone leaves no handle (Windows' handle ceiling)."""
        for dat in (self.cell_dat, self.portal_dat):
            if dat is not None:
                dat.let_go_here()
