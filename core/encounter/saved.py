"""Saved encounters: a tree kept under a name, to make another like it.

No Qt here; the Build page's "Save this
encounter…" and "New from a saved encounter…" ask the questions
(`panels/encounters/build.py`).

**What is saved** (`collect`): the tree shown, whole - every weenie its
generator rows spawn and its creatures drop, from its first node down, folded
boxes and hidden loot included - and of those, every weenie that is the
project's own: a file in the project's folders, or one the draft made or
changed (as the draft has it). ACE's own weenies, and any weenie from a folder
that is not the project's, are kept as references by number (`refs`), never
copied. With the weenies go the events they use (GeneratorEvent, StartEvent,
StopEvent, InqEvent), each with the state its event file gives it, else Off.
Who hears a signal is not part of the tree (`canvas.py`), so a weenie that is
only wired to the tree by a signal is not saved with it.

**The file.** One JSON file per saved encounter in the toolkit's data folder
(`core.settings.data_dir()`, folder "saved encounters"; `ACTK_DATA` and
`ACTK_CACHE` move it, so a test writes inside its sandbox), named from the
encounter's name with spaces and no underscores. JSON because the standard
library reads it, a version number travels in it, and each weenie is kept as
the SQL ACE's own writer format gives it - the text the toolkit's parser and
writer already round-trip - so a saved encounter is readable with the folders
it came from gone. A file whose `version` is newer than `VERSION` is refused
whole, said so (`NewerError`), and nothing is made from it.
Format 3 is a fight file's (`fightfile.py`): the same keys and `"kind": "fight"`, each weenie's
SQL a list of its lines, `test_only` on a test lever, no time of saving. `load` reads all three;
"Save this encounter…" still writes format 2 (`WRITES`), byte for byte as before.

**What a saved encounter is**: the shape of the tree - its nodes, each with its kind
(creature, item, generator, controller), how it comes from the node above (the
parent's generator rows and create list, with their counts and chances, kept in
the parent's SQL) and its signal links (its emote sets) - and, for each node a
template made, which template and the answers it was given (`made_by`, the
draft's record `Draft.made_by`, kept for the project in the toolkit's data
folder as each draft is written: `links.load_made`). A node with no record - a
creature, an item, a placeholder, a copy of ACE's own, a generator made by
hand, anything built before the records were kept or read from disk with none -
is "not from a template".

**Making one again** (`prepare`, `plan`, then `insert` inside one
`Draft.apply`: one Undo step, nothing written until his Write):

* **a node a template made is made again** from what that template wrote, with
  whatever was changed on it since (its signals, its script), under a fresh
  WCID and the names his find-and-replace pairs give - not by running the
  template's function again, which would lose what was added to it after - and
  the template's record goes with it, its answers renamed the same way, so the
  new nodes are its as the old were (a coordinator's waves keep their creatures
  reporting, `waves.sync`);
* **every other node is asked about**, all in one list in the same form: it can
  hold the weenie it held as saved (the project's own made again as a new copy;
  ACE's own by number; a placeholder made again), another weenie found by WCID
  or name (one of ACE's own taken as it is or copied into the project, as "+
  Add" offers), or a placeholder under a name; a generator or a controller can
  also be made by a template (`links.node_steps`: the Generator and Controller
  templates of "+ Add", asked with the same small forms, all but "Counts
  deaths", whose creatures are ticked on the canvas), made with nothing above
  it (the saved rows hold its place: `templates.call`'s `alone`) and recorded as
  that template's like any node a template made. Each row starts as it was saved,
  so pressing Make with nothing changed makes the encounter as it was. A node
  given another weenie keeps its place: the rows that made the old one name the
  new one, and the signal actions the old one had (on hearing, on death, as it
  is made) are put on the new one where it is the project's own; on ACE's own
  they cannot be, and it is said;
* a file of format 1 (before the records) is read with every node asked about.

* every saved weenie takes a fresh WCID from the project's ranges (the draft's), by
  its kind's band where the project has one (`Draft.take_wcid`, the kind from
  `projects.weenie_kind` and the facts the folder index reads from the SQL);
* each is parsed (`sqlread.parse`), moved to its new number (`Weenie.retarget`:
  every `object_Id`), and every `weenie_Class_Id` that names another saved
  weenie - generator rows, create list, emote sets and emote actions, every
  table that has the column - is changed to that weenie's new number on the
  parsed rows, never in the text; a number naming anything else (ACE's own) is
  left as it is;
* names are changed by his find-and-replace pairs (plain text, case
  sensitive, each pair in turn) in every text column of the weenie
  (`batch.TEXT_COLUMNS`: names, emote quests - signals heard and quest marks -
  and every action's message - signals sent, quest marks, events - and the rest),
  and the class name is made again, `<WCID>-<NameInCamelCase>`;
* the comment after each generator row (`/* Generate Boss One (900101) ... */`) is
  written again once the rows and names are settled, as ACE's writer would, so it
  names what the row now makes (`draft._refresh_comment`);
* the events used are made as new event files under their new names
  (`Draft.add_event`, state as saved), beside the project's other event files;
* the result is refused, saying which, when a new signal or event is one the
  project's folders or the draft already have (ignoring case, as ACE matches
  signals and events: `model.signal_key`, `model.event_key`). A weenie name
  left unchanged is allowed (his): its WCID differs, and ACE finds a weenie by
  number. Quest marks are listed, not checked, since a creature's own quests
  ("my" quests) are kept per creature and his player marks may be meant to be
  shared.

What `plan` and `insert` change is the parsed weenie; the old WCIDs and names
can be left only where they name a weenie that was not saved (ACE's own).
"""
import copy
import datetime
import json
import os
from dataclasses import dataclass, field

from ..counting import counted
from .. import settings
from .. import safewrite
from ..propmeta import ENUMS
from ..projects import CREATURES, ITEMS, weenie_kind
from ..weenie import sqlread
from ..weenie.batch import text_slots
from ..weenie.identity import safe_filename, suggest_class_name
from ..weenie.index import facts_of
from . import draft as D
from . import model as M
from . import links as lk
from . import templates as tm

VERSION = 3                 # the newest format read: 3 is a fight file's (`fightfile.py`), its SQL a line a list item
WRITES = 2                  # what "Save this encounter…" writes: a saved encounter has nothing of format 3's
FOLDER = "saved encounters"
GENERATION = ENUMS["EmoteCategory"]["Generation"]   # 9: as it is made (waves.py)
OFF = ENUMS["GameEventState"]["Off"]         # 3: StartEvent can start it (templates.py, "A new event")
WEENIE, CLASS, SIGNAL, QUEST, EVENT = "weenie name", "class name", "signal", "quest mark", "event"
_EMOTE_TYPES = None


class NewerError(ValueError):
    """A saved encounter written by a newer version of the program."""


@dataclass
class Saved:
    name: str
    root: int
    weenies: list = field(default_factory=list)     # [{"wcid", "kind", "sql", "made_by", "stub"}], the root's
    #                                                 first when it is one; made_by None: not from a template
    events: list = field(default_factory=list)      # [{"name", "state"}]
    refs: list = field(default_factory=list)        # WCIDs in the tree kept as references
    saved: str = ""
    project: str = ""
    path: str = ""
    ref_kinds: dict = field(default_factory=dict)   # {WCID: kind} of the references, for the question
    version: int = VERSION
    fight: bool = False                             # a fight file's (format 3, `fightfile.py`)

    def blob(self):
        return {"version": WRITES, "name": self.name, "saved": self.saved, "project": self.project,
                "root": self.root, "weenies": self.weenies, "events": self.events, "refs": self.refs,
                "ref_kinds": {str(k): v for k, v in self.ref_kinds.items()}}


def folder():
    return os.path.join(settings.data_dir(), FOLDER)


def path_for(name, into=None):
    """The file a saved encounter of this name is kept in: in his own data folder,
    or in `into` (the templates folder's folder for them, `core.templateproject`)."""
    base = safe_filename(name)
    if not base:
        raise ValueError("Give the saved encounter a name.")
    return os.path.join(into or folder(), base + ".json")


# ---- saving ----------------------------------------------------------------------

def tree_wcids(enc, root):
    """Every WCID in the tree under `root`, in the order met (root first): what
    its generator rows spawn and what creatures drop, each once."""
    out, seen, stack = [], set(), [root]
    while stack:
        wcid = stack.pop()
        if wcid in seen or not wcid:
            continue
        seen.add(wcid)
        out.append(wcid)
        part = enc.part(wcid)
        if part is None:
            continue
        kids = [s.wcid for s in part.spawns if not s.treasure and not s.placeholder]
        kids += [x.wcid for x in part.drops if x.wcid]
        stack.extend(reversed(kids))
    return out


def _uses_events(part):
    names = [part.event] if part.event else []
    names += [u.name for u in part.starts + part.stops + part.asks]
    return [M.event_name(n) for n in names if str(n or "").strip()]


def base_kind(wcid):
    """The kind of Base ACE's weenie `wcid`, told from its file's bytes as the folder index tells a file
    (the Explorer's and the Plan's reading); None when the library or the file cannot be read."""
    try:
        from .. import baseace
        from ..weenie import index
        lib = baseace.library()
        raw = lib.data("weenies", int(wcid)) if lib is not None else None
        got = index.type_and_facts(raw) if raw else None
        return weenie_kind(*got) if got else None
    except Exception:                  # noqa: BLE001
        return None


def _ref_kind(enc, wcid, part):
    """The kind of a weenie kept by number: its type where the folder read has
    it, else what Base ACE's own file says of it (the Explorer's reading), else an
    item when the tree has it only as a drop, else a creature (nothing could be read)."""
    if part is not None:
        return weenie_kind(part.type, {})
    got = base_kind(wcid)
    if got:
        return got
    for p in enc.parts.values():
        if any(x.wcid == wcid for x in p.drops) and not any(sp.wcid == wcid for sp in p.spawns):
            return ITEMS
    return CREATURES


def kind_of_sql(sql, wtype):
    return weenie_kind(wtype, facts_of(sql.encode("utf-8"), wtype))


def collect(d, enc, root, project_folders, name, project="", made=None, stubs=()):
    """A Saved of the tree under `root` as `enc` shows it (module docstring).
    `d` is the draft, or None for a tree shown as read; `made` the records of
    which template made what (the draft's, else the project's kept ones), and
    `stubs` the WCIDs that are placeholders now."""
    made = d.made_by if made is None and d is not None else (made or {})
    name = str(name or "").strip()
    if not name:
        raise ValueError("Give the saved encounter a name.")
    out = Saved(name, int(root), saved=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), project=project)
    events, keys = [], set()
    for wcid in tree_wcids(enc, root):
        part = enc.part(wcid)
        if d is not None and wcid in d.weenies:
            w = d.weenies[wcid]
            sql = d.sql_of(wcid)
        elif part is not None and lk.within(part.path, project_folders):
            sql, _nl = sqlread.read_text(part.path)
            w = None
        else:
            out.refs.append(wcid)
            out.ref_kinds[wcid] = _ref_kind(enc, wcid, part)
            continue
        wtype = w.type if w is not None else part.type
        rec = made.get(wcid)
        out.weenies.append({"wcid": wcid, "kind": kind_of_sql(sql, wtype), "sql": sql,
                            "made_by": copy.deepcopy(rec) if rec else None,
                            "stub": wcid in stubs or (d is not None and wcid in d.stubs)})
        if part is not None:
            for ev in _uses_events(part):
                if M.event_key(ev) not in keys:
                    keys.add(M.event_key(ev))
                    events.append(ev)
    if not out.weenies:
        raise ValueError("Nothing in this tree is the project's own: every weenie in it is a Base ACE weenie or "
                         "from another folder, so there is nothing to save.")
    for ev in events:
        state = None
        if d is not None and M.event_key(ev) in d.events:
            state = d.events[M.event_key(ev)].state
        if state is None:
            state = next((e.state for e in enc.events_read if M.event_key(e.name) == M.event_key(ev)), OFF)
        out.events.append({"name": ev, "state": int(state)})
    return out


def write(saved, replace=False, into=None):
    """Write it to its file; refuses an existing name unless `replace`. `into` is
    another folder than his own (the templates folder's)."""
    path = path_for(saved.name, into)
    if os.path.exists(path) and not replace:
        raise FileExistsError(path)
    os.makedirs(into or folder(), exist_ok=True)
    safewrite.write_text(path, json.dumps(saved.blob(), indent=1))
    saved.path = path
    return path


# ---- the list --------------------------------------------------------------------

def load(path):
    """The Saved in this file. NewerError for a newer format; ValueError when it
    is not a saved encounter."""
    try:
        with open(path, encoding="utf-8") as fh:
            blob = json.load(fh)
    except (OSError, ValueError) as err:
        raise ValueError(f"{os.path.basename(path)} could not be read: {err}") from err
    if not isinstance(blob, dict) or not isinstance(blob.get("version"), int):
        raise ValueError(f"{os.path.basename(path)} is not a saved encounter.")
    if blob["version"] > VERSION:
        raise NewerError(f"{os.path.basename(path)} was saved by a newer version of the program (format "
                         f"{blob['version']}; this one reads {VERSION}). Nothing was made from it.")
    try:
        # format 1 kept no record of templates: every node of it is asked about
        # format 3 (a fight file) keeps each weenie's SQL as a list of its lines, and marks the test-only ones
        s = Saved(str(blob["name"]), int(blob["root"]),
                  [dict({"wcid": int(w["wcid"]), "kind": str(w["kind"]), "sql": _sql_text(w["sql"]),
                         "made_by": (dict(w["made_by"]) if isinstance(w.get("made_by"), dict)
                                     and w["made_by"].get("template") else None),
                         "stub": bool(w.get("stub"))}, **({"test_only": True} if w.get("test_only") else {}))
                   for w in blob["weenies"]],
                  [{"name": str(e["name"]), "state": int(e["state"])} for e in blob.get("events", [])],
                  [int(r) for r in blob.get("refs", [])], str(blob.get("saved", "")),
                  str(blob.get("project", "")), path,
                  {int(k): str(v) for k, v in (blob.get("ref_kinds") or {}).items()}, blob["version"],
                  blob.get("kind") == "fight")
    except (KeyError, TypeError, ValueError) as err:
        raise ValueError(f"{os.path.basename(path)} is not a saved encounter ({err}).") from err
    return s


def _sql_text(v):
    """A weenie's SQL as kept: one string (formats 1 and 2), or its lines (format 3: a line a list item, so a
    diff of the file shows the lines changed)."""
    if isinstance(v, list):
        return "\n".join(str(x) for x in v)
    if not isinstance(v, str):
        raise TypeError("a weenie's SQL is not text")
    return v


TEMPLATE_MARK = "  (template)"


def listing(extra=None):
    """[(name, path, when saved, how many weenies)] of the saved encounters,
    by name; a file that cannot be read is listed with what is wrong. Those in
    `extra` (the templates folder's folder for them) follow his own, their names
    ending TEMPLATE_MARK."""
    out = []
    for where, mark in ((folder(), ""), (extra, TEMPLATE_MARK)):
        try:
            names = sorted(os.listdir(where), key=str.casefold) if where else []
        except OSError:
            continue
        for f in names:
            if not f.endswith(".json"):
                continue
            path = os.path.join(where, f)
            try:
                s = load(path)
                out.append((s.name + mark, path, s.saved, len(s.weenies)))
            except ValueError as err:
                out.append((f[:-5] + mark, path, "", str(err)))
    return out


def rename(path, new):
    s = load(path)
    target = path_for(new)
    if os.path.exists(target) and os.path.normcase(target) != os.path.normcase(path):
        raise FileExistsError(target)
    s.name = str(new).strip()
    write(s, replace=True)
    if os.path.normcase(s.path) != os.path.normcase(path):
        os.remove(path)
    return s.path


def delete(path):
    os.remove(path)


# ---- making one again --------------------------------------------------------------

# what an asked node holds (`Choice.how`)
AS_SAVED, OWN, COPY, PICKED, STUB, TEMPLATE = "saved", "own", "copy", "weenie", "placeholder", "template"
HOW_WORDS = {AS_SAVED: "as saved: a new copy of the project's weenie", OWN: "Base ACE's, by number",
             COPY: "a copy of Base ACE's, made the project's", PICKED: "a weenie of the project's",
             STUB: "a placeholder", TEMPLATE: "a template's"}


@dataclass
class Asked:
    """A node not made by a template: what it held when saved."""
    old: int                   # its WCID as saved
    kind: str                  # creature, item, generator, controller (`projects.KINDS`)
    name: str
    saved_how: str             # AS_SAVED for the project's own, OWN for ACE's (or another folder's), STUB
    places: int = 1            # how many places in the tree hold it


@dataclass
class Choice:
    how: str
    wcid: int = None           # OWN, PICKED: the weenie; COPY: ACE's own to copy
    name: str = ""             # STUB: the placeholder's name
    path: str = None           # COPY: the file it is copied from
    template: str = ""         # TEMPLATE: the step (`links.STEPS`) of "+ Add" it is made by
    values: dict = None        # TEMPLATE: the answers given in that step's form

    def words(self):
        if self.how == AS_SAVED:
            return HOW_WORDS[AS_SAVED]
        if self.how == TEMPLATE:
            return f"made by the template \"{lk.STEPS[self.template].title}\""
        if self.how == STUB:
            return f"a placeholder named \"{self.name}\""
        if self.how == COPY:
            return f"a copy of ACE's {self.wcid}"
        return f"{HOW_WORDS[self.how]}: {self.wcid}"


@dataclass
class Prepared:
    """What does not depend on the names typed, worked out once as the form
    opens: the new WCIDs, each saved weenie parsed and moved to its new number
    with its references rewritten, the names it carries, what the project's
    folders and the draft already hold, and the nodes to ask about."""
    saved: Saved
    wcids: dict = field(default_factory=dict)        # old WCID -> new (every saved weenie)
    weenies: list = field(default_factory=list)      # parsed, renumbered; names not yet changed
    names: list = field(default_factory=list)        # [(what, old)] each name once, in the order met
    have: dict = field(default_factory=dict)         # {what: set of keys} already in the project
    root: int = None
    asked: list = field(default_factory=list)        # [Asked]: the nodes not from a template
    made_by: dict = field(default_factory=dict)      # new WCID -> the template's record, as saved

    def default(self, a):
        """What pressing Make with nothing changed puts in this node: what it held."""
        if a.saved_how == STUB:
            return Choice(STUB, name=a.name)
        if a.saved_how == OWN:
            return Choice(OWN, wcid=a.old)
        return Choice(AS_SAVED)


@dataclass
class Plan:
    prepared: Prepared
    rules: list
    names: list = field(default_factory=list)        # [(what, old, new)]
    events: list = field(default_factory=list)       # [(new name, state)]
    collisions: list = field(default_factory=list)   # sentences
    choices: dict = field(default_factory=dict)      # old WCID -> Choice, for the asked nodes

    @property
    def saved(self):
        return self.prepared.saved

    @property
    def wcids(self):
        return self.prepared.wcids

    @property
    def root(self):
        return self.prepared.root

    @property
    def ok(self):
        return not self.collisions

    def choice(self, old):
        a = next((x for x in self.prepared.asked if x.old == old), None)
        if a is None:
            return None
        if old in self.choices:
            return self.choices[old]
        c = self.prepared.default(a)
        if c.how == STUB:                   # a placeholder made again as saved is renamed with the rest
            c.name = replace_all(c.name, self.rules)
        return c

    def made(self, old):
        """Whether the saved weenie `old` is made again from its SQL: a
        template's node always, an asked one when it is kept as saved."""
        c = self.choice(old)
        return c is None or c.how == AS_SAVED

    def weenies(self):
        """The new weenies made from their SQL, names changed: copies, made
        each time asked."""
        out = []
        back = {new: old for old, new in self.prepared.wcids.items()}
        for src in self.prepared.weenies:
            if not self.made(back.get(src.class_id)):
                continue
            w = copy.deepcopy(src)
            for row, col in text_slots(w):
                row[col] = replace_all(row[col], self.rules)
            w.class_name = suggest_class_name("", w.class_id, w.name)
            out.append(w)
        return out


def replace_all(text, rules):
    for find, repl in rules:
        if find:
            text = text.replace(find, repl)
    return text


def _replace_values(v, rules):
    if isinstance(v, str):
        return replace_all(v, rules)
    if isinstance(v, list):
        return [_replace_values(x, rules) for x in v]
    if isinstance(v, dict):
        return {k: _replace_values(x, rules) for k, x in v.items()}
    return v


def moved(v, wcids):
    """`v` (a record, or any part of one) with every whole number that is an old WCID of `wcids` ({old: new}) changed
    to the new one, at any depth: the boss, the way on, the reports, the Hot Spot's fight, the group. A bool is not a
    number here. Shared with a fight file's copy (`fightfile.insert`)."""
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return wcids.get(v, v)
    if isinstance(v, dict):
        return {k: moved(x, wcids) for k, x in v.items()}
    if isinstance(v, list):
        return [moved(x, wcids) for x in v]
    return v


def _quest_types():
    global _EMOTE_TYPES
    if _EMOTE_TYPES is None:
        _EMOTE_TYPES = frozenset(v for k, v in ENUMS["EmoteType"].items() if "Quest" in k)
    return _EMOTE_TYPES


_QUEST_SETS = None


def names_of(w):
    """{what: [names]} a weenie carries: its name, class name, signals, quest
    marks and events."""
    global _QUEST_SETS
    if _QUEST_SETS is None:
        cats = ENUMS["EmoteCategory"]
        _QUEST_SETS = frozenset(cats[k] for k in ("QuestSuccess", "QuestFailure", "QuestNoFellow"))
    part = M.part_of(w, "")
    out = {WEENIE: [w.name], CLASS: [w.class_name],
           SIGNAL: [u.name for u in part.sends] + [u.name for u in part.hears if u.name],
           EVENT: _uses_events(part), QUEST: []}
    for es in w.emotes:
        q = es.fields.get("quest")
        if q and es.fields.get("category") in _QUEST_SETS:
            out[QUEST].append(str(q).split("@")[0])
        for a in es.actions:
            if a.get("type") in _quest_types() and a.get("message"):
                out[QUEST].append(str(a["message"]).split("@")[0])
    return out


def retarget_refs(w, wcids):
    """Every `weenie_Class_Id` of the weenie that names one of `wcids`' old
    numbers, changed to the new one. Returns how many."""
    n = 0
    rows = [r for t in w.tables.values() for r in t]
    rows += [es.fields for es in w.emotes] + [a for es in w.emotes for a in es.actions]
    for r in rows:
        v = r.get("weenie_Class_Id")
        if v in wcids:
            r["weenie_Class_Id"] = wcids[v]
            n += 1
    return n


def _inside(folders):
    """A quick test of whether a path is in one of these folders."""
    heads = tuple(os.path.join(os.path.normcase(os.path.abspath(f)), "") for f in folders)

    def test(path):
        if not path or not heads:
            return False
        path = os.path.normcase(path if os.path.isabs(path) else os.path.abspath(path))
        return path.startswith(heads)
    return test


def existing_names(d, enc, project_folders):
    """{what: set of keys} the project's folders and the draft already hold."""
    have = {WEENIE: set(), SIGNAL: set(), EVENT: set()}
    inside = _inside(project_folders)
    drafted = d.weenies if d is not None else {}
    for wcid, part in enc.parts.items():
        if wcid not in drafted and not inside(part.path):
            continue
        have[WEENIE].add(str(part.name).casefold())
        have[SIGNAL].update(M.signal_key(u.name) for u in part.sends + part.hears if u.name)
        have[EVENT].update(M.event_key(e) for e in _uses_events(part))
    for e in enc.events_read:
        if inside(e.path):
            have[EVENT].add(M.event_key(e.name))
    if d is not None:
        have[EVENT].update(d.events)
    return have


def _places(saved, weenies):
    """{WCID: how many rows in the saved tree name it}."""
    out = {}
    for w in weenies:
        for t in (D.GENERATOR, "weenie_properties_create_list"):
            for r in w.rows(t):
                v = r.get("weenie_Class_Id")
                if v:
                    out[v] = out.get(v, 0) + 1
    return out


def prepare(saved, d, enc, project_folders, stock=None):
    """The part of making `saved` again that does not depend on the names
    typed (`Prepared`). Raises ValueError when the project has no WCID left."""
    p = Prepared(saved)
    taken = set(d.weenies) | set(d.base.parts)
    for item in saved.weenies:
        if d.first_wcid is None and d.projects is not None and d.own_project:
            new = d.projects.next_free(d.own_project, taken=taken, kind=item["kind"], by=d.hold_key)
            if new is None:
                raise ValueError(f"The project \"{d.own_project}\" has no free WCID left for all "
                                 f"{len(saved.weenies)} weenies: give it another range on the Project tab.")
        else:
            new = d.take_wcid(item["kind"], also=taken)
        taken.add(new)
        p.wcids[item["wcid"]] = new
    seen, parsed = set(), []
    for item in saved.weenies:
        w = sqlread.parse(item["sql"])
        parsed.append(w)
        for what, names in names_of(w).items():
            for n in names:
                key = (what, n if what == CLASS else str(n).casefold())
                if key not in seen:
                    seen.add(key)
                    p.names.append((what, n))
        if item.get("made_by"):
            p.made_by[p.wcids[item["wcid"]]] = copy.deepcopy(item["made_by"])
        else:
            kind = item["kind"]
            if item.get("stub"):            # a placeholder is a creature or an item, whatever its emotes make it
                kind = CREATURES if w.type in tm.CREATURE_TYPES else ITEMS
            p.asked.append(Asked(item["wcid"], kind, w.name, STUB if item.get("stub") else AS_SAVED))
    places = _places(saved, parsed)
    for item, w in zip(saved.weenies, parsed):
        w.retarget(p.wcids[item["wcid"]])
        retarget_refs(w, p.wcids)
        w.newline, w.warnings = "\n", []
        w.last_modified = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        p.weenies.append(w)
    stock = stock if stock is not None else getattr(d, "stock", {}) or {}
    for ref in saved.refs:
        part = enc.part(ref) if enc is not None else None
        p.asked.append(Asked(ref, (base_kind(ref) if part is None else None) or saved.ref_kinds.get(ref)
                             or (weenie_kind(part.type, {}) if part else CREATURES),
                             (part.name if part is not None else "") or stock.get(ref, ""), OWN))
    for a in p.asked:
        a.places = max(1, places.get(a.old, 0))
    for ev in saved.events:
        key = (EVENT, str(ev["name"]).casefold())
        if key not in seen:
            seen.add(key)
            p.names.append((EVENT, ev["name"]))
    p.root = p.wcids.get(saved.root, saved.root)
    p.have = existing_names(d, enc, project_folders)
    return p


def plan(prep, rules, choices=None):
    """What making it again would create with the names changed by `rules`
    [(find, replace)] and the asked nodes holding `choices` {old WCID: Choice}
    (what each held, where none is given), and whether any new signal or
    event is taken. Cheap: the names are the saved ones with the rules applied,
    as the weenies' text will be."""
    rules = [(str(f), str(r)) for f, r in rules if str(f)]
    p = Plan(prep, rules, choices=dict(choices or {}))
    for a in prep.asked:
        c = p.choices.get(a.old)
        if c is None:
            continue
        if c.how == STUB and not str(c.name or "").strip():
            p.collisions.append(f"the placeholder for {a.old} {a.name} needs a name")
        if c.how in (OWN, PICKED, COPY) and c.wcid is None:
            p.collisions.append(f"pick the weenie {a.old} {a.name} is to hold")
        if c.how == TEMPLATE and c.template not in {k for _l, k in lk.node_steps(a.kind)}:
            p.collisions.append(f"{a.old} {a.name} cannot be made by that template")
    class_of = {}
    for w in prep.weenies:
        class_of[w.class_name] = suggest_class_name("", w.class_id, replace_all(w.name, rules))
    for what, old in prep.names:
        new = class_of.get(old, old) if what == CLASS else replace_all(old, rules)
        p.names.append((what, old, new))
    seen = set()
    for ev in prep.saved.events:
        new = replace_all(ev["name"], rules)
        if M.event_key(new) not in seen:
            seen.add(M.event_key(new))
            p.events.append((new, ev["state"]))
    news = {SIGNAL: {}, EVENT: {}}
    for what, _o, n in p.names:
        if what in news:
            news[what].setdefault(M.signal_key(n) if what == SIGNAL else M.event_key(n), n)
    for what in (SIGNAL, EVENT):             # a weenie name may be kept: its WCID differs (his)
        for key, n in news[what].items():
            if key in prep.have[what]:
                p.collisions.append(f"the {what} \"{n}\" is already in the project's folders or the draft")
    return p


def _signal_actions(w):
    """The actions of a weenie that join it to others by a signal: what it
    does on hearing one, as it dies and as it is made (`links._WORDS`)."""
    out = []
    for es in w.emotes:
        cat = es.fields.get("category")
        if cat not in (tm.RECEIVE, tm.DEATH, GENERATION):
            continue
        quest = es.fields.get("quest") if cat == tm.RECEIVE else None
        for a in sorted(es.actions, key=lambda a: a.get("order") or 0):
            if a.get("type") in lk._WORDS:
                out.append((cat, quest, a))
    return out


def _carry(d, src, new, rules):
    """Put the saved weenie's signal actions on the weenie that now holds its
    node, where it lacks them. Returns a sentence, or None."""
    acts = _signal_actions(src)
    if not acts:
        return None
    if not d.editable(new):
        return (f"{d.label(new)} is a Base ACE weenie: what {src.name} did with signals ("
                + ", ".join(f"{a.get('message') or ''}".strip() or "an action" for _c, _q, a in acts[:3])
                + ") is not on it.")
    w = d.weenie(new)
    put = 0
    for cat, quest, a in acts:
        a = dict(a, message=replace_all(a["message"], rules) if isinstance(a.get("message"), str) else a.get("message"))
        quest = replace_all(quest, rules) if quest else quest
        if not D.has_action(w, cat, quest, a.get("type"), a.get("message")):
            D.add_actions(w, cat, quest, [dict(a)])
            put += 1
    if put:
        d._applied = None
        return f"{d.label(new)} is given the {counted(put, 'signal action')} {src.name} had."
    return None


def _top(d, made):
    """Of the weenies a template just made, the one nothing else of them
    spawns, drops or carries: the node the saved rows are to name. The lowest
    such WCID when there are several."""
    named = set()
    for w in made:
        for t in (D.GENERATOR, "weenie_properties_create_list"):
            named.update(r.get("weenie_Class_Id") for r in d.weenies[w].rows(t))
    tops = sorted(set(made) - named)
    return tops[0] if tops else min(made)


def _by_template(d, c):
    """A node given a template in the list (`Choice` TEMPLATE): the step of "+
    Add" run with the answers given, with nothing above it (`templates.call`,
    `alone`), recorded as made by it (`Draft.made_by`, kept for the project in
    `encounter nodes.json` when written). Returns (the WCID the saved rows now
    name, sentences). The tree's start is left as it was: the template's own
    "first node" is this node's place."""
    from . import copies as cp
    step = lk.STEPS[c.template]
    values = dict(step.fixed)
    values.update(c.values or {})
    stock = values.pop("stock_pick", None)
    start, before = d.start, set(d.new)
    if stock is not None:
        said = cp.add_copied(d, step.template, None, values, *stock, lenient=True)
    else:
        said = tm.call(d, step.template, None, values, alone=True, lenient=True)
    made = sorted(set(d.new) - before - set(d.stubs) - set(d.copies))
    if not made:
        raise ValueError(f"The template \"{step.title}\" made no weenie for this node.")
    d.start = start
    return _top(d, made), said


def insert(d, p, at=None):
    """Put a plan into the draft (inside `Draft.apply`, so all of it is one
    Undo step): each asked node's weenie as chosen, the weenies made from
    their SQL, their event files, the templates' records, and the first of
    them under the box `at` (or as the tree's start). Returns sentences."""
    from . import copies as cp
    if not p.ok:
        raise ValueError("Not made: " + "; ".join(p.collisions) + ".")
    made = p.weenies()
    for w in made:
        if w.class_id in d.weenies or d.base.part(w.class_id) is not None:
            raise ValueError(f"WCID {w.class_id} is taken now: open \"New from a saved encounter…\" again.")
    for w in made:
        d.weenies[w.class_id] = w
        d.new.add(w.class_id)
    d._applied = None
    said = []
    final = {}                                   # the number each new copy's rows name -> what holds that node
    src_of = {p.wcids[old]: w for old, w in ((it["wcid"], w) for it, w in
                                             zip(p.saved.weenies, p.prepared.weenies))}
    for a in p.prepared.asked:
        c = p.choice(a.old)
        fresh = p.wcids.get(a.old, a.old)        # what the saved rows name now
        if c.how == AS_SAVED:
            continue
        if c.how in (OWN, PICKED):
            new = int(c.wcid)
        elif c.how == COPY:
            new, words = cp.make_copy(d, c.path, c.wcid)
            said += words
        elif c.how == TEMPLATE:
            new, words = _by_template(d, c)
            said += words
        else:
            before = set(d.new)
            said += tm.placeholder(d, None, c.name, "item" if a.kind == ITEMS else "creature")
            new = next(iter(set(d.new) - before))
        final[fresh] = new
        src = src_of.get(fresh)
        if src is not None and new != fresh:
            note = _carry(d, src, new, p.rules)
            if note:
                said.append(note)
    if final:
        for w in made:
            retarget_refs(w, final)
    for w in made:                               # the rows' comments name what they make now, as ACE's writer would
        for r in w.rows(D.GENERATOR):
            D._refresh_comment(d, r)
    for name, state in p.events:
        if d.event_defined(name) is None:
            d.add_event(name, state)
    for new, rec in p.prepared.made_by.items():
        rec = moved(_replace_values(copy.deepcopy(rec), p.rules), p.wcids)    # names and every WCID a record holds
        rec["reported"] = []
        d.made_by[new] = rec
    asked = [a for a in p.prepared.asked if p.choice(a.old).how != AS_SAVED]
    said.insert(0, f"From the saved encounter \"{p.saved.name}\": {counted(len(made), 'new weenie')} "
                   f"({', '.join(str(w.class_id) for w in made)}) and {counted(len(p.events), 'new event file')}."
                + (" " + "; ".join(f"{a.old} {a.name} holds {p.choice(a.old).words()}" for a in asked) + "."
                   if asked else ""))
    root = final.get(p.root, p.root)
    if at is None:
        d.start = root
    else:
        said += tm.add_child(d, at, tm.SPAWN, wcid=root)
    return said
