"""The CustomClothingBase mod's JSON, read as the server reads it: read-only.

OptimShi's CustomClothingBase mod (v1.11, the one a server runs) lets a JSON
file stand in for, or add to, a ClothingBase (0x10) in the portal dat. What the
server shows is the dat's table with the file merged over it, so the Models
panel reads the same files the same way to show what players will see. Nothing
here writes: the mod watches its folder, and a file written there is live.

Every rule below is the mod's own, read at its commit 122145d (PatchClass.cs, ClothingTableEx.cs,
HexConverter.cs, JsonConverters/ClothingTableJsonConverter.cs):

- **Which file.** `{id:X}.json` in the mod's `json` folder (PatchClass.cs:25):
  upper-case hex, no leading zeros. A file named any other way is never looked
  for. On Windows the name's case does not matter.
- **Which ids.** Every ClothingTable the dat has is merged with its file when
  one exists (PostUnpack, :70-78). An id the dat lacks is read only if it is
  above 0x10000000 and at most 0x10FFFFFF (:87): it starts as an empty stub
  table (:249-279) and the file is merged over that.
- **Merging** (:142-158). The file's base effects replace the dat's for the
  same Setup whole, and add the others; its sub-palette effects do the same per
  PaletteTemplate. Nothing is removed.
- **A file the mod cannot read** (:282-304) is logged and dropped: a ClothingBase
  the dat has keeps the dat's own; a new one stays the empty stub, so an item
  wearing it shows nothing.
- **The JSON** is System.Text.Json with trailing commas allowed and property
  names matched without regard to case (:32-38); comments are an error. Every
  uint is read by HexUintJsonConverter (HexConverter.cs: TryParseHex): a string
  "0x..." is hex, any other string or number decimal, and anything else - a
  negative, a fraction, true, null - fails the file. Base effects are keyed by
  Setup the same way (HexKeyDictionaryConverter); sub-palette effects are keyed
  by PaletteTemplate in plain decimal digits, since no converter is registered
  for that dictionary and System.Text.Json's own reads its keys. A list or an
  effect given as null fails the file too: Convert() reads straight through it.
- **A palette set may be a palette** (0x04, PreUnpack :113-131): a set of that
  one palette, which core.dat.dress.members already does.
"""
import json
import os
import re

from core.dat.clothing import Clothing

FIRST, LAST = 0x10000000, 0x10FFFFFF  # ids the mod adds when the dat lacks them
# where a server keeps the mod; ACTK_MOD moves it, so a test never reads his
FOLDER = os.environ.get("ACTK_MOD") or r"C:\ACE\Mods\CustomClothingBase"


class ModJsonError(Exception):
    pass


def file_name(cid):
    """The one name the mod looks for."""
    return f"{cid:X}.json"


def json_dir(folder):
    """The folder the files are in: always `<mod>/json`, the one folder the mod
    reads (CustomClothingBase PatchClass.cs:24, `ContentDir`), whether or not it is
    made yet; the `json` folder itself may be picked too, and is then itself."""
    if os.path.basename(os.path.normpath(folder)).lower() == "json":
        return folder
    return os.path.join(folder, "json")


# ---- the JSON, as System.Text.Json reads it -------------------------------------
class _Fraction(str):
    """A number with a fraction or an exponent: GetUInt32 refuses it."""


class _Object(list):
    """A JSON object, as its (name, value) pairs in order: names repeat."""


_TRAILING = re.compile(r'("(?:[^"\\]|\\.)*")|,(\s*[\]}])')


def _loads(text):
    # trailing commas are allowed; strings are passed over untouched
    text = _TRAILING.sub(lambda m: m.group(1) or m.group(2), text)
    try:
        return json.loads(text, object_pairs_hook=_Object, parse_float=_Fraction,
                          parse_constant=_Fraction)
    except ValueError as exc:
        raise ModJsonError(f"not JSON the mod reads: {exc}") from None


_DECIMAL = re.compile(r"\s*\+?([0-9][0-9,]*)(?:\.0*)?\s*$")
_HEX = re.compile(r"\s*([0-9A-Fa-f]+)\s*$")


def _parse_text(s):
    """HexExtensions.TryParseHex: "0x" then hex, else a decimal number."""
    if s.startswith("0x"):
        m = _HEX.match(s[2:])
        n = int(m.group(1), 16) if m else None
    else:
        m = _DECIMAL.match(s)
        n = int(m.group(1).replace(",", "")) if m else None
    return n if n is not None and n <= 0xFFFFFFFF else None


def _uint(v, where):
    if isinstance(v, str) and not isinstance(v, _Fraction):
        n = 0 if v == "0" else _parse_text(v)
    elif isinstance(v, int) and not isinstance(v, bool):
        n = v if 0 <= v <= 0xFFFFFFFF else None
    else:
        n = None
    if n is None:
        raise ModJsonError(f"{where}: {json.dumps(v) if not isinstance(v, _Fraction) else v} "
                           f"is not a number the mod reads")
    return n


def _fields(pairs, where):
    """An object's properties by lower-cased name, the last of a name winning."""
    if not isinstance(pairs, _Object):
        raise ModJsonError(f"{where}: an object was expected")
    return {k.lower(): v for k, v in pairs}


def _list(v, where):
    if not isinstance(v, list) or isinstance(v, _Object):
        raise ModJsonError(f"{where}: a list was expected")
    return v


def _entries(pairs, where, key):
    """A dictionary's entries, its keys read by `key`; a later key wins."""
    if not isinstance(pairs, _Object):
        raise ModJsonError(f"{where}: an object was expected")
    out = {}
    for k, v in pairs:
        n = key(k)
        if n is None:
            raise ModJsonError(f"{where}: the key {k!r} is not one the mod reads")
        out[n] = v
    return out


def _setup_key(k):
    return _parse_text(k)


def _template_key(k):
    return int(k) if k.isascii() and k.isdigit() and int(k) <= 0xFFFFFFFF else None


def parse(text, cid):
    """One file's table, as a Clothing; ModJsonError says why the mod would
    drop it."""
    top = _fields(_loads(text), "the file")
    if "id" in top:
        _uint(top["id"], "Id")
    effects, subs, icons = {}, {}, {}
    base = top.get("clothingbaseeffects", _Object())
    for setup, effect in _entries(base, "ClothingBaseEffects", _setup_key).items():
        where = f"ClothingBaseEffects 0x{setup:08X}"
        objs = []
        for k, obj in enumerate(_list(_fields(effect, where).get("cloobjecteffects", []),
                                      f"{where} CloObjectEffects")):
            w = f"{where} CloObjectEffects[{k}]"
            f = _fields(obj, w)
            swaps = []
            for j, tex in enumerate(_list(f.get("clotextureeffects", []), f"{w} CloTextureEffects")):
                t = _fields(tex, f"{w} CloTextureEffects[{j}]")
                swaps.append((_uint(t.get("oldtexture", 0), f"{w} OldTexture"),
                              _uint(t.get("newtexture", 0), f"{w} NewTexture")))
            objs.append((_uint(f.get("index", 0), f"{w} Index"),
                         _uint(f.get("modelid", 0), f"{w} ModelId"), swaps))
        effects[setup] = objs
    pal = top.get("clothingsubpaleffects", _Object())
    for template, effect in _entries(pal, "ClothingSubPalEffects", _template_key).items():
        where = f"ClothingSubPalEffects {template}"
        f = _fields(effect, where)
        groups = []
        for k, sub in enumerate(_list(f.get("closubpalettes", []), f"{where} CloSubPalettes")):
            w = f"{where} CloSubPalettes[{k}]"
            g = _fields(sub, w)
            ranges = []
            for j, rng in enumerate(_list(g.get("ranges", []), f"{w} Ranges")):
                r = _fields(rng, f"{w} Ranges[{j}]")
                ranges.append((_uint(r.get("offset", 0), f"{w} Offset"),
                               _uint(r.get("numcolors", 0), f"{w} NumColors")))
            groups.append((_uint(g.get("paletteset", 0), f"{w} PaletteSet"), ranges))
        icons[template] = _uint(f.get("icon", 0), f"{where} Icon")
        subs[template] = groups
    return table(cid, effects, icons, subs)


def table(cid, effects, icons, subs):
    """A Clothing from its effects, with the flat lists core.dat.clothing keeps."""
    textures = [(part, old, new) for objs in effects.values()
                for part, _m, swaps in objs for old, new in swaps]
    models = [(setup, part, model) for setup, objs in effects.items() for part, model, _s in objs]
    return Clothing(cid, icons, textures, models, effects, subs)


def merge(base, over):
    """MergeClothingTable: the file's effects replace the dat's per Setup and
    per PaletteTemplate, and add the rest; the dat's order is kept."""
    effects = dict(base.effects) if base is not None else {}
    effects.update(over.effects)
    icons = dict(base.icons) if base is not None else {}
    icons.update(over.icons)
    subs = dict(base.subpalettes) if base is not None else {}
    subs.update(over.subpalettes)
    return table(over.clothing_id, effects, icons, subs)


class Mod:
    """What the mod's folder does to the dat's clothing."""

    def __init__(self, folder):
        self.folder = folder
        self.tables = {}              # id -> its file's Clothing, as read
        self.new = set()              # ids the dat lacks, added by the mod
        self.problems = []            # (file name, what is wrong, what the server does)

    def apply(self, cloths):
        """The dat's clothing with the mod's merged over it, as the server has it."""
        out = dict(cloths)
        for cid, over in self.tables.items():
            out[cid] = merge(cloths.get(cid), over)
        return out

    def said(self):
        if not self.tables and not self.problems:
            return f"no ClothingBase files in {json_dir(self.folder)}"
        s = (f"{len(self.tables):,} ClothingBase{'s' if len(self.tables) != 1 else ''} from the mod "
             f"({len(self.tables) - len(self.new):,} merged over the dat's, {len(self.new):,} new)")
        if self.problems:
            s += f"; {len(self.problems):,} file{'s' if len(self.problems) != 1 else ''} the server would not use"
        return s


def read_folder(folder, dat_ids):
    """Every file in the mod's json folder, judged as the mod judges it.
    `dat_ids`: the ClothingBase ids the dat has."""
    mod = Mod(folder)
    where = json_dir(folder)
    if not os.path.isdir(where) and os.path.isdir(folder):
        where = ""                      # a mod folder with no json folder yet: no files
    try:
        names = sorted(n for n in (os.listdir(where) if where else ()) if n.lower().endswith(".json")
                       and os.path.isfile(os.path.join(where, n)))
    except OSError as exc:
        mod.problems.append(("", f"the folder cannot be read: {exc}", "nothing from the mod is shown"))
        return mod
    dat_ids = set(dat_ids)
    for name in names:
        stem = name[:-5]
        try:
            cid = int(stem, 16)
        except ValueError:
            mod.problems.append((name, "its name is not a ClothingBase id in hex", "never read"))
            continue
        if cid > 0xFFFFFFFF or cid >> 24 != 0x10:
            mod.problems.append((name, f"its name means 0x{cid:X}, not a ClothingBase (0x10...)", "never read"))
            continue
        if name.lower() != file_name(cid).lower():
            mod.problems.append((name, f"the mod looks for 0x{cid:08X} as {file_name(cid)}", "never read"))
            continue
        known = cid in dat_ids
        if not known and not FIRST < cid <= LAST:
            mod.problems.append((name, f"0x{cid:08X} is not in the dat, and the mod adds only "
                                       f"0x{FIRST + 1:08X}-0x{LAST:08X}", "never read"))
            continue
        try:
            with open(os.path.join(where, name), encoding="utf-8-sig") as f:
                text = f.read()
            mod.tables[cid] = parse(text, cid)
        except (OSError, UnicodeDecodeError, ModJsonError) as exc:
            mod.problems.append((name, str(exc), "the dat's own is used" if known
                                 else "an empty table: an item wearing it shows nothing"))
            if not known:
                mod.tables[cid] = table(cid, {}, {}, {})
                mod.new.add(cid)
            continue
        if not known:
            mod.new.add(cid)
    return mod
