"""Many near-identical weenies from one: the batch maker's logic, with no window.

"Water Gen 9"). Everything
here is pure: it reads a parsed `Weenie`, returns new ones, and writes nothing. The
panel (`panels/batch`) is the only thing that writes files.

What a copy changes, and nothing else
-------------------------------------

* **The weenie's own id**, by `Weenie.retarget`: every table's `object_Id`, and the
  emote sets'. A `weenie_Class_Id` on an emote, create-list or generator row names a
  *different* weenie and stays. The old tool replaced the WCID as text through the whole
  file, so it also changed any longer number containing it and any property that merely
  held the same digits; this reads the weenie and cannot.
* **`class_Name`**, built the way new weenies' are,
  `<WCID>-<NameInCamelCase>` (`identity.suggest_class_name`, the same function the Weenie
  panel's "New weenie..." uses): no spaces, no underscores. ACE's `weenie` table has a
  unique key on `class_Name` (`Database/Base/WorldBase.sql:743-749`), so copies that kept
  the original's class name could not all be loaded; the old tool kept it. Turned off
  (`Spec.rename_class`) a copy keeps its source's class name, which is how a copy with no
  rules and the same id comes out byte for byte the source.
* **Text, by rules** (`Rule`: find, replace, run top to bottom, case-sensitive; the
  replacement may hold `{n}`, the copy's number, and `{wcid}`, its WCID). Rules touch the
  weenie's *string values* and no number. Those are every text column of the weenie
  tables in `Database/Base/WorldBase.sql`:

      weenie_properties_string.value                 (:1247-1251: Name, Use, ...)
      weenie_properties_emote.quest                  (:967)
      weenie_properties_emote_action.message         (:992)
      weenie_properties_emote_action.test_String     (:993)
      weenie_properties_book_page_data.author_Name   (:884)
      weenie_properties_book_page_data.author_Account (:885)
      weenie_properties_book_page_data.page_Text     (:887)

  `class_Name` is not among them: it is rebuilt from the name, not rewritten.
  `TEXT_COLUMNS` is that list. A rule that changed nothing in any copy is reported
  (`Plan.unused_rules`): that is nearly always a typo.
* **Name**, optionally, after the rules (`Spec.name`; `{n}` and `{wcid}` work in it).
* **Gender and heritage group**, optionally, with the Setup that goes with them, read
  from the client's character creation table (`core.dat.chargen`). ACE looks a body up as
  `CharGen.HeritageGroups[(uint)Heritage].Genders[(int)Gender]`
  (`ACE.Server/WorldObjects/WorldObject_Networking.cs:992`, `Creature.cs:173`, fork at
  `212e05e`): the heritage key is PropertyInt 188 `HeritageGroup`, the sex key is
  PropertyInt 113 `Gender` (`Gender` enum: 1 Male, 2 Female), and the Setup is that sex's
  `setup` (`SexCG.cs:150-176`, read in `chargen._sex`). So `bodies_of(cg)` returns
  `{(heritage, gender): the Sex row}` from the dat and nothing is typed here. With no dat the
  option is unavailable. The string properties `HeritageGroupName` and `Sex` are read by
  ACE only when the integers are missing (`Creature.cs:152-162`), but a copy that says
  "Male" beside Gender 2 reads wrongly to whoever opens it, so where a copy already
  carries one it is rewritten to the enum's own name: "Female",
  "Gharundim". That is what ACE parses there (`Enum.TryParse`, case ignored, apostrophes
  dropped); a player's own is the dat's spelling (`PlayerFactory.cs:45-47`). A copy
  without the text is not given one.
* **The look goes with the body** (`_look`; pass 2 saw a Mite Scamp
  made a Lugian Male stand in the mite's purple). A copy given a body whose Setup is not
  the source's loses every row that dressed the source's body (`LOOK`; read at
  `aadedb3`): ClothingBase, and PaletteTemplate and Shade, which act only through it
  (`WorldObject_Networking.cs:916-950`; a creature with nothing worn falls back to it,
  `Creature_Networking.cs:239-240`); and the face, HeadObject, Hairstyle, the eye, nose
  and mouth textures and the skin, hair and eye palettes (`:978-1031`). The body's own
  PaletteBase is written in their place. ACE then dresses the face from the same
  character creation row as the Setup: for a creature with HeritageGroup and Gender it
  sets PaletteBase from the row and fills each face part the weenie lacks, rolled each
  spawn (`Creature.cs:95, 148-258`). A Gear Knight is given Hairstyle 0, its first body
  style, since ACE shows no head model on one (`WorldObject_Networking.cs:984-1000`). A
  copy whose source already has that Setup keeps its own look.
* **CreatureType comes from the new body**: a copy
  whose Setup changes is given the CreatureType of the heritage's body, from the NPC
  Builder's own rule (`core.npc.CHOSEN_CREATURE_TYPES`: Gear Knight 99, Empyrean 51,
  Penumbraen 22, Undead 14; every other heritage Human 31, which is what its stock NPCs
  carry), and the notes box says from what to what. A source already on that Setup keeps
  its own. The face is rolled by ACE at each spawn, not pinned.

Everything else is carried over exactly (a deep copy), written by `WeenieWriter` in ACE's
format at full precision.

Checks, before anything is written (`check`): each is a sentence and a `kind`. All are
warnings the user may accept except `invalid` (a WCID that is not 1 to 4,294,967,295,
`projects.MAX_WCID`), which stops the batch, and `exists`, an existing file, which is
never overwritten without its own explicit yes (`Row.overwrites`).

A quest name a copy carries with a space (`projectsql.camel_note`) is a
`quest` warning. A quest name is what
ACE looks a quest up by (`quest_names`): the `message` of every emote action whose
EmoteType has "Quest" in its name (`EmoteManager.cs:627, 673, 1272` at aadedb3), and
the `quest` of a QuestSuccess, QuestFailure or QuestNoFellow set, which is matched on
that message (`:675`); each cut at its first "@", as `core/encounter/saved.py` reads
them.
"""
import copy
import os
from dataclasses import dataclass, field

from ..counting import counted
from .. import projectsql
from ..propmeta import ENUMS
from .identity import filename_for, suggest_class_name, trim_name

TEXT_COLUMNS = (
    ("weenie_properties_string", "value"),
    ("weenie_properties_emote", "quest"),
    ("weenie_properties_emote_action", "message"),
    ("weenie_properties_emote_action", "test_String"),
    ("weenie_properties_book_page_data", "author_Name"),
    ("weenie_properties_book_page_data", "author_Account"),
    ("weenie_properties_book_page_data", "page_Text"),
)
NAME_TYPE = 1                      # PropertyString.Name
CLASS_NAME_LIMIT = 100             # class_Name varchar(100): WorldBase.sql:745
MAX_WCID = 4294967295


# ACE's property numbers, looked up in the generated enums, never typed here
def _prop(owner, name):
    from ..enums._generated import ENUMS
    return ENUMS[owner][name]


GENDER = _prop("PropertyInt", "Gender")                  # 113
HERITAGE = _prop("PropertyInt", "HeritageGroup")         # 188
SETUP = _prop("PropertyDataId", "Setup")                 # 1
MOTION_TABLE = _prop("PropertyDataId", "MotionTable")
SOUND_TABLE = _prop("PropertyDataId", "SoundTable")
PHYSICS_TABLE = _prop("PropertyDataId", "PhysicsEffectTable")
DEFAULT_SCALE = _prop("PropertyFloat", "DefaultScale")
SEX_NAME = _prop("PropertyString", "Sex")
HERITAGE_NAME = _prop("PropertyString", "HeritageGroup")   # ACE's HeritageGroupName text
PALETTE_BASE = _prop("PropertyDataId", "PaletteBase")    # 6
HAIRSTYLE = _prop("PropertyInt", "Hairstyle")            # 9012
GEARKNIGHT = ENUMS["HeritageGroup"]["Gearknight"]        # 6
CREATURE_TYPE = _prop("PropertyInt", "CreatureType")      # 2
HUMAN = ENUMS["CreatureType"]["Human"]                    # 31

# The rows that dress a body (WorldObject_Networking.cs:907-1031 at aadedb3): what a
# copy given another body loses from its source, unless the body sets it (`_look`)
LOOK = (("weenie_properties_d_i_d", PALETTE_BASE, "PaletteBase"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "ClothingBase"), "ClothingBase"),
        ("weenie_properties_int", _prop("PropertyInt", "PaletteTemplate"), "PaletteTemplate"),
        ("weenie_properties_float", _prop("PropertyFloat", "Shade"), "Shade"),
        ("weenie_properties_int", HAIRSTYLE, "Hairstyle"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "HeadObject"), "HeadObject"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "SkinPalette"), "SkinPalette"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "HairPalette"), "HairPalette"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "EyesPalette"), "EyesPalette"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "EyesTexture"), "EyesTexture"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "DefaultEyesTexture"),
         "DefaultEyesTexture"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "NoseTexture"), "NoseTexture"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "DefaultNoseTexture"),
         "DefaultNoseTexture"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "MouthTexture"), "MouthTexture"),
        ("weenie_properties_d_i_d", _prop("PropertyDataId", "DefaultMouthTexture"),
         "DefaultMouthTexture"))


@dataclass
class Rule:
    find: str
    replace: str = ""


@dataclass
class Spec:
    count: int = 1
    first_wcid: int = 1
    step: int = 1
    start_n: int = 1
    rules: list = field(default_factory=list)
    name: str = ""                  # when set, every copy's name (after the rules)
    gender: int = 0                 # PropertyInt 113 value; 0 leaves it
    heritage: int = 0               # PropertyInt 188 value; 0 leaves it
    bodies: dict = field(default_factory=dict)   # (heritage, gender) -> chargen.Sex row, from the dat
    rename_class: bool = True

    def wcid(self, k):
        return self.first_wcid + k * self.step

    def number(self, k):
        return self.start_n + k


NO_SOURCE_RULE = ("Copy 1", "Copy {n}")


def default_rule(name):
    """The rule a new batch starts with, as (find, replace with): the weenie's
    own name, replaced by that name with the copy's number - "Olthoi Guard"
    becomes "Olthoi Guard {n}", and a name that already ends in a number has
    that number counted ("Water Gen 1" becomes "Water Gen {n}"). With no weenie
    chosen yet there is no name to find, and the rule is a made-up example that
    shows the shape: find "Copy 1", replace with "Copy {n}"."""
    name = str(name or "").strip()
    if not name:
        return NO_SOURCE_RULE
    stem = name.rstrip("0123456789")
    if stem.strip() and stem != name:
        return (name, stem + "{n}")
    return (name, name + " {n}")


def expand(text, n, wcid):
    """A replacement with `{n}` and `{wcid}` filled in. Nothing else in braces is
    touched (a plain replace, not str.format: a message may hold braces)."""
    return text.replace("{n}", str(n)).replace("{wcid}", str(wcid))


def apply_rules(text, rules, n, wcid, hits=None):
    """The text after every rule in order. `hits[i]` gains the number of
    replacements rule i made. An empty `find` does nothing."""
    for i, r in enumerate(rules):
        if not r.find:
            continue
        c = text.count(r.find)
        if c:
            text = text.replace(r.find, expand(r.replace, n, wcid))
            if hits is not None:
                hits[i] += c
    return text


_QUEST_KINDS = None


def quest_slots(w):
    """[(row dict, column)] of every quest name the weenie carries (see the module's
    docstring), in `text_slots` order."""
    global _QUEST_KINDS
    if _QUEST_KINDS is None:
        cats = ENUMS["EmoteCategory"]
        _QUEST_KINDS = (frozenset(cats[k] for k in ("QuestSuccess", "QuestFailure", "QuestNoFellow")),
                        frozenset(v for k, v in ENUMS["EmoteType"].items() if "Quest" in k))
    sets, types = _QUEST_KINDS
    out = [(es.fields, "quest") for es in w.emotes
           if es.fields.get("category") in sets and isinstance(es.fields.get("quest"), str)]
    out += [(a, "message") for es in w.emotes for a in es.actions
            if a.get("type") in types and isinstance(a.get("message"), str)]
    return out


def quest_names(texts):
    """The quest names in `texts`, each cut at its first "@", once each, in order."""
    out = []
    for t in texts:
        q = t.split("@")[0]
        if q and q not in out:
            out.append(q)
    return out


def text_slots(w):
    """[(row dict, column)] for every string value of the weenie, in table order."""
    out = []
    for table, col in TEXT_COLUMNS:
        if table == "weenie_properties_emote":
            rows = [es.fields for es in w.emotes]
        elif table == "weenie_properties_emote_action":
            rows = [a for es in w.emotes for a in es.actions]
        else:
            rows = w.rows(table)
        out += [(r, col) for r in rows if isinstance(r.get(col), str)]
    return out


def _bodies_note(spec):
    return bool(spec.gender or spec.heritage)


def _set_prop(w, table, type_id, value):
    rows = w.tables.setdefault(table, [])
    for r in rows:
        if r.get("type") == type_id:
            r["value"] = value
            return
    rows.append({"object_Id": w.class_id, "type": type_id, "value": value})
    rows.sort(key=lambda r: r.get("type", 0))


def _value(w, table, type_id):
    for r in w.rows(table):
        if r.get("type") == type_id:
            return r.get("value")
    return None


def _enum_name(enum, value):
    """ACE's own name for an enum value ("Sho", "Female"), or None."""
    from ..enums._generated import ENUMS
    for name, v in ENUMS[enum].items():
        if v == value:
            return name
    return None


def _body(w, spec):
    """(heritage, gender, setup or None) a copy ends up with under the spec."""
    h = spec.heritage or _value(w, "weenie_properties_int", HERITAGE) or 0
    g = spec.gender or _value(w, "weenie_properties_int", GENDER) or 0
    sex = spec.bodies.get((h, g))
    return h, g, sex.setup if sex is not None else None


def _body_sets(w, sex):
    """[(table, type id, value, words)] a body's row sets on a copy of `w`: the Setup,
    and from the same row the scale (DefaultScale = scale / 100), MotionTable,
    SoundTable and PhysicsEffectTable. A table the row gives as 0 is left as the weenie
    has it; a scale of exactly 100 writes no DefaultScale unless `w` has one (then 1)."""
    out = [("weenie_properties_d_i_d", SETUP, sex.setup, "Setup")]
    if sex.scale != 100 and sex.scale or _value(w, "weenie_properties_float",
                                                 DEFAULT_SCALE) is not None:
        scale = (sex.scale or 100) / 100
        out.append(("weenie_properties_float", DEFAULT_SCALE, scale, f"DefaultScale {scale:g}"))
    for type_id, value, words in ((MOTION_TABLE, sex.motion, "MotionTable"),
                                  (SOUND_TABLE, sex.sound_table, "SoundTable"),
                                  (PHYSICS_TABLE, sex.physics, "PhysicsEffectTable")):
        if value:
            out.append(("weenie_properties_d_i_d", type_id, value, words))
    return out


def _look(w, sex, heritage):
    """(sets, drops) for a copy of `w` given this body: sets [(table, type id, value,
    words)], drops [(table, type id, words)]. Nothing when `w` already has the body's
    Setup: its own look was made for it. Otherwise the body's PaletteBase is set (ACE
    sets it from the same row anyway, `Creature.cs:181`), a Gear Knight is given hair
    style 0, its body style (`WorldObject_Networking.cs:984-1000`), and every other
    `LOOK` row the source has is dropped, so ACE fills the face from the body
    (`Creature.cs:233-258`) and no colour of the source's own is left over."""
    if _value(w, "weenie_properties_d_i_d", SETUP) == sex.setup:
        return [], []
    sets = []
    if sex.base_palette:
        sets.append(("weenie_properties_d_i_d", PALETTE_BASE, sex.base_palette, "PaletteBase"))
    if heritage == GEARKNIGHT and sex.hair_styles:
        sets.append(("weenie_properties_int", HAIRSTYLE, 0, "Hairstyle 0"))
    set_ids = {(t, i) for t, i, _v, _words in sets}
    drops = [(t, i, words) for t, i, words in LOOK
             if (t, i) not in set_ids and _value(w, t, i) is not None]
    return sets, drops


def body_creature_type(heritage):
    """The CreatureType a body of this heritage has: the NPC Builder's own rule
    (`core.npc.race_creature_type` picks in `CHOSEN_CREATURE_TYPES`: Gear Knight,
    Empyrean, Penumbraen -> Shadow, Undead), else Human, which the shipped library's stock
    NPCs of every other heritage carry (80% or more; docs/NPC Builder.md, "Creature
    types"). A Lugian is Human there too: its four stock NPCs are."""
    from ..npc import CHOSEN_CREATURE_TYPES
    return CHOSEN_CREATURE_TYPES.get(heritage, HUMAN)


def _creature_type(w, sex, heritage):
    """(old, new) CreatureType of a copy of `w` given this body, or None: nothing when `w`
    already has the body's Setup (as `_look`) or already has the type. `old` is None when `w`
    has none."""
    if _value(w, "weenie_properties_d_i_d", SETUP) == sex.setup:
        return None
    old, new = _value(w, "weenie_properties_int", CREATURE_TYPE), body_creature_type(heritage)
    return None if old == new else (old, new)


def _drop_prop(w, table, type_id):
    if table in w.tables:
        w.tables[table] = [r for r in w.tables[table] if r.get("type") != type_id]


def make_copy(src, k, spec, hits=None, wcid=None):
    """Copy number k (0-based) of `src` under the spec: a new Weenie, `src` untouched. `wcid` is the
    number the plan gave the copy (`wcids`, which passes over taken ones); without it, first + k * step."""
    w = copy.deepcopy(src)
    wcid, n = (spec.wcid(k) if wcid is None else wcid), spec.number(k)
    w.retarget(wcid)
    rules = spec.rules
    hits = hits if hits is not None else [0] * len(rules)
    for row, col in text_slots(w):
        row[col] = apply_rules(row[col], rules, n, wcid, hits)
    if spec.name:
        w.set_name(trim_name(expand(spec.name, n, wcid)))
    if spec.heritage:
        _set_prop(w, "weenie_properties_int", HERITAGE, spec.heritage)
    if spec.gender:
        _set_prop(w, "weenie_properties_int", GENDER, spec.gender)
    for chosen, type_id, enum in ((spec.heritage, HERITAGE_NAME, "HeritageGroup"),
                                  (spec.gender, SEX_NAME, "Gender")):
        said = _enum_name(enum, chosen) if chosen else None
        if said and _value(w, "weenie_properties_string", type_id) is not None:
            _set_prop(w, "weenie_properties_string", type_id, said)
    if _bodies_note(spec):
        h, g, _setup = _body(w, spec)
        sex = spec.bodies.get((h, g))
        if sex is not None:
            sets, drops = _look(src, sex, h)
            for table, type_id, value, _words in _body_sets(src, sex) + sets:
                _set_prop(w, table, type_id, value)
            kind = _creature_type(src, sex, h)
            if kind is not None:
                _set_prop(w, "weenie_properties_int", CREATURE_TYPE, kind[1])
            for table, type_id, _words in drops:
                _drop_prop(w, table, type_id)
    if spec.rename_class:
        w.class_name = suggest_class_name("", wcid, w.name)
    return w


@dataclass
class Warn:
    kind: str       # invalid, used, stock, name, class, range, alias, exists, body, long, quest
    text: str


def _alias(wcid):
    from ..projects import recipe_alias         # core.projects reads core.weenie.index: not at import
    return recipe_alias(wcid) is not None


def _alias_warning(wcid):
    from ..projects import alias_warning        # core.projects reads core.weenie.index: not at import
    return alias_warning(wcid)


@dataclass
class Row:
    k: int
    wcid: int
    name: str
    class_name: str
    filename: str
    path: str = ""
    quests: list = field(default_factory=list)     # the copy's quest names (`quest_names`)
    warnings: list = field(default_factory=list)
    overwrites: bool = False       # the file is there already

    @property
    def blocked(self):
        return any(w.kind == "invalid" for w in self.warnings)

    def says(self):
        return "; ".join(w.text for w in self.warnings)


@dataclass
class Plan:
    rows: list
    unused_rules: list              # indexes of rules that changed nothing in any copy
    empty_rules: list               # indexes of rules with nothing to find
    notes: list                     # sentences about the whole batch
    shared: list = field(default_factory=list)   # [Warn] every copy had, said once (`_fold`)

    @property
    def blocked(self):
        return any(r.blocked for r in self.rows)

    @property
    def overwrites(self):
        return [r for r in self.rows if r.overwrites]


def wcids(spec, lk):
    """The WCID of each copy: first + k * step, but a number that is taken (a file in an assigned
    folder, a project's Plan, ACE-World's own weenie, a range of another project) or that
    ACE's recipes read as a stock item (`core.projects.recipe_alias`) is passed over, a step at a
    time, as "next free" does. A number outside 1 to MAX_WCID, or a
    step of 0, is left as it is (`check` says so). the first copy skips as well."""
    out, step = [], spec.step
    for k in range(max(0, spec.count)):
        c = spec.wcid(k) if not out or step == 0 else out[-1] + step
        guard = 0
        while step and 0 < c <= MAX_WCID and lk.taken(c) and guard < 100000:
            c += step
            guard += 1
        out.append(c)
    return out


def plan(src, spec, folder="", lookup=None):
    """The rows a batch would write, cheaply: no copy of the weenie is made. Text
    rules are run over the string values alone (`text_slots`), once per copy.

    `lookup` is a `Lookup` (the checks' sources); without one only the checks that
    need nothing outside the batch run."""
    slots = text_slots(src)
    name_row = _name_row(src)
    quest_ids = {(id(row), col) for row, col in quest_slots(src)}
    texts = [(row[col], row is name_row and col == "value", (id(row), col) in quest_ids)
             for row, col in slots]
    rules = spec.rules
    hits = [0] * len(rules)
    rows = []
    wcids_ = wcids(spec, lookup if lookup is not None else Lookup())
    for k in range(len(wcids_)):
        wcid, n = wcids_[k], spec.number(k)
        name = name_row["value"] if name_row is not None else ""
        quests = []
        for (text, is_name, is_quest) in texts:
            out = apply_rules(text, rules, n, wcid, hits)
            if is_name:
                name = out
            if is_quest:
                quests.append(out)
        if spec.name:
            name = expand(spec.name, n, wcid)
        cname = suggest_class_name("", wcid, name) if spec.rename_class else src.class_name
        fname = filename_for(wcid, name)
        row = Row(k, wcid, name, cname, fname,
                  os.path.join(folder, fname) if folder else "", quest_names(quests))
        rows.append(row)
    notes = check(src, spec, rows, lookup if lookup is not None else Lookup())
    shared = _fold(rows)
    return Plan(rows,
                [i for i, r in enumerate(rules) if r.find and hits[i] == 0 and spec.count > 0],
                [i for i, r in enumerate(rules) if not r.find],
                notes, shared)


def _fold(rows):
    """Take off the rows a warning every row carries (the same kind, and the same words
    but for the row's own WCID) and return it once, as Warn("kind", "its WCID is ...").
    Needs two or more rows; a warning only some rows have stays on them; `invalid`
    stays, it blocks the write row by row."""
    if len(rows) < 2:
        return []

    def said(r, w):
        return w.kind, w.text.replace(f"WCID {r.wcid}", "its WCID")
    common = [said(rows[0], w) for w in rows[0].warnings if w.kind != "invalid"]
    out = []
    for key in common:
        if key in out or not all(key in [said(r, w) for w in r.warnings] for r in rows):
            continue
        out.append(key)
    for r in rows:
        r.warnings = [w for w in r.warnings if said(r, w) not in out]
    return [Warn(kind, text) for kind, text in out]


def _name_row(w):
    for r in w.rows("weenie_properties_string"):
        if r.get("type") == NAME_TYPE:
            return r
    return None


class Lookup:
    """What the checks ask about the world outside the batch. Every part optional.

    who_has(wcid)        [(name, where)] files that define it, in any assigned folder
    stock_name(wcid)     name of ACE-World's own weenie with it, or None
    ranges               [Range] of the project the target folder belongs to
    project              that project's name, or ""
    other_range(wcid)    [(project name)] other projects whose ranges hold it
    in_folder            {wcid: [paths]} the target folder's own weenies
    class_names          {class name: wcid} taken in the folder and the registry
    exists(path)         whether a file is there
    planned(wcid)        (project, row name) of a project's Plan holding it, no file yet, or None
    """

    def __init__(self, who_has=None, stock_name=None, project="", ranges=None,
                 other_range=None, in_folder=None, class_names=None, exists=None, planned=None):
        self.who_has = who_has or (lambda wcid: [])
        self.stock_name = stock_name or (lambda wcid: None)
        self.project, self.ranges = project, ranges or []
        self.other_range = other_range or (lambda wcid: [])
        self.in_folder = in_folder or {}
        self.class_names = class_names or {}
        self.exists = exists or os.path.exists
        self.planned = planned or (lambda wcid: None)

    def taken(self, wcid):
        """Whether a copy passes over this number: a file in an assigned folder has it, a
        project's Plan holds it (`core/projectplan.py`), it is
        ACE-World's own, it is in another project's range, or ACE's recipes read it as a stock item.
        The target folder's own files (`in_folder`) are not passed over: a copy there is warned of
        and asks "Replace files?" as before."""
        if self.planned(wcid):
            return True
        return bool(self.who_has(wcid) or self.stock_name(wcid) is not None
                    or self.other_range(wcid) or _alias(wcid))


def check(src, spec, rows, lk):
    """Put each row's warnings in place; returns the sentences about the whole batch."""
    names, classes = {}, {}
    for r in rows:
        names.setdefault(r.name, []).append(r)
        classes.setdefault(r.class_name, []).append(r)
    h, g, setup = _body(src, spec)
    for r in rows:
        w = r.warnings
        if not 0 < r.wcid <= MAX_WCID:
            w.append(Warn("invalid", f"WCID {r.wcid} is not a number from 1 to {MAX_WCID:,}"))
            continue
        taken = list(lk.who_has(r.wcid))
        taken += [(os.path.basename(p), p) for p in lk.in_folder.get(r.wcid, ())
                  if p not in {x[1] for x in taken}]
        if taken:
            nm, where = taken[0]
            more = f" (and {len(taken) - 1} more)" if len(taken) > 1 else ""
            w.append(Warn("used", f"WCID {r.wcid} is already used by {nm}{more}"))
        stock = lk.stock_name(r.wcid)
        if stock is not None:
            w.append(Warn("stock", f"WCID {r.wcid} is ACE-World's own \"{stock}\""))
        if lk.ranges and not any(r.wcid in rg for rg in lk.ranges):
            w.append(Warn("range", f"WCID {r.wcid} is outside the ranges of project "
                                   f"\"{lk.project}\""))
        for other in lk.other_range(r.wcid):
            w.append(Warn("range", f"WCID {r.wcid} is inside a range of project \"{other}\""))
        alias = _alias_warning(r.wcid)
        if alias:
            w.append(Warn("alias", alias))
        if len(names[r.name]) > 1:
            first = names[r.name][0]
            if first is not r:
                w.append(Warn("name", f"same name as the copy with WCID {first.wcid}"))
        if len(classes[r.class_name]) > 1:
            first = classes[r.class_name][0]
            if first is not r:
                w.append(Warn("class", f"same class name as the copy with WCID {first.wcid}"))
        other = lk.class_names.get(r.class_name)
        if other is not None and other != r.wcid:
            w.append(Warn("class", f"class name {r.class_name} is already WCID {other}'s; "
                                   "ACE needs each to be unique"))
        if len(r.class_name) > CLASS_NAME_LIMIT:
            w.append(Warn("long", f"class name is {len(r.class_name)} characters; ACE's "
                                  f"column holds {CLASS_NAME_LIMIT}"))
        for q in r.quests:
            bad = projectsql.camel_note(q)
            if bad:
                w.append(Warn("quest", f"quest name \"{q}\" has {bad}; a quest name is "
                                       "one word"))
        if r.path and lk.exists(r.path):
            r.overwrites = True
            w.append(Warn("exists", f"{r.filename} already exists in the folder"))
    notes = []
    if _bodies_note(spec):
        if not spec.bodies:
            notes.append("Gender and heritage were set but no body table is loaded, so the "
                         "Setup is left as it is.")
        elif setup is None:
            notes.append(f"Character creation has no body for heritage {h} and gender {g}: "
                         "the Setup, scale and tables are left as they are.")
        else:
            look_sets, drops = _look(src, spec.bodies[(h, g)], h)
            sets = [words for _t, _i, _v, words in _body_sets(src, spec.bodies[(h, g)])
                    + look_sets]
            who = " ".join(x for x in (_enum_name("HeritageGroup", h), _enum_name("Gender", g))
                           if x) or f"Heritage {h}, gender {g}"
            notes.append(f"{who}: {_and(sets)} set from character creation.")
            if drops:
                notes.append(f"{_and([words for _t, _i, words in drops])} of the source "
                             "removed, so the server dresses the face and colours from the "
                             "body.")
            kind = _creature_type(src, spec.bodies[(h, g)], h)
            if kind is not None:
                said = lambda v: "none" if v is None else (_enum_name("CreatureType", v) or str(v))
                notes.append(f"CreatureType changed from {said(kind[0])} to {said(kind[1])}, "
                             "the new body's.")
        texts = [label for chosen, t, label in ((spec.heritage, HERITAGE_NAME, "HeritageGroup"),
                                                (spec.gender, SEX_NAME, "Sex"))
                 if chosen and _value(src, "weenie_properties_string", t) is not None]
        if texts:
            notes.append(f"The text {' and '.join(texts)} this weenie carries is changed to "
                         "match, in ACE's own spelling.")
    own = _self_refs(src)
    if own:
        notes.append(f"{counted(own, 'row names', 'rows name')} this weenie's own WCID ({src.class_id}) as another "
                     "weenie; in the copies they still name the original.")
    return notes


def _and(words):
    return f"{', '.join(words[:-1])} and {words[-1]}" if len(words) > 1 else words[0]


def _self_refs(w):
    n = 0
    for es in w.emotes:
        n += es.fields.get("weenie_Class_Id") == w.class_id
        n += sum(a.get("weenie_Class_Id") == w.class_id for a in es.actions)
    for t in ("weenie_properties_create_list", "weenie_properties_generator"):
        n += sum(r.get("weenie_Class_Id") == w.class_id for r in w.rows(t))
    return n


def bodies_of(cg):
    """{(HeritageGroup, Gender): the Sex row} from a character creation table
    (`core.dat.chargen.read`): its setup, scale, motion, sound_table and physics (the
    PhysicsEffectTable) are what a copy is given (`_body_sets`)."""
    return {(hk, sk): s for hk, h in cg.heritages.items() for sk, s in h.sexes.items()}


def load_bodies(dat_path):
    """`bodies_of` for the dat at the path; {} when it is unreadable or has none."""
    from ..dat import chargen
    from ..dat.container import Dat, DatError
    try:
        with Dat(dat_path) as dat:
            blob = dat.read(chargen.FILE_ID)
            return bodies_of(chargen.read(blob)) if blob else {}
    except (DatError, chargen.CharGenError, OSError):
        return {}
