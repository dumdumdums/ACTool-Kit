"""What is known about each SurfaceTexture beyond its picture: who uses it, and
what colours it looks like. The Appearance editor's texture search reads these.

**Who uses it.** A Setup uses a texture when one of its parts' models has a
Surface showing it; a ClothingBase uses one when a model it puts on a body
shows it, or a texture swap names it (core.dat.clothing). Read from the dat
alone: each model's surface list, without its mesh (Resolver.surfaces_of).

**What colours it looks like.** Up to three colours that cover most of it, each
with its share of the picture: pixels quantised to 4 bits a channel (4,096
buckets), the fullest buckets averaged back to colours, see-through pixels
(alpha under 128) left out. A paletted picture is read in its own palette, as
the texture grid draws it. About 1,024 pixels of each are read, and of a DXT
picture only the blocks they sit in are decoded (core.dat.texture.sampled_rgba).
Reading every picture is still the costly part, so both answers are kept on disk per dat, under its path,
size and time, as the panel's other indexes are (core.dat.modellib.dat_index).
"""
import hashlib
import json
import os

VERSION = 1
TOP = 3                               # colours kept a texture
CLOSE = 60.0                          # a colour this near (RGB distance) counts as found


def uses(resolver, setup_ids, cloths):
    """{"setups": {texture: [Setup ids]}, "wearables": {texture: [ClothingBase
    ids]}}: who uses each texture, from the dat alone."""
    shows = {}                        # model -> textures its surfaces show

    def textures_of(gfx):
        if gfx not in shows:
            got = set()
            for sid in resolver.surfaces_of(gfx) or ():
                s = resolver.surface(sid)
                if s is not None and s.texture:
                    got.add(s.texture)
            shows[gfx] = got
        return shows[gfx]

    by_setup, by_cloth = {}, {}
    for sid in setup_ids:
        setup = resolver.setup(sid)
        for gfx in (setup.parts if setup is not None else ()):
            for tid in textures_of(gfx):
                by_setup.setdefault(tid, set()).add(sid)
    for cid, cloth in cloths.items():
        for effect in cloth.effects.values():
            for _part, model, swaps in effect:
                for tid in textures_of(model) | {new for _old, new in swaps}:
                    by_cloth.setdefault(tid, set()).add(cid)
    return {"setups": {t: sorted(s) for t, s in by_setup.items()},
            "wearables": {t: sorted(c) for t, c in by_cloth.items()}}


def overlay(found, resolver, cloths, ids):
    """`found` (from uses(), kept per dat) with the ClothingBases in `ids`
    read again from `cloths`: what the CustomClothingBase mod changes
    (core.dat.modjson) is not in the dat the answer was kept for."""
    ids = set(ids)
    if not ids:
        return found
    wear = {}
    for tid, cids in found["wearables"].items():
        kept = [c for c in cids if c not in ids]
        if kept:
            wear[tid] = kept
    extra = uses(resolver, (), {cid: cloths[cid] for cid in ids if cid in cloths})
    for tid, cids in extra["wearables"].items():
        wear[tid] = sorted(set(wear.get(tid, ())) | set(cids))
    return {"setups": found["setups"], "wearables": wear}


def colours(rgba, step=1):
    """[(r, g, b, share)]: up to TOP colours covering most of an RGBA picture,
    fullest first; every `step`-th pixel read."""
    buckets = {}
    n = 0
    for i in range(0, len(rgba) - 3, 4 * step):
        if rgba[i + 3] < 128:
            continue
        r, g, b = rgba[i], rgba[i + 1], rgba[i + 2]
        key = (r >> 4) << 8 | (g >> 4) << 4 | b >> 4
        got = buckets.get(key)
        if got is None:
            buckets[key] = [1, r, g, b]
        else:
            got[0] += 1
            got[1] += r
            got[2] += g
            got[3] += b
        n += 1
    if not n:
        return []
    best = sorted(buckets.values(), key=lambda v: -v[0])[:TOP]
    return [(v[1] // v[0], v[2] // v[0], v[3] // v[0], round(v[0] / n, 3)) for v in best]


def closeness(want, have):
    """How far a texture's colours are from a colour sought: the nearest of
    them, made nearer by how much of the picture it covers. Lower is closer;
    None for a texture with no colours known."""
    if not have:
        return None
    r, g, b = want
    return min(((r - hr) ** 2 + (g - hg) ** 2 + (b - hb) ** 2) ** 0.5 / (0.5 + share)
               for hr, hg, hb, share in have)


def cache_path(path, cache_dir, what):
    """Where an answer for this dat is kept, or None."""
    if not cache_dir:
        return None
    try:
        s = os.stat(path)
    except OSError:
        return None
    key = hashlib.sha1(f"{VERSION}|{os.path.abspath(path)}|{s.st_size}|{s.st_mtime_ns}"
                       .encode("utf-8")).hexdigest()[:16]
    return os.path.join(cache_dir, f"{what} {key}.json")


def load(where, ids):
    """A kept answer, if it is one for these textures: {texture: value}."""
    if not where:
        return None
    try:
        with open(where, encoding="utf-8") as f:
            got = json.load(f)
        if got.get("ids") != list(ids):
            return None
        return got["data"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def save(where, ids, data):
    if not where:
        return
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        tmp = where + ".part"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"ids": list(ids), "data": data}, f)
        os.replace(tmp, where)
    except OSError:
        pass


def keyed(data):
    """JSON keeps keys as strings: back to texture ids."""
    return {int(k): v for k, v in data.items()}
