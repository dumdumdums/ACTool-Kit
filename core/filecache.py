"""What a folder's files gave last time, kept in one file a folder: its name, its read and its write.

Eight readers keep "what this file gave, by its size and mtime" beside each other in the
cache folder - the weenie index, the Project panel's other tables, the landblock GUIDs, the
stock recipes, the Appearance editor's scan, Property search's scan, the encounter model and
the quests. Each had its own copy of the same three things: the kept file's name, made from the
folder's path; the read, which trusts nothing but a blob of its own version and shape; and the
write, which never raises. Copies drift: the quests' own version number was read by nothing,
because its file was read and written through the encounter model's (`core/encounter/quests.py`),
and three of the writes went round the safe write. They are here once.

What stays with each reader is what really differs: its rows, how it compares a file's size and
time (nanoseconds in all eight now) and its loop over the folder.
Nothing here changes a byte of any kept file, so no cache is thrown away by moving to it.

- `path_for(folder, root)` is the one name: the folder's path made safe, its last 60 letters, and
  ten of its sha1, `.json`. sha1 and not `hash()`, which is seeded per process for strings: that
  would hand every run a different name and the cache would never once be read. A reader that
  keeps a second file for the folder swaps the ending (`path_for(...)[:-5] + " quests.bin"`).
- JSON: `load(path, version)` gives the kept `{file: row}` or `{}` - unreadable, not JSON, another
  version, another shape (`read` gives None for those, where a reader must tell a kept file with
  no rows from no kept file); `save(path, version, files)` writes `{"version": ..., "files": ...}`.
  `key` is the version's name in the blob where a second kind of cache shares the folder's file
  name with another number (the landblock editor's base cache, "base").
- marshal (faster for big blobs of packed rows, and Python's own, so the head carries the
  Python version too: a blob from another Python is not trusted): `load_bin`, `save_bin`, the
  blob `((version, (major, minor)), files)`.
- A save goes through `core.safewrite` (a temporary of its own beside the file, swapped in; on
  Windows the swap waits out a reader that holds the file) and never raises: a folder that
  cannot be cached is read again, not lost. It answers whether the file was written.
"""
import hashlib
import json
import marshal
import os
import re
import sys

from . import safewrite


def path_for(folder, root):
    """Where a folder's cache lives under `root`: one file per folder, named after it."""
    full = os.path.abspath(folder)
    safe = re.sub(r"[^0-9A-Za-z]+", "-", full).strip("-")
    stamp = hashlib.sha1(full.encode("utf-8")).hexdigest()[:10]
    return os.path.join(root, f"{safe[-60:]}-{stamp}.json")


def read(path, version, key="version"):
    """The `{file: row}` kept at `path` by `save` with this `version`, or None when there is none to trust."""
    try:
        with open(path, encoding="utf-8") as fh:
            blob = json.load(fh)
    except (OSError, ValueError):
        return None
    if isinstance(blob, dict) and blob.get(key) == version and isinstance(blob.get("files"), dict):
        return blob["files"]
    return None


def load(path, version, key="version"):
    """As `read`, with {} for none."""
    got = read(path, version, key)
    return {} if got is None else got


def save(path, version, files, key="version", compact=False):
    """Keep `files` at `path` under `version`. Never raises; True when it was written.
    dumps, not dump: the same text from the C encoder (dump runs Python's own), 0.03s against
    0.08s for 50,331 entries. `compact` leaves out the spaces after "," and ":"."""
    try:
        text = json.dumps({key: version, "files": files}, separators=(",", ":") if compact else None)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safewrite.write_text(path, text)
        return True
    except (OSError, ValueError, TypeError):
        return False


def _head(version):
    return (version, sys.version_info[:2])


def load_bin(path, version):
    """The `{file: row}` kept at `path` by `save_bin` with this `version` and this Python, or {}."""
    try:
        with open(path, "rb") as fh:
            blob = marshal.load(fh)
        if blob[0] == _head(version) and isinstance(blob[1], dict):
            return blob[1]
    except (OSError, ValueError, EOFError, TypeError, IndexError, KeyError):
        pass
    return {}


def save_bin(path, version, files):
    """Keep `files` at `path` under `version` and this Python. Never raises; True when written."""
    try:
        data = marshal.dumps((_head(version), files))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safewrite.write_bytes(path, data)
        return True
    except (OSError, ValueError, TypeError):
        return False
