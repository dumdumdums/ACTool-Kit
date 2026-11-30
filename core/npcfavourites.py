"""Texture favourites per plating part: the NPC Builder's stars on the Plating step's "Any
texture" grid (panels/npcbuilder/plating.py). No Qt here.

The Gear Knight Creator (reference/Gear Knight Creator v15.html, `favList`, `favToggle`,
`favToAllParts`, `buildFavStrip`) keeps one list of starred textures for each texture slot:
a star on a library cell stars it for the slot picked, a shift-click stars it for all 16
plating parts, and the slot's favourites are shown first ("Favourites for 9 Chest", a strip
over the grid) or alone ("Show only this slot's favourites"). Here the same: one list per
plating part, keyed by the part's number as the look file and `core/npcplating.py` key it
(0 the abdomen ... 15), in the order they were starred. Not per race or sex: the parts are
the Gear Knight's, and a texture id is the same thing in any portal dat (a favourite the dat
lacks is simply never listed, as `core/favourites.py` says of its own).

**The file.** One JSON file in the toolkit's data folder (`core.settings.data_dir()`;
`ACTK_DATA` and `ACTK_CACHE` move it, so a test writes in its sandbox) - never in the repo,
a project or the clothing mod's folder - written through core/safewrite, as `core/npclooks.py`
keeps saved looks. The Creator keeps its favourites in the browser and offers a file it
writes every five minutes; here every star is written at once. A file
that cannot be read, is not this shape, or is of a newer version is said in one line and
left alone: nothing is written over it until it is moved away (`Store.damaged`), and no
star can be put on or taken off meanwhile.

The Appearance editor's and the "Any palette" grid's stars are `core/favourites.py`'s and
are not touched here. That module's TEXTURES list (one list for every part, kept in the
settings) is what the "Any texture" grid starred before. **It is carried over once**: when this file does not exist yet and the old list holds textures,
each becomes a favourite of every plating part (what Shift+click does), written to the
file the first time the parts are known (`carry_over`), and said once. The old entry is
left as it is, never written or deleted; an old entry that does not read whole carries
nothing and says nothing. Once the file exists the old list is never read again.
"""
import json
import os

from core import favourites, safewrite, settings

VERSION = 1
FILE = "npc texture favourites.json"


def path():
    return os.path.join(settings.data_dir(), FILE)


def old_list():
    """The stars of the old one list (`core.favourites.TEXTURES`), in its order; none when
    it is empty or any part of it does not read as an id."""
    text = str(settings.load_value(favourites.TEXTURES, "") or "").strip()
    try:                               # "" reads as no id, so as nothing
        return list(dict.fromkeys(int(t, 16) for t in text.split(",")))
    except ValueError:
        return []


def _hex(v):
    return f"0x{int(v):08X}"


class Store:
    """The favourites, read from `where` (the data folder's file by default)."""

    def __init__(self, where=None):
        self.where = where or path()
        self.parts = {}                # part number -> [texture id, in the order starred]
        self.damaged = ""              # why the file is left alone, in one line; "" when it is fine
        self.carry = []                # the old list's stars, to carry over: only while there is no file
        self.read()

    def read(self):
        self.parts, self.damaged, self.carry = {}, "", []
        try:
            with open(self.where, encoding="utf-8") as fh:
                blob = json.load(fh)
        except FileNotFoundError:
            self.carry = old_list()
            return
        except (OSError, ValueError) as e:
            self.damaged = (f"The texture favourites file could not be read ({type(e).__name__}): it is left as it "
                            f"is, and no star is put on or taken off until it is moved away: {self.where}")
            return
        if not isinstance(blob, dict) or not isinstance(blob.get("parts"), dict) \
                or not isinstance(blob.get("version"), int):
            self.damaged = ("The texture favourites file is not one the toolkit wrote: it is left as it is, and no "
                            f"star is put on or taken off until it is moved away: {self.where}")
            return
        if blob["version"] > VERSION:
            self.damaged = ("The texture favourites file is from a newer toolkit: it is left as it is, and no star is "
                            f"put on or taken off until it is moved away: {self.where}")
            return
        parts = {}
        try:
            for k, ids in blob["parts"].items():
                got = list(dict.fromkeys(int(t, 16) for t in ids))
                if got:
                    parts[int(k)] = got
        except (TypeError, ValueError, AttributeError):
            self.damaged = ("The texture favourites file is not one the toolkit wrote: it is left as it is, and no "
                            f"star is put on or taken off until it is moved away: {self.where}")
            return
        self.parts = parts

    def of(self, part):
        """The part's favourites, in the order starred."""
        return list(self.parts.get(part, ()))

    def has(self, part, tid):
        return tid in self.parts.get(part, ())

    def count(self, part):
        return len(self.parts.get(part, ()))

    def write(self):
        """Raises OSError (not written), or ValueError while the file is damaged."""
        if self.damaged:
            raise ValueError(self.damaged)
        blob = {"version": VERSION,
                "parts": {str(k): [_hex(t) for t in v] for k, v in sorted(self.parts.items()) if v}}
        text = json.dumps(blob, indent=1, sort_keys=True)
        os.makedirs(os.path.dirname(self.where) or ".", exist_ok=True)
        safewrite.write_text(self.where, text + "\n")

    def set(self, parts, tid, on):
        """Star `tid` (on) or take its star off for every part in `parts`, then write. A
        part that has it already keeps its place in the order. Raises as `write` does,
        the favourites then as they were."""
        before = {k: list(v) for k, v in self.parts.items()}
        for p in parts:
            have = self.parts.get(p, [])
            if on and tid not in have:
                self.parts[p] = have + [tid]
            elif not on and tid in have:
                rest = [t for t in have if t != tid]
                if rest:
                    self.parts[p] = rest
                else:
                    self.parts.pop(p, None)
        try:
            self.write()
        except (OSError, ValueError):
            self.parts = before
            raise

    def carry_over(self, parts):
        """The old list's stars made favourites of every part in `parts` and written, once.
        Returns how many were carried (0: nothing to carry). Raises as `write` does, nothing
        then carried and the old list kept to try again."""
        if not self.carry or not parts:
            return 0
        ids = self.carry
        before = {k: list(v) for k, v in self.parts.items()}
        for p in parts:
            have = self.parts.get(p, [])
            self.parts[p] = have + [t for t in ids if t not in have]
        try:
            self.write()
        except (OSError, ValueError):
            self.parts = before
            raise
        self.carry = []
        return len(ids)

    def toggle(self, part, tid):
        """Star it for the part, or take the star off. Returns whether it is starred now."""
        on = not self.has(part, tid)
        self.set([part], tid, on)
        return on


def ordered(ids, favourites, only=False):
    """`ids` with the favourites first, in the order starred (those `ids` holds), then the
    rest in their own order; with `only`, the favourites alone."""
    have = set(ids)
    first = [t for t in favourites if t in have]
    if only:
        return first
    starred = set(first)
    return first + [t for t in ids if t not in starred]
