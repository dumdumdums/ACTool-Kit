"""What the 3D view draws, built from the dat: a Setup or a model placed as
triangles, its pictures decoded, dressed in a ClothingBase as ACE dresses it.
No Qt: this runs on a worker thread, and the view (core.view3d) only uploads
what it makes.

`Builder` holds one dat's readers and what dressing needs of it - character
creation's bodies, every ClothingBase (the clothing mod's and the templates'
merged over the dat's), the palettes and palette sets read so far - and makes a
`Scene` for a request. The Appearance editor's worker is one (panels/models/
worker.py adds its lists, thumbnails and texture facts); the Look view any
panel can show (core.look3d) is another, with nothing more.

**A request** is a dict: "number", "setup" or "gfx", "models" ({part: model},
swaps over the Setup's own), "textures" ({(part, old 0x05): new 0x05}),
"placement", "highres", "effects" (see below), and one of
- "wear": a body from character creation wearing a ClothingBase (`dress`);
- "colours": a Setup coloured through a ClothingBase of its own
  (`creature_colours`).

**Effects.** A request with "effects" - the (Setup, placement) whose effects
the asker already holds, or None for none - gets the shown Setup's effects read
into `Scene.effects` (core.dat.particles.gather_setup) when its own (Setup,
placement) differs from that, so a swap or a texture tried, which change
neither, reads nothing again: an emitter follows its part index whatever
model is put there (ACE PartArray.cs:451-470). Left as None it is kept. A
Setup that draws nothing but whose effects make something is framed on where
they go (`Gathered.sphere`) instead of round its unseen parts. A request
without "effects" (the Look view, thumbnails) reads none.

**A weenie's own look** (`look_request`) is decided as the Appearance editor's
"Edit appearance" decides it, from the same pieces (`look_of`,
`fitting_bodies`): something ACE dresses a body with is shown on the first body
it has a look for; anything else as its own Setup, dressed in its ClothingBase
where that has a look for the Setup. Read in ACE (212e05e):

    WorldObject_Networking.cs:906-976   an object's own ClothingBase (DID 7)
        is applied only where it has an effect for the object's own Setup
        (:922); the effect's part models and texture swaps go on (:925-934);
        its colour ranges only when the weenie has a Shade (float 12) or a
        PaletteTemplate (int 3) (:940), the PaletteTemplate picking the
        sub-palette effect, else the table's first (:943-951), each range's
        palette picked from its set by the Shade, 0 when unset (:956-966)
    WorldObject_Networking.cs:1015-1017 the PaletteBase (DID 6) is the
        palette the ranges go over
    Creature_Networking.cs:152-219      something worn (ValidLocations in
        Clothing, Armor or Cloak) dresses its wearer by the wearer's Setup,
        and its ranges are sent whether or not it has a PaletteTemplate or
        Shade (:188-211)
    WorldObject_Properties.cs:917-921, WorldObject_Networking.cs:374-375,
        493-494                         DefaultScale (float 39) is the scale
        sent with the object (ObjScale), when it is at least 0.001
"""
import os

from core.dat import clothing, dress, meshes, modjson, particles, slots, tailor, texture
from core.dat.chargen import FILE_ID as CHARGEN, CharGenError, read as read_chargen
from core.dat.container import DatError
from core.dat.library import Library


class Builder:
    """One dat's readers and what dressing needs, for building Scenes."""

    def __init__(self):
        self.lib = None
        self.high = None
        self.high_path = ""
        self.resolver = None
        self.empty = frozenset()      # the models that show nothing, once named
        self.skeleton = None          # the player skeleton's parents (core.dat.slots)
        self.bodies = []              # core.dat.dress.Body, from character creation
        self.cloths = {}              # 0x10 id -> core.dat.clothing.Clothing, the mod's merged in
        self.dat_cloths = {}          # the same, as the dat has them
        self.mod_folder = ""          # the CustomClothingBase mod's folder, if it is read
        self.mod = None               # core.dat.modjson.Mod, when it is
        self.templates_folder = ""    # the folder templates are read from: the mod's json folder
        self.staged = {}              # 0x10 id -> a template's ClothingBase, shipped or in the mod's folder
        self.used = {}                # 0x06 id -> the palette indices it uses
        self.sets = {}                # 0x0F id -> its palettes
        self.fx_cache = {}            # particle files read (core.dat.particles.gather)

    def open_dat(self, path, high_path=""):
        """Open a portal dat - raising DatError or OSError when it cannot be -
        and the highres dat if one is given and there; read character
        creation's bodies and every ClothingBase."""
        self.close_dat()
        self.lib = Library(path)
        # The high-res pictures many textures list first live in a dat of their
        # own (see core.dat.meshes): the Folders menu's "Client highres dat",
        # which is the one beside the portal dat when none is set (core.places).
        high = high_path
        try:
            self.high = Library(high) if high and os.path.isfile(high) else None
        except (DatError, OSError):
            self.high = None
        self.high_path = high if self.high is not None else ""   # the highres dat read, if one is
        self.resolver = meshes.Resolver(self.lib, self.high)
        self.fx_cache = {}
        self.skeleton = slots.skeleton(self.resolver.setup(slots.HUMAN_MALE))
        self.bodies, self.dat_cloths, self.used, self.sets = [], {}, {}, {}
        dat = self.lib.dat
        blob = dat.read(CHARGEN)
        if blob:
            try:
                self.bodies = dress.bodies(read_chargen(blob))
            except CharGenError:
                self.bodies = []
        for e in dat.of_kind(clothing.KIND):
            try:
                self.dat_cloths[e.object_id] = clothing.read(dat.read(e.object_id))
            except (clothing.ClothingError, TypeError):
                continue
        self.read_mod()

    def read_mod(self):
        """Every ClothingBase as the server would have it: the clothing mod's
        JSON over the dat's; then the templates in the mod's json folder over that -
        the workshop shows a template's ClothingBase as the server has it."""
        dat_ids = set(self.dat_cloths)
        self.mod = modjson.read_folder(self.mod_folder, dat_ids) if self.mod_folder else None
        self.cloths = self.mod.apply(self.dat_cloths) if self.mod is not None else dict(self.dat_cloths)
        self.staged = {}
        for t in (tailor.listing(self.templates_folder) if self.templates_folder else []):
            if t.cloth is not None:
                cid = t.cloth.clothing_id
                if self.mod is not None and cid in self.mod.tables:
                    self.staged[cid] = self.cloths[cid]      # a file of the mod's own: applied above, not over itself
                    continue
                self.staged[cid] = self.cloths[cid] = modjson.merge(self.cloths.get(cid), t.cloth)

    def close_dat(self):
        for lib in (self.lib, self.high):
            if lib is not None:
                lib.close()
        self.lib = self.high = self.resolver = None

    def look_of(self, req):
        """What a ClothingBase does to an object's own Setup: req is {"cloth",
        "setup", "template"}; the answer adds "effect" - the Setup's [(part,
        model, [(old, new)])], None when the ClothingBase is not there or has
        no effect for the Setup, in which case ACE applies none of it
        (WorldObject_Networking.cs:922) - and "groups", the PaletteTemplate's
        [(set, [(first colour, colours)])]."""
        c = self.cloths.get(req.get("cloth") or 0)
        effect = c.effects.get(req.get("setup")) if c is not None else None
        option = dress.option_for(c, req.get("template")) if effect is not None else None
        return dict(req, effect=effect,
                    groups=list(c.subpalettes[option]) if option is not None else [])

    def fitting_bodies(self, cloth):
        """The indices of character creation's bodies a ClothingBase has a look
        for, its own or its base heritage's (dress.effect_for)."""
        c = self.cloths.get(cloth or 0)
        if c is None:
            return []
        return [i for i, b in enumerate(self.bodies) if dress.effect_for(c, b.setup) is not None]

    def look_request(self, look):
        """A weenie's look - what the handoff's "wear" exchange carries:
        {"cloth", "setup", "base", "template", "shade", "worn"} - as a build
        request, the way "Edit appearance" shows it: (request, a sentence on
        what is shown), or (None, why nothing can be).

        A look carrying "built" - a build request already made, {"setup", "models",
        "textures", "layers", "base"}, as the NPC Builder makes one from CharGen
        (core.npc.look) - is drawn as it is, dressed in its "worn" [(ClothingBase,
        PaletteTemplate, Shade)] in that order when it has them (core.npcclothes); the request then
        carries "unshown", the ClothingBases of those that change nothing on this Setup (not in the
        dat or the mod, or no look for it or its base heritage's: Creature_Networking.cs:152-221)."""
        built = look.get("built")
        if built:
            sid = built.get("setup") or 0
            if self.resolver is None or self.resolver.setup(sid) is None:
                return None, f"Its Setup 0x{sid:08X} is not one this dat has"
            models, textures = dict(built.get("models") or {}), dict(built.get("textures") or {})
            layers, base = list(built.get("layers") or []), built.get("base") or 0
            worn = list(built.get("worn") or ())
            if worn:
                # what it wears, in the order the server dresses it (core.npcclothes), put
                # on as an item worn by a body is (core.dat.dress.wear)
                d = dress.Dressed(sid, base)
                d.parts, d.textures, d.layers = models, textures, layers
                d.tags = [("face",)] * len(layers)
                unshown = []      # what changes nothing: not in the dat or the mod, or no look for this Setup
                for cid, template, shade in worn:
                    c = self.cloths.get(cid)
                    if c is None or not dress.wear(d, c, template, shade, self.palette_set):
                        unshown.append(cid)
                models, textures, layers = d.parts, d.textures, d.layers
            out = {"setup": sid, "models": models, "textures": textures, "layers": layers, "base": base}
            if worn:
                out["unshown"] = unshown      # read back from the Scene's request (core/treasureroll.py)
            return (out, f"Setup 0x{sid:08X} with the face chosen" + (f", wearing {len(worn)}" if worn else ""))
        cloth, setup = look.get("cloth") or 0, look.get("setup") or 0
        if cloth and (look.get("worn", True) or not setup):
            fits = self.fitting_bodies(cloth)
            if fits:
                body = self.bodies[fits[0]]
                return ({"wear": {"body": fits[0], "cloth": cloth, "template": look.get("template"),
                                  "shade": look.get("shade") or 0.0}},
                        f"Worn by {body.name} (0x{body.setup:08X}), as ACE dresses a body with it")
            if not setup:
                why = ("is not in this dat or the clothing mod" if cloth not in self.cloths
                       else "has no look for any body in this dat")
                return None, f"Its ClothingBase 0x{cloth:08X} {why}"
        if self.resolver is None or self.resolver.setup(setup) is None:
            return None, f"Its Setup 0x{setup:08X} is not one this dat has"
        req = {"setup": setup}
        if not cloth:
            return req, f"Setup 0x{setup:08X}, no ClothingBase"
        got = self.look_of({"cloth": cloth, "setup": setup, "template": look.get("template")})
        if got["effect"] is None:
            return req, (f"Setup 0x{setup:08X} bare: ClothingBase 0x{cloth:08X} has no look for it, "
                         "so ACE applies none of it")
        req["models"] = {part: model for part, model, _s in got["effect"]}
        req["textures"] = {(part, old): new for part, _m, swaps in got["effect"] for old, new in swaps}
        # with neither a PaletteTemplate nor a Shade, ACE sends none of its ranges
        ranged = look.get("template") is not None or look.get("shade") is not None
        groups = got["groups"] if ranged else []
        req["colours"] = {"creature": setup, "base": look.get("base") or None,
                          "shade": look.get("shade") or 0.0,
                          "extra": [(ps, [(o, n)]) for ps, ranges in groups for o, n in ranges]}
        return req, (f"Setup 0x{setup:08X} in ClothingBase 0x{cloth:08X}"
                     + ("" if ranged else ", without its colours: the weenie has neither a "
                        "PaletteTemplate nor a Shade"))

    def build(self, req):
        """A Scene for a request, or a sentence saying why there is none."""
        r = self.resolver
        r.use_highres = req.get("highres", True)
        scene = Scene(req)
        models_over, over = req.get("models") or {}, req.get("textures") or {}
        layers, worn, dressed = req.get("layers"), set(), None
        if req.get("wear") and self.bodies:
            carried = self.carried(req, models_over, over)
            dressed, n_body, scene.wear = self.dress(req["wear"], carried[0] if carried else None)
            if carried:
                # another body than the one the swaps were made on: drawn as Save writes it for this body
                models_over, over = {}, {}
                scene.wear["swaps_from"], scene.wear["left_here"] = carried[2], carried[1]
                scene.wear["one_body"] = bool(req.get("one_body"))
            else:
                shared, alone = tailor.split(over)
                key = next((s for s in (dressed.setup, dress.FALLBACK.get(dressed.setup)) if s in alone), None)
                over = {**shared, **alone.get(key, {})}
            req = dict(req, setup=dressed.setup)
            worn = set(scene.wear["covers"])
            # the swaps made by hand go over what is worn
            models_over = {**dressed.parts, **models_over}
            over = {**dressed.textures, **over}
            layers = dressed.layers
            item_layers = dressed.layers[n_body:]
        base = req.get("base", dressed.base if dressed else 0)
        recolour = self.recolourer(layers, base) if layers else None
        if req.get("setup"):
            setup = r.setup(req["setup"])
            if setup is None:
                return f"0x{req['setup']:08X} is not a Setup this can read"
            scene.part_ids = list(setup.parts)
            scene.default_script = setup.default_script
            scene.default_tables = (setup.default_motion_table, setup.default_sound_table,
                                    setup.default_script_table)
            scene.placements = sorted(setup.placements)
            scene.player_shaped = slots.is_player_shaped(setup, self.skeleton)
            if req.get("colours") and not req.get("wear"):
                layers, base, scene.colours = self.creature_colours(req["setup"], setup, models_over,
                                                                    req["colours"])
                recolour = self.recolourer(layers, base) if layers else None
            # its own parts, not any swapped in: a body's slots are its own
            scene.body = slots.body_slots(setup, self.empty, self.skeleton)
            scene.where = [(o[0], o[2]) for o, _q in setup.frames()]
            parts = meshes.build(setup, r.gfx, req.get("placement", 0), models_over)
            scene.missing = [(i, models_over.get(i, g))
                             for i, g in enumerate(setup.parts)
                             if r.gfx(models_over.get(i, g)) is None]
        else:
            g = r.gfx(req["gfx"])
            if g is None:
                return f"0x{req['gfx']:08X} is not a model this can read"
            scene.part_ids = [req["gfx"]]
            parts = [meshes.place(g, (0, 0, 0), (1, 0, 0, 0))]
        body_uses = set()
        for p in parts:
            surfs = []
            for sid, floats in p.batches.items():
                s = r.surface(sid)
                old = s.texture if s is not None and s.is_image else 0
                new = over.get((p.index, old)) if old else None
                key = (p.index, sid) if new else sid
                if key not in scene.looks:
                    scene.looks[key] = r.look(sid, new, recolour)
                surfs.append((sid, old, new or old))
                if (scene.wear is not None or scene.colours is not None) and old:
                    lk = scene.looks[key]
                    scene.texture_uses[(p.index, new or old)] = (lk.palette, self.uses(lk.picture))
                    if lk.drawn_for:
                        scene.drawn_for[(p.index, new or old)] = lk.drawn_for
                if p.index in worn and scene.looks[key].rgba:
                    lk = scene.looks[key]
                    scene.worn_rgba[(p.index, new or old)] = (lk.width, lk.height, lk.rgba)
                if scene.wear is not None and p.index not in worn and scene.looks[key].opacity > 0:
                    body_uses |= self.uses(scene.looks[key].picture)
                if scene.looks[key].opacity <= 0.0:
                    continue        # a surface that shows nothing: not drawn
                scene.batches.append((p.index, key, meshes.pack(floats), len(floats) // meshes.FLOATS_PER_VERTEX))
            scene.parts.append((p.index, p.gfx_id, surfs, p.triangles))
        scene.centre, scene.radius = meshes.bounds(parts)
        scene.box = meshes.box(parts)
        if "effects" in req and req.get("setup"):
            key = scene.effects_key = (req["setup"], req.get("placement", 0))
            if tuple(req["effects"] or ()) != key:
                scene.effects = particles.gather_setup(r, r.setup(req["setup"]), req["setup"],
                                                       req.get("placement", 0), self.fx_cache)
            got = scene.effects
            if not scene.batches and got is not None and got.made and got.sphere is not None:
                scene.centre, scene.radius = got.sphere
        if scene.wear is not None:
            # an item's colour range that reaches colours the body itself
            # shows would recolour the body too
            scene.wear["clashes"] = [(pid, o, n, len(body_uses & set(range(o, o + n))))
                                     for pid, o, n in item_layers
                                     if body_uses & set(range(o, o + n))]
            # each part worn on its own, in the body's colours, for its picture
            for part in sorted(worn):
                if part in models_over:
                    got = self.build({"number": 0, "highres": False, "gfx": models_over[part],
                                      "layers": layers, "base": base,
                                      "textures": {(0, old): new for (p, old), new in over.items()
                                                   if p == part}})
                    if not isinstance(got, str):
                        scene.part_scenes[part] = got
        return scene

    def recolourer(self, layers, base):
        """A palette's colours with an object's SubPalettes laid over them,
        each palette done once per scene - only the object's base palette's:
        a picture naming any other keeps its own colours, unless it was swapped
        onto a surface whose own picture names the base (core.dat.dress)."""
        done = {}

        def recolour(pid):
            if pid != base:
                return None
            if pid not in done:
                own = self.lib.palette(pid)
                done[pid] = dress.compose(own, layers, self.lib.palette) if own else None
            return done[pid]
        return recolour

    def palette_set(self, pid):
        if pid not in self.sets:
            self.sets[pid] = dress.read_palette_set(self.lib.dat.read(pid))
        return self.sets[pid]

    def uses(self, picture):
        """The palette indices a picture uses (none if it is not paletted)."""
        if not picture:
            return set()
        if picture not in self.used:
            lib = self.high if (self.high is not None and picture in self.high.dat.files
                                and picture not in self.lib.dat.files) else self.lib
            try:
                self.used[picture] = texture.indices(lib.texture_of(picture))
            except texture.TextureError:
                self.used[picture] = set()
        return self.used[picture]

    def swatches(self, palettes, ranges):
        """{palette: [(r, g, b)]}: each palette's colours across the first
        range, every one of them, to tell the palettes of a set apart."""
        out = {}
        if not ranges:
            return out
        o, n = ranges[0][0], ranges[0][1]
        for pid in palettes:
            cols = self.lib.palette(pid)
            if cols and o < len(cols):
                out[pid] = [((c >> 16) & 255, (c >> 8) & 255, c & 255) for c in cols[o:o + max(1, n)]]
        return out

    def carried(self, req, models, textures):
        """The swaps by hand made on another body (req "swaps_on", a body's index) as Save writes
        them for the body shown (`tailor.every_body`, the same rule, with "one_body"): (the item
        with every body's look so, the facts on the swaps this body does not get (`tailor.fill_ins`),
        the name of the body they were made on) - or None when the body shown is that body, or
        shares its Setup, or there is nothing to carry."""
        w = req["wear"]
        on, c = req.get("swaps_on"), self.cloths.get(w.get("cloth") or 0)
        if c is None or on is None or not (models or textures):
            return None
        body = self.bodies[min(w.get("body", 0), len(self.bodies) - 1)]
        origin = self.bodies[min(on, len(self.bodies) - 1)]
        if origin.setup == body.setup:
            return None
        made_on = self.resolver.setup(origin.setup) if self.resolver is not None else None
        parts = list(made_on.parts) if made_on is not None else []
        try:
            effects, left = tailor.every_body(c, origin.setup, models, textures, parts, self.model_textures,
                                              bool(req.get("one_body")))
        except tailor.TailorError:
            return None
        key = next((s for s in (body.setup, dress.FALLBACK.get(body.setup)) if s in effects), None)
        facts = tailor.fill_ins(c, origin.setup, textures, [x for x in left if x[0] == key],
                                self.model_surfaces, parts)
        return (clothing.Clothing(c.clothing_id, c.icons, c.textures, c.models, effects, c.subpalettes),
                facts, origin.name)

    def model_textures(self, gfx):
        """The textures a model's surfaces show, or None when it cannot be read: which bodies a texture
        swapped on a body's own model reaches (`tailor.every_body`)."""
        got = self.model_surfaces(gfx)
        return None if got is None else {t for t in got if t}

    def model_surfaces(self, gfx):
        """The texture each of a model's surfaces shows, in order (0 for one with none), or None when
        it cannot be read: where a swapped texture sits on another body's model (`tailor.fill_ins`)."""
        sids = self.resolver.surfaces_of(gfx) if self.resolver is not None else None
        if sids is None:
            return None
        return [s.texture if s is not None else 0 for s in map(self.resolver.surface, sids)]

    def dress(self, wear, cloth=None):
        """A body from character creation wearing a ClothingBase, as
        core.dat.dress builds it, and what the panel shows of it: the body,
        whether the item has a look for it, its palette options, its range
        groups and their pieces - each with the palette its set gives at the
        item's Shade - the groups added to it, and how many SubPalettes the
        body carries. Items worn under it ("under": [(ClothingBase,
        PaletteTemplate, Shade)], a shirt or trousers under armour) go on
        first, as ACE sends clothes before armour (Creature_Networking.cs:
        123-127, 144-218), every item's ranges in the one list the body is
        drawn with. "sources" says what put each range there. Returns the
        Dressed body, how many ranges come before the item's own, and the
        info."""
        body = self.bodies[min(wear.get("body", 0), len(self.bodies) - 1)]
        pset = self.palette_set
        d = dress.dress_body(body, pset, skin_shade=wear.get("skin", 0.5),
                             hair_shade=wear.get("hair", 0.5))
        info = {"body": body.name, "setup": body.setup, "cloth": wear.get("cloth") or 0,
                "fits": None, "options": [], "option": None, "groups": [], "extra": [],
                "covers": [], "layers": 0, "shade": wear.get("shade", 0.0), "under": []}
        for cid, template, shade in wear.get("under") or ():
            cu, start = self.cloths.get(cid), len(d.layers)
            fits = cu is not None and dress.wear(d, cu, template, shade, pset)
            d.tags[start:] = [("under", cid)] * (len(d.layers) - start)
            info["under"].append({"cloth": cid, "fits": fits,
                                  "options": sorted(cu.subpalettes) if cu is not None else [],
                                  "option": dress.option_for(cu, template) if cu is not None else None})
        n_body = len(d.layers)
        c = cloth if cloth is not None else self.cloths.get(wear.get("cloth") or 0)
        if c is not None:
            shade = wear.get("shade", 0.0)
            pieces, extra = wear.get("pieces") or {}, wear.get("extra") or []
            info["fits"] = dress.wear(d, c, wear.get("template"), shade, pset, pieces, extra)
            info["options"] = sorted(c.subpalettes)
            info["option"] = dress.option_for(c, wear.get("template"))
            if info["fits"]:
                info["covers"] = [part for part, _m, _s in dress.effect_for(c, body.setup)]
                for g, (ps, ranges) in enumerate(c.subpalettes.get(info["option"], [])):
                    mem = dress.members(pset, ps)
                    info["groups"].append({
                        "set": ps, "ranges": list(ranges), "members": mem,
                        "chosen": dress.at_shade(pset, ps, shade),
                        "swatches": self.swatches(mem, ranges),
                        "pieces": self.piece_info(dress.pieces_of(c, info["option"], g, pieces), ps, shade)})
                    info["groups"][-1]["strips"] = self.strips_of(info["groups"][-1]["pieces"])
                for ps, ranges in extra:
                    info["extra"].append({"set": ps, "ranges": list(ranges),
                                          "pieces": self.piece_info([tuple(r) + (None,) for r in ranges],
                                                                    ps, shade)})
                    info["extra"][-1]["strips"] = self.strips_of(info["extra"][-1]["pieces"])
        info["layers"] = len(d.layers)
        info["sources"] = [(tag, o, n) for tag, (_p, o, n) in zip(d.tags, d.layers)]
        info["base"] = d.base
        info["shade_moves"] = self.shade_moves(info)
        return d, n_body, info

    def shade_moves(self, info):
        """Whether the item's Shade changes anything on the look an info describes: some range of
        its groups or added ranges takes a set of more than one palette (its own piece's set where
        it was given one). A set of one palette gives that palette at any Shade (PaletteSet.cs:28-48);
        what is worn under it has Shades of its own."""
        sets = [p[2] or grp["set"] for grp in info["groups"] + info["extra"] for p in grp["pieces"]]
        return dress.sets_move(self.palette_set, sets)

    def palettes_of(self, setup, models_over):
        """[(palette, surfaces)]: the palettes a Setup's paletted pictures are
        drawn through (each Surface's own, else its picture's), most used first;
        and {palette: the colours those pictures use}."""
        r, counts, used = self.resolver, {}, {}
        for i, gfx_id in enumerate(setup.parts):
            g = r.gfx(models_over.get(i, gfx_id))
            for sid in (g.surfaces if g is not None else ()):
                s = r.surface(sid)
                if s is None or not s.is_image:
                    continue
                pic, lib = r.picture_of(s.texture)
                try:
                    tex = lib.texture_of(pic) if pic else None
                except texture.TextureError:
                    tex = None
                if tex is not None and tex.fmt in texture.NEEDS_PALETTE:
                    pid = s.palette or tex.palette_id
                    counts[pid] = counts.get(pid, 0) + 1
                    used.setdefault(pid, set()).update(self.uses(pic))
        return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])), used

    def creature_colours(self, sid, setup, models_over, col):
        """A Setup coloured through a new ClothingBase of its own (a preview):
        what ACE would send for a creature whose weenie names it (DID 7) with a
        Shade or PaletteTemplate, and a PaletteBase (DID 6) of `base`, with no
        palette, part or texture rows of its own, which ACE would use instead
        (WorldObject_Networking.cs:906-976, 1015-1017; Creature_Networking.cs:
        129-140). Its ranges are the groups added ("extra"), each a set at the
        one Shade. Returns the layers, the base palette and the info the
        Colours tab shows, with the colours the Setup's pictures drawn through
        the base use ("base_uses") and the base palette's own ("base_rgb"), so
        the tab can offer what nothing added covers yet."""
        shade, extra = col.get("shade", 0.0), col.get("extra") or []
        bases, used = self.palettes_of(setup, models_over)
        base = col.get("base") or (bases[0][0] if bases else 0)
        layers, sources, shown = [], [], []
        for k, (ps, ranges) in enumerate(extra):
            for o, n in ranges:
                so, sn = dress.snap(o, n)
                if sn:
                    layers.append((dress.at_shade(self.palette_set, ps, shade), so, sn))
                    sources.append((("added", k, 0), so, sn))
            shown.append({"set": ps, "ranges": list(ranges),
                          "pieces": self.piece_info([tuple(r) + (None,) for r in ranges], ps, shade)})
            shown[-1]["strips"] = self.strips_of(shown[-1]["pieces"])
        info = {"creature": sid, "fits": True, "options": [], "option": None, "groups": [],
                "extra": shown, "under": [], "covers": [], "cloth": 0, "body": "", "shade": shade,
                "layers": len(layers), "sources": sources, "base": base, "bases": bases,
                "base_uses": sorted(used.get(base, ())),
                "base_rgb": [((c >> 16) & 255, (c >> 8) & 255, c & 255) for c in (self.lib.palette(base) or [])]}
        info["shade_moves"] = self.shade_moves(info)
        return layers, base, info

    def piece_info(self, piece_list, group_set, shade):
        """Each piece: its colours, its own set or None, the palette it takes
        at the shade, and that palette's colour at the piece's middle."""
        out = []
        for o, n, own in piece_list:
            pid = dress.at_shade(self.palette_set, own or group_set, shade)
            out.append((o, n, own, pid, self.swatches([pid], [(o, n)]).get(pid)))
        return out

    def strips_of(self, pieces):
        """For each piece (from piece_info), the colours its palette gives it,
        one per colour index: what the range bar draws."""
        out = []
        for o, n, _own, pid, _rgb in pieces:
            cols = self.lib.palette(pid) if pid else None
            out.append([((c >> 16) & 255, (c >> 8) & 255, c & 255) for c in cols[o:o + n]] if cols else [])
        return out


class Scene:
    """One view's worth of drawing, made on the worker, uploaded by the GUI."""

    def __init__(self, req):
        self.request = req
        self.number = req["number"]
        self.view = req.get("view")
        self.player_shaped = False    # the player skeleton (core.dat.slots)
        self.wear = None              # what is worn, when a body is dressed: Worker.dress
        self.part_scenes = {}         # part index -> that worn part alone, in its colours
        self.worn_rgba = {}           # (part, shown 0x05) -> (w, h, RGBA) as worn
        self.texture_uses = {}        # (part, shown 0x05) -> (its palette, the colours it uses)
        # (part, shown 0x05) -> the palette a swapped-in picture names, when drawn through another
        self.drawn_for = {}
        self.colours = None           # a Setup's colours through a new ClothingBase: Worker.creature_colours
        self.body = None              # {part index: slot} (core.dat.slots.body_slots)
        self.where = []               # (x, z) of each part in the Default pose
        self.part_ids = []
        self.placements = []
        self.parts = []           # (index, gfx id, [(surface, old 0x05, shown 0x05)], triangles)
        self.batches = []         # (part index, look key, float32 bytes, vertex count)
        self.looks = {}           # look key -> meshes.Look
        self.missing = []         # (part index, model id not in the dat)
        self.centre, self.radius = (0.0, 0.0, 0.0), 1.0
        self.box = None           # (low, high) corners round every part, None for no mesh
        self.default_script = 0   # a Setup's default PhysicsScript (0x33...), 0 for none
        self.default_tables = (0, 0, 0)   # its default MotionTable, SoundTable and PhysicsScriptTable, 0 for none
        self.effects = None       # core.dat.particles.Gathered, when read for this request
        self.effects_key = None   # (Setup, placement) whose effects go with what is shown, None for none
