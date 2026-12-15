"""The models panel's worker: everything that reads or decodes the dat, on its
own thread.

The panel never calls a method here. It emits a signal connected to a slot, so
Qt queues the call onto this thread; a plain call would run on the caller's
thread, which is how a background scan once ended up drawing on the GUI thread.

**What runs here, and when.**
- `open`: once per dat. Lists every Setup and GfxObj, reads every Setup (to
  count those that will not read), and every SurfaceTexture with its first
  picture's size (for "same size only"), character creation's bodies and every
  ClothingBase (0.4s of it, for what each fits). About four seconds on a real dat over the mount, less on the user's disk.
- `name`: once per dat and weenie folder. Reads every model once, to find the
  ones that show nothing ("empty model"), then the weenies' names.
- `show`: once per view. Builds the meshes and decodes the pictures they show.
  Each request names its view (the base or the donor) and carries a number; one
  older than that view's newest is skipped before any work is done, so
  scrolling through textures does not queue a backlog. An answer that is
  overtaken while being built is still sent: the panel drops any answer that is
  not to its view's newest request.
- `animation`: a Setup's default animation read (core.dat.models.read_animation)
  and turned into each part's move at each frame (core.dat.meshes.motion), once
  per Setup picked in "Animated Setups"; the panel only steps through them. It
  also sends the sphere round every part at every frame (`meshes.moved_bounds`),
  which the view is framed on while the animation plays: many animations put
  their parts metres from where the Setup stands at rest. With it go each part's
  frame at each frame (`poses`, for the effects tied to a part) and the effect
  hooks in each frame - CreateParticle, CreateBlockingParticle, StopParticle,
  DestroyParticle, CallPES, DefaultScript - that run playing forward (direction
  Both or Forward, ACE Sequence.cs:262-270, 389), with the emitters and scripts
  they lead to and their models (core.dat.particles).
- a Setup's effects are read with its Scene when the panel asks
  (core.dat.scenes, "effects").
- `effect`: one effect picked in the effect libraries - a script, or an emitter
  alone - read with every script and emitter it leads to and their models, and
  the parts it plays on: those of the Setup shown, one part for a model alone,
  or, with nothing shown, every part at the origin. It is run for
  `particles.TRIAL` seconds here, so a view with nothing else in it can be
  framed on what it draws. What uses each effect file (core.dat.effectlib) is
  worked out with the dat's index in `open`, once per dat and kept.
- building a Scene, dressing a body and colouring a Setup are core.dat.scenes'
  (`Builder`), which this is one of: the Weenie panel's Look view builds with
  another (core.look3d).
"""
import hashlib
import os

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QImage

from core import settings
from core.dat import (clothing, dress, effectlib, meshes, modellib, modelnames, models, modjson,
                      palettelist, particles, tailor, texfacts, texture)
from core.dat.container import DatError
from core.dat.scenes import Builder
from core.weenie import appearance
from .common import DONOR, PLAYER




def begin(fx, picked):
    """Start an effect picked in the effect libraries on a core.dat.particles
    Effects: a script played from its start, or an emitter made alone, tied to
    the whole object (part -1, ParticleEmitter.cs:40) at its origin."""
    if picked.get("script"):
        fx.start(picked["script"])
    else:
        fx.create(picked["emitter"], particles.WHOLE, (0.0, 0.0, 0.0), 0)


class Worker(QObject, Builder):
    indexed = Signal(object)          # the index, see `open`
    named = Signal(object)            # a core.dat.modelnames.Names
    thumb_ready = Signal(int, object)  # id, ("png", bytes) / ("scene", Scene) / ...
    naming = Signal(int, int)         # weenie files read, of how many
    scene_ready = Signal(object)      # a Scene
    strips_ready = Signal(object)     # the palette grid's rows: Worker.strips
    facts_ready = Signal(object)      # {"uses": ..., "colours": ... or None}: Worker.facts
    facts_progress = Signal(int, int)  # textures read for their colours, of how many
    mod_read = Signal(object)         # what the clothing mod's JSON does: Worker.mod_summary
    template_saved = Signal(object)   # {"path", "cid", "name"}, {"problem"} or {"left", "req"}: Worker.save_template
    look_ready = Signal(object)       # a creature's ClothingBase as the workshop holds one: Worker.look
    animation_ready = Signal(object)  # a Setup's default animation as moves: Worker.animation
    effect_ready = Signal(object)     # an effect picked in the effect libraries: Worker.effect
    failed = Signal(str)
    donor_failed = Signal(int, str)   # a donor asked for (its number) that cannot be drawn, and why
    player_failed = Signal(int, str)  # the player body for size (its number) that cannot be drawn, and why

    def __init__(self):
        QObject.__init__(self)
        Builder.__init__(self)
        self.thumb_dir = ""
        self.gfx_ids = []
        self.newest = {}              # view -> number, set from the GUI thread
        self._all_sets = None         # every palette set, once asked for
        self._uses = self._colours = None   # core.dat.texfacts, once asked for
        self.path, self.setup_ids, self.st_ids = "", [], []

    @Slot(str, str)
    def open(self, path, high_path=""):
        self.close()
        try:
            self.open_dat(path, high_path)
        except (DatError, OSError) as exc:
            self.failed.emit(f"{path}: {exc}")
            return
        # Thumbnails are cached per dat: its path, size and time name the folder,
        # so a different or patched dat never shows another's pictures. They
        # are 96 pixels square, for the texture grid; the lists scale them down.
        st = os.stat(path)
        key = hashlib.sha1(f"{os.path.abspath(path)}|{st.st_size}|{st.st_mtime_ns}"
                           .encode("utf-8")).hexdigest()[:12]
        self.thumb_dir = os.path.join(settings.cache_dir("models"), "thumbs-96", key)
        dat = self.lib.dat
        setups = sorted(e.object_id for e in dat.of_kind(models.SETUP))
        gfx = sorted(e.object_id for e in dat.of_kind(models.GFXOBJ))
        self.gfx_ids = gfx
        # refused Setups and texture sizes: worked out once per dat and kept
        index = modellib.dat_index(self.resolver, path,
                                   os.path.join(settings.cache_dir("models"), "index"))
        refused, textures = index["refused"], index["textures"]
        self.path, self.setup_ids, self.st_ids = path, setups, [t[0] for t in textures]
        self._uses = self._colours = self._all_sets = None
        self.indexed.emit({"bodies": [(b.name, b.setup) for b in self.bodies],
                           "clothing": {cid: sorted(c.effects) for cid, c in self.cloths.items()},
                           "dat_clothing": sorted(self.dat_cloths),
                           "mod": self.mod_summary(),
                           "setups": setups, "gfx": gfx, "textures": textures,
                           "animated": index.get("animated", []),
                           "effects": effectlib.Index(index.get("effects")),
                           "refused": refused, "path": path,
                           "highres": self.high_path or None,
                           "thumbs": self.thumb_dir})

    # ---- the CustomClothingBase mod -------------------------------------------
    @Slot(str)
    def set_mod(self, folder):
        """Read the clothing mod's JSON from this folder ("" for none) and dress
        with it from now on, as the server does. Read only, every time asked:
        the files are his, and live on the server."""
        self.mod_folder = folder or ""
        if self.lib is None:
            return                    # read when the dat is opened
        self._read_mod()
        self.mod_read.emit(dict(self.mod_summary(),
                                clothing={cid: sorted(c.effects) for cid, c in self.cloths.items()}))

    def _read_mod(self):
        self.read_mod()
        self._uses = None             # who wears a texture changes with the mod

    @Slot(str)
    def set_templates_folder(self, folder):
        """Read templates from this folder, the mod's json folder ("" for none), from now on."""
        self.templates_folder = folder or ""
        if self.lib is None:
            return                    # read when the dat is opened
        self._read_mod()
        self.mod_read.emit(dict(self.mod_summary(),
                                clothing={cid: sorted(c.effects) for cid, c in self.cloths.items()}))

    @Slot(object)
    def look(self, req):
        """What a ClothingBase does to a creature's own Setup, as the workshop
        holds a creature's look (Builder.look_of)."""
        self.look_ready.emit(self.look_of(req))

    @Slot(object)
    def save_template(self, req):
        """Make what the panel shows a ClothingBase of its own and save it, with
        its note, into the mod's json folder (core.dat.tailor.save_live): req is {"mod",
        "cid", "name", "models", "textures", "own_parts", "opened", "one_body", "left_ok"} with "wear" (the
        wear request) for an item on a body, or "creature" (the colours
        request, with "base" the palette shown) for a Setup. Says what it did
        with `template_saved`, then reads the folder again. Swaps that leave bodies out (`every_body`)
        write nothing: `template_saved` hands back {"left", "req"}, and the panel sends req again with
        "left_ok" the list he saw."""
        try:
            cid = req["cid"]
            why = tailor.check_id(cid, self.dat_cloths)
            if why:
                raise tailor.TailorError(why)
            models, textures = req.get("models") or {}, req.get("textures") or {}
            opened = req.get("opened")    # the template it was opened from (tailor.carried)
            if req.get("wear"):
                w = req["wear"]
                c = self.cloths.get(w.get("cloth") or 0)
                if c is None:
                    raise tailor.TailorError("there is no item shown to save")
                body = self.bodies[min(w.get("body", 0), len(self.bodies) - 1)]
                own_parts = req.get("own_parts") or ()
                on = req.get("swaps_on")
                if on is not None and self.bodies[min(on, len(self.bodies) - 1)].setup != body.setup:
                    # the swaps were made on another body than the one shown: the rule is from that body,
                    # as the view draws every other body (Builder.carried)
                    body = self.bodies[min(on, len(self.bodies) - 1)]
                    made_on = self.resolver.setup(body.setup)
                    own_parts = list(made_on.parts) if made_on is not None else []
                one = bool(req.get("one_body"))
                # swaps on every body unless "This body only": the bodies a texture swap
                # cannot reach are asked about before anything is written, then saved as he said; with
                # what each wears there instead and the swaps that would put the new texture there too
                _effects, left = tailor.every_body(c, body.setup, models, textures, own_parts,
                                                   self.model_textures, one)
                if left and left != req.get("left_ok"):
                    self.template_saved.emit({"left": left, "req": req, "facts": tailor.fill_ins(
                        c, body.setup, textures, left, self.model_surfaces, own_parts)})
                    return
                new = tailor.made(c, cid, body.setup, w.get("template"), w.get("pieces"),
                                  w.get("extra") or (), models, textures, own_parts,
                                  one, self.model_textures)
                note = tailor.Note(req["name"], "wearable", cid, dress.option_for(new, w.get("template")),
                                   w.get("shade"), source=c.clothing_id, one_body=one)
                note = tailor.carried(opened, note, ranged=tailor.has_ranges(new))
            else:
                col = req["creature"]
                # opened from a template with a PaletteTemplate: the colours go
                # under that option, so the weenie keeps the one it had
                template = opened.template if opened is not None else None
                new = tailor.creature(cid, col["creature"], template, col.get("extra") or (), models,
                                      textures, req.get("own_parts") or ())
                note = tailor.Note(req["name"], "creature", cid, template, col.get("shade", 0.0),
                                   setup=col["creature"], base=col.get("base") or 0)
                note = tailor.carried(opened, note, col.get("base_by_hand", False), tailor.has_ranges(new))
            was = tailor.file_bytes(os.path.join(modjson.json_dir(req["mod"]), modjson.file_name(cid)))
            path = tailor.save_live(req["mod"], new, note)
        except (tailor.TailorError, modjson.ModJsonError, OSError) as exc:
            self.template_saved.emit({"problem": str(exc)})
            return
        self.templates_folder = modjson.json_dir(req["mod"])
        self._read_mod()
        self.mod_read.emit(dict(self.mod_summary(),
                                clothing={cid: sorted(c.effects) for cid, c in self.cloths.items()}))
        # the file's bytes before and after, for the weenie's Undo to put the old file back
        self.template_saved.emit({"path": path, "cid": cid, "name": req["name"],
                                  "before": was, "after": tailor.file_bytes(path)})

    def mod_summary(self):
        """{"folder", "said", "problems": [(file, what is wrong, what the server
        does)], "ids": the ClothingBases it gives, "new": those the dat lacks}."""
        m = self.mod
        if m is None:
            return {"folder": "", "said": "", "problems": [], "ids": [], "new": [],
                    "staged": sorted(self.staged)}
        return {"folder": m.folder, "said": m.said(), "problems": list(m.problems),
                "ids": sorted(m.tables), "new": sorted(m.new), "staged": sorted(self.staged)}

    @Slot(str)
    def name(self, folder):
        """Names for every Setup, model and texture: from a folder of weenies
        (core.weenie.appearance, cached per file) and the dat's own clothing
        and character creation tables when there is a folder, else the
        shipped library (core.dat.modellib)."""
        if self.resolver is None:
            return
        r = self.resolver
        shipped = modellib.load()
        # models that show nothing: the shipped list, else read every model
        empty = (sorted(shipped.empty & set(self.gfx_ids)) if shipped is not None
                 else modellib.find_empty(r, self.gfx_ids))
        self.empty = frozenset(empty)   # a body's slots prefer parts that show
        if folder and os.path.isdir(folder):
            records = appearance.scan_folder(
                folder, cache_root=settings.cache_dir("models"),
                on_progress=lambda done, total: self.naming.emit(done, total))
            self.named.emit(modellib.build(r, self.lib.dat, records, empty))
            return
        names = shipped if shipped is not None else modellib.build(r, self.lib.dat, [], empty)
        if shipped is not None:
            names.empty = set(empty)
            for setup, body in modellib.bodies(self.lib.dat):
                names.add(setup, modelnames.BODY, [body])
        self.named.emit(names)

    @Slot(object)
    def show(self, req):
        """req: {"number", "setup" or "gfx", "models": {part: gfx},
        "textures": {(part, old 0x05): new 0x05}, "placement"}"""
        if req["number"] < self.newest.get(req.get("view"), 0) or self.resolver is None:
            return
        got = self.build(req)
        if isinstance(got, str) and req.get("view") == DONOR:
            self.donor_failed.emit(req["number"], got)
        elif isinstance(got, str) and req.get("view") == PLAYER:
            self.player_failed.emit(req["number"], got)
        elif isinstance(got, str):
            self.failed.emit(got)
        else:
            self.scene_ready.emit(got)

    @Slot(object)
    def animation(self, req):
        """req: {"setup", "anim", "placement", "number"}. Sends {"setup", "anim",
        "number", "frames": [[16 floats a part]...]} - each part's move from where
        the pose drew it to where the frame puts it (core.dat.meshes.motion) - or
        with "said" saying why there are none; and "centre" and "radius", the sphere round
        every part at every frame. Part i follows frame i for the parts
        the animation has, the rest stay where they are (PartArray.cs:594-606,
        aadedb3: `Math.Min(NumParts, curFrame.Frames.Count)`); a frame's PosFrames,
        which move the whole object, are not applied."""
        out = {"setup": req["setup"], "anim": req["anim"], "number": req.get("number", 0), "frames": []}
        r = self.resolver
        setup = r.setup(req["setup"]) if r is not None else None
        blob = r.dat.read(req["anim"]) if r is not None else None
        if setup is None or blob is None:
            out["said"] = f"Animation 0x{req['anim']:08X} is not in this dat"
            self.animation_ready.emit(out)
            return
        try:
            anim = models.read_animation(blob)
        except models.ModelError as exc:
            out["said"] = f"Animation 0x{req['anim']:08X} would not read: {exc}"
            self.animation_ready.emit(out)
            return
        rest = setup.frames(req.get("placement", models.DEFAULT_PLACEMENT))
        n = min(len(rest), anim.parts)
        out["frames"] = [[meshes.motion(rest[i], frame[i]) for i in range(n)] for frame in anim.frames]
        out["poses"] = [[frame[i] if i < n else rest[i] for i in range(len(rest))] for frame in anim.frames]
        out["parts"], out["default"] = len(setup.parts), setup.default_script
        out["hooks"] = {}
        for k, hooks in enumerate(anim.frame_hooks):
            run = [h for h in hooks if h is not None and h.kind in particles.EFFECT_HOOKS
                   and h.direction in (0, 1)]
            if run:
                out["hooks"][k] = run
        if out["hooks"]:
            every = [h for hs in out["hooks"].values() for h in hs]
            ems, scs = particles.gather(r.dat, [setup.default_script] if setup.default_script else [],
                                        every, self.fx_cache)
            out["effects"] = (ems, scs, particles.kit(r, sorted({e.hw_gfx_obj_id for e in ems.values()
                                                                if e.hw_gfx_obj_id})))
        if out["frames"]:
            out["centre"], out["radius"] = meshes.moved_bounds(
                meshes.build(setup, r.gfx, req.get("placement", models.DEFAULT_PLACEMENT)), out["frames"])
        if not out["frames"]:
            out["said"] = f"Animation 0x{req['anim']:08X} has no frames"
        self.animation_ready.emit(out)

    ALONE = 1 << 16               # parts an effect played with nothing shown may name: all at the origin

    @Slot(object)
    def effect(self, req):
        """req: {"number", "script" or "emitter", "setup" (the Setup shown, 0 for
        none), "model" (True when a model alone is shown), "placement"}. Sends
        {"number", "script", "emitter", "data": a core.dat.particles.Gathered
        (default 0; `sphere` round what it draws in its first seconds)}."""
        out = {"number": req.get("number", 0), "script": req.get("script") or 0,
               "emitter": req.get("emitter") or 0, "data": None}
        r = self.resolver
        if r is None:
            self.effect_ready.emit(out)
            return
        g = particles.Gathered()
        g.key, g.default = None, 0
        setup = r.setup(req["setup"]) if req.get("setup") else None
        if setup is not None:
            g.parts = len(setup.parts)
            g.frames = list(setup.frames(req.get("placement", models.DEFAULT_PLACEMENT)))
        elif req.get("model"):
            g.parts, g.frames = 1, [((0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0))]
        else:
            g.parts, g.frames = self.ALONE, []
        if out["script"]:
            g.emitters, g.scripts = particles.gather(r.dat, [out["script"]], cache=self.fx_cache)
        else:
            g.scripts = {}
            g.emitters, _none = particles.gather(r.dat, emitter_ids=[out["emitter"]], cache=self.fx_cache)
        g.kit = particles.kit(r, sorted({e.hw_gfx_obj_id for e in g.emitters.values() if e.hw_gfx_obj_id}))
        run, g.sphere, g.made = particles.trial(g, begin=lambda e: begin(e, out))
        g.said = run.said()
        out["data"] = g
        self.effect_ready.emit(out)

    def all_sets(self):
        """{palette set: its palettes}, every 0x0F in the dat, read once."""
        if self._all_sets is None:
            self._all_sets = palettelist.palette_sets(self.lib.dat, self.palette_set)
        return self._all_sets

    @Slot(object)
    def strips(self, req):
        """Every palette set as it colours one range at one shade, for the
        palette grid: {"number", "first", "count", "shade", "rows": [(set,
        palettes in it, the palette at the shade, [(r, g, b)] across the range,
        and the same for each palette in the set - up to 12, evenly picked -
        when it has more than one)]}, sets of one palette first - they give it
        whatever the shade. Every colour of a range up to 192 (wider than the
        grid draws it); a wider one, 192 evenly picked, and a set's own
        palettes 64: a whole palette's range across all 2,681 sets on a real dat was 9.2 million colours and 1GB otherwise."""
        if self.lib is None:
            return
        o, n, shade = req["first"], max(8, req["count"]), req.get("shade", 0.0)

        def across(pid, most=192):
            cols = self.lib.palette(pid) if pid else None
            return [((c >> 16) & 255, (c >> 8) & 255, c & 255)
                    for c in dress.evenly(cols[o:min(o + n, len(cols))], most)] if cols else []
        rows = []
        for sid, mem in self.all_sets().items():
            pid = dress.at_shade(self.palette_set, sid, shade)
            strip = across(pid)
            if strip:
                rows.append((sid, len(mem), pid, strip,
                             [across(m, 64) for m in dress.evenly(mem, 12)] if len(mem) > 1 else []))
        rows.sort(key=lambda r: (r[1] != 1, r[0]))
        self.strips_ready.emit(dict(req, rows=rows))

    @Slot(bool)
    def facts(self, with_colours):
        """Who uses each texture, and - asked for - what colours each looks
        like (core.dat.texfacts), worked out once per dat and kept. The
        colours read every texture's picture: progress is said as it goes."""
        if self.resolver is None:
            return
        cache = os.path.join(settings.cache_dir("models"), "index")
        if self._uses is None:
            where = texfacts.cache_path(self.path, cache, "uses")
            got = texfacts.load(where, self.st_ids)
            if got is None:
                got = texfacts.uses(self.resolver, self.setup_ids, self.dat_cloths)
                texfacts.save(where, self.st_ids, got)
            got = {k: texfacts.keyed(v) for k, v in got.items()}
            # kept for the dat alone; the mod's tables are read again over it
            self._uses = texfacts.overlay(got, self.resolver, self.cloths,
                                          self.mod.tables if self.mod is not None else ())
        if with_colours and self._colours is None:
            where = texfacts.cache_path(self.path, cache, "colours")
            got = texfacts.load(where, self.st_ids)
            if got is None:
                got = {}
                for i, tid in enumerate(self.st_ids):
                    if i % 250 == 0:
                        self.facts_progress.emit(i, len(self.st_ids))
                    got[tid] = self.texture_colours(tid)
                texfacts.save(where, self.st_ids, got)
            self._colours = {tid: [tuple(c) for c in v] for tid, v in texfacts.keyed(got).items()}
            self.facts_progress.emit(len(self.st_ids), len(self.st_ids))
        self.facts_ready.emit({"uses": self._uses, "colours": self._colours})

    def texture_colours(self, tid):
        """A texture's colours as the grid draws it: its portal picture in its
        own palette; about 1,024 of its pixels read - and, for a DXT picture,
        only the blocks they sit in decoded (texture.sampled_rgba)."""
        pic, lib = self.resolver.picture_of(tid, portal_only=True)
        if not pic:
            return []
        try:
            tex = lib.texture_of(pic)
        except texture.TextureError:
            return []
        if tex.is_jpeg:
            img = QImage.fromData(tex.data)
            if img.isNull():
                return []
            img = img.convertToFormat(QImage.Format_RGBA8888)
            w, h = img.width(), img.height()
            return texfacts.colours(bytes(img.constBits())[:w * h * 4], max(1, w * h // 1024))
        colours = lib.palette(tex.palette_id) if tex.fmt in texture.NEEDS_PALETTE else None
        try:
            got = texture.sampled_rgba(tex, colours, max(1, tex.width * tex.height // 1024))
        except texture.TextureError:
            return []
        return texfacts.colours(got)

    @Slot(list)
    def thumbs(self, ids):
        """Thumbnails for ids on screen: a cached PNG when there is one, else a
        low-res Scene to draw (Setups, models) or a picture (textures). The GUI
        draws and caches them; GL is not this thread's to use."""
        for oid in ids:
            if self.resolver is None:
                return
            path = os.path.join(self.thumb_dir, f"{oid:08X}.png") if self.thumb_dir else ""
            if path and os.path.isfile(path):
                try:
                    with open(path, "rb") as fh:
                        self.thumb_ready.emit(oid, ("png", fh.read()))
                    continue
                except OSError:
                    pass
            self.thumb_ready.emit(oid, self._thumb(oid))

    def _thumb(self, oid):
        kind = oid >> 24
        if kind == models.SURFACE_TEXTURE:
            pic, lib = self.resolver.picture_of(oid, portal_only=True)
            if not pic:
                return ("none",)
            try:
                tex = lib.texture_of(pic)
                if tex.is_jpeg:
                    return ("jpeg", tex.data)
                colours = lib.palette(tex.palette_id) if tex.fmt in texture.NEEDS_PALETTE else None
                return ("rgba", tex.width, tex.height, texture.to_rgba(tex, colours))
            except texture.TextureError:
                return ("none",)
        if kind == clothing.KIND:
            # a wearable: its inventory icon, for its first palette option
            c = self.cloths.get(oid)
            icon = c.icons[min(c.icons)] if c is not None and c.icons else 0
            if not icon or icon not in self.lib.dat.files:
                return ("none",)
            try:
                tex = self.lib.texture_of(icon)
                colours = self.lib.palette(tex.palette_id) if tex.fmt in texture.NEEDS_PALETTE else None
                return ("rgba", tex.width, tex.height, texture.to_rgba(tex, colours))
            except texture.TextureError:
                return ("none",)
        if kind == 0x06:
            # a picture named outright: a template's inventory icon; one the
            # dat lacks is a texture that cannot be read, like any other
            try:
                tex = self.lib.texture_of(oid)
                colours = self.lib.palette(tex.palette_id) if tex.fmt in texture.NEEDS_PALETTE else None
                return ("rgba", tex.width, tex.height, texture.to_rgba(tex, colours))
            except texture.TextureError:
                return ("none",)
        if kind in (models.SETUP, models.GFXOBJ):
            got = self.build({"number": 0, "highres": False,
                              ("setup" if kind == models.SETUP else "gfx"): oid})
            return ("none",) if isinstance(got, str) else ("scene", got)
        return ("none",)

    @Slot()
    def close(self):
        self.close_dat()


class Shelf(QObject):
    """The libraries of weenies (core.weenie.appearance), read on a thread of
    their own: base ACE's 43,916 weenies take about 5s to read the first time
    from the shipped library (then its cached rows, about 0.06s), and the dat's
    worker stays free to draw meanwhile. The rows come sorted; the panel only
    filters them."""
    ready = Signal(object)            # {"library", "name", "rows"}

    @Slot(object)
    def read(self, req):
        """req: {"library": "base"} or {"library": "project", "name", "folders"}."""
        cache = settings.cache_dir("models")
        said = ""
        if req["library"] == "base":
            rows = appearance.base_rows(cache)
            if not rows:
                from core import baselib
                ok, why = baselib.status()
                said = why if not ok else "Base ACE's library has no weenies to show."
        else:
            files = {}
            rows = appearance.folder_rows(req.get("folders") or [], cache_root=cache, files=files)
            req = dict(req, files=files)
        self.ready.emit(dict(req, rows=rows, said=said))
