"""Unsaved edits, kept on disk so a crash does not lose them.

Nothing writes a weenie's own file until Save is pressed. But an edit that
lives only in memory dies with the program, so every edit is also written
here - beside the file, never over it - as the exact text Save would write.
Save, or choosing to throw the edits away, removes it. Whatever is left when
the program starts again is work that was never saved, and is offered back.

One draft per weenie file, named by a hash of the file's full path, as JSON:

    path      the weenie file it belongs to
    text      what Save would have written, with the file's own line endings
    newline   that line ending
    made      when the draft was last written (seconds since the epoch)
    source    the file's size and mtime when it was opened, so a file
              changed on disk since - by another editor, or git - is said to
              be, rather than quietly overwritten by a restore and a Save
    unwritten true for a weenie whose file was never written: one handed to a
              weenie tab unsaved (the Quest builder's Emotes, his walkthrough
              of Dec 7, item 33), kept under the path its Save writes. The
              window's "Open them" opens it on this text, unsaved, where a
              draft of a file that is gone is only named

Each write goes to a temporary file first and is then moved into place, so a
crash halfway through a write leaves the previous draft, not half of one.
"""
import hashlib
import json
import os
import time

from core import safewrite


class Draft:
    __slots__ = ("path", "text", "newline", "made", "source", "unwritten")

    def __init__(self, path, text, newline, made, source, unwritten=False):
        self.path, self.text, self.newline = path, text, newline
        self.made, self.source, self.unwritten = made, source, unwritten

    def file_changed(self):
        """True when the weenie file is not as it was when the edits began:
        changed on disk since, or gone."""
        return stamp(self.path) != self.source

    def when(self):
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(self.made))


def stamp(path):
    """[size, mtime in ns] of a file, or None if it is not there."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return [st.st_size, st.st_mtime_ns]


def _norm(path):
    return os.path.normcase(os.path.abspath(path))


class Drafts:
    def __init__(self, folder):
        self.folder = folder

    def _file(self, path):
        h = hashlib.sha1(_norm(path).encode("utf-8")).hexdigest()[:20]
        return os.path.join(self.folder, f"{h}.json")

    def put(self, path, text, newline, source, unwritten=False):
        """Keep `text` as the unsaved state of `path` (`unwritten`: a file never written yet).
        True if it was written."""
        target = self._file(path)
        got = {"path": path, "text": text, "newline": newline, "made": time.time(), "source": source}
        if unwritten:
            got["unwritten"] = True
        try:
            os.makedirs(self.folder, exist_ok=True)
            safewrite.write_text(target, json.dumps(got))
        except OSError:
            return False
        return True

    def get(self, path):
        """The draft kept for `path`, or None."""
        return self._load(self._file(path), path)

    def drop(self, path):
        try:
            os.remove(self._file(path))
        except OSError:
            pass

    def all(self):
        """Every draft kept, newest first."""
        try:
            names = os.listdir(self.folder)
        except OSError:
            return []
        out = [self._load(os.path.join(self.folder, n))
               for n in names if n.endswith(".json")]
        return sorted((d for d in out if d is not None),
                      key=lambda d: d.made, reverse=True)

    def _load(self, file, path=None):
        try:
            with open(file, encoding="utf-8") as fh:
                got = json.load(fh)
            d = Draft(got["path"], got["text"], got.get("newline", "\n"),
                      float(got["made"]), got.get("source"), bool(got.get("unwritten")))
        except (OSError, ValueError, KeyError, TypeError):
            return None
        # Two paths can only share a file name through a hash collision; a
        # draft that names another file is not this one's.
        if path is not None and _norm(d.path) != _norm(path):
            return None
        return d
