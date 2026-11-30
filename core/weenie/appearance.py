"""What each weenie looks like, read from a folder of weenies fast enough to name
every Setup, model and texture in the dat by the weenies that use them.

The dat has no names for its Setups (0x02), models (0x01) or textures (0x05).
Weenies do: a weenie's name is a name for the Setup it is drawn with, for the
ClothingBase it wears, and for any part model or texture it swaps in. So this
reads, from each weenie file, only:

    weenie                        its WCID and type (index._WEENIE)
    weenie_properties_string 1    its name
    weenie_properties_d_i_d 1     Setup           (written in hex by ACE)
    weenie_properties_d_i_d 7     ClothingBase
    weenie_properties_d_i_d 6     PaletteBase
    weenie_properties_d_i_d 22    PhysicsEffectTable (which effect script each
                                  effect kind plays on it: core.dat.effectlib)
    weenie_properties_int 9       ValidLocations (where it can be worn)
    weenie_properties_int 3       PaletteTemplate
    weenie_properties_float 12    Shade
    weenie_properties_anim_part   (index, model)  (written in decimal)
    weenie_properties_texture_map (index, old, new)

the same way `core.weenie.index` reads the list: regular expressions over the
file's bytes, about a tenth of a millisecond a file, nothing parsed whole. It is
for naming, and for the Appearance editor's libraries of weenies (each shown in
its own Setup, ClothingBase, PaletteTemplate, Shade and PaletteBase, as "Edit
appearance" shows one; what those do is read in ACE in core.dat.scenes'
docstring); nothing here edits or saves. A file it cannot read is left out.

Results are cached per file by size and mtime, as the index's are, so a folder
read once is read again in the time it takes to stat it.
"""
import json
import os
import re

from .index import _NAME_ROW, _STRING_BLOCK, _WEENIE, cache_path_for, iter_sql_files
from .sqlread import MAX_FILE_BYTES

CACHE_VERSION = 5      # 5 added the PhysicsEffectTable
SETUP_DID, CLOTHING_DID, PALETTE_BASE_DID, EFFECT_TABLE_DID = 1, 7, 6, 22

_NUM = rb"(0x[0-9A-Fa-f]+|\d+)"
_DID_BLOCK = re.compile(rb"INSERT\s+INTO\s+`weenie_properties_d_i_d`.*?;", re.I | re.S)
_DID_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*" + _NUM + rb"\s*\)")
_INT_BLOCK = re.compile(rb"INSERT\s+INTO\s+`weenie_properties_int`.*?;", re.I | re.S)
_INT_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*(-?\d+)\s*\)")
VALID_LOCATIONS, PALETTE_TEMPLATE = 9, 3
_FLOAT_BLOCK = re.compile(rb"INSERT\s+INTO\s+`weenie_properties_float`.*?;", re.I | re.S)
_FLOAT_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*(-?[0-9.]+(?:[eE][+-]?\d+)?)\s*\)")
SHADE = 12
_ANIM_BLOCK = re.compile(rb"INSERT\s+INTO\s+`weenie_properties_anim_part`.*?;", re.I | re.S)
_ANIM_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*" + _NUM + rb"\s*\)")
_TEX_BLOCK = re.compile(rb"INSERT\s+INTO\s+`weenie_properties_texture_map`.*?;", re.I | re.S)
_TEX_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*" + _NUM + rb"\s*,\s*" + _NUM + rb"\s*\)")


def _int(b):
    s = b.decode("ascii")
    return int(s, 16) if s[:2] in ("0x", "0X") else int(s)


def scan_bytes(raw):
    """{"wcid", "type", "name", "setup", "clothing", "locations", "parts",
    "textures", "base", "template", "shade", "effects"} or None ("effects" the
    PhysicsEffectTable, 0 for none); "template" and "shade" are
    None where the weenie has none, as ACE tells "none" from 0 (scenes.py)."""
    m = _WEENIE.search(raw)
    if m is None:
        return None
    name = ""
    block = _STRING_BLOCK.search(raw)
    if block:
        row = _NAME_ROW.search(block.group(0))
        if row:
            name = row.group(1).decode("utf-8", "replace").replace("''", "'")
    out = {"wcid": int(m.group(1)), "type": int(m.group(3)), "name": name, "setup": 0, "clothing": 0,
           "locations": 0, "parts": [], "textures": [], "base": 0, "template": None, "shade": None,
           "effects": 0}
    block = _DID_BLOCK.search(raw)
    if block:
        for ty, value in _DID_ROW.findall(block.group(0)):
            ty = int(ty)
            if ty == SETUP_DID:
                out["setup"] = _int(value)
            elif ty == CLOTHING_DID:
                out["clothing"] = _int(value)
            elif ty == PALETTE_BASE_DID:
                out["base"] = _int(value)
            elif ty == EFFECT_TABLE_DID:
                out["effects"] = _int(value)
    block = _INT_BLOCK.search(raw)
    if block:
        for ty, value in _INT_ROW.findall(block.group(0)):
            if int(ty) == VALID_LOCATIONS:
                out["locations"] = int(value) & 0xFFFFFFFF
            elif int(ty) == PALETTE_TEMPLATE:
                out["template"] = int(value)
    block = _FLOAT_BLOCK.search(raw)
    if block:
        for ty, value in _FLOAT_ROW.findall(block.group(0)):
            if int(ty) == SHADE:
                try:
                    out["shade"] = float(value)
                except ValueError:
                    pass
    block = _ANIM_BLOCK.search(raw)
    if block:
        out["parts"] = [(int(i), _int(v)) for i, v in _ANIM_ROW.findall(block.group(0))]
    block = _TEX_BLOCK.search(raw)
    if block:
        out["textures"] = [(int(i), _int(o), _int(n))
                           for i, o, n in _TEX_ROW.findall(block.group(0))]
    return out


def scan_file(path):
    try:
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return None
        with open(path, "rb") as fh:
            return scan_bytes(fh.read())
    except OSError:
        return None


def scan_folder(folder, cache_root=None, on_progress=None, should_stop=None, paths_out=None):
    """[record] for every weenie under a folder, using and refreshing the cache.

    `on_progress(done, total)` is called every 2,000 files. `paths_out`, a list, is given
    each record's file, in the records' order (File ▸ Reload from disk reads a weenie
    picked from a project's library again from its file)."""
    paths = list(iter_sql_files(folder))
    cache_file = cache_path_for(folder, cache_root) if cache_root else None
    old = {}
    if cache_file:
        try:
            with open(cache_file, encoding="utf-8") as fh:
                blob = json.load(fh)
            if blob.get("version") == CACHE_VERSION:
                old = blob.get("files", {})
        except (OSError, ValueError, AttributeError):
            old = {}
    new, out = {}, []
    read = 0                        # files read again rather than taken from the cache
    for i, path in enumerate(paths):
        if should_stop is not None and should_stop():
            break
        try:
            st = os.stat(path)
        except OSError:
            continue
        key = [st.st_size, st.st_mtime_ns]
        hit = old.get(path)
        if hit is not None and hit[0] == key:
            rec = hit[1]
        else:
            rec = scan_file(path)
            read += 1
        new[path] = [key, rec]
        if rec is not None:
            out.append(rec)
            if paths_out is not None:
                paths_out.append(path)
        if on_progress is not None and (i + 1) % 2000 == 0:
            on_progress(i + 1, len(paths))
    # Written only when it would say something new: a file read again, or one
    # come or gone. Rewriting it unchanged was 2.0s of the 2.4s a warm scan of
    # his 50,316 weenies took (linked VM).
    if cache_file and (read or new.keys() != old.keys()):
        try:
            os.makedirs(os.path.dirname(cache_file), exist_ok=True)
            tmp = cache_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                # dumps, not dump: the same text from the C encoder, about 4x
                # faster on 50,000 entries (0.07s against 0.28s)
                fh.write(json.dumps({"version": CACHE_VERSION, "files": new}))
            os.replace(tmp, cache_file)
        except (OSError, ValueError, TypeError):
            pass
    return out


# ---- the Appearance editor's libraries of weenies ------------------------------
# One row a weenie: (wcid, name, library, setup, ClothingBase, PaletteTemplate,
# Shade, PaletteBase, ValidLocations, PhysicsEffectTable). Ten recolours of one
# armour are ten rows.
CREATURES, GEAR, OBJECTS = "creatures", "gear", "objects"
WCID, NAME, LIBRARY, SETUP, CLOTH, TEMPLATE, SHADE_AT, BASE, LOCATIONS, EFFECT_TABLE = range(10)
# WeenieType: Creature 10, Vendor 12, Cow 15, GamePiece 61, Pet 69, CombatPet 71 -
# the types ACE builds a Creature or a kind of one for (core.dat.modelnames)
CREATURE_TYPES = frozenset({10, 12, 15, 61, 69, 71})
# EquipMask (ACE.Entity/Enum/EquipMask.cs): Clothing | Armor | Cloak, the slots ACE
# dresses a body from (core.dat.modelnames.COVERS), and MeleeWeapon, Shield,
# MissileWeapon, MissileAmmo, Held and TwoHanded. Which list a weenie is in is the
# toolkit's sorting alone; nothing here is a mechanic of the server's.
COVERS = 0x80000000 | 0x1FF | 0x7E00 | 0x08000000
WIELDED = 0x100000 | 0x200000 | 0x400000 | 0x800000 | 0x1000000 | 0x2000000
GEAR_SLOTS = COVERS | WIELDED
LIBRARY_VERSION = 3     # 3 added the PhysicsEffectTable


def library_of(rec):
    """Which library a weenie is listed in: a creature by its type, then armour and
    weapons by where they are worn or wielded, else an object."""
    if rec["type"] in CREATURE_TYPES:
        return CREATURES
    if rec["locations"] & GEAR_SLOTS:
        return GEAR
    return OBJECTS


def look_row(rec):
    """A weenie's row, or None when it has neither a Setup nor a ClothingBase to show."""
    if not rec or not (rec.get("setup") or rec.get("clothing")):
        return None
    return (rec["wcid"], rec.get("name") or "", library_of(rec), rec.get("setup") or 0,
            rec.get("clothing") or 0, rec.get("template"), rec.get("shade"), rec.get("base") or 0,
            rec.get("locations") or 0, rec.get("effects") or 0)


def row_order(row):
    return (row[WCID], row[NAME].strip().lower())


def wear_request(row):
    """What "Edit appearance" sends for a weenie, from its row - with no "wcid",
    so showing one from a library never makes it the weenie "Apply" goes back to."""
    return {"cloth": row[CLOTH], "setup": row[SETUP], "base": row[BASE], "template": row[TEMPLATE],
            "shade": row[SHADE_AT], "worn": bool(row[LOCATIONS] & COVERS),
            "name": f"{row[WCID]} {row[NAME]}".strip()}


def reread(path, wcid):
    """A weenie's file read again for File ▸ Reload from disk: (what "Edit appearance"
    sends for it, "") - the Setup, ClothingBase, PaletteBase, PaletteTemplate, Shade,
    PhysicsEffectTable and where it is worn, with its "wcid" and "name" - or (None, why
    not) when the file is gone, is not a weenie, is another weenie now, or no longer has
    a Setup or a ClothingBase to show."""
    if not os.path.isfile(path):
        return None, "the file is not there any more"
    rec = scan_file(path)
    if rec is None:
        return None, "it could not be read as a weenie"
    if rec["wcid"] != wcid:
        return None, f"it holds weenie {rec['wcid']} now, not {wcid}"
    row = look_row(rec)
    if row is None:
        return None, "it has neither a Setup nor a ClothingBase to show now"
    return dict(wear_request(row), wcid=wcid, effects=rec.get("effects") or 0), ""


def base_rows(cache_root=None, should_stop=None):
    """Every row of base ACE's weenies (the shipped library, core.baselib), sorted
    by WCID: about 5s to read every text, so kept in `cache_root` under the
    library's identity and read from there after. [] with no library."""
    from core import baselib
    try:
        lib = baselib.open()
    except baselib.Missing:
        return []
    where = None
    if cache_root:
        import hashlib
        key = hashlib.sha1(f"{LIBRARY_VERSION}|{lib.identity()}".encode("utf-8")).hexdigest()[:16]
        where = os.path.join(cache_root, f"library looks {key}.json")
        try:
            with open(where, encoding="utf-8") as fh:
                return [tuple(r) for r in json.load(fh)]
        except (OSError, ValueError, TypeError):
            pass
    rows = []
    for _key, raw in lib.each("weenies"):
        if should_stop is not None and should_stop():
            return []
        row = look_row(scan_bytes(raw))
        if row is not None:
            rows.append(row)
    rows.sort(key=row_order)
    if where:
        try:
            os.makedirs(cache_root, exist_ok=True)
            tmp = where + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(rows))
            os.replace(tmp, where)
        except OSError:
            pass
    return rows


def folder_rows(folders, cache_root=None, files=None):
    """The rows of every weenie in these folders (a project's), sorted by WCID; a
    WCID in two files counts once, the first folder's. `files`, a dict, is given
    {WCID: the file it was read from} for those."""
    seen, rows = set(), []
    for folder in folders:
        if not folder or not os.path.isdir(folder):
            continue
        found = []
        for rec, path in zip(scan_folder(folder, cache_root=cache_root, paths_out=found), found):
            row = look_row(rec)
            if row is not None and row[WCID] not in seen:
                seen.add(row[WCID])
                rows.append(row)
                if files is not None:
                    files[row[WCID]] = path
    rows.sort(key=row_order)
    return rows
