"""Typing in the NPC Builder's SQL tab: what is typed is read back into the picks where
a pick can hold it, and the rest is kept as typed. No Qt: the panel
(panels/npcbuilder/view.py) reads the picks back and shows the words.

His answers to the rules: "q1. A / q2. a / q3. a / yes to yours" - a pick changed after
typing wins and says so; a typed stat is kept and the stats pick says "edited"; every
copy on the Many tab carries what is kept.

**How.** The panel parses the text (`core.sqledit`), reads back into the picks what
differs from what the picks wrote just before (the name, class name, level, the three
ticks, the clothes, what it Does: `changed_picks`), makes the NPC again from the picks
(`base`), and keeps whatever of the typed weenie still differs from it (`keep`): a
`Typed`. Every later `make` lays it over the NPC the picks make (`lay`), so Save, the
"not saved" line and every Many copy carry it. What is kept, by kind of table:

* a property (int, int64, bool, float, string, DID, IID; a position by its type): its
  typed value, or that it was deleted (`GONE`);
* the four stats tables (`npc.STAT_TABLES`): together and whole, as typed;
* the emote sets: whole, as typed (when they do not read back as what the Actions tab
  writes);
* the weenie's type;
* any other table (the create list, spells, a generator, a book...): the rows typed
  that the picks do not write, and the picks' rows deleted.

**Not kept** (`IGNORED`, said in words): the WCID and `last_Modified` (Save chooses
them); the values every NPC the builder makes carries (`FIXED`); and, while the NPC has
a look file, its ClothingBase and Shade, which that file decides (`LOOK_FILE`).

**A pick changed later wins** (`replaced`): each kept property, the stats, the emotes
and the type remember what the picks wrote when it was typed; when the picks write
something else there later, the typed value goes and the panel names the tab. Rows
typed into another table never clash and stay.

With nothing typed, `lay` is never called: what Save writes is what it wrote before
typing was possible, byte for byte.

**The look read back** (the second pull request; his rules (1), (4) and (5) (a), "yes to
yours"). Only a look row typed otherwise than the picks wrote just before is looked at
(`_touched`): a row he did not touch is never taken, so a race typed over carries none
of the old race's rows with it, and the builder's own SQL typed back unchanged changes
no pick. `typed_race` reads the race and sex - HeritageGroup (int 188) or the race's
name (string 4); Gender (int 113) or "Male"/"Female" (string 3); an Anekshay by its
Setup (DID 1) - and the panel then picks them as a click on the Look tab would, which
sets again what that race or sex lacks. `face_back` reads the rest into the face of the
race and sex then picked: the body (DID 1) where that race and sex have it; the head by
its model (DID 18) or style number (int 9012) where the sex lists it; eyes, nose and
mouth (DIDs 9-14) where the sex lists the texture pair; skin, hair and eye colour (DIDs
17, 15, 16) - one of the race's own, else any 0x04 palette, which "any palette" takes;
the size (float 39); an Anekshay's look, colour and shade (DID 7, int 3, float 12). A
face row deleted is a "Random feature on spawn". A value no pick can take is kept as
typed, the pick left, and said (`Typed.refused`: the sentence, in place of "Kept as
typed" for that row); a Gear Knight's own helm has no eyes, nose or mouth to pick, and
one with another race's head keeps its race, sex and body as that head sets them.
Every row read here is the Look tab's when a pick replaces it later (`LOOK_KEYS`).
"""
import copy
from dataclasses import dataclass, field

from . import npc
from . import npcaction as D
from .enums._generated import ENUMS
from .weenie.model import EmoteSet

T_INT64, T_IID, T_POSITION = "weenie_properties_int64", "weenie_properties_i_i_d", "weenie_properties_position"
PROP_TABLES = {npc.T_INT: ("PropertyInt", "int"), T_INT64: ("PropertyInt64", "int64"),
               npc.T_BOOL: ("PropertyBool", "bool"), npc.T_FLOAT: ("PropertyFloat", "float"),
               npc.T_STRING: ("PropertyString", "string"), npc.T_DID: ("PropertyDataId", "DID"),
               T_IID: ("PropertyInstanceId", "IID")}
STATS = "stats"
EMOTES = "emotes"
TYPE = ("weenie", "type")
CLOTHING_BASE, SHADE = 7, 12
# what every NPC the builder makes carries, the same on all (core.npc.new_weenie)
FIXED = frozenset([(npc.T_INT, k) for k, _v in npc.STOCK_INTS] + [(npc.T_FLOAT, k) for k, _v in npc.STOCK_FLOATS]
                  + [(npc.T_BOOL, npc.B_STUCK), (npc.T_STRING, npc.S_TEMPLATE)])
LOOK_FILE = frozenset([(npc.T_DID, CLOTHING_BASE), (npc.T_FLOAT, SHADE)])
_SKIP = ("object_Id", "_comment", "id")
# the look's rows: what the Look tab writes (a typed one it replaces is said to be the Look tab's)
HERITAGE, GENDER, HAIRSTYLE = (npc.T_INT, npc.I_HERITAGE), (npc.T_INT, npc.I_GENDER), (npc.T_INT, npc.I_HAIRSTYLE)
SEX_WORD, RACE_WORD = (npc.T_STRING, npc.S_SEX), (npc.T_STRING, npc.S_HERITAGE)
SETUP, HEAD, SCALE = (npc.T_DID, npc.D_SETUP), (npc.T_DID, npc.D_HEAD), (npc.T_FLOAT, npc.F_SCALE)
CLOTH, TEMPLATE, CSHADE = (npc.T_DID, CLOTHING_BASE), (npc.T_INT, 3), (npc.T_FLOAT, SHADE)
PAIRS = (("eyes", "Eyes", (npc.T_DID, npc.D_EYES), (npc.T_DID, npc.D_EYES_OLD)),
         ("nose", "Nose", (npc.T_DID, npc.D_NOSE), (npc.T_DID, npc.D_NOSE_OLD)),
         ("mouth", "Mouth", (npc.T_DID, npc.D_MOUTH), (npc.T_DID, npc.D_MOUTH_OLD)))
COLOURS = ((npc.SKIN, "Skin colour", (npc.T_DID, npc.D_SKIN)), (npc.HAIR, "Hair colour", (npc.T_DID, npc.D_HAIR)),
           (npc.EYECOLOUR, "Eye colour", (npc.T_DID, npc.D_EYECOLOUR)))
LOOK_KEYS = frozenset([HERITAGE, GENDER, HAIRSTYLE, SEX_WORD, RACE_WORD, SETUP, HEAD, SCALE, CLOTH, TEMPLATE, CSHADE]
                      + [k for _p, _w, new, old in PAIRS for k in (new, old)] + [k for _p, _w, k in COLOURS]
                      + [(npc.T_DID, k) for k in (npc.D_MOTION, npc.D_SOUND, npc.D_COMBAT, npc.D_BASE,
                                                  npc.D_PHYSICS)])
KEPT_LOOK = "kept as typed; the Look tab still shows its own."

# ---- a stock NPC's look read back (open item 18; his answers N1-N4, Dec 8) --------------------
# The tables character creation sets for a race and sex: one an NPC has of its own, or lacks, is kept as
# it is and said, never blocking its look.
CHARGEN_TABLES = frozenset((npc.T_DID, k) for k in (npc.D_MOTION, npc.D_SOUND, npc.D_COMBAT, npc.D_BASE,
                                                     npc.D_PHYSICS))
# an NPC's own outfit: a ClothingBase of the dat's, with its PaletteTemplate and Shade
OUTFIT_KEYS = frozenset([CLOTH, TEMPLATE, CSHADE])
RACE_WORDS = frozenset([RACE_WORD, SEX_WORD])
# the face's rows: part of a face pinned that the picks cannot hold keeps the look from reading back
FACE_KEYS = frozenset([HEAD, HAIRSTYLE] + [k for _p, _w, new, old in PAIRS for k in (new, old)]
                      + [k for _p, _w, k in COLOURS])
def ace_race(w):
    """(HeritageGroup, Gender) as ACE reads them for a creature's face: int 188 and int 113, and only
    where one is absent the string, HeritageGroup (string 4) with its apostrophes taken out and Sex
    (string 3), parsed as the enum's name with case ignored (`core.npc.heritage_of`); None for one it
    cannot read. (.NET's parse would also take a number in words; no stock NPC has one, and None leaves
    the look unread and the file as it is.)
    ACE: `Creature.GenerateNewFace`, Creature.cs:151-162 at 7aab12b (the same at 7233b0e, a server's),
    run for every creature but a player as it is made (Creature.cs:94-96, both constructors, :66 and :75);
    it sets the two ints it read, so a spawned NPC has them either way."""
    ints, words = w.props(npc.T_INT), w.props(npc.T_STRING)
    race, sex = ints.get(npc.I_HERITAGE), ints.get(npc.I_GENDER)
    if race is None:
        race = npc.heritage_of(words.get(npc.S_HERITAGE), ENUMS["HeritageGroup"])
    if sex is None:
        want = str(words.get(npc.S_SEX) or "").casefold()     # Sex is parsed as it is: no apostrophe taken out
        sex = next((v for k, v in ENUMS["Gender"].items() if k.casefold() == want and v), None)
    return race, sex


def race_ints(w):
    """{key: value}: int 188 and int 113 where the weenie lacks them and ACE reads them from its strings
    (`ace_race`): what Save writes for such an NPC, as for the builder's own. Writing
    them changes nothing a player sees: ACE sets the same two at spawn before anything reads them."""
    ints = w.props(npc.T_INT)
    race, sex = ace_race(w)
    out = {}
    if ints.get(npc.I_HERITAGE) is None and race is not None:
        out[HERITAGE] = int(race)
    if ints.get(npc.I_GENDER) is None and sex is not None:
        out[GENDER] = int(sex)
    return out


def with_race_ints(w):
    """A copy of weenie `w` with `race_ints` written on it."""
    out = copy.deepcopy(w)
    for (table, k), v in race_ints(w).items():
        npc._set(out, table, k, v)
    return out


class _Gone:
    def __repr__(self):
        return "GONE"


GONE = _Gone()          # a property the picks write that was deleted by typing
ABSENT = None           # what `props_of` gives for a property not written


def _clean(r):
    return {k: v for k, v in r.items() if k not in _SKIP}


def _same(a, b):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) < 1e-9
        except (TypeError, ValueError):
            return False
    return a == b


def props_of(w):
    """{(table, type): value} of every property row; a position's whole row (cleaned)."""
    out = {}
    for t in PROP_TABLES:
        for r in w.rows(t):
            out[(t, r.get("type"))] = r.get("value")
    for r in w.rows(T_POSITION):
        out[(T_POSITION, r.get("position_Type"))] = _clean(r)
    return out


def _stats(w):
    return {t: [_clean(r) for r in w.rows(t)] for t in npc.STAT_TABLES}


def _emotes(w):
    return [D.set_key(es) for es in w.emotes]


def _list_tables(w):
    return [t for t in w.tables if t not in PROP_TABLES and t != T_POSITION and t not in npc.STAT_TABLES]


def prop_words(key):
    """A property in words: its name and where it is ("ClothingBase (DID 7)")."""
    table, k = key
    if key == TYPE:
        return "the weenie's type"
    if table == T_POSITION:
        names = {v: n for n, v in ENUMS["PositionType"].items()}
        return f"{names.get(k, 'position')} (position {k})"
    owner, short = PROP_TABLES.get(table, (None, table))
    names = {v: n for n, v in ENUMS[owner].items()} if owner in ENUMS else {}
    return f"{names.get(k, short)} ({short} {k})"


def look_words():
    """The look's rows in words (`prop_words`), as `replaced` names them."""
    return {prop_words(k) for k in LOOK_KEYS}


def table_words(table):
    return table.replace("weenie_properties_", "").replace("_", " ")


@dataclass
class Typed:
    """What typing keeps over what the picks make. `props` {(table, type): value or
    GONE}; `whole` {STATS: {table: rows}, EMOTES: [EmoteSet]}; `wtype` the weenie's type
    or None; `added` / `removed` {table: [rows]}; `base` what the picks wrote at each
    kept property, STATS, EMOTES and TYPE when it was typed (how `replaced` knows a pick
    changed it)."""
    props: dict = field(default_factory=dict)
    whole: dict = field(default_factory=dict)
    wtype: int = None
    added: dict = field(default_factory=dict)
    removed: dict = field(default_factory=dict)
    base: dict = field(default_factory=dict)
    refused: dict = field(default_factory=dict)   # {key: sentence}: a look row no pick can take

    def __bool__(self):
        return bool(self.props or self.whole or self.wtype is not None
                    or any(self.added.values()) or any(self.removed.values()))

    def count(self):
        """How many rows are kept as typed (a deleted row counts one; the stats one; the emotes one)."""
        return (len(self.props) + len(self.whole) + (self.wtype is not None)
                + sum(len(v) for v in self.added.values()) + sum(len(v) for v in self.removed.values()))

    def words(self):
        """What is kept, in words, one entry each: a look row no pick could take is said by
        its own sentence (`refused`), not here."""
        out = []
        for key, v in sorted(self.props.items(), key=lambda kv: (str(kv[0][0]), kv[0][1] or 0)):
            if key in self.refused:
                continue
            out.append(prop_words(key) + (" deleted" if v is GONE else ""))
        if STATS in self.whole:
            out.append("the stats")
        if EMOTES in self.whole:
            out.append("the emotes")
        if self.wtype is not None:
            out.append(prop_words(TYPE))
        for t, rows in self.added.items():
            if rows:
                out.append(f"{len(rows)} {table_words(t)} row{'s' if len(rows) != 1 else ''}")
        for t, rows in self.removed.items():
            if rows:
                out.append(f"{len(rows)} {table_words(t)} row{'s' if len(rows) != 1 else ''} deleted")
        return out


@dataclass
class Kept:
    """What `keep` made of a typed weenie: the `Typed`, and what was typed and not kept,
    in words: `wcid` True when the WCID typed is not the one shown; `fixed` and `look`
    the properties of FIXED and LOOK_FILE typed otherwise."""
    typed: Typed
    wcid: bool = False
    fixed: list = field(default_factory=list)
    look: list = field(default_factory=list)


def keep(typed_w, base, look_file=False, before=None):
    """What of weenie `typed_w` (the text read) differs from `base` (the NPC the picks
    make, after reading back): a Kept. `look_file` True when the NPC has a look file, whose
    rows (LOOK_FILE) typing does not change. `before`, the NPC the picks made just before
    reading back: a property or the stats typed as it wrote them was not touched, and is
    never kept (a race typed over then takes none of the old race's rows with it)."""
    out = Typed()
    kept = Kept(out, wcid=int(typed_w.class_id) != int(base.class_id))
    want, have = props_of(typed_w), props_of(base)
    was = props_of(before) if before is not None else None
    for key in sorted(set(want) | set(have), key=lambda k: (str(k[0]), k[1] or 0)):
        a, b = want.get(key, ABSENT), have.get(key, ABSENT)
        if a is not ABSENT and b is not ABSENT and _same(a, b) or a is ABSENT and b is ABSENT:
            continue
        if was is not None and not _touched(want, was, key):
            continue
        if key in FIXED:
            kept.fixed.append(prop_words(key))
            continue
        if look_file and key in LOOK_FILE:
            kept.look.append(prop_words(key))
            continue
        out.props[key] = GONE if a is ABSENT else a
        out.base[key] = b
    if _stats(typed_w) != _stats(base) and (before is None or _stats(typed_w) != _stats(before)):
        out.whole[STATS] = {t: [_clean(r) for r in typed_w.rows(t)] for t in npc.STAT_TABLES}
        out.base[STATS] = _stats(base)
    if _emotes(typed_w) != _emotes(base):
        out.whole[EMOTES] = [EmoteSet(fields={k: v for k, v in es.fields.items() if k != "object_Id"},
                                      actions=[dict(a) for a in es.actions]) for es in typed_w.emotes]
        out.base[EMOTES] = _emotes(base)
    if int(typed_w.type) != int(base.type):
        out.wtype = int(typed_w.type)
        out.base[TYPE] = int(base.type)
    for t in sorted(set(_list_tables(typed_w)) | set(_list_tables(base))):
        left = [_clean(r) for r in base.rows(t)]
        add = []
        for r in typed_w.rows(t):
            c = _clean(r)
            if c in left:
                left.remove(c)
            else:
                add.append(c)
        if add:
            out.added[t] = add
        if left:
            out.removed[t] = left
    return kept


def replaced(typed, base):
    """The kept properties (and the stats, emotes or type) the picks now write otherwise than
    when they were typed: each taken out of `typed`, and returned in words. Rows deleted by
    typing that the picks no longer write are let go, unsaid."""
    gone = []
    have = props_of(base)
    for key in list(typed.props):
        if not _same(have.get(key, ABSENT), typed.base.get(key, ABSENT)) and \
                not (have.get(key, ABSENT) is ABSENT and typed.base.get(key, ABSENT) is ABSENT):
            del typed.props[key]
            typed.base.pop(key, None)
            typed.refused.pop(key, None)
            gone.append(prop_words(key))
    if STATS in typed.whole and _stats(base) != typed.base.get(STATS):
        del typed.whole[STATS]
        typed.base.pop(STATS, None)
        gone.append("stats")
    if EMOTES in typed.whole and _emotes(base) != typed.base.get(EMOTES):
        del typed.whole[EMOTES]
        typed.base.pop(EMOTES, None)
        gone.append("emotes")
    if typed.wtype is not None and int(base.type) != typed.base.get(TYPE):
        typed.wtype = None
        typed.base.pop(TYPE, None)
        gone.append(prop_words(TYPE))
    for t in list(typed.removed):
        rows = [_clean(r) for r in base.rows(t)]
        typed.removed[t] = [r for r in typed.removed[t] if r in rows]
        if not typed.removed[t]:
            del typed.removed[t]
    return gone


def lay(typed, w):
    """A copy of weenie `w` (the NPC the picks make, or a Many copy of it) with what
    typing keeps laid over it."""
    w = copy.deepcopy(w)
    wid = w.class_id
    for (table, k), v in typed.props.items():
        if table == T_POSITION:
            rows = [r for r in w.rows(T_POSITION) if r.get("position_Type") != k]
            if v is not GONE:
                rows.append(dict(v, object_Id=wid))
                rows.sort(key=lambda r: r.get("position_Type", 0))
            w.tables[T_POSITION] = rows
        elif v is GONE:
            w.tables[table] = [r for r in w.rows(table) if r.get("type") != k]
        else:
            npc._set(w, table, k, v)
    for t, rows in typed.whole.get(STATS, {}).items():
        w.tables[t] = [dict(r, object_Id=wid) for r in rows]
    if EMOTES in typed.whole:
        w.emotes = [EmoteSet(fields=dict(es.fields, object_Id=wid), actions=[dict(a) for a in es.actions])
                    for es in typed.whole[EMOTES]]
    if typed.wtype is not None:
        w.type = typed.wtype
    for t, rows in typed.removed.items():
        have = w.tables.get(t, [])
        for r in rows:
            i = next((i for i, x in enumerate(have) if _clean(x) == r), None)
            if i is not None:
                del have[i]
    for t, rows in typed.added.items():
        w.tables.setdefault(t, []).extend(dict(r, object_Id=wid) for r in rows)
    for t in [t for t, rows in w.tables.items() if not rows]:
        del w.tables[t]
    return w


def changed_picks(typed_w, before):
    """What the Who box, the Clothes tab and the Actions tab hold that the typed weenie
    `typed_w` writes otherwise than `before` (the NPC the picks made just before): {pick:
    value}, of "name", "class_name", "level", "attackable", "talk", "give", "clothes"
    (core.npcclothes rows) and "does" (True: the emote sets, the shop's rows or the
    Actions tab's properties differ - the panel reads them). Only what differs is given, so
    reading back never changes a pick that was not typed."""
    from . import npcclothes as C
    out = {}
    a, b = props_of(typed_w), props_of(before)
    if typed_w.name != before.name:
        out["name"] = typed_w.name
    if typed_w.class_name != before.class_name:
        out["class_name"] = typed_w.class_name
    lv = a.get((npc.T_INT, npc.I_LEVEL))
    if lv != b.get((npc.T_INT, npc.I_LEVEL)) and isinstance(lv, int) and not isinstance(lv, bool):
        out["level"] = lv
    att = a.get((npc.T_BOOL, npc.B_ATTACKABLE), True)
    if att != b.get((npc.T_BOOL, npc.B_ATTACKABLE), True):
        out["attackable"] = bool(att)
    use = a.get((npc.T_INT, npc.I_USEABLE))
    if use != b.get((npc.T_INT, npc.I_USEABLE)):
        out["talk"] = use == npc.USE_REMOTE
    give = a.get((npc.T_BOOL, npc.B_ALLOWGIVE), False)
    if give != b.get((npc.T_BOOL, npc.B_ALLOWGIVE), False):
        out["give"] = bool(give)
    worn = C.outfit_of(typed_w)
    if worn != C.outfit_of(before):
        out["clothes"] = worn
    shop = [_clean(r) for r in typed_w.rows(C.CREATE_LIST) if not int(r.get("destination_Type") or 0) & C.WIELD]
    shop_b = [_clean(r) for r in before.rows(C.CREATE_LIST) if not int(r.get("destination_Type") or 0) & C.WIELD]
    if _emotes(typed_w) != _emotes(before) or shop != shop_b or int(typed_w.type) != int(before.type):
        out["does"] = True
    return out


# ---- the look read back ----------------------------------------------------------------
def _touched(a, b, key):
    """Whether property `key` was typed otherwise than the picks wrote it ({key: value} each)."""
    x, y = a.get(key, ABSENT), b.get(key, ABSENT)
    if x is ABSENT or y is ABSENT:
        return x is not y
    return not _same(x, y)


def _hex(v):
    return f"0x{int(v):08X}" if isinstance(v, int) and not isinstance(v, bool) else repr(v)


def _norm(name):
    return str(name or "").replace("'", "").replace(" ", "").casefold()


def typed_race(cat, typed_w, before, race, sex, donor=False):
    """(race id, sex id, {key: sentence}): the race and sex weenie `typed_w` names where it
    was typed otherwise than `before` (what the picks wrote), else `race`'s and `sex`'s;
    a race or sex typed that the builder does not offer is said, and the pick left. With
    `donor` (a Gear Knight wearing another race's head) the race and sex are the head's,
    set on the Look tab: typed, each is kept as typed."""
    from core import npcanekshay as A
    a, b = props_of(typed_w), props_of(before)
    rid, sid = race["id"], sex["id"]
    refused = {}
    touched = [k for k in (HERITAGE, GENDER, SEX_WORD, RACE_WORD) if _touched(a, b, k)]
    if donor:
        for k in touched:
            refused[k] = (f"{prop_words(k)}: a Gear Knight wearing another race's head takes that head's race and "
                          f"sex, picked on the Look tab's Head row - {KEPT_LOOK}")
        return rid, sid, refused
    setup = a.get(SETUP)
    an_sex = {v: k for k, v in A.SETUPS.items()}
    if _touched(a, b, SETUP) and setup in an_sex and A.ANEKSHAY in cat and not touched:
        return A.ANEKSHAY, an_sex[setup], refused       # an Anekshay's Setup typed: that race and sex (on one, its other sex)
    if HERITAGE in touched and a.get(HERITAGE, ABSENT) is not ABSENT:
        v = a[HERITAGE]
        if v in cat and not cat[v].get("creature"):
            rid = v
        else:
            refused[HERITAGE] = f"Race {v} (HeritageGroup) is not a race the NPC Builder offers: {KEPT_LOOK}"
    elif RACE_WORD in touched and a.get(RACE_WORD, ABSENT) is not ABSENT:
        found = [k for k, r in cat.items() if not r.get("creature") and _norm(r["name"]) == _norm(a[RACE_WORD])]
        if found:
            rid = found[0]
        else:
            refused[RACE_WORD] = f"Race '{a[RACE_WORD]}' (string 4) is not a race the NPC Builder offers: {KEPT_LOOK}"
    sexes = cat[rid]["sexes"] if rid in cat else race["sexes"]
    words = {_norm({1: "Male", 2: "Female"}.get(k, s["name"])): k for k, s in sexes.items()}
    if GENDER in touched and a.get(GENDER, ABSENT) is not ABSENT:
        if a[GENDER] in sexes:
            sid = a[GENDER]
        else:
            refused[GENDER] = f"Sex {a[GENDER]} (Gender) is not a {cat.get(rid, race)['name']} sex: {KEPT_LOOK}"
    elif SEX_WORD in touched and a.get(SEX_WORD, ABSENT) is not ABSENT:
        if _norm(a[SEX_WORD]) in words:
            sid = words[_norm(a[SEX_WORD])]
        else:
            refused[SEX_WORD] = (f"Sex '{a[SEX_WORD]}' (string 3) is not a {cat.get(rid, race)['name']} sex: "
                                 f"{KEPT_LOOK}")
    if sid not in sexes:
        sid = next(iter(sexes))
    return rid, sid, refused


def face_back(race, sex, face, typed_w, before, gear=False, donor=False, plate_custom=False,
              scale_range=(0.05, 10.0)):
    """(face, {key: sentence}, [part]) - the face of race and sex `race`, `sex` (a Gear
    Knight's head's, with another race's) with every look row of `typed_w` typed otherwise
    than `before` read into it where the pick can hold it; the sentences of what it could
    not take (kept as typed); the parts a deleted row left to the server. `gear` True when the NPC is a
    Gear Knight (its own helm has no eyes, nose or mouth; with `donor` its body is
    the Gear Knight's own); `plate_custom` when its Hairstyle is written 0 (plating
    textures of its own)."""
    a, b = props_of(typed_w), props_of(before)
    refused, randomised = {}, []
    f = copy.deepcopy(face)
    name = race["name"]

    def touched(key):
        return _touched(a, b, key)

    def ok(g):
        return npc.fit(race, sex, g)

    if race.get("creature"):                # an Anekshay: its look, colour, shade and size
        if touched(SETUP) and a.get(SETUP) not in (sex["setup"],):
            refused[SETUP] = f"Body {_hex(a.get(SETUP))} is not an Anekshay body: {KEPT_LOOK}"
        for key, field_, valid, what in (
                (CLOTH, "cloth", lambda v: v in {c for c, _w in race.get("looks") or ()}, "look (ClothingBase)"),
                (TEMPLATE, "template", lambda v: v in {t for t, _n, _c in race.get("templates") or ()},
                 "colour (PaletteTemplate)"),
                (CSHADE, "shade", lambda v: isinstance(v, (int, float)) and 0.0 <= float(v) <= 1.0, "shade")):
            if touched(key) and a.get(key, ABSENT) is not ABSENT:
                v = a[key]
                if valid(v):
                    f[field_] = float(v) if field_ == "shade" else int(v)
                else:
                    refused[key] = (f"{_hex(v) if field_ != 'shade' else v} is not an Anekshay {what}: "
                                    f"{KEPT_LOOK}")
        _size(a, f, touched, refused, scale_range)
        return f, refused, randomised
    gk_own = gear and not donor
    f["random"] = set(face.get("random") or ())
    f["any"] = dict(face.get("any") or {})
    if touched(SETUP) and a.get(SETUP, ABSENT) is not ABSENT:
        bodies = [] if donor else [s for s, _n in npc.bodies(race, sex)]
        if a[SETUP] in bodies:
            f = ok(dict(f, body=a[SETUP]))
        elif donor:
            refused[SETUP] = (f"Body {_hex(a[SETUP])}: a Gear Knight wearing another race's head keeps the Gear "
                              f"Knight's body - {KEPT_LOOK}")
        else:
            refused[SETUP] = f"Body {_hex(a[SETUP])} is not a {name} {sex['name']} body: {KEPT_LOOK}"
    # the head: by its model (DID 18), or a Gear Knight's body style by its number (int 9012)
    if touched(HEAD) or touched(HAIRSTYLE):
        v18, v_st = a.get(HEAD), a.get(HAIRSTYLE)
        allowed = npc.styles_for(sex, f["body"]) if sex["styles"] else []
        if gk_own:
            if v_st is None:
                refused[HAIRSTYLE] = f"A Gear Knight's body style cannot be left to the server: {KEPT_LOOK}"
            elif plate_custom:
                refused[HAIRSTYLE] = (f"Hairstyle {v_st}: with plating textures of its own a Gear Knight is written "
                                      f"Hairstyle 0, its body style picked on the Plating step - {KEPT_LOOK}")
            elif v_st in allowed:
                f = ok(dict(f, style=v_st))
            else:
                refused[HAIRSTYLE] = f"Hairstyle {v_st} is not a {name} body style: {KEPT_LOOK}"
        elif v18 is None and v_st is None:
            if npc.HEAD not in f["random"]:
                f = ok(dict(f, random=f["random"] | {npc.HEAD}))
                randomised.append(npc.HEAD)
        elif v18 is not None and touched(HEAD):
            k = next((k for k in allowed if sex["styles"][k]["head"] == v18), None)
            if k is None:
                refused[HEAD] = f"Head {_hex(v18)} is not a {name} head: {KEPT_LOOK}"
            else:
                f = ok(dict(f, style=k, random=f["random"] - {npc.HEAD}))
        elif v_st is not None and v18 is None:
            if v_st in allowed:
                f = ok(dict(f, style=v_st, random=f["random"] - {npc.HEAD}))
            else:
                refused[HAIRSTYLE] = f"Hairstyle {v_st} is not a {name} head: {KEPT_LOOK}"
    # eyes, nose and mouth: the texture pair (new, old) the sex lists
    bald = npc._bald(sex, f)
    for part, word, new, old in PAIRS:
        if not (touched(new) or touched(old)):
            continue
        n_, o_ = a.get(new), a.get(old)
        strips = {"eyes": sex["eyes"], "nose": sex["noses"], "mouth": sex["mouths"]}[part]
        if gk_own:
            refused[new if n_ is not None or o_ is None else old] = (
                f"{word}: a Gear Knight's own helm has no {part} to pick on the Look tab - {KEPT_LOOK}")
            continue
        if n_ is None and o_ is None:
            if part not in f["random"]:
                f = ok(dict(f, random=f["random"] | {part}))
                randomised.append(part)
            continue
        if n_ is None or o_ is None:
            refused[new if n_ is None else old] = (f"{word}: DIDs {new[1]} and {old[1]} are a pair, and one was "
                                                   f"taken out - {KEPT_LOOK}")
            continue
        firsts = [(s["first_bald"] if bald else s["first"]) if part == "eyes" else s["first"] for s in strips]
        k = next((k for k, p in enumerate(firsts) if p == (o_, n_)), None)
        if k is None:
            refused[new] = (f"{word} {_hex(n_)} (with {_hex(o_)}) {'are' if part == 'eyes' else 'is'} not "
                            f"{'' if part == 'eyes' else 'a '}{name} {part}: {KEPT_LOOK}")
        else:
            f = ok(dict(f, **{part: k}, random=f["random"] - {part}))
    # colours: one of the race's own, else any palette
    for part, word, key in COLOURS:
        if not touched(key):
            continue
        v = a.get(key)
        if v is None:
            if part not in f["random"]:
                f["any"].pop(part, None)
                f = ok(dict(f, random=f["random"] | {part}))
                randomised.append(part)
            continue
        g = dict(f, random=f["random"] - {part})
        g["any"] = dict(f["any"])
        g["any"].pop(part, None)
        if part == npc.SKIN and v in sex["skin"]:
            g["skin"] = sex["skin"].index(v)
        elif part == npc.HAIR and any(v in ps for ps in sex["hair"]):
            g["hair"] = next(i for i, ps in enumerate(sex["hair"]) if v in ps)
            g["hair_shade"] = sex["hair"][g["hair"]].index(v)
        elif part == npc.EYECOLOUR and v in sex["eyecolours"]:
            g["eye colour"] = sex["eyecolours"].index(v)
        elif isinstance(v, int) and not isinstance(v, bool) and v >> 24 == 0x04:
            g["any"][part] = v                  # "any palette" takes any palette
        else:
            refused[key] = f"{word} {_hex(v)} is not a palette (0x04...): {KEPT_LOOK}"
            continue
        f = ok(g)
    _size(a, f, touched, refused, scale_range)
    return f, refused, randomised


def _size(a, f, touched, refused, scale_range):
    if not touched(SCALE):
        return
    v = a.get(SCALE)
    if v is None:
        f["scale"] = 1.0                        # written only when not 1
    elif isinstance(v, (int, float)) and not isinstance(v, bool) and scale_range[0] <= float(v) <= scale_range[1]:
        f["scale"] = round(float(v), 4)
    else:
        refused[SCALE] = (f"Size {v:g} (DefaultScale) is outside the {scale_range[0]:g} to {scale_range[1]:g} times "
                          f"the Look tab offers: {KEPT_LOOK}")
