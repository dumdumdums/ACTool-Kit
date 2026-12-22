"""The weenies opened lately ("Home and Plan", piece 7): the Home tab's card "Opened recently".

The toolkit kept no list of recent files before this (the window keeps its tabs in the order last shown,
`core.panes`, only while they are open), so this is a short list of its own in the toolkit's settings: the last `KEEP` weenies opened as a weenie tab, latest first, each its WCID, name and file (none for
one of Base ACE's opened read-only). The shell notes each one as its weenie tab is opened or shown
(`shell/frameitems.py`, `open_item`); nothing here reads a file.

Held as JSON text under one key, so the settings store keeps it the same on Windows and Linux.
"""
import json
import os
import weakref

from . import settings

KEY = "home.recent"
KEEP = 8
_watchers = []


def recent():
    """[{"wcid", "name", "path"}] latest first; [] with none kept, or a value that does not read."""
    try:
        got = json.loads(settings.load_value(KEY, "[]") or "[]")
    except (TypeError, ValueError):
        return []
    out = []
    for e in got if isinstance(got, list) else []:
        if isinstance(e, dict) and isinstance(e.get("wcid"), int):
            out.append({"wcid": e["wcid"], "name": str(e.get("name") or ""), "path": str(e.get("path") or "")})
    return out


def _same(a, b):
    if a["path"] or b["path"]:
        return bool(a["path"]) and bool(b["path"]) and os.path.normcase(a["path"]) == os.path.normcase(b["path"])
    return a["wcid"] == b["wcid"]


def note(wcid, name, path=""):
    """A weenie opened: put first, once (by its file, or by its WCID for one of Base ACE's), the list kept at
    `KEEP`, and every watcher told."""
    try:
        wcid = int(wcid)
    except (TypeError, ValueError):
        return
    entry = {"wcid": wcid, "name": str(name or ""), "path": os.path.normpath(path) if path else ""}
    kept = [entry] + [e for e in recent() if not _same(e, entry)]
    settings.save_value(KEY, json.dumps(kept[:KEEP]))
    for ref in list(_watchers):
        method = ref()
        if method is None:
            _watchers.remove(ref)
        else:
            method()


def watch(method):
    """Call a bound method (no arguments) each time a weenie is noted. Held weakly."""
    _watchers.append(weakref.WeakMethod(method))
