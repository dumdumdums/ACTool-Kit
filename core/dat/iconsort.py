"""The icon sort, read back: which group each image is in, and what uses it.

tools/sort_icons.py works out, for every image in the portal dat, what points at
it - weenies, the spell and skill tables, clothing, character creation, the
DidMappers, fonts, the server's own code, hand labels - and writes the
answer to `icon sort.json` at the repo root. Working it out needs the author's
50,000 weenie files and takes the better part of a minute, so the icon browser
does not do it: it reads the file the tool wrote. That decision is the whole
point of this module. Reading the file takes about 0.07s for the 5.5MB one, so
it is done once, when a dat is opened, and every question after that is a
dictionary lookup.

A sort made from another dat would put every image in the wrong group, and say
so with confidence. So a sort is used only if it accounts for nearly all of the
dat's images (`fits`); the highres dat, opened by mistake, fails that at once.

Groups are named for what uses an image (core/dat/iconcats.py: "Weapons: Melee",
"Armor: Head", "Textures"), several joined by " + " where an image has several
uses, and a group may carry a subgroup after a colon. Character
creation's subgroup is a comma list ("eye strip, sex"), so a subgroup there is
matched as one item of that list. `menu()` turns that into the main groups, each
with its subgroups, for a dropdown.
"""
import json
import os

from . import iconcats

FILE_NAME = "icon sort.json"
DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), FILE_NAME)

NOT_PLACED = "not yet placed"

# How much of a dat a sort must account for before it is believed.
FITS = 0.99


class SortError(Exception):
    pass


def where():
    """The sort file to read: $ACTK_ICON_SORT if set, else the repo root's."""
    return os.environ.get("ACTK_ICON_SORT") or DEFAULT_PATH


def _hex(key):
    return int(key, 16)


def roles(group):
    """[(main, [subgroups])] for one group name.

    "inventory icon + clothing icon" -> [("inventory icon", []), ("clothing icon", [])]
    "inventory icon: weapons"        -> [("inventory icon", ["weapons"])]
    "character creation: eye strip, sex + texture"
        -> [("character creation", ["eye strip", "sex"]), ("texture", [])]
    """
    out = []
    for part in group.split(" + "):
        main, _colon, sub = part.partition(": ")
        subs = [s.strip() for s in sub.split(", ")] if sub else []
        out.append((main.strip(), subs))
    return out


class IconSort:
    """One `icon sort.json`, indexed by image id."""

    def __init__(self, data, path=""):
        self.path = path
        self.made = data.get("made", "")
        self.group_of = {}                    # id -> group name
        for group, ids in (data.get("groups") or {}).items():
            for key in ids:
                self.group_of[_hex(key)] = group
        self._uses = {}                       # id -> [line]
        self._names = {}                      # id -> lowercased text to search
        self._read_uses(data)

    # ---- what uses an image ----------------------------------------------------
    def _add(self, key, line, name=""):
        oid = _hex(key)
        self._uses.setdefault(oid, []).append(line)
        if name:
            self._names[oid] = self._names.get(oid, "") + "\n" + name.lower()

    def _read_uses(self, d):
        for key, rows in (d.get("icon_uses") or {}).items():
            for r in rows:
                self._add(key, f"weenie {r['wcid']} {r['name']} - {r['property']}"
                               f"  ({r['file']})", r["name"])
        for key, rows in (d.get("spell_of") or {}).items():
            for r in rows:
                self._add(key, f"spell {r['spell']} {r['name']}", r["name"])
        for key, rows in (d.get("skill_of") or {}).items():
            for r in rows:
                self._add(key, f"skill {r['skill']} {r['name']}", r["name"])
        for key, rows in (d.get("component_of") or {}).items():
            for r in rows:
                self._add(key, f"spell component {r['component']} {r['name']}",
                          r["name"])
        for key, rows in (d.get("clothing_of") or {}).items():
            for r in rows:
                self._add(key, f"clothing table {r['clothing']}, palette "
                               f"{r['palette']}")
        for field in ("chargen_of", "chargen_texture_of"):
            for key, rows in (d.get(field) or {}).items():
                for r in rows:
                    self._add(key, f"character creation: {r['category']} - "
                                   f"{r['label']}", r["label"])
        for key, rows in (d.get("interface_of") or {}).items():
            for r in rows:
                self._add(key, f"{r['table']} / {r['name']}",
                          f"{r['table']} {r['name']}")
        for key, rows in (d.get("font_of") or {}).items():
            for r in rows:
                self._add(key, f"font {r['font']}, {r['layer']}")
        for key, rows in (d.get("server_of") or {}).items():
            for r in rows:
                self._add(key, f"set by the server: {r['what']}  ({r['ace']})",
                          r["what"])
        for key, what in (d.get("by_eye") or {}).items():
            self._add(key, f"by eye: {what}", what)
        for key, group in (d.get("labelled") or {}).items():
            self._add(key, f"your label: {group}", group)
        for key, owners in (d.get("texture_of") or {}).items():
            for st in owners:
                self._add(key, f"texture in SurfaceTexture {st}")

    def uses(self, object_id):
        """Every line saying what uses this image, the weenies first."""
        return list(self._uses.get(object_id, ()))

    def group(self, object_id):
        return self.group_of.get(object_id, NOT_PLACED)

    # ---- the dropdown ----------------------------------------------------------
    def menu(self):
        """[(main, count, [(sub, count)])], in the regrouping's own order
        (`iconcats.ORDER`: weapons and armour first, what is no icon last), a group
        it does not name after those, biggest first.

        "not yet placed" comes last whatever its size: it is what is left over.
        """
        mains, subs = {}, {}
        for oid, group in self.group_of.items():
            seen = set()
            for main, ss in roles(group):
                if main not in seen:
                    seen.add(main)
                    mains[main] = mains.get(main, 0) + 1
                for s in ss:
                    key = (main, s)
                    subs[key] = subs.get(key, 0) + 1
        rank = {m: i for i, m in enumerate(iconcats.ORDER)}
        order = sorted(mains.items(), key=lambda kv: (kv[0] == NOT_PLACED, rank.get(kv[0], len(rank)),
                                                      -kv[1], kv[0]))
        return [(m, n, sorted(((s, c) for (mm, s), c in subs.items() if mm == m),
                              key=lambda sc: (-sc[1], sc[0])))
                for m, n in order]

    def only_in(self, object_id, mains):
        """Whether every role an image has is one of `mains`.

        "character creation: eye strip + texture" is only in {"texture",
        "character creation"}; "inventory icon + interface icon" is not only
        in {"interface icon"}, because something an item uses is still there.
        An image the sort does not place is in no group, so never only in any.
        """
        return all(m in mains for m, _subs in roles(self.group(object_id)))

    def in_choice(self, object_id, main, sub=None):
        """Whether an image belongs under a dropdown choice."""
        for m, ss in roles(self.group(object_id)):
            if m == main and (sub is None or sub in ss):
                return True
        return False

    # ---- searching by name -----------------------------------------------------
    def named(self, query):
        """The ids whose names contain `query`, which must be 3 characters or more."""
        q = (query or "").strip().lower()
        if len(q) < 3:
            return set()
        return {oid for oid, text in self._names.items() if q in text}

    # ---- belonging to a dat ----------------------------------------------------
    def fits(self, ids):
        """Whether this sort was made from the dat holding `ids`."""
        ids = list(ids)
        if not ids:
            return False
        known = sum(1 for i in ids if i in self.group_of)
        return known / len(ids) >= FITS


def load(path=None):
    """An IconSort from a file, or SortError saying why not."""
    path = path or where()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError as exc:
        raise SortError(f"no icon sort at {path}") from exc
    except ValueError as exc:
        raise SortError(f"{path} is not an icon sort: {exc}") from exc
    if not isinstance(data, dict) or "groups" not in data:
        raise SortError(f"{path} has no groups in it")
    return IconSort(data, path)
