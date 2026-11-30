"""Putting a kill quest's counter on the creatures that count it. No Qt.

A kill quest counts a creature when the creature carries the text property KillQuest
(PropertyString 45) with the quest's kill name; ACE reads KillQuest, KillQuest2 (49) and
KillQuest3 (50) at death (`Creature_Death.cs:44-49` in ACEmulator/ACE at aadedb3;
`PropertyString.cs` for the numbers). `plan` works out, for each project file named, what
would be written: the counter in the first of the three that is free, nothing when one of
them already holds it, and a skip, said, when all three hold other values. The panel asks
once, listing the files, and writes only on a yes (`write`): each file through
`safewrite`, in the toolkit's canonical format (only the files actually edited), the `.es`
beside it left alone. Only the files given are touched; the panel gives the current
project's own, never Base ACE's.
"""
import os
from dataclasses import dataclass

from . import safewrite
from .weenie import sqlread
from .weenie.sqlwrite import WeenieWriter

KILL_KEYS = (45, 49, 50)                   # KillQuest, KillQuest2, KillQuest3
NAMES = {45: "KillQuest", 49: "KillQuest2", 50: "KillQuest3"}
ADD, HAS, SKIP, BAD = "add", "has", "skip", "bad"
TABLE = "weenie_properties_string"


@dataclass
class Item:
    path: str
    state: str          # ADD, HAS, SKIP or BAD
    key: int = 0        # the property to write (ADD), or the one already holding the counter (HAS)
    text: str = ""      # the file as it would be written (ADD)
    bom: bool = False
    note: str = ""      # in words, for the question and the line after

    @property
    def label(self):
        return os.path.basename(self.path)


def plan(paths, counter, lookups=None):
    """[Item] for each of `paths`, what adding `counter` as a kill quest would do to it."""
    out = []
    for path in paths:
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
            text = raw.decode("utf-8-sig")
            w = sqlread.parse(text.replace("\r\n", "\n"), path)
        except (OSError, UnicodeDecodeError, sqlread.SqlParseError) as err:
            out.append(Item(path, BAD, note=f"{os.path.basename(path)} cannot be read ({getattr(err, 'said', None) or err})"))
            continue
        held = {r["type"]: r["value"] for r in w.rows(TABLE) if r.get("type") in KILL_KEYS}
        same = next((k for k in KILL_KEYS if held.get(k) == counter), None)
        if same is not None:
            out.append(Item(path, HAS, same, note=f"{os.path.basename(path)} already has {NAMES[same]} = {counter}"))
            continue
        free = next((k for k in KILL_KEYS if k not in held), None)
        if free is None:
            out.append(Item(path, SKIP, note=f"{os.path.basename(path)} already has KillQuest, KillQuest2 and "
                                             f"KillQuest3 set to other quests: left as it is"))
            continue
        rows = w.tables.setdefault(TABLE, [])
        rows.append({"object_Id": w.class_id, "type": free, "value": counter})
        rows.sort(key=lambda r: r.get("type", 0))
        new = WeenieWriter(lookups, strict=False).write(w)
        if b"\r\n" in raw:
            new = new.replace("\r\n", "\n").replace("\n", "\r\n")     # the file's own line endings kept
        out.append(Item(path, ADD, free, new, raw.startswith(b"\xef\xbb\xbf"),
                        note=f"{os.path.basename(path)}: {NAMES[free]}" + (" (the first is another quest's)" if free != 45 else "")))
    return out


def write(items, projects=None):
    """Write the ADD items, each whole through `safewrite`; every panel is told of them. Returns
    (the paths written, [words for each one that could not be])."""
    done, failed = [], []
    for it in items:
        if it.state != ADD:
            continue
        try:
            safewrite.write_text(it.path, it.text, "utf-8-sig" if it.bom else "utf-8", newline="")
            done.append(it.path)
        except OSError as err:
            failed.append(f"{it.label} not written ({err.strerror or err})")
    if done and projects is not None:
        projects.wrote(*done)
    return done, failed
