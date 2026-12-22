"""One reader for the lists the toolkit keeps in one JSON file for every project.

Each such file is `{"version": n, "projects": {...}}` in the data folder, read whole, one project's
entry changed and the whole written back: the signals switched off and the templates' records
(`core/encounter/links.py`), the placeholders (`core/encounter/stubs.py`), the To place list
(`core/toplace.py`), the GitHub links (`core/githubsync.py`); `core/choices.py` keeps his own values
the same way under another key. A file that did not read used to count as an empty one, so the next
save wrote that emptiness over every other project's entries (the review of Dec 21, S6). So:

- `read(path, version)` is for showing: {} when there is no file or it does not read.
- `read_to_save(path, version)` is for a save: {} only when there is no file, or one of an older
  version (as before). A file that is there and does not read, or is a newer toolkit's, raises
  `Unread`, an `OSError` whose words say the file was left as it is, so whoever catches a refused
  write says this too. It is never moved, mended or written over here.
- `read_bytes(path)` waits for a file held for a moment on Windows, as `core/safewrite.py`'s swap
  does (`REPLACE_TRIES`, `REPLACE_STEP`, the same two Windows codes): one refused open is not a
  damaged file. The project list (`core/projects.py`) is read with it as well.
"""
import errno
import json
import os

from . import readfile, safewrite

LEFT = "the file there could not be read, so it is left as it is. Mend it, or move it away: {path}"


class Unread(OSError):
    """A kept file that is there and does not read: nothing is written over it."""

    def __init__(self, path):
        super().__init__(errno.EIO, LEFT.format(path=path))


def read_bytes(path):
    """The file's bytes, the open tried again while another program holds the file (Windows)."""
    n = 1
    while True:
        try:
            return readfile.read_bytes(path)
        except PermissionError as err:
            if getattr(err, "winerror", None) not in safewrite.IN_USE or n >= safewrite.REPLACE_TRIES:
                raise
        safewrite._sleep(safewrite.REPLACE_STEP * n)
        n += 1


def read_to_save(path, version, key="projects"):
    """The dict under `key`, to change and write back; `Unread` when the file is there and does not read."""
    try:
        blob = json.loads(read_bytes(path).decode("utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        raise Unread(path) from None
    v = blob.get("version") if isinstance(blob, dict) else None
    if not isinstance(v, int) or v > version:
        raise Unread(path)
    if v < version:
        return {}
    got = blob.get(key)
    if got is None:
        return {}
    if not isinstance(got, dict):
        raise Unread(path)
    return got


def read(path, version, key="projects"):
    """The same to show: {} when it does not read."""
    try:
        return read_to_save(path, version, key)
    except OSError:
        return {}


def write(path, version, entries, key="projects"):
    """The whole file written back, safely (`core/safewrite.py`). Raises OSError."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    safewrite.write_text(path, json.dumps({"version": version, key: entries}, indent=1))
