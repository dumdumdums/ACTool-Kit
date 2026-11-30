"""Saved looks: the NPC Builder's look kept under a name, to put back later. No Qt here;
the Look tab's "Saved looks" under the 3D view (panels/npcbuilder/looks.py) asks the
questions.

The Gear Knight Creator's "Saved combinations" (reference/Gear Knight Creator v15.html,
`comboLoad`/`combosave`/`comboload`/`combodel`) keep one thing under a name: the 16
plating parts' body styles. Not the name, WCID, class
name, level or stats, not what it Does: those are the NPC's, not its look.

**The file.** One JSON file in the toolkit's data folder (`core.settings.data_dir()`,
`ACTK_DATA` and `ACTK_CACHE` move it, so a test writes in its sandbox) - never in the
repo, a project or the clothing mod's folder - written through core/safewrite. A file
that cannot be read, is not this shape, or is of a newer version is said in one line
and left alone: nothing is written over it until it is moved away (`Store.damaged`). Version
2 added the clothes (a look's "worn" list); a version 1 file still reads, its looks having no
"worn" entry, and putting one of those back leaves the clothes worn as they are. A look saved with nothing worn has `"worn": []`, and
putting it back takes everything off.

**Putting one back** (`restore`) goes as far as the dat open allows and lists what it
could not: a race or sex the dat lacks puts back nothing; a body, head style, eye, nose
or mouth strip, colour, palette, borrowed head, plating texture or split piece the dat
lacks is left as the race starts it (or dropped), each said. The clothes replace the ones
worn; a worn item Base ACE lacks is left out and named. A split and clothes cannot both
show in game, but the panel asks before it makes the two (GK1), and a look put
back is no question: a look holding both is put back as saved, both, and the panel says so.
"""
import json
import os

from core import npc, npcanekshay, npcplating, npcsplit, safewrite, settings

VERSION = 2
FILE = "npc saved looks.json"
FACE_NUMBERS = ("style", "eyes", "nose", "mouth", "skin", "hair", "hair_shade", "eye colour")
WORDS = {"style": "head style", "eyes": "eyes", "nose": "nose", "mouth": "mouth", "skin": "skin colour",
         "hair": "hair colour", "hair_shade": "hair shade", "eye colour": "eye colour"}


def path():
    return os.path.join(settings.data_dir(), FILE)


def clean(name):
    """A name as kept: spaces at either end taken off, runs of spaces made one."""
    return " ".join(str(name or "").split())


class Store:
    """The saved looks, read from `where` (the data folder's file by default)."""

    def __init__(self, where=None):
        self.where = where or path()
        self.looks = {}                # name -> look (`capture`)
        self.damaged = ""              # why the file is left alone, in one line; "" when it is fine
        self.read()

    def read(self):
        self.looks, self.damaged = {}, ""
        try:
            with open(self.where, encoding="utf-8") as fh:
                blob = json.load(fh)
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            self.damaged = (f"The saved looks file could not be read ({type(e).__name__}): it is left as it is, "
                            f"and no look is saved until it is moved away: {self.where}")
            return
        if not isinstance(blob, dict) or not isinstance(blob.get("looks"), dict) \
                or not isinstance(blob.get("version"), int):
            self.damaged = ("The saved looks file is not one the toolkit wrote: it is left as it is, and no look "
                            f"is saved until it is moved away: {self.where}")
            return
        if blob["version"] > VERSION:
            self.damaged = ("The saved looks file is from a newer toolkit: it is left as it is, and no look is "
                            f"saved until it is moved away: {self.where}")
            return
        self.looks = {clean(k): v for k, v in blob["looks"].items() if clean(k) and isinstance(v, dict)}

    def names(self):
        return sorted(self.looks, key=str.casefold)

    def find(self, name):
        """The name kept that is `name`, letter case aside, or None."""
        want = clean(name).casefold()
        return next((k for k in self.looks if k.casefold() == want), None)

    def write(self):
        """Raises OSError (not written), or ValueError while the file is damaged."""
        if self.damaged:
            raise ValueError(self.damaged)
        text = json.dumps({"version": VERSION, "looks": self.looks}, indent=1, sort_keys=True, ensure_ascii=False)
        os.makedirs(os.path.dirname(self.where) or ".", exist_ok=True)
        safewrite.write_text(self.where, text + "\n")

    def put(self, name, look):
        """Keep `look` under `name` (one kept under it, letter case aside, replaced), then write."""
        old = self.find(name)
        before = dict(self.looks)
        if old is not None:
            del self.looks[old]
        self.looks[clean(name)] = look
        self._write_or_undo(before)

    def rename(self, old, new):
        before = dict(self.looks)
        look = self.looks.pop(old)
        gone = self.find(new)
        if gone is not None:
            del self.looks[gone]
        self.looks[clean(new)] = look
        self._write_or_undo(before)

    def delete(self, name):
        before = dict(self.looks)
        del self.looks[name]
        self._write_or_undo(before)

    def _write_or_undo(self, before):
        try:
            self.write()
        except (OSError, ValueError):
            self.looks = before
            raise


# ---- a look, as kept ------------------------------------------------------------------

def capture(race_id, sex_id, face, plate, split, shade, worn=()):
    """The look as kept: plain JSON (sets as sorted lists, plating parts and split pieces
    as lists of numbers)."""
    f = {k: v for k, v in face.items() if k not in ("random", "any")}
    f["random"] = sorted(face.get("random") or ())
    f["any"] = {str(k): int(v) for k, v in (face.get("any") or {}).items()}
    p = {"donor": (plate or {}).get("donor"), "style": int((plate or {}).get("style") or 0),
         "parts": sorted([int(k), kind, int(v)] for k, (kind, v) in ((plate or {}).get("parts") or {}).items())}
    s = {str(part): [[int(o), int(n), int(c)] for o, n, c in pieces] for part, pieces in (split or {}).items()}
    return {"race": int(race_id), "sex": int(sex_id), "face": f, "plate": p, "split": s, "shade": float(shade or 0),
            "worn": [dict(r) for r in (worn or ())]}


def _hex(v):
    return f"0x{int(v):08X}"


def _clothes(saved, wearables):
    """(the worn rows to put on, [what was left out, in words]) from a look's "worn" list;
    rows None when the entry is not a list (left as worn). `wearables`: the WCIDs Base ACE
    has as wearables, or None when not read yet (not checked)."""
    if not isinstance(saved, list):
        return None, ["its clothes (not readable): the clothes worn are left as they are"]
    rows, gone = [], []
    for r in saved:
        try:
            wcid = int(r["weenie_Class_Id"])
            row = dict(r, weenie_Class_Id=wcid)
        except (KeyError, TypeError, ValueError):
            gone.append("a worn row that could not be read")
            continue
        if wearables is not None and wcid not in wearables:
            gone.append(f"the worn item {wcid} (not in Base ACE)")
        else:
            rows.append(row)
    return rows, gone


def restore(look, cat, names=None, palettes=(), textures=(), wearables=None):
    """(look to put on, [what could not be put back, in words]). The look is {"race",
    "sex", "face", "plate", "split", "shade", "worn"} in the panel's own forms ("worn": the
    rows to wear in place of those worn now, or None when the look holds no clothes and what
    is worn stays), or None with one line saying why nothing is put back. `palettes` and
    `textures` are the dat's 0x04 and 0x05 ids (empty: not checked). The split is put back
    as saved whatever is worn now."""
    try:
        rid, sid, saved = int(look["race"]), int(look["sex"]), dict(look["face"])
        plate_in, split_in = dict(look.get("plate") or {}), dict(look.get("split") or {})
        shade = min(max(float(look.get("shade") or 0.0), 0.0), 1.0)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None, ["It is not a look this toolkit can read: nothing put back."]
    race = (cat or {}).get(rid)
    if race is None:
        return None, [f"Its race (heritage {rid}) is not in the dat open: nothing put back."]
    sex = race["sexes"].get(sid)
    if sex is None:
        return None, [f"Its sex ({sid}) is not one {race['name']} has in the dat open: nothing put back."]
    missed = []
    pals, texs = set(palettes or ()), set(textures or ())
    rows = None
    if "worn" in look:                       # a look saved before clothes were held has no entry
        rows, lost = _clothes(look["worn"], wearables)
        missed += lost
    if race.get("creature"):
        start = npcanekshay.default_face(race, sex)
        face = dict(start)
        for key, have in (("cloth", {c for c, _w in race["looks"]}), ("template", {t for t, _n, _c in race["templates"]})):
            v = saved.get(key)
            if v in have:
                face[key] = v
            elif v is not None:
                missed.append(f"{'its look' if key == 'cloth' else 'its colour'} {_hex(v) if key == 'cloth' else v}")
        face["shade"] = min(max(float(saved.get("shade") or 0.0), 0.0), 1.0) if face["template"] == saved.get(
            "template") else start["shade"]
        face["scale"] = _scale(saved, start)
        return {"race": rid, "sex": sid, "face": face, "plate": npcplating.empty(), "split": {}, "shade": shade,
                "worn": rows}, missed
    # the plate first: a borrowed head decides whose face it is
    plate = npcplating.empty()
    frace, fsex = race, sex
    if npcplating.gear(race):
        donor = plate_in.get("donor")
        if donor:
            if int(donor) in dict(npcplating.donors(cat)):
                plate["donor"] = int(donor)
                frace = cat[int(donor)]
                fsex = npcplating.donor_sex(frace, sid)
            else:
                missed.append(f"the borrowed head (heritage {donor}): the Gear Knight's own head")
        n = len(sex.get("styles") or ())
        plate["style"] = min(max(int(plate_in.get("style") or 0), 0), max(n - 1, 0))
        have = {p for p, _m, _b in sex.get("plating") or ()}
        parts, lost = {}, 0
        for p, kind, v in plate_in.get("parts") or ():
            ok = p in have and ((kind == npcplating.STYLE and 0 <= v < n)
                                or (kind == npcplating.TEXTURE and (not texs or v in texs)))
            if ok:
                parts[int(p)] = (kind, int(v))
            else:
                lost += 1
        if lost:
            missed.append(f"{lost} plating part{'s' if lost > 1 else ''} (its texture or body style)")
        plate["parts"] = parts
    bodies = [b for b, _n in npc.bodies(race, sex, names)]
    body = saved.get("body")
    if body not in bodies:
        if body is not None:
            missed.append(f"its body {_hex(body)}")
        body = bodies[0]
    start = npc.default_face(frace, fsex, names) if plate["donor"] is None else \
        npcplating.donor_face(frace, fsex, body, 1.0)
    face = dict(start, body=body)
    for k in FACE_NUMBERS:
        if k in saved:
            face[k] = saved[k]
    face["random"] = set(saved.get("random") or ())
    face["any"] = {}
    for part, v in (saved.get("any") or {}).items():
        if pals and int(v) not in pals:
            missed.append(f"the {npc.PART_WORDS.get(part, part)}'s palette {_hex(v)}")
        else:
            face["any"][part] = int(v)
    face["scale"] = _scale(saved, start)
    fitted = npc.fit(frace, fsex, face)
    for k in FACE_NUMBERS:
        if k in saved and fitted.get(k) != saved[k]:
            missed.append(f"its {WORDS[k]} ({saved[k]})")
    lost_random = set(saved.get("random") or ()) - fitted["random"]
    if lost_random:
        missed.append("\"Random feature on spawn\" on " + ", ".join(sorted(lost_random)))
    split = {}
    for part in npcsplit.ORDER:
        pieces = split_in.get(part)
        if not pieces:
            continue
        try:
            got = [(int(o), int(n), int(c)) for o, n, c in pieces]
        except (TypeError, ValueError):
            got = []
        o0, n0 = npcsplit.BANDS[part]
        tiles = bool(got) and got[0][0] == o0 and sum(n for _o, n, _c in got) == n0 and all(
            got[i][0] + got[i][1] == got[i + 1][0] for i in range(len(got) - 1)) and all(
            o % npcsplit.STEP == 0 for o, _n, _c in got)
        if not tiles:
            missed.append(f"the split {npc.PART_WORDS[part]}: its pieces do not fit the band")
            continue
        clean_ = []
        for o, n, c in got:
            if c and pals and (c >> 24) == 0x04 and c not in pals:
                missed.append(f"the split {npc.PART_WORDS[part]}'s palette {_hex(c)}")
                c = 0
            clean_.append((o, n, c))
        split[part] = clean_
    return {"race": rid, "sex": sid, "face": fitted, "plate": plate, "split": split,
            "shade": shade, "worn": rows}, missed


def _scale(saved, start):
    try:
        v = float(saved.get("scale"))
    except (TypeError, ValueError):
        return start["scale"]
    return round(min(max(v, 0.05), 10.0), 4)
