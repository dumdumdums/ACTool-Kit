"""The NPC Builder's finished pictures, kept on disk: the race buttons' pictures and the
face grids' (each hair style's head, each eye, nose and mouth strip), as PNG bytes.

Why: "NPC Builder: the race pictures" took
3.2-3.3 s and "the face grids" 1.15-1.2 s on every opening, warm the same as cold:
nothing was kept. The panel's one worker reads the dat (`open`), then the stock NPCs
and every wearable of Base ACE (`stock`, asked at the same moment, over a second), and
only then builds the pictures, which the window thread then draws through OpenGL. With
the pictures kept, the worker hands them back with the dat (`open` reads this file), the
window puts them on at once, and only a picture not kept waits for the worker.

**What is kept**: for each picture, the PNG of the very pixmap shown (lossless: the same
pixels come back), under an entry key (`entry`) made from what the picture is of - its
kind, its cell's value, the whole build request or texture and colours it was made from,
the size it is shown at and the screen's pixel ratio. A picture of other colours, another
body or another size has another key, so a colour change still makes what it must.

**What the file is keyed to** (`key_of`): the portal dat's own path (made real and
case-folded), its size and modification time to the nanosecond, and `VERSION`, raised
whenever what is kept or how a picture is made changes. All are written in the file and
checked on reading: any that differs and nothing is used; the pictures are made again and
the file written again.

**A damaged file is never used** (as core/placelist.py): `MAGIC`, a header giving the
lengths and a CRC-32 of everything after it; a file cut short, padded or with a byte
changed reads as nothing kept. Written through core/safewrite.py; a write that fails
costs the next opening the pictures' making and nothing else.
"""
import hashlib
import json
import os
import struct
import zlib

from core import safewrite

MAGIC = b"ACTK npc pictures\n"
VERSION = 1
_HEAD = struct.Struct("<III")          # header length, body length, CRC-32 of both
_ENTRY = struct.Struct("<HI")          # entry key length, PNG length
MOST = 4000                            # entries kept at most in one file (the newest win)


def _real(path):
    return os.path.normcase(os.path.realpath(path))


def key_of(dat_path):
    """What kept pictures are made from: {"version", "path", "size", "mtime_ns"}; None
    when the dat cannot be looked at."""
    try:
        st = os.stat(dat_path)
    except OSError:
        return None
    return {"version": VERSION, "path": _real(dat_path), "size": st.st_size, "mtime_ns": st.st_mtime_ns}


def file_for(root, dat_path):
    name = hashlib.sha1(_real(dat_path).encode("utf-8", "surrogatepass")).hexdigest()[:16]
    return os.path.join(root, f"npc pictures {name}.bin")


def _canon(v):
    """A value as one text whatever order its dicts and sets were made in: a dict as its
    items sorted by their texts, a set sorted, a tuple as a list, anything else its repr."""
    if isinstance(v, dict):
        return "{" + ",".join(sorted(f"{_canon(k)}:{_canon(x)}" for k, x in v.items())) + "}"
    if isinstance(v, (set, frozenset)):
        return "<" + ",".join(sorted(_canon(x) for x in v)) + ">"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_canon(x) for x in v) + "]"
    return repr(v)


def entry(kind, value, made_from, size, ratio):
    """A picture's entry key: what it is of - its kind, its cell's value, everything it was
    made from, its size and the pixel ratio - as one text, hashed."""
    text = _canon([kind, value, made_from, size, round(float(ratio), 4)])
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def save(root, dat_path, key, pictures):
    """Keep {entry key: PNG bytes} for the dat whose key (`key_of`) is `key`. False when it
    could not be written."""
    if not root or key is None:
        return False
    items = list(pictures.items())[-MOST:]
    body = b"".join(_ENTRY.pack(len(k), len(png)) + k.encode("ascii") + png for k, png in items)
    head = json.dumps(dict(key, count=len(items))).encode("utf-8")
    blob = MAGIC + _HEAD.pack(len(head), len(body), zlib.crc32(head + body)) + head + body
    try:
        os.makedirs(root, exist_ok=True)
        safewrite.write_bytes(file_for(root, dat_path), blob)
    except OSError:
        return False
    return True


def load(root, dat_path, key):
    """{entry key: PNG bytes} kept for this dat, or {}: none kept, kept for another key
    (the dat changed, or `VERSION` did), or the file damaged in any way."""
    if not root or key is None:
        return {}
    try:
        with open(file_for(root, dat_path), "rb") as fh:
            blob = fh.read()
    except OSError:
        return {}
    try:
        if not blob.startswith(MAGIC):
            return {}
        at = len(MAGIC)
        head_len, body_len, crc = _HEAD.unpack_from(blob, at)
        at += _HEAD.size
        if zlib.crc32(blob[at:]) != crc or len(blob) - at != head_len + body_len:
            return {}
        head = json.loads(blob[at:at + head_len].decode("utf-8"))
        if any(head.get(k) != v for k, v in key.items()):
            return {}
        at += head_len
        out = {}
        for _n in range(head["count"]):
            klen, plen = _ENTRY.unpack_from(blob, at)
            at += _ENTRY.size
            out[blob[at:at + klen].decode("ascii")] = blob[at + klen:at + klen + plen]
            at += klen + plen
        return out
    except (ValueError, KeyError, IndexError, TypeError, struct.error, UnicodeDecodeError):
        return {}
