"""Quest templates: a quest's structure kept under a name, to start another like it.

No Qt
here; the Quest builder page's "Save as template…" and its Templates list ask the
questions (`panels/encounters/quests.py`, `panels/npcbuilder/npcaction.py`; the form of blanks is
`questblanks.py`, beside this).

**What a template keeps** (`make`): the quest's description as the Quest builder and
the NPC Builder's Actions tab share it (`core/npcaction.py`) - its kind, every reply and
line, its lists (a quest read in the wide format keeps its parts and sets as they are),
timers, counts, XP, the level it needs and the line said below it, and every other
number - which boxes it has (how many creatures to kill or that drop the item, whether
the item has its pick-up timer), and no weenie:
the NPC, each creature, the item to bring (and any other item its lists take), and each
item given are **blanks** (`Blank`), named in words ("the NPC", "creature 1", "the item
to bring", "reward item 1"), with the weenie that was there kept as a hint (`was`,
`was_name`), never as the value. A blank is one weenie: one WCID named twice (an item
handed in and given back) is one blank. The shop (a quest is never a shop) and the
quest rows' times are not kept.

**What is refused** (`TemplateRefused`, in words): a quest not in the builder's format
(drawn faint, "left alone": it has no description to keep), one with no NPC, and an
NPC that gives no quest.

**Making a quest from one** (`fill`): a NEW quest - `QuestGraph` with no file behind it
- from the structure, with each blank filled by the weenie picked, or left for later
where the page can hold a gap: the item to bring and the reward item of a quest on the
single fields (0: the form says it is missing, as it does for a new quest, and nothing
is written until it is picked) and a creature (left out of the quest: a kill task with
none is flagged by the page's checks). The NPC is always picked (the page needs it to
plan anything), and so is every item of a quest in lists (the lists name the weenie in
their rows; 0 there is not something the page flags). Every WCID is changed where the
description holds one - the item and reward fields, the item a part takes, every
`weenie_Class_Id` of its sets and rows - never as text.

**Quest names** (the hard part): every name the quest makes its own is made again from
the new quest's name, as a new quest makes them. On the single fields that is the quest
name alone - `<Quest>Kills` (the kill counter, also on each creature), `<Quest>Killed`
(the boss flag) and `<Quest>Pickup` (the item's timer) follow from it. For a quest in
lists (`wide_mapping`): every name of every part that begins with the first quest's
name keeps what follows it (`npcaction.renamed`'s rule), and every other name it makes its
own - one its NPC writes, its kill counter, a later part's quest - is made as the
builder makes it (`<New>Kills`, `<New>Killed`, `<New>Part2`), so a stock NPC's
`PolarDilloKills` beside `PolarDilloTask` becomes `RatTaskKills`; the rows of those
names that were Base ACE's (not the project's) are kept with their numbers
(`extra_rows`) and written as the new quest's own. A name the quest only asks and that
is not made from it (a flag another quest stamps, a gate) stays and is listed
(`kept_names`). The same name as the template's makes the same structure, every name
as it was. `fill` then checks it: with another name, no name the template's quest made
its own may be left in what the new one writes (`names_in`), or it refuses
(`ValueError`). `taken(g, reading)` says which of a new quest's own names the project,
Base ACE or another quest already uses; the page refuses those, so two quests from one
template never share a flag.

**Lines that name a weenie** (`mentions`): his text is never rewritten; the lines that
name a blank's old weenie by name are counted, for the form's foot ("3 lines mention
Old Marden").

**The file.** JSON in the templates folder's `quest templates` folder
(`core.templateproject.QUEST_FOLDER`, beside `encounter templates`), named from the
template's name with spaces and no underscores (`file_name`). A `version` newer than
`VERSION` is refused whole (`NewerError`). `rename` changes the name in the file and
the file's name; `remove` deletes it. A quest saved as a template, loaded with every
blank filled by what it had and the same name, plans exactly the files the quest
planned (`tests/test_quest_templates.py`).
"""
import copy
import datetime
import json
import os
from dataclasses import dataclass, field

from .. import npcaction as D
from .. import npcparts as P
from .. import safewrite
from ..weenie.identity import safe_filename
from . import quests as Q

VERSION = 1
EXT = ".json"
KIND = "quest template"
NPC_KEY = "npc"
FINISHER = "finisher"                 # the NPC that finishes the quest, a blank of its own ("A second NPC")
TEXT_FIELDS = ("took", "too_few", "first", "start", "not_yet", "done", "again", "go_see")
WCID_KEYS = ("weenie_Class_Id",)
_LINES = frozenset(P.ROW_KINDS[k] for k in P.LINE_KINDS)    # what a quest says: Tell, Say, broadcasts


class TemplateRefused(ValueError):
    """Why a quest cannot be kept as a template, in words."""


class NewerError(ValueError):
    """A template written by a newer version of the program."""


@dataclass
class Blank:
    """One weenie of the quest, kept as a gap to fill: `key` its id in the template,
    `label` its name on screen, `pick` what the search window starts in ("npc",
    "creature", "item"), `was` the WCID it held, `was_name` that weenie's name (a
    hint), `role` what it did in words, `later` whether it may be left for later."""
    key: str
    label: str
    pick: str
    was: int
    was_name: str = ""
    role: str = ""
    later: bool = False

    def blob(self):
        return {"key": self.key, "label": self.label, "pick": self.pick, "was": self.was,
                "was_name": self.was_name, "role": self.role, "later": self.later}


@dataclass
class Template:
    """A quest's structure. `does` the description with the old WCIDs still in it
    (`fill` changes each by its blank); `creatures` and `droppers` the blanks' keys in
    order; `quest` the quest's name when kept; `kept_names` names it asks that are not
    made from it; `written` the names it wrote (the rows, counter, flag, timer)."""
    name: str
    quest: str
    kind: str
    does: dict
    blanks: list = field(default_factory=list)
    creatures: list = field(default_factory=list)
    droppers: list = field(default_factory=list)
    item_timer: bool = False
    kept_names: list = field(default_factory=list)
    written: list = field(default_factory=list)
    extra_rows: list = field(default_factory=list)
    saved: str = ""
    project: str = ""
    path: str = ""
    version: int = VERSION

    @property
    def wide(self):
        return bool(self.does.get("wide"))

    def blank(self, key):
        return next((b for b in self.blanks if b.key == key), None)

    def blob(self):
        return {"version": VERSION, "kind": KIND, "name": self.name, "quest": self.quest, "quest_kind": self.kind,
                "saved": self.saved, "project": self.project, "item_timer": self.item_timer,
                "creatures": list(self.creatures), "droppers": list(self.droppers),
                "kept_names": list(self.kept_names), "written": list(self.written),
                "extra_rows": copy.deepcopy(self.extra_rows),
                "blanks": [b.blob() for b in self.blanks], "does": self.does}


# ---- the names a quest uses -------------------------------------------------------------

def _walk(obj, fn):
    """`fn(dict)` on every dict inside `obj`, itself included."""
    if isinstance(obj, dict):
        fn(obj)
        for v in obj.values():
            _walk(v, fn)
    elif isinstance(obj, list):
        for v in obj:
            _walk(v, fn)


def names_in(g):
    """Every quest name graph `g` writes or asks, folded ({folded: as written}): what its
    NPC's sets name (a set's quest, every action of `Q.NAMED`), its quest rows, its kill
    counter or boss flag, and the item's timer."""
    out = {}

    def add(n):
        n = Q.quest_of(n)
        if n:
            out.setdefault(n.casefold(), n)
    if g.does is None:
        return out
    built = D.build(g.does)
    for es in built.emotes:
        add(es.fields.get("quest"))
        for a in es.actions:
            if a.get("type") in Q.NAMED:
                add(a.get("message"))
    for row in Q.rows_of(g):
        add(row.name)
    if g.kind == D.KILL:
        add(D.counter_of(g.does))
    elif g.kind == D.BOSS:
        add(D.flag_of(g.does))
    if g.item_timer and Q.item_of(g):
        add(Q.pickup_name(g.name))
    return out


def own_names(g):
    """The names graph `g` makes its own ({folded: as written}): its quest rows, its kill
    counter or boss flag and the item's timer - what two quests must never share."""
    out = {}
    for row in Q.rows_of(g):
        out.setdefault(Q.fold(row.name), Q.quest_of(row.name))
    if g.kind == D.KILL and D.counter_of(g.does):
        out.setdefault(Q.fold(D.counter_of(g.does)), D.counter_of(g.does))
    elif g.kind == D.BOSS and D.flag_of(g.does):
        out.setdefault(Q.fold(D.flag_of(g.does)), D.flag_of(g.does))
    if g.name:
        out.setdefault(Q.fold(g.name), g.name)
    return out


def taken(g, reading, skip=None):
    """[name] of new graph `g`'s own names (`own_names`) that the project's quest files,
    Base ACE's quest rows, or another of the project's quests already use - so a quest
    made from a template never shares a flag. `skip` the WCID of an NPC whose quest the
    new one takes the place of: its names, and its rows, are not counted."""
    rows, others, own = set(reading.rows) | set(reading.base_quests), set(), set()
    for other in reading.quests:
        names = {Q.fold(n) for n in other.names} | (set(names_in(other)) if other.editable else set())
        if skip is not None and other.npc == skip:
            own |= names                        # its rows are its own: a quest put back in its place
        else:
            others |= names
    return [n for k, n in own_names(g).items() if k in others or (k in rows and k not in own)]


# ---- making a template -------------------------------------------------------------------

def _shop_cleared(d):
    d = copy.deepcopy(d)
    d["shop"] = copy.deepcopy(D.blank()["shop"])
    return d


def _is_wcid(v):
    """A number naming a weenie (an action's comments are kept beside it as words)."""
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def _wcids_of(g):
    """[(WCID, role, pick)] the description names, in order: the item to bring, each
    other item a part takes, each reward, any other weenie a row names."""
    out = []

    def add(w, role, pick):
        w = int(w or 0)
        if w > 0 and all(w != x for x, _r, _p in out):
            out.append((w, role, pick))
    d = g.does
    if not d.get("wide"):
        if g.kind == D.BRING:
            add(d["quest"].get("item"), "item", "item")
        add(d["quest"].get("reward"), "reward", "item")
        return out
    parts = d["wide"]["parts"]
    for i, part in enumerate(parts):
        add(part.get("item"), "item" if i == 0 else "item more", "item")
    for part in parts:
        for s in part["sets"]:
            for a in s["actions"]:
                if a.get("type") == D.A_GIVE:
                    add(a.get("weenie_Class_Id"), "reward", "item")
    for part in parts:
        for s in part["sets"]:
            if s["fields"].get("weenie_Class_Id"):
                add(s["fields"]["weenie_Class_Id"], "item more", "item")
            for a in s["actions"]:
                if a.get("type") in (D.A_TAKE, D.A_INQ_OWNS):
                    add(a.get("weenie_Class_Id"), "item more", "item")
    holder = []
    _walk(d["wide"], lambda x: holder.extend(x[k] for k in WCID_KEYS if _is_wcid(x.get(k))))
    for w in holder:
        add(w, "other", "item")
    return out


def make(g, name, label_of=None, project="", when=None, rows=None):
    """A template of quest graph `g` under `name` (Template); `label_of(wcid)` a weenie's
    name for the hints; `rows` {folded name: core.questevent.Quest} of the quest rows the
    project and Base ACE have, for a quest in lists whose own names have their rows
    elsewhere (Base ACE's, for a stock NPC): a quest made from it under a new name writes
    its rows with the same numbers (`Template.extra_rows`). TemplateRefused, in words, for
    a quest that cannot be one."""
    name = str(name or "").strip()
    if not safe_filename(name):
        raise TemplateRefused("A template needs a name.")
    if g is None or g.does is None:
        raise TemplateRefused("This quest is not in the builder's format: it is drawn and left alone here, so there "
                              "is nothing of it to keep as a template.")
    if not g.npc:
        raise TemplateRefused("The quest has no NPC.")
    if g.does.get("mode") != D.QUEST:
        raise TemplateRefused("The NPC gives no quest yet: there is no quest to keep.")
    d = _shop_cleared(g.does)
    if not d.get("wide") and g.kind != D.BRING:
        d["quest"]["item"] = 0                      # an item left over from another kind: not written
    if d.get("wide"):
        D.settle(d)                                 # an edit made through the single fields, in its lists
        for r in d["wide"]["rows"]:
            r["last_modified"] = ""                 # the clock is not part of a structure
        mapping = wide_mapping(d, g.name, PROBE)
    else:
        mapping = {}
    words = (lambda w: str(label_of(w) or "")) if label_of else (lambda w: "")   # noqa: E731
    t = Template(name=name, quest=g.name, kind=g.kind, does=d, item_timer=bool(g.item_timer), project=project,
                 saved=(when or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M:%S"))
    t.blanks.append(Blank(NPC_KEY, "the NPC", "npc", int(g.npc), _name(words(g.npc)), "gives the quest"))
    seen = {int(g.npc): NPC_KEY}
    if g.finisher:
        t.blanks.append(Blank(FINISHER, "the NPC that finishes it", "npc", int(g.finisher), _name(words(g.finisher)),
                              "finishes the quest"))
        seen[int(g.finisher)] = FINISHER

    def blank_for(w, label_, pick, role, later):
        w = int(w)
        if w in seen:
            return seen[w]
        key = label_
        t.blanks.append(Blank(key, label_, pick, w, _name(words(w)), role, later))
        seen[w] = key
        return key
    boss = g.kind == D.BOSS
    for i, c in enumerate(g.creatures if g.kind in (D.KILL, D.BOSS) else (), 1):
        t.creatures.append(blank_for(c, f"{'boss' if boss else 'creature'} {i}", "creature",
                                     "its death marks the killer" if boss else "counts as a kill", True))
    for i, c in enumerate(g.droppers if g.kind == D.BRING else (), 1):
        t.droppers.append(blank_for(c, f"creature {i} that drops the item", "creature", "drops the item on death",
                                    True))
    n_item = n_reward = n_other = 0
    single = not d.get("wide")
    for w, role, pick in _wcids_of(g):
        if role == "item":
            blank_for(w, "the item to bring", pick, "handed in", single)
        elif role == "reward":
            n_reward += 1
            blank_for(w, f"reward item {n_reward}", pick, "given as a reward", single)
        elif role == "item more":
            n_item += 1
            blank_for(w, f"item {n_item + 1} to bring", pick, "handed in (another part of the quest)", False)
        else:
            n_other += 1
            blank_for(w, f"another weenie {n_other}", pick, "named in its lists", False)
    own = own_names(g)
    if d.get("wide"):
        have = {Q.fold(r["name"]) for r in d["wide"]["rows"]}
        for p in d["wide"]["parts"]:
            for n in p["names"].values():
                if n and Q.fold(n) in mapping:
                    own.setdefault(Q.fold(n), Q.quest_of(n))
                    q = (rows or {}).get(Q.fold(n))
                    if q is not None and Q.fold(n) not in have:
                        have.add(Q.fold(n))
                        t.extra_rows.append({"name": Q.quest_of(n), "min_delta": int(q.min_delta),
                                             "max_solves": int(q.max_solves), "message": q.message or "",
                                             "last_modified": ""})
    t.written = sorted(own.values(), key=str.casefold)
    prefix = Q.fold(g.name)
    t.kept_names = sorted((n for k, n in names_in(g).items() if k not in own and k not in mapping
                           and not k.startswith(prefix)), key=str.casefold)
    return t


PROBE = "ActkTemplateProbe"
SLOT_ENDS = {"counter": "Kills", "flag": "Killed"}    # as a new quest makes them (`npcaction.counter_name`, ...)


def wide_mapping(d, old, new):
    """{folded old name: new name} for a quest in lists (`d["wide"]`) whose first quest
    `old` is to be called `new`, the way a new quest makes its names: every name of every
    part that begins with `old` keeps what follows it (`npcaction.renamed`'s rule); every
    other name the quest makes its own - one its NPC writes (`Q.WRITES`), its kill
    counter, a later part's own quest - is made from `new` as the builder makes it
    (`<new>Kills` for a counter, `<new>Killed` for a flag, `<new>Part2` for part 2's
    quest, `<new><Slot>` else), numbered on where two would meet. A name only asked
    (a flag or gate another quest stamps) is not in it: it stays."""
    wd = d["wide"]
    written = set()
    for p in wd["parts"]:
        for st in p["sets"]:
            for a in st["actions"]:
                if a.get("type") in Q.WRITES and a.get("message"):
                    written.add(Q.fold(a["message"]))
    pre = Q.fold(old)
    out, made = {}, set()

    def give(name):
        n, k = name, 2
        while Q.fold(n) in made:
            n, k = f"{name}{k}", k + 1
        made.add(Q.fold(n))
        return n
    for p in wd["parts"]:                       # the names made from the quest's own first: as `renamed`
        for slot, n in p["names"].items():
            if n and Q.fold(n).startswith(pre) and Q.fold(n) not in out:
                out[Q.fold(n)] = give(new + Q.quest_of(n)[len(Q.quest_of(old)):])
    for i, p in enumerate(wd["parts"]):
        for slot, n in p["names"].items():
            k = Q.fold(n)
            if not n or k in out:
                continue
            if slot == "counter" or k in written or (slot == "quest" and i > 0):
                end = SLOT_ENDS.get(slot) or (f"Part{i + 1}" if slot == "quest" else slot[:1].upper() + slot[1:])
                out[k] = give(new + end)
    return out


def _name(label):
    """'Old Marden (12345)' -> 'Old Marden'."""
    s = str(label or "")
    if s.endswith(")") and " (" in s:
        s = s[:s.rindex(" (")]
    return "" if s.startswith("WCID ") else s


# ---- the file ------------------------------------------------------------------------

def file_name(name):
    base = safe_filename(name)
    if not base:
        raise TemplateRefused("A template needs a name.")
    return base + EXT


def to_text(t):
    return json.dumps(t.blob(), indent=1, sort_keys=False)


def from_blob(blob, path=""):
    where = os.path.basename(path) or "The template"
    if not isinstance(blob, dict) or blob.get("kind") != KIND or not isinstance(blob.get("version"), int):
        raise ValueError(f"{where} is not a quest template.")
    if blob["version"] > VERSION:
        raise NewerError(f"{where} was saved by a newer version of the program (format {blob['version']}; this "
                         f"one reads {VERSION}). Nothing was made from it.")
    try:
        t = Template(name=str(blob["name"]), quest=str(blob.get("quest", "")), kind=str(blob["quest_kind"]),
                     does=dict(blob["does"]), item_timer=bool(blob.get("item_timer")),
                     creatures=[str(k) for k in blob.get("creatures", [])],
                     droppers=[str(k) for k in blob.get("droppers", [])],
                     kept_names=[str(n) for n in blob.get("kept_names", [])],
                     written=[str(n) for n in blob.get("written", [])],
                     extra_rows=[{"name": str(r["name"]), "min_delta": int(r["min_delta"]),
                                  "max_solves": int(r["max_solves"]), "message": str(r.get("message") or ""),
                                  "last_modified": ""} for r in blob.get("extra_rows", [])],
                     saved=str(blob.get("saved", "")), project=str(blob.get("project", "")), path=path,
                     version=blob["version"])
        t.blanks = [Blank(str(b["key"]), str(b["label"]), str(b["pick"]), int(b["was"]), str(b.get("was_name", "")),
                        str(b.get("role", "")), bool(b.get("later"))) for b in blob["blanks"]]
    except (KeyError, TypeError, ValueError) as err:
        raise ValueError(f"{where} is not a quest template ({err}).") from err
    if t.blank(NPC_KEY) is None or "quest" not in t.does:
        raise ValueError(f"{where} is not a quest template (it has no NPC or no quest).")
    return t


def load(path):
    """The Template in this file. NewerError for a newer format; ValueError when it is
    not a quest template."""
    try:
        with open(path, encoding="utf-8") as fh:
            blob = json.load(fh)
    except (OSError, ValueError) as err:
        raise ValueError(f"{os.path.basename(path)} could not be read: {err}") from err
    return from_blob(blob, path)


def rename(path, new):
    """The template at `path` named `new`: its name inside and its file's name. The new
    path; FileExistsError when another template has that name."""
    t = load(path)
    target = os.path.join(os.path.dirname(path), file_name(new))
    if os.path.exists(target) and os.path.normcase(os.path.abspath(target)) != os.path.normcase(
            os.path.abspath(path)):
        raise FileExistsError(target)
    t.name = str(new).strip()
    safewrite.write_text(target, to_text(t))
    if os.path.normcase(os.path.abspath(target)) != os.path.normcase(os.path.abspath(path)):
        os.remove(path)
    return target


def remove(path):
    os.remove(path)


# ---- making a quest from one -----------------------------------------------------------

def mentions(t):
    """[(old name, lines)] of each blank whose old weenie a line of the quest names, by
    name, case ignored: what the form's foot lists, his text left as it is."""
    lines = []
    d = t.does
    if d.get("wide"):
        _walk(d["wide"], lambda x: lines.append(x["message"]) if x.get("type") in _LINES and x.get("message")
              else None)
    else:
        lines += [s for s in d["click"].get("lines") or [] if s]
        lines += [s for s in d["aloud"].get("lines") or [] if s]
        lines += [d["quest"].get(f) for f in TEXT_FIELDS if d["quest"].get(f)]
    out = []
    for b in t.blanks:
        n = b.was_name.strip()
        if not n or any(n.casefold() == x.casefold() for x, _c in out):
            continue
        count = sum(1 for s in lines if n.casefold() in str(s).casefold())
        if count:
            out.append((n, count))
    return out


def mention_words(t):
    """The form's foot: one line a name ("3 lines mention Old Marden"), else ""."""
    return " ".join(f"{c} line{'s' if c != 1 else ''} mention{'' if c != 1 else 's'} {n}."
                    for n, c in mentions(t))


def missing(t, picks):
    """[blank label] still to be picked before `fill` can run: the NPC, and every blank
    that cannot be left for later."""
    return [b.label for b in t.blanks if not int(picks.get(b.key) or 0) and not b.later]


def _swap(d, m):
    """Every WCID of description `d` that is a key of `m` made its value, in place: the
    single fields' item and reward, a part's item, every `weenie_Class_Id` - and the old
    weenie's name the row's comment kept dropped, so the writer names the new one."""
    def one(x):
        for k in WCID_KEYS + ("item", "reward", "finisher"):
            v = x.get(k)
            if _is_wcid(v) and v in m and m[v] != v:
                x[k] = m[v]
                labels = x.get("_labels")
                if isinstance(labels, dict) and k in labels:     # the old weenie's name in its comment
                    x["_labels"] = {c: w for c, w in labels.items() if c != k}
                    if not x["_labels"]:
                        del x["_labels"]
    _walk(d, one)


def fill(t, name, picks):
    """A new quest (QuestGraph, never saved) from template `t`, named `name` (cleaned as a
    new quest's name is), each blank `picks[key]` (a WCID, or 0/None for later where the
    blank allows it). ValueError, in words, when a blank must be picked, the name is
    empty, or a name the template wrote is still in the new quest (it never should be:
    the check that two quests from one template never share a flag)."""
    new = D.quest_name(name)
    if not new:
        raise ValueError("The quest needs a name: letters or digits.")
    left = missing(t, picks)
    if left:
        raise ValueError("Pick " + ", ".join(left) + " first.")
    m = {b.was: int(picks.get(b.key) or 0) for b in t.blanks}
    d = copy.deepcopy(t.does)
    _swap(d, m)
    if d.get("wide"):
        if Q.fold(new) != Q.fold(t.quest):      # the same name: the same structure, every name as it was
            d["wide"]["rows"] += copy.deepcopy(t.extra_rows)    # its own rows, kept elsewhere: written now
            D.rename_all(d, wide_mapping(d, t.quest, new))
    else:
        d["quest"]["name"] = new                # the rest of its names follow from this one
    by_key = {b.key: int(picks.get(b.key) or 0) for b in t.blanks}
    g = Q.QuestGraph(name=d["quest"]["name"] if d.get("wide") else new, npc=by_key[NPC_KEY], does=d,
                     creatures=[w for w in (by_key[k] for k in t.creatures) if w],
                     droppers=[w for w in (by_key[k] for k in t.droppers) if w],
                     item_timer=bool(t.item_timer))
    if Q.fold(new) != Q.fold(t.quest):
        now = names_in(g)
        left = [n for n in t.written if Q.fold(n) in now]
        if left:
            raise ValueError(f"The quest name{'s' if len(left) != 1 else ''} {', '.join(left)} of the template "
                             f"would still be written by the new quest: nothing was made.")
    return g


def renamed_words(t, g):
    """What the new quest's own names are, and which asked names stay, in words."""
    own = sorted(own_names(g).values(), key=str.casefold)
    out = "Its quest names: " + ", ".join(own) + "." if own else ""
    if t.kept_names:
        out += (" Kept as they are (another quest's, only asked here): " + ", ".join(t.kept_names) + ".")
    return out.strip()
