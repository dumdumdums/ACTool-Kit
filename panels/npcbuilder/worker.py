"""The NPC Builder's reading, on a thread of its own: character creation and the
palettes it names (`core.npc.catalogue`), the pictures of the face's grids - each
eye, nose and mouth strip's texture in the face's colours, and each hair style as a
small 3D scene (`core.npc.strip_rgba`, `head_request`), and each race's head or body for its
button in the race strip (`RACES`, the same way) - from a core.dat.scenes.Builder
opened on the portal dat, and the stock NPCs and every wearable item of the base ACE
library (`core.npc.stock_record`, `core.npcclothes.wearable_of`), in one pass over it. The big 3D view has its own worker (core.look3d's).
For "Any palette" it lists every palette id in the dat with the catalogue (ids
alone, core.dat.palettelist) and reads palettes only when asked, a screenful at a
time as the grid's rows come into view (`palettes`): each a strip across the
part's (or piece's) colours and its swatch colour, never kept here; for a split
band's cards, a palette's every colour across the band (`full`). For a split piece's colour as a
palette set, every set in the dat (`sets`): each across the piece's colours at the
Shade, with its members - read once a dat, as the Appearance editor's worker reads them.
For a Gear Knight's plating (core.npcplating): its Setup's plating parts read with the
catalogue, every SurfaceTexture's id listed with it, and the textures in view on the
Plating step drawn in the face's colours when asked (`textures`): its body styles, its
parts and the "Any texture" grid are all shown as those textures, never as 3D scenes.

Nothing is decoded on the window thread: a head's scene is built here and only drawn
there (core.view3d.Thumbnailer, which must run where GL is). Each answer carries the
number of the question it answers and this worker itself; the panel drops an answer
that is not to its newest question from its current worker (CLAUDE.md, Traps: a stopped
worker's late answers), and a question older than the newest one asked is skipped here
before any work (`newest`, set from the window thread).
"""
from PySide6.QtCore import QObject, Signal, Slot

from core import npc, npcanekshay, npcclothes, npcpics, npcplating
from core.dat import dress, palettelist
from core.dat.chargen import FILE_ID as CHARGEN, CharGenError, read as read_chargen
from core.dat.container import DatError
from core.dat.scenes import Builder
from core.enums._generated import ENUMS


RACES = "races"                   # the kind of picture on a race's button: each race's head or body


class Worker(QObject):
    read = Signal(object)         # {"number", "who", "dat", "catalogue" or None, "names", "said"}
    stocked = Signal(object)      # {"number", "who", "stock": [(WCID, name, heritage, gender, level)],
    #                               "wearables": {WCID: core.npcclothes.Wearable},
    #                               "types": {heritage: {CreatureType or None: count}},
    #                               "items": [(WCID, name)], "quests": [quest name], "said"}
    pictured = Signal(object)     # {"number", "who", "kind", "key", "items": [(index, picture or None)]}
    paletted = Signal(object)     # {"who", "dat", "window", "full", "items": [(palette, strip or None, swatch or None)]}
    textured = Signal(object)     # {"who", "dat", "key", "items": [(texture, picture or None, kind)], "full"}
    setted = Signal(object)       # {"who", "dat", "window", "shade", "rows" or None, "members": {set: [palettes]}}
    counted = Signal(object)      # {"who", "dat", "key", "plating": {index: pixels}, "face": {index: pixels}}

    def __init__(self):
        super().__init__()
        self.stop = False
        self.newest = {}          # kind -> the newest question's number, set from the window thread
        self.builder = Builder()
        self.opened = None        # the dat the builder has open
        self._all_sets = None     # {set: its palettes}, every 0x0F of the dat open, read once

    @Slot(object)
    def open(self, req):
        out = {"number": req["number"], "who": self, "dat": req["dat"], "catalogue": None, "said": ""}
        b = self.builder
        try:
            b.open_dat(req["dat"])
            self.opened = req["dat"]
            self._all_sets = None
        except (DatError, OSError) as err:
            self.opened = None
            self.read.emit(dict(out, said=f"The dat could not be read: {err}"))
            return
        try:
            blob = b.lib.dat.read(CHARGEN)
            if not blob:
                self.read.emit(dict(out, said="This dat has no character creation file (0x0E000002)."))
                return
            cat = npc.catalogue(read_chargen(blob), b.palette_set, b.lib.palette,
                                has=lambda fid: fid in b.lib.dat.files)
            names = npc.setup_names(ENUMS["SetupConst"])
            an = npcanekshay.race(b.cloths, b.palette_set, b.lib.palette,
                                  {v: k for k, v in ENUMS["PaletteTemplate"].items()},
                                  has=lambda fid: fid in b.lib.dat.files)
            if an is not None:
                cat[npcanekshay.ANEKSHAY] = an      # after character creation's races
            self.plating_facts(cat)
            kept_key = npcpics.key_of(req["dat"])
            kept = npcpics.load(req.get("cache"), req["dat"], kept_key)   # the finished pictures kept
            self.read.emit(dict(out, kept=kept, kept_key=kept_key, catalogue=cat, names=names, cloths=self.cloth_facts(cat), cloth_shades=self.cloth_shades(),
                                palettes=palettelist.palette_ids(b.lib.dat),
                                textures=sorted(f for f in b.lib.dat.files if f >> 24 == 0x05)))
        except (CharGenError, DatError, OSError) as err:
            self.read.emit(dict(out, said=f"Character creation could not be read from the dat: {err}"))

    def plating_facts(self, cat):
        """A Gear Knight sex's plating parts (core.npcplating.plating_of): its Setup's
        part models and the textures they show, read from the dat, put in the sex as
        "plating" - [(part, model, base texture)]."""
        res = self.builder.resolver

        def textures_of(gfx):
            out = []
            for sid in res.surfaces_of(gfx) or ():
                srf = res.surface(sid)
                if srf is not None and srf.texture:
                    out.append(srf.texture)
            return out
        race = cat.get(npc.GEARKNIGHT)
        for sex in (race or {}).get("sexes", {}).values():
            setup = res.setup(sex["setup"])
            sex["plating"] = npcplating.plating_of(list(setup.parts), textures_of) if setup is not None else []

    def cloth_shades(self):
        """{ClothingBase id: {PaletteTemplate: (whether a Shade changes anything on it, whether it
        has a colour range)}} for every ClothingBase the dat has, by the rule the Appearance
        editor's Shade slider uses (core.dat.dress.option_moves)."""
        from core.dat import dress
        pset = self.builder.palette_set
        return {cid: {o: dress.option_moves(pset, c, o) for o in c.subpalettes}
                for cid, c in self.builder.cloths.items()}

    def cloth_facts(self, cat):
        """{ClothingBase id: (its PaletteTemplates, {body Setup: [the parts it puts on]})}
        for every ClothingBase the dat has (and the clothing mod, as the server would
        have them), only for the Setups a body of the catalogue can be: what the Clothes
        tab says of each item - its colours by name, whether it shows at all -
        without holding the ClothingBases on the window thread."""
        from core.dat import dress
        bodies = set()
        for race in cat.values():
            for sex in race["sexes"].values():
                bodies |= {sex["setup"], *sex["more_bodies"]} | {st["alternate"] for st in sex["styles"]}
        bodies |= {dress.FALLBACK[b] for b in list(bodies) if b in dress.FALLBACK}
        bodies.discard(0)
        out = {}
        for cid, c in self.builder.cloths.items():
            out[cid] = (sorted(c.subpalettes), {s: [p for p, _m, _w in eff] for s, eff in c.effects.items()
                                                if s in bodies})
        return out

    @Slot(object)
    def pictures(self, req):
        """req: {"number", "kind", "key", "dat", and for strips "textures", "layers",
        "base"; for heads "requests": [(style, build request)]}."""
        kind = req["kind"]
        if req["number"] < self.newest.get(kind, 0) or self.opened != req.get("dat") or self.stop:
            return
        items = []
        if kind in (npc.HEADS, RACES):
            for k, build in req["requests"]:
                if req["number"] < self.newest.get(kind, 0) or self.stop:
                    return            # a newer question came: this one is dropped
                if "look" in build:   # a race built from its look (an Anekshay): the dat's own way
                    build, _said = self.builder.look_request(build["look"])
                    if build is None:
                        items.append((k, None))
                        continue
                    build = dict(build, number=0, highres=False)
                scene = self.builder.build(build)
                items.append((k, None if isinstance(scene, str) else scene))
        else:
            for k, tid in enumerate(req["textures"]):
                if tid is None:
                    continue          # kept on disk: the panel has it already (core/npcpics.py)
                items.append((k, npc.strip_rgba(self.builder, tid, req["layers"], req["base"])))
        self.pictured.emit({"number": req["number"], "who": self, "kind": kind, "key": req["key"],
                            "items": items})

    @Slot(object)
    def textures(self, req):
        """req: {"dat", "key", "ids", "layers", "base", and "full" for the Texture view's
        one picture}. Each SurfaceTexture as the Plating step's grid shows it, on the body
        in the face's colours, and what kind of picture it is (core.npcplating.texture_picture),
        a screenful at a time. "full" is sent back with the answer: the picture is the same,
        the receiver keeps it whole."""
        if self.opened != req.get("dat") or self.stop:
            return
        items = []
        for tid in req["ids"]:
            if self.stop:
                return
            pic, kind = npcplating.texture_picture(self.builder, tid, req["layers"], req["base"])
            items.append((tid, pic, kind))
        self.textured.emit({"who": self, "dat": req["dat"], "key": req["key"], "items": items,
                            "full": bool(req.get("full"))})

    @Slot(object)
    def split_counts(self, req):
        """req: {"dat", "key", "look", "parts"}. A Gear Knight's plating and head, counted
        by palette index (core.npcplating.split_counts): a few textures, read each time a
        look is asked for (the panel asks once a look)."""
        if self.opened != req.get("dat") or self.stop:
            return
        got = npcplating.split_counts(self.builder, req["look"], req["parts"])
        self.counted.emit({"who": self, "dat": req["dat"], "key": req["key"], "plating": got[0], "face": got[1]})

    @Slot(object)
    def palettes(self, req):
        """req: {"dat", "ids", "window": (first colour, count), "full"}. Each palette's
        colours in that window as a strip (64 at most, evenly picked; every one when
        `full`) and the one at its middle, the swatch (as core.npc.SAMPLE takes a
        race's); None for both when the dat lacks it or it has none there."""
        if self.opened != req.get("dat") or self.stop:
            return
        first, count = req["window"]
        items = []
        for pid in req["ids"]:
            if self.stop:
                return
            cols = palettelist.colours(self.builder.lib.dat, pid)
            part = cols[first:first + count] if cols else None
            if not part:
                items.append((pid, None, None))
                continue
            rgb = [((c >> 16) & 255, (c >> 8) & 255, c & 255) for c in part]
            items.append((pid, rgb if req.get("full") else dress.evenly(rgb, 64),
                          rgb[min(count // 2, len(rgb) - 1)]))
        self.paletted.emit({"who": self, "dat": req["dat"], "window": tuple(req["window"]),
                            "full": bool(req.get("full")), "items": items})

    @Slot(object)
    def sets(self, req):
        """req: {"dat", "window": (first colour, count), "shade", "ids" or None}. With
        `ids`, those sets' members alone; without, every palette set in the dat as the
        palette grid shows it (core.palettegrid.PaletteGrid.fill: set, palettes in it,
        the palette at the shade, its colours across the window, and each member's -
        up to 12, evenly picked), sets of one palette first, and every set's members."""
        if self.opened != req.get("dat") or self.stop:
            return
        if self._all_sets is None:
            self._all_sets = palettelist.palette_sets(self.builder.lib.dat, self.builder.palette_set)
        every = self._all_sets
        out = {"who": self, "dat": req["dat"], "window": tuple(req["window"]), "shade": req.get("shade", 0.0),
               "rows": None}
        if req.get("ids") is not None:
            self.setted.emit(dict(out, members={sid: list(every.get(sid) or []) for sid in req["ids"]}))
            return
        o, n = req["window"]
        shade = out["shade"]

        def across(pid, most=192):
            cols = self.builder.lib.palette(pid) if pid else None
            return [((c >> 16) & 255, (c >> 8) & 255, c & 255)
                    for c in dress.evenly(cols[o:min(o + n, len(cols))], most)] if cols else []
        rows = []
        for sid, mem in every.items():
            if self.stop:
                return
            pid = dress.at_shade(self.builder.palette_set, sid, shade)
            strip = across(pid)
            if strip:
                rows.append((sid, len(mem), pid, strip,
                             [across(m, 64) for m in dress.evenly(mem, 12)] if len(mem) > 1 else []))
        rows.sort(key=lambda r: (r[1] != 1, r[0]))
        self.setted.emit(dict(out, rows=rows, members={sid: list(mem) for sid, mem in every.items()}))

    @Slot(object)
    def stock(self, req):
        from core import baselib
        out = {"number": req["number"], "who": self, "stock": [], "said": ""}
        try:
            lib = baselib.open()
        except baselib.Missing as err:
            self.stocked.emit(dict(out, said=str(err)))
            return
        try:
            library = lib.identity()
        except OSError:
            library = None
        kept = npcclothes.kept_stock(req.get("cache"), library)    # read before: the same library's
        got, types, wear = kept if kept is not None else ([], {}, {})
        for _key, raw in (lib.each("weenies") if kept is None else ()):
            if self.stop:
                return
            rec = (npc.stock_record(raw, ENUMS["HeritageGroup"], ENUMS["Gender"])
                   or npcanekshay.stock_record(raw))
            if rec is not None:
                got.append(rec)
                c = types.setdefault(rec[2], {})
                t = npc.creature_type_of(raw)
                c[t] = c.get(t, 0) + 1
            w = npcclothes.wearable_of(raw)
            if w is not None:
                wear[w.wcid] = w
        if kept is None:
            got.sort()
            npcclothes.keep_stock(req.get("cache"), library, got, types, wear)
        # every weenie's name and every quest's, for the Actions tab's pickers and its name check: the
        # library's index, no text read
        items = lib.list("weenies")
        quests = [k for k, _n in lib.list("quests")] if lib.has_kind("quests") else []
        self.stocked.emit(dict(out, stock=got, wearables=wear, types=types, items=items, quests=quests))

    @Slot()
    def close(self):
        self.builder.close_dat()
        self.opened = None
