"""The names of Setups, models and textures: built from a folder of weenies and
the dat, and shipped as `core/data/model names.json.gz` so a new user has them
without a weenie folder.

**What ships.** `tools/build model names.py` runs `build` over the author's
merged ACE-World folder and the retail portal dat and saves the result: every
name of every kind (core.dat.modelnames), which names are creatures', the
models that show nothing, and how many weenies it came from. Ids only - nothing
of the dat itself. Character creation's body names are not shipped: they are
read from the dat that is open, which is quick.

**How it is used** (panels/models/worker.py): with a weenie folder, the folder's
own names; without one, the shipped library. Either way the empty models come
from the shipped list when there is one, so the 15,000 models need not be read
to find them; a dat whose empty models differ from retail's would want the
library rebuilt. ACTK_MODEL_NAMES points elsewhere (the tests use it).
"""
import gzip
import hashlib
import json
import os

from . import chargen, clothing, effectlib, meshes, models, modelnames

VERSION = 1
DEFAULT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "data", "model names.json.gz")


def path():
    return os.environ.get("ACTK_MODEL_NAMES") or DEFAULT


def find_empty(resolver, gfx_ids):
    """The models that show nothing, by reading every one's surfaces (seconds).

    Only the surfaces: decoding every mesh to look at its surface list held
    every one of them afterwards (Resolver.surfaces_of).
    """
    return [g for g in gfx_ids
            if (got := resolver.surfaces_of(g)) is not None
            and meshes.shows_nothing(got, resolver.opacity)]


# Bump when what `dat_index` works out changes, so no older answer is reused.
INDEX_VERSION = 3      # 3 added "effects" (core.dat.effectlib.summary)


def dat_index(resolver, path, cache_dir=None):
    """What the Appearance editor lists, worked out from the dat once and remembered.

    {"refused": Setups that will not read, "textures": [(SurfaceTexture id,
    its portal picture, width, height)], "animated": [(Setup id, its default
    animation)] - each Setup whose default animation (SetupModel.cs:101) is an
    Animation this dat has, for the Appearance editor's "Animated Setups";
    "effects": every effect table, script and emitter and what uses each, for its
    effect libraries (core.dat.effectlib.summary: every 0x34 and 0x33 read once,
    the Setups' default scripts and tables taken from the Setups read here)}. Counting the refused Setups reads all
    5,935 and sizing the textures reads all 7,221 - over the link to the user's pc,
    1.1-1.6s and 1.6-2.0s on every open, for an answer that changes only when
    the dat does. So it is kept in `cache_dir` under the dat's path, size and
    time, as the thumbnails are, and a patched dat - or a version of this code
    that works it out differently - finds no answer and works it out again.
    The Setup and model lists themselves are not kept: the dat's directory
    gives them in a moment.
    """
    dat = resolver.dat
    st_ids = sorted(e.object_id for e in dat.of_kind(models.SURFACE_TEXTURE))
    where = None
    if cache_dir:
        try:
            s = os.stat(path)
            key = hashlib.sha1(f"{INDEX_VERSION}|{os.path.abspath(path)}|{s.st_size}|"
                               f"{s.st_mtime_ns}".encode("utf-8")).hexdigest()[:16]
            where = os.path.join(cache_dir, f"index {key}.json")
            with open(where, encoding="utf-8") as f:
                got = json.load(f)
            textures = [tuple(t) for t in got["textures"]]
            # a file of the right name and the wrong contents is not trusted
            if [t[0] for t in textures] == st_ids and isinstance(got["refused"], int):
                return {"refused": got["refused"], "textures": textures,
                        "animated": [tuple(a) for a in got["animated"]], "effects": dict(got["effects"])}
        except (OSError, ValueError, KeyError, TypeError):
            pass
    refused, animated, scripts, tables = 0, [], [], []
    for sid in sorted(e.object_id for e in dat.of_kind(models.SETUP)):
        s = resolver.setup(sid)
        if s is None:
            refused += 1
            continue
        if s.default_animation and s.default_animation in dat.files:
            animated.append((sid, s.default_animation))
        if s.default_script:
            scripts.append((sid, s.default_script))
        if s.default_script_table:
            tables.append((sid, s.default_script_table))
    effects = effectlib.summary(dat, scripts, tables)
    textures = []
    for sid in st_ids:
        # sizes are the portal picture's, so "same size" means the same thing
        # whether or not high-res is on
        pic, _lib = resolver.picture_of(sid, portal_only=True)
        head = resolver.lib.header(pic) if pic else None
        textures.append((sid, pic, head.width if head else 0, head.height if head else 0))
    if where:
        try:
            os.makedirs(cache_dir, exist_ok=True)
            tmp = where + ".part"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"refused": refused, "textures": textures, "animated": animated,
                           "effects": effects}, f)
            os.replace(tmp, where)
        except OSError:
            pass
    return {"refused": refused, "textures": textures, "animated": animated, "effects": effects}


def bodies(dat):
    """[(Setup id, "Aluvian Male")] from the dat's character creation table."""
    out = []
    blob = dat.read(chargen.FILE_ID)
    if blob:
        try:
            cg = chargen.read(blob)
        except chargen.CharGenError:
            return out
        for h in cg.heritages.values():
            for sex in h.sexes.values():
                out.append((sex.setup, f"{h.name} {sex.name}"))
    return out


def build(resolver, dat, records, empty, with_bodies=True):
    """Names from scanned weenies (core.weenie.appearance) and the dat."""
    worn = {}

    def clothing_of(cid):
        if cid not in worn:
            blob = dat.read(cid)
            try:
                worn[cid] = clothing.read(blob) if blob else None
            except clothing.ClothingError:
                worn[cid] = None
        return worn[cid]

    def setup_parts(sid):
        s = resolver.setup(sid)
        return s.parts if s is not None else None

    def model_textures(gid):
        got = resolver.surfaces_of(gid)
        if got is None:
            return None
        return [s.texture for s in map(resolver.surface, got) if s is not None and s.is_image]

    return modelnames.build(records, setup_parts, model_textures, clothing_of,
                            bodies(dat) if with_bodies else (), empty)


def save(names, to=None):
    """Write a Names (without character creation's bodies) as the library:
    gzipped JSON, each name once in a table and referred to by number, since
    the same names recur across thousands of ids (3.2MB plain, 0.6MB so)."""
    kept = {oid: {kind: c for kind, c in kinds.items() if c and kind != modelnames.BODY}
            for oid, kinds in names.by.items()}
    kept = {oid: kinds for oid, kinds in kept.items() if kinds}
    strings = sorted({n for kinds in kept.values() for c in kinds.values() for n in c})
    number = {n: i for i, n in enumerate(strings)}
    out = {"version": VERSION, "weenies": names.weenies,
           "creatures": sorted(number[n] for n in names.creatures if n in number),
           "empty": [f"{g:08X}" for g in sorted(names.empty)],
           "wearable": [f"{c:08X}" for c in sorted(names.wearable or ())],
           "strings": strings,
           "names": {f"{oid:08X}": {kind: [x for n, count in sorted(c.items(), key=lambda nc: number[nc[0]])
                                           for x in (number[n], count)]
                                    for kind, c in sorted(kinds.items())}
                     for oid, kinds in sorted(kept.items())}}
    target = to or path()
    tmp = target + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, target)
    return target


def load(src=None):
    """The shipped Names, or None if there is none or it will not read."""
    try:
        with gzip.open(src or path(), "rt", encoding="utf-8") as fh:
            got = json.load(fh)
        if got.get("version") != VERSION:
            return None
        strings = got["strings"]
        n = modelnames.Names()
        n.shipped = True
        n.weenies = int(got.get("weenies", 0))
        n.creatures = {strings[i] for i in got.get("creatures", ())}
        n.empty = {int(g, 16) for g in got.get("empty", ())}
        n.wearable = {int(c, 16) for c in got["wearable"]} if "wearable" in got else None
        for oid, kinds in got.get("names", {}).items():
            for kind, flat in kinds.items():
                n.by[int(oid, 16)][kind].update(
                    {strings[flat[i]]: flat[i + 1] for i in range(0, len(flat), 2)})
        return n
    except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError, EOFError):
        return None
