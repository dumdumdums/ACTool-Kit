"""A ClothingBase made in the workshop: built from what was changed, written
as the CustomClothingBase mod's JSON, staged, and put on the server. No Qt.

**What is made.** The Appearance editor holds changes as a preview: a range group's
pieces, groups added, and models and textures swapped by hand
(core.dat.dress.wear, panels/models/view.py). `made` turns them into a
ClothingBase that needs none of them - worn as it is, it gives the body the
same parts, textures and SubPalettes, in the same order (tests/test_tailor.py
holds it to that). Pieces in a row taking the same palette set go out as one
CloSubPalette; a piece with a set of its own starts a new one. Swaps by hand
are for the one body they were made on: that Setup's effect takes them, every
other Setup's is the item's own. `creature` makes the ClothingBase a Setup is
coloured through.

**A creature's own ClothingBase** (ACEmulator/ACE @ 212e05e,
WorldObject_Networking.cs:906-976): an object with a ClothingBase (DID 7) has
it applied only if the table has an effect for the object's own Setup (:923),
so a creature's table carries one for its Setup even with nothing swapped; its
ranges are sent only when the weenie has a Shade or a PaletteTemplate (:940),
the PaletteTemplate picking the sub-palette effect, else the first (:942-951);
and the effect's icon, when it has one, replaces the weenie's (:953-954). The
palette they go over is the weenie's PaletteBase (DID 6, :1015-1016).

**A template** is that ClothingBase and the weenie properties that go with it
(`Note`): ClothingBase, PaletteTemplate and Shade, a creature's Setup and
PaletteBase, and - in the templates the toolkit ships, taken from real weenies
(tools/build templates.py) - its icon and whatever else the client is told
about how the thing looks and moves. It is one file: the mod's JSON, with the properties in a
property of their own, "ACToolkit". The mod reads its files with
System.Text.Json and no setting that refuses a property its class lacks
(CustomClothingBase at 122145d, PatchClass.cs:32-41, :294), so it passes over
it. A template for an item that changes no ClothingBase - a weapon, a creature
as the dat has it - has the property and no tables, and is never put on the
server.

**Saved again from a template** (`carried`): a template opened in the workshop
and saved while its look is shown keeps what it was - its kind, weenie, Setup,
PaletteBase, Icon and other rows - and only its look is replaced: the new
ClothingBase, and a Shade or palette he changed. Without it, a shipped weapon
re-saved came back as a creature's template with none of its other rows.

**Staging, then the server.** The mod watches its json folder (only that
folder: JsonFileWatcher.cs:10-15) and a file there is live. So `save` writes to
a staging folder of the user's choosing, and `publish` copies one staged file
into the mod's folder - the only thing here that writes there, and only when
asked. `same_folder` says when the two are one, so the panel can ask first.
"""
import json
import os

from core import safewrite
from core.dat import dress, modjson

NOTE = "ACToolkit"          # the property the mod passes over
BASE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "data", "clothing templates")


class TailorError(Exception):
    pass


# ---- building ------------------------------------------------------------------
def _groups(cloth, option, pieces, extra):
    """The option's CloSubPalettes with the pieces and added groups written in:
    [(set, [(offset, colours)])], giving the layers dress.wear gives, in order."""
    out = []
    for g, (pset, _ranges) in enumerate(cloth.subpalettes[option]) if option is not None else ():
        run = None                    # (set, ranges): pieces in a row with one set
        for o, n, own in dress.pieces_of(cloth, option, g, pieces):
            ps = own or pset
            if run is None or run[0] != ps:
                run = (ps, [])
                out.append(run)
            run[1].append((o, n))
        if run is None:
            out.append((pset, []))    # a group with nothing to send keeps its place
    out += [(ps, [tuple(r) for r in ranges]) for ps, ranges in extra]
    return out


def _swapped(effect, models, textures, own_parts):
    """An effect with the swaps made by hand over it, as the panel draws them:
    a model swapped replaces the part's, a texture swapped replaces the swap of
    the same old texture or is added; a part the effect lacks gets an object
    effect of its own, with the body's own model unless one was swapped in."""
    parts = {part: [model, dict(swaps)] for part, model, swaps in effect}
    order = [part for part, _m, _s in effect]
    for part in sorted(set(models) | {p for p, _o in textures}):
        if part not in parts:
            if part not in models and not part < len(own_parts):
                raise TailorError(f"part {part} has a texture swapped and no model to put it on")
            parts[part] = [own_parts[part] if part < len(own_parts) else 0, {}]
            order.append(part)
        if part in models:
            parts[part][0] = models[part]
    for (part, old), new in textures.items():
        parts[part][1][old] = new
    return [(part, parts[part][0], list(parts[part][1].items())) for part in order]


def made(cloth, cid, setup, template, pieces=None, extra=(), models=None, textures=None,
         own_parts=()):
    """`cloth` as it is worn on the body `setup` in `template`, with its pieces,
    added groups and swaps by hand, as a ClothingBase of its own, `cid`."""
    effects = {s: [(p, m, list(sw)) for p, m, sw in e] for s, e in cloth.effects.items()}
    if models or textures:
        key = next((s for s in (setup, dress.FALLBACK.get(setup)) if s in effects), None)
        if key is None:
            raise TailorError(f"0x{cloth.clothing_id:08X} has no look for the body 0x{setup:08X}")
        effects[key] = _swapped(effects[key], models or {}, textures or {}, own_parts)
    subs = {t: [(ps, list(r)) for ps, r in groups] for t, groups in cloth.subpalettes.items()}
    icons = dict(cloth.icons)
    option = dress.option_for(cloth, template)
    if option is None and extra:
        option = template or 0        # an item with no colours given some
        icons[option] = 0
    if option is not None:
        subs[option] = _groups(cloth, option if option in cloth.subpalettes else None,
                               pieces or {}, extra)
    return modjson.table(cid, effects, icons, subs)


def creature(cid, setup, template, extra, models=None, textures=None, own_parts=()):
    """The ClothingBase a Setup is coloured through: an effect for the Setup
    (ACE applies nothing without one) holding the swaps made by hand, and one
    sub-palette effect of the groups added."""
    effect = _swapped([], models or {}, textures or {}, own_parts)
    return modjson.table(cid, {setup: effect}, {template or 0: 0},
                         {template or 0: [(ps, [tuple(r) for r in ranges]) for ps, ranges in extra]})


# ---- the note: the weenie properties a template carries ---------------------------
ALSO = {"d_i_d": "weenie_properties_d_i_d", "int": "weenie_properties_int",
        "float": "weenie_properties_float"}


class Note:
    """What a weenie needs to take a template's look. `kind` is "wearable" (an
    item on a body), "creature" (a Setup, coloured through a ClothingBase of
    its own if it has one) or "item" (anything else: no body to show it on).
    `also` is any other property that goes with the look, as (table, type,
    value) with the table one of ALSO's: a creature's MotionTable and scale,
    which the workshop does not show but a weenie given the Setup needs."""
    __slots__ = ("name", "kind", "cloth", "template", "shade", "setup", "base", "source", "icon", "also",
                 "wcid")

    def __init__(self, name="", kind="wearable", cloth=0, template=None, shade=None,
                 setup=0, base=0, source=0, icon=0, also=(), wcid=0):
        self.name, self.kind, self.cloth = name, kind, cloth
        self.template, self.shade = template, shade
        self.setup, self.base, self.source = setup, base, source
        self.icon, self.also = icon, [tuple(r) for r in also]
        self.wcid = wcid              # the weenie a shipped template was taken from

    def properties(self):
        """[(table, type, value)]: the weenie rows the template sets - what it
        names and nothing else. A creature coloured through a ClothingBase with
        neither a PaletteTemplate nor a Shade gets a Shade: without one of them
        ACE sends none of its ranges (WorldObject_Networking.cs:940)."""
        rows = [("weenie_properties_d_i_d", ty, value)
                for ty, value in ((1, self.setup), (6, self.base), (7, self.cloth), (8, self.icon)) if value]
        if self.template is not None:
            rows.append(("weenie_properties_int", 3, self.template))
        shade = self.shade
        if shade is None and self.kind == "creature" and self.cloth and self.template is None:
            shade = 0.0
        if shade is not None:
            rows.append(("weenie_properties_float", 12, shade))
        return rows + [(ALSO[table], ty, value) for table, ty, value in self.also]

    def as_json(self):
        d = {"Name": self.name, "Kind": self.kind}
        for key, value in (("ClothingBase", self.cloth), ("Setup", self.setup),
                           ("PaletteBase", self.base), ("Icon", self.icon), ("From", self.source)):
            if value:
                d[key] = f"0x{value:08X}"
        if self.template is not None:
            d["PaletteTemplate"] = self.template
        if self.shade is not None:
            d["Shade"] = self.shade
        if self.wcid:
            d["Weenie"] = self.wcid
        if self.also:
            d["Also"] = [[table, ty, f"0x{value:08X}" if table == "d_i_d" else value]
                         for table, ty, value in self.also]
        return d


def carried(opened, new, base_by_hand=False, ranged=False):
    """The note a template saved from the workshop is written with, when it
    was opened from another template (`opened`, shipped or staged) and what
    is shown is still that template's look; `new` is the note the save would
    write on its own. The opened template's kind, Setup, PaletteBase, Icon,
    weenie and its other rows (`also`: a creature's MotionTable, SoundTable,
    CombatTable, PhysicsEffectTable and scale, a weapon's SoundTable,
    PhysicsEffectTable and scale) are kept as they were; the look - the new
    ClothingBase, its PaletteTemplate, and a Shade or PaletteBase changed in
    the workshop (`base_by_hand`: picked by him) - replaces only the look. A
    Shade the workshop shows as it was given is kept as written, None
    included, unless the new ClothingBase has ranges (`ranged`) and neither
    a PaletteTemplate nor a Shade would remain to send them
    (WorldObject_Networking.cs:940)."""
    if opened is None:
        return new
    wearable = new.kind == "wearable"
    kind = opened.kind if (opened.kind == "wearable") == wearable else new.kind
    base = new.base if base_by_hand and new.base else opened.base
    shade = new.shade
    if shade is not None and abs(shade - (opened.shade or 0.0)) < 1e-9:
        shade = opened.shade
    if shade is None and new.template is None and ranged:
        shade = 0.0
    return Note(new.name, kind, new.cloth, new.template, shade, new.setup or opened.setup, base,
                new.source or opened.source, opened.icon, opened.also, opened.wcid)


def has_ranges(cloth):
    """Whether a ClothingBase colours anything: some range in some option."""
    return any(ranges for groups in cloth.subpalettes.values() for _ps, ranges in groups)


def _id(v, what):
    if v is None:
        return 0
    try:
        return int(v, 16) if isinstance(v, str) else int(v)
    except (TypeError, ValueError):
        raise TailorError(f"{what}: {v!r} is not an id") from None


def note_of(text, cid=0):
    """A file's note, or None when it has none: a ClothingBase file that is
    not a template. TailorError says why a note cannot be used."""
    try:
        top = json.loads(modjson._TRAILING.sub(lambda m: m.group(1) or m.group(2), text))
    except ValueError as exc:
        raise TailorError(f"not JSON: {exc}") from None
    if not isinstance(top, dict):
        raise TailorError("not a JSON object")
    raw = next((v for k, v in top.items() if k.lower() == NOTE.lower()), None)
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise TailorError(f"{NOTE} is not an object")
    f = {k.lower(): v for k, v in raw.items()}
    kind = f.get("kind", "wearable")
    if kind not in ("wearable", "creature", "item"):
        raise TailorError(f"{NOTE}: Kind {kind!r} is not wearable, creature or item")
    try:
        template = None if f.get("palettetemplate") is None else int(f["palettetemplate"])
        shade = None if f.get("shade") is None else float(f["shade"])
    except (TypeError, ValueError):
        raise TailorError(f"{NOTE}: PaletteTemplate and Shade must be numbers") from None
    also = []
    for row in f.get("also") or ():
        try:
            table, ty, value = row
            if table not in ALSO:
                raise ValueError
            also.append((table, int(ty), float(value) if table == "float" else _id(value, "Also")))
        except (TypeError, ValueError):
            raise TailorError(f"{NOTE}: Also has a row that is not [table, type, value]: {row!r}") from None
    return Note(str(f.get("name") or ""), kind, _id(f.get("clothingbase"), "ClothingBase") or cid,
                template, shade, _id(f.get("setup"), "Setup"), _id(f.get("palettebase"), "PaletteBase"),
                _id(f.get("from"), "From"), _id(f.get("icon"), "Icon"), also, _id(f.get("weenie"), "Weenie"))


# ---- the mod's JSON, written -------------------------------------------------------
def dump(cloth, note=None):
    """A ClothingBase as the mod's JSON: ids as "0x" hex strings, as the mod
    writes them, PaletteTemplate keys in plain decimal, as it must read them,
    counts as numbers; then the note. `cloth` None: the note alone."""
    top = {}
    if cloth is not None:
        top["Id"] = f"0x{cloth.clothing_id:08X}"
        top["ClothingBaseEffects"] = {
            f"0x{setup:08X}": {"CloObjectEffects": [
                {"Index": part, "ModelId": f"0x{model:08X}", "CloTextureEffects": [
                    {"OldTexture": f"0x{old:08X}", "NewTexture": f"0x{new:08X}"}
                    for old, new in swaps]}
                for part, model, swaps in objs]}
            for setup, objs in cloth.effects.items()}
        top["ClothingSubPalEffects"] = {
            str(template): {"Icon": f"0x{cloth.icons.get(template, 0):08X}", "CloSubPalettes": [
                {"Ranges": [{"Offset": o, "NumColors": n} for o, n in ranges],
                 "PaletteSet": f"0x{pset:08X}"}
                for pset, ranges in groups]}
            for template, groups in cloth.subpalettes.items()}
    if note is not None:
        top[NOTE] = note.as_json()
    return json.dumps(top, indent=2) + "\n"


# ---- ids and folders ---------------------------------------------------------------
def next_id(used):
    """The first ClothingBase id the mod can add that nothing has: one past the
    highest in use, among the ids it adds (modjson.FIRST and LAST)."""
    top = max((c for c in used if modjson.FIRST < c <= modjson.LAST), default=modjson.FIRST)
    if top >= modjson.LAST:
        raise TailorError("no ClothingBase id is left for the mod to add")
    return top + 1


def check_id(cid, dat_ids):
    """Why a new ClothingBase cannot take this id, or "". One the dat has is
    refused: the mod would merge the file over it for every item wearing it."""
    if cid in dat_ids:
        return (f"0x{cid:08X} is in the dat: saving over it would change every item that "
                f"wears it. A change gets a ClothingBase of its own")
    if not modjson.FIRST < cid <= modjson.LAST:
        return (f"the mod adds only 0x{modjson.FIRST + 1:08X} to 0x{modjson.LAST:08X}; "
                f"0x{cid:08X} would never be read")
    return ""


STAGING_PARTS = ("ACToolkit", "staging")       # the one default staging folder, under documents
OLD_STAGING_PARTS = ("AC Toolkit", "Clothing staging")    # where it was found before: carried over once


def _documents(documents):
    return os.environ.get("ACTK_DOCUMENTS") or documents or os.path.expanduser("~")


def staging_default(documents):
    """Where templates are staged until a folder is chosen: "ACToolkit\\staging"
    in the user's documents - never inside the mod's folder, which the server reads.
    ACTK_DOCUMENTS moves it, so a test never reads his."""
    return os.path.join(_documents(documents), *STAGING_PARTS)


def old_staging_default(documents):
    """The folder the default used to be: "AC Toolkit\\Clothing staging"."""
    return os.path.join(_documents(documents), *OLD_STAGING_PARTS)


def carry_staging(old, new):
    """Copy the files of the old default staging folder into the new one, once the
    caller has decided to: never over a file already there, never touching `old`.
    Returns (copied, skipped) as lists of names relative to the folder."""
    copied, skipped = [], []
    for root, _dirs, files in os.walk(old):
        for name in sorted(files):
            src = os.path.join(root, name)
            rel = os.path.relpath(src, old)
            dst = os.path.join(new, rel)
            if os.path.exists(dst):
                skipped.append(rel)
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            safewrite.copy_file(src, dst, exclusive=True)
            copied.append(rel)
    return copied, skipped


def same_folder(a, b):
    """Whether the staging folder `a` is where the mod `b` reads its files: its
    json folder, however either is spelled."""
    if not a or not b:
        return False

    def norm(p):
        return os.path.normcase(os.path.realpath(p))
    return norm(a) == norm(modjson.json_dir(b))


def save(folder, cloth, note):
    """Write a template into the staging folder as the mod's file for its id;
    the folder is made if it is not there. Returns the path."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, modjson.file_name(cloth.clothing_id))
    text = dump(cloth, note)
    # The temporary name ends .actk-tmp, not .json: the mod's watcher passes it by
    # (CustomClothingBase JsonFileWatcher.cs:13, Filter = "*.json").
    safewrite.write_text(path, text, newline="\n")
    return path


def state(staging, mod_folder, cid):
    """A staged file against the server's: "no mod folder", "not on the
    server", "on the server" (the same bytes) or "differs from the server's"."""
    if not mod_folder:
        return "no mod folder"
    there = os.path.join(modjson.json_dir(mod_folder), modjson.file_name(cid))
    if not os.path.isfile(there):
        return "not on the server"
    try:
        with open(there, "rb") as a, open(os.path.join(staging, modjson.file_name(cid)), "rb") as b:
            return "on the server" if a.read() == b.read() else "differs from the server's"
    except OSError:
        return "differs from the server's"


def files_stamp(staging, mod_folder):
    """What the JSON files in the staging folder and the mod's json folder are
    now - name, size, modified time and file id of each - so a reader that has
    them can tell when one was saved again under the same name (a ClothingBase
    applied to a weenie a second time) and read them again. Cheap: one listing
    and a stat a file."""
    out = []
    for folder in (staging, modjson.json_dir(mod_folder) if mod_folder else ""):
        if not folder:
            continue
        try:
            with os.scandir(folder) as it:
                for e in it:
                    if e.name.lower().endswith(".json") and e.is_file():
                        st = e.stat()
                        out.append((folder, e.name, st.st_size, st.st_mtime_ns, st.st_ino))
        except OSError:
            continue
    return tuple(sorted(out))


def publish(staging, mod_folder, cid):
    """Copy one staged file into the mod's json folder: live on the server.
    Returns the path written. The file is read as the mod reads it first."""
    name = modjson.file_name(cid)
    src = os.path.join(staging, name)
    try:
        with open(src, encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise TailorError(f"{name} cannot be read from staging: {exc}") from None
    try:
        modjson.parse(text, cid)
    except modjson.ModJsonError as exc:
        raise TailorError(f"{name}: the mod would not use it - {exc}") from None
    if not mod_folder or not os.path.isdir(mod_folder):
        raise TailorError("the mod's folder is not there")
    where = modjson.json_dir(mod_folder)
    dst = os.path.join(where, name)
    try:
        with open(src, "rb") as f:
            raw = f.read()
        os.makedirs(where, exist_ok=True)       # <mod>/json, the one folder the mod reads
        safewrite.write_bytes(dst, raw)         # .actk-tmp: not *.json, the watcher passes it by
    except OSError as exc:
        raise TailorError(f"{name} cannot be put on the server: {exc}") from None
    _tell_the_mod(dst)
    return dst


LATER_NS = 2_000_000        # 2 ms: past the coarsest step a file time is kept in (FAT aside)


def _tell_the_mod(path):
    """Write a file's own bytes into it again, in place.

    The mod clears its cache only when its watcher reports a file *changed*
    (CustomClothingBase `JsonFileWatcher.cs:13-17`, at `122145d`: `*.json`,
    LastWrite and FileName, and `Changed` the one event heard). A file swapped
    in by a rename is reported as renamed - and the temporary's name is not
    `*.json` - so the server kept the look it had until
    `@clear-clothing-cache`. The swap stays, so the mod can
    never read half a file; this write, of the same bytes, is what it hears.

    The write must leave a later LastWrite than the swap did. On Windows the
    clock that stamps a file moves in steps of a millisecond or more, and the
    write lands in the swap's own step, so the time is then set a step on by hand."""
    before = os.stat(path).st_mtime_ns
    with open(path, "r+b") as f:
        data = f.read()
        f.seek(0)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    after = os.stat(path)
    if after.st_mtime_ns <= before:
        os.utime(path, ns=(after.st_atime_ns, before + LATER_NS))


class Template:
    """One template found in a folder."""
    __slots__ = ("path", "note", "cloth", "shipped", "problem")

    def __init__(self, path, note, cloth, shipped, problem=""):
        self.path, self.note, self.cloth = path, note, cloth
        self.shipped, self.problem = shipped, problem


# a Template's `shipped` for one read from the templates folder's `clothing mods`
# folder (core/templateproject.py): true, so it is opened and never saved over as a
# shipped one is, and told apart from one by this value
PROJECT = "template project"

_shipped = {}


def shipped(folder=None):
    """The templates the toolkit ships with, read once: they do not change
    while it runs, and there are hundreds."""
    folder = folder or BASE_DIR
    if folder not in _shipped:
        _shipped[folder] = listing(folder, True)
    return _shipped[folder]


def read_template(path, shipped=False):
    """The template in one file, or None when the file carries no note (it is not a
    template). One that cannot be read comes back with `problem` saying why - what
    `listing` lists for it, and what File ▸ Reload from disk reads a template again with."""
    name = os.path.basename(path)
    try:
        cid = int(name[:-5], 16)
    except ValueError:
        cid = 0
    if cid >> 24 != 0x10:
        cid = 0
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
        note = note_of(text, cid)
        if note is None:
            return None
        has = any(k.lower() in ("clothingbaseeffects", "clothingsubpaleffects")
                  for k in json.loads(modjson._TRAILING.sub(lambda m: m.group(1) or m.group(2), text)))
        cloth = modjson.parse(text, cid) if cid and has else None
    except (OSError, UnicodeDecodeError, TailorError, modjson.ModJsonError) as exc:
        return Template(path, Note(name=name, cloth=cid), None, shipped, str(exc))
    return Template(path, note, cloth, shipped)


def listing(folder, shipped=False):
    """The templates in a folder, by name: every .json with a note. A file
    named as a ClothingBase carries its table; one that cannot be read is
    listed with why."""
    out = []
    try:
        names = sorted(n for n in os.listdir(folder) if n.lower().endswith(".json")
                       and os.path.isfile(os.path.join(folder, n)))
    except OSError:
        return out
    for name in names:
        t = read_template(os.path.join(folder, name), shipped)
        if t is not None:
            out.append(t)
    return sorted(out, key=lambda t: (t.note.name.lower(), t.path))
