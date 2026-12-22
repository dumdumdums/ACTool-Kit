"""What an encounter or a quest needs standing in the world, and whether it stands
yet: the Landblock editor's "To place" list. No Qt.

**What stands in the world, and what is made.** Read in ACEmulator/ACE @ aadedb3 at
`aadedb3`, paths under `Source/ACE.Server/`: a landblock, as it loads, makes every
`landblock_instance` row on it that is not a link child (`Entity/Landblock.cs:204-246`,
`Factories/WorldObjectFactory.cs:275-300`); a link child is made by the instance it
hangs from (`WorldObject_Links.cs:20-28`). Everything else in an encounter is made by
something already there: a generator's rows (`WorldObject_Generators.cs:41-51`, the
encounter model's docstring, `core/encounter/model.py`) and a creature's create-list
rows put on its corpse (`Creature_Death.cs:688-705`). So an encounter's weenie must be
*placed* - stand as a landblock instance - exactly when nothing in the project makes
it; what a generator or a death makes needs no place of its own.

**What is on the list** (`from_encounter`, `from_quest`; the rule is the same):

* an encounter is the tree the Complex Encounter page draws (its top weenie, what its
  generator rows make and what its creatures drop, all the way down), and the weenies
  joined to that tree by one signal or event: those that hear a signal the tree sends,
  send a signal the tree hears, start, stop or ask an event the tree follows, or
  follow an event the tree starts. A signal is heard only on the sender's landblock
  within the hearer's radius (`Entity/Landblock.cs:985-999`); an event is the whole
  server's (`Managers/EventManager.cs:20-38`).
* each of those that nothing in the project makes is a row: the tree's top, a
  building block or a lever standing on its own (the rare spell clearer, a hot spot, is
  always one: nothing makes it, and one row stands for as many as a room needs), a
  creature or an item nothing makes
  (listed rather than dropped: it may be meant to stand loose, or may be missing a
  generator - its line says so). One that something makes is not a row, but the
  generator at the top of what makes it is, when that generator is outside the tree.
* a quest's rows are its NPC and, for each creature it needs killed and the item it
  needs brought, the generators in the project that make them; a creature or item
  nothing in the project makes, gives or drops is a row itself. A reward is given by
  the NPC and needs no place.
* the rest - what generators make, what creatures drop, rewards, and the events used -
  is counted under "Needs no place", by kind.

**Placed** (`read_placed`, `status`). A row is placed when an instance of its WCID
stands on a landblock in the project's own landblock files: for each landblock, the
file the Landblock editor takes as the project's version of it
(`core.landblock.landblockfiles.project_version`: the exact `XXXX.sql` first, then the others in
name order, the first that places anything there). The landblock open in the editor
with edits not saved counts as it stands now, said "not saved yet": a thing placed
there ticks at once, and one deleted there unticks. A WCID wanted by more than one row
(two encounters sharing a generator) is ticked once for each instance standing, in
the order the rows are listed.

**Kept** (`load`, `save`): per project, in the toolkit's data folder ("to place.json"),
as the encounter builder's own per-project records are (`links.save_made`); never in a
project's folders.
"""
import os
from dataclasses import dataclass, field

from . import keptfile, settings
from .landblock import landblockfiles
from .encounter import canvas as cv
from .encounter import model as M

VERSION = 1
FILE = "to place.json"
ENCOUNTER, QUEST = "encounter", "quest"
GENERATOR, BLOCK, LEVER, NPC, CREATURE, ITEM = (
    "generator", "building block", "lever", "the quest's NPC", "creature", "item")
GENERATORS, BLOCKS, CREATURES, ITEMS, LEVERS, EVENTS = (
    "generators", "building blocks", "creatures", "items", "levers", "events")
NONE_ORDER = (CREATURES, ITEMS, GENERATORS, BLOCKS, LEVERS, EVENTS)
_SINGULAR = {GENERATORS: "generator", BLOCKS: "building block", CREATURES: "creature", ITEMS: "item",
             LEVERS: "lever", EVENTS: "event"}
_GEN_KINDS = (cv.GENERATOR, cv.EVENT_GEN, cv.SIGNAL_GEN)


@dataclass
class Row:
    """One weenie to stand in the world: its WCID, name, what it is, and one line of
    what it is and where it should go."""
    wcid: int
    name: str
    kind: str
    line: str
    sure: bool = True              # False: listed because nothing makes it, not known to belong

    def blob(self):
        return {"wcid": self.wcid, "name": self.name, "kind": self.kind, "line": self.line, "sure": self.sure}


@dataclass
class Group:
    """What one encounter or one quest needs standing (`rows`), and how many things of
    each kind it has that need no place (`none`, {plural kind: count})."""
    kind: str
    name: str
    rows: list = field(default_factory=list)
    none: dict = field(default_factory=dict)
    source: str = ""               # where it was loaded from, in words

    @property
    def key(self):
        return (self.kind, self.name.casefold())

    @property
    def title(self):
        return ("Encounter: " if self.kind == ENCOUNTER else "Quest: ") + self.name

    def none_words(self):
        """"5 creatures, 2 items, 1 event", or ""."""
        out = []
        for k in NONE_ORDER:
            n = self.none.get(k, 0)
            if n:
                out.append(f"{n} {k if n != 1 else _SINGULAR[k]}")
        return ", ".join(out)

    def blob(self):
        return {"kind": self.kind, "name": self.name, "rows": [r.blob() for r in self.rows],
                "none": dict(self.none), "source": self.source}


def from_blob(b):
    """A Group from what `Group.blob` gave; ValueError when it is not one."""
    try:
        kind = str(b["kind"])
        if kind not in (ENCOUNTER, QUEST):
            raise ValueError(f"not an encounter or a quest: {kind}")
        rows = [Row(int(r["wcid"]), str(r.get("name") or ""), str(r.get("kind") or ""),
                    str(r.get("line") or ""), bool(r.get("sure", True))) for r in b.get("rows") or ()]
        none = {str(k): int(v) for k, v in (b.get("none") or {}).items()}
        return Group(kind, str(b["name"]), rows, none, str(b.get("source") or ""))
    except (KeyError, TypeError, AttributeError) as err:
        raise ValueError(f"not a list to place ({err})") from err


# ---- an encounter -------------------------------------------------------------------------

def _tree(enc, root):
    """Every WCID under `root` (root first) as the canvas draws it: generator rows that
    make a weenie, and a creature's drops on death."""
    out, seen, stack = [], set(), [root]
    while stack:
        wcid = stack.pop()
        if not wcid or wcid in seen:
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


def _makers(enc):
    """{WCID: [WCIDs that make it]}: generator rows and drops on death, in the project."""
    out = {}
    for wcid, parts in enc.spawned_by.items():
        out.setdefault(wcid, []).extend(p for p, _s in parts)
    for p in enc.parts.values():
        for x in p.drops:
            if x.wcid:
                out.setdefault(x.wcid, []).append(p.wcid)
    return out


def _tops(makers, wcid, most=200):
    """The weenies at the top of what makes `wcid`: nothing makes them."""
    out, seen, stack = [], set(), [wcid]
    while stack and len(seen) < most:
        w = stack.pop()
        if w in seen:
            continue
        seen.add(w)
        up = [m for m in makers.get(w, ()) if m != w]
        if not up:
            if w != wcid:
                out.append(w)
            continue
        stack.extend(up)
    return out


def _joined(enc, tree):
    """{WCID outside the tree: why, in words} of the weenies one signal or event away."""
    inside = set(tree)
    out = {}

    def add(wcid, why):
        if wcid not in inside and wcid not in out:
            out[wcid] = why
    for w in tree:
        p = enc.part(w)
        if p is None:
            continue
        for u in p.sends:
            sig = enc.signals.get(M.signal_key(u.name))
            for h in (sig.hearers if sig else ()):
                add(h.wcid, f"hears the signal {u.name}")
        for u in p.hears:
            sig = enc.signals.get(M.signal_key(u.name)) if u.name else None
            for s in (sig.senders if sig else ()):
                add(s.wcid, f"sends the signal {u.name}")
        names = [p.bound] if p.bound else []
        for name in names:
            ev = enc.events.get(M.event_key(name))
            for u in (ev.starts + ev.stops + ev.asks if ev else ()):
                add(u.wcid, f"starts or stops the event {M.event_name(name)}")
        for u in p.starts + p.stops:
            ev = enc.events.get(M.event_key(u.name))
            for g in (ev.bound if ev else ()):
                add(g, f"follows the event {M.event_name(u.name)}")
    return out


def _name(enc, wcid, names):
    p = enc.part(wcid)
    if p is not None and p.name:
        return p.name
    return (names or {}).get(wcid, "")


def _kind(part):
    """GENERATOR, BLOCK, LEVER, CREATURE or ITEM, as the canvas tells them."""
    k = cv.kind_of(part)
    if k in _GEN_KINDS:
        return GENERATOR
    if k == cv.CONTROLLER:
        return BLOCK
    if k == cv.LEVER:
        return LEVER
    if k == cv.CREATURE:
        return CREATURE
    return ITEM


def _plural(kind):
    return {GENERATOR: GENERATORS, BLOCK: BLOCKS, LEVER: LEVERS, CREATURE: CREATURES}.get(kind, ITEMS)


def _line(enc, part, kind, why=""):
    """What it is and where it should go, in words for someone who has never seen ACE's SQL."""
    joined = f" It {why}." if why else ""
    if kind == GENERATOR:
        made = [enc.label(s.wcid) for s in part.spawns if not s.treasure and not s.placeholder][:2]
        what = (" It makes " + " and ".join(made) + ("…" if len(part.spawns) > 2 else "") + ".") if made else ""
        event = f" The event {M.event_name(part.bound)} starts it." if part.bound else ""
        return f"A generator.{what}{event}{joined} Place it where what it makes should appear."
    if kind == BLOCK and part.type == cv.HOTSPOT_TYPE:     # the rare spell clearer (`templates.rare_clearer`)
        return (f"A hot spot that clears players' own rare spells.{joined} It touches a player within about 5 to 7 m "
                f"of where it stands: place as many as the room needs, where players walk.")
    if kind == BLOCK:
        r = part.hear_radius or 0
        return (f"A building block.{joined} It hears signals only from things on its own landblock within "
                f"{r} m of it, so place it near what it works with.")
    if kind == LEVER:
        local = any(u.category is not None for u in part.sends)
        where = ("Its signal is heard only on the landblock it stands on: place it near what hears it."
                 if local else "Anywhere you can reach in game.")
        return f"A lever.{joined} {where}"
    noun = "A creature" if kind == CREATURE else "An item"
    return (f"{noun}.{joined} Nothing in the project makes it: place it if it should stand in the world; "
            f"if a generator should make it, it needs no place.")


def _patterns(enc):
    """{WCID: patterns.Found} of the AoE patterns' weenies that may stand on their own: the
    building block he places, and the run of a pattern a boss starts (`core.encounter.patterns`)."""
    from .encounter import patterns as PT
    out = {}
    for f in PT.found(enc):
        if f.block is not None:
            out[f.block] = f
        elif f.run is not None:
            out[f.run] = f
    return out


def _pattern_line(enc, part, f, why=""):
    """An AoE pattern's own weenie, in words: where its building block goes, or that a boss makes its run."""
    joined = f" It {why}." if why else ""
    if part.wcid == f.block:
        r = part.hear_radius or 0
        return (f"The building block of the AoE pattern {f.name}.{joined} The pattern appears around it: place it "
                f"where the pattern's middle should be. It hears signals only from things on its own landblock "
                f"within {r} m of it.")
    return (f"The run of the AoE pattern {f.name}, which a boss starts.{joined} Placed on its own it never starts: "
            f"give the boss a generator row for it and a Generate emote (the AoE hot spots tab says "
            f"how), and do not place it.")


def from_encounter(enc, root, name=None, names=None, source="", also=None):
    """The Group of what the encounter under `root` needs standing (module docstring).
    `enc` is a linked `model.Encounter` (the project's folders read, or a saved
    encounter's weenies, `from_saved`); `names` {WCID: name} of weenies it lacks;
    `also` {WCID: why} of what stands for it though nothing joins it to the tree (a
    scripted fight's way in, `core/encounter/fightgate.py`), each a row of its own."""
    tree = _tree(enc, root)
    joined = _joined(enc, tree)
    makers = _makers(enc)
    rows, listed = [], set()
    whole = set(tree)
    pats = _patterns(enc)

    def row(wcid, why="", sure=True):
        if wcid in listed:
            return
        listed.add(wcid)
        part = enc.part(wcid)
        if part is None:
            rows.append(Row(wcid, _name(enc, wcid, names), ITEM,
                            "Not in the project's folders: what it is cannot be told. Place it if it should "
                            "stand in the world.", False))
            return
        kind = _kind(part)
        unsure = kind in (CREATURE, ITEM)
        if wcid in pats:                    # an AoE pattern's own weenie: said as what it is
            kind, line, sure = BLOCK, _pattern_line(enc, part, pats[wcid], why), wcid == pats[wcid].block
            rows.append(Row(wcid, part.name, kind, line, sure))
        else:
            rows.append(Row(wcid, part.name, kind, _line(enc, part, kind, why), sure and not unsure))
        whole.update(_tree(enc, wcid))

    row(root)
    for wcid, why in (also or {}).items():   # stands for the tree, nothing joining it: said as what it is for
        if wcid in listed or enc.part(wcid) is None:
            row(wcid, why)
            continue
        listed.add(wcid)
        rows.append(Row(wcid, enc.part(wcid).name, ITEM, f"It {why}. Place it where players go into the room.", True))
    for wcid, why in joined.items():
        if not makers.get(wcid):
            row(wcid, why)
            continue
        tops = [t for t in _tops(makers, wcid) if t not in set(tree)]
        for t in tops:
            row(t, f"makes {enc.label(wcid)}, which {why}")
        if not tops:
            whole.update(_tree(enc, wcid))           # made inside the tree: needs no place
    none = {}
    for wcid in whole:
        if wcid in listed:
            continue
        part = enc.part(wcid)
        k = _plural(_kind(part)) if part is not None else ITEMS
        none[k] = none.get(k, 0) + 1
    events = set()
    for wcid in whole:
        p = enc.part(wcid)
        if p is None:
            continue
        for n in ([p.event] if p.event else []) + [u.name for u in p.starts + p.stops + p.asks]:
            if str(n or "").strip():
                events.add(M.event_key(n))
    if events:
        none[EVENTS] = len(events)
    title = name or _name(enc, root, names) or str(root)
    return Group(ENCOUNTER, title, rows, none, source)


def from_saved(saved, names=None):
    """The Group of a saved encounter (`core.encounter.saved.Saved`), its weenies read
    from the SQL kept in it, under the WCIDs they had when it was saved."""
    from .weenie import sqlread
    enc = M.Encounter([])
    for w in saved.weenies:
        try:
            part = M.part_of(sqlread.parse(w["sql"], ""), "")
        except (sqlread.SqlParseError, ValueError, TypeError):
            continue
        enc.parts.setdefault(part.wcid, part)
    M.link(enc)
    return from_encounter(enc, saved.root, saved.name, names, source="a saved encounter")


# ---- a quest ------------------------------------------------------------------------------

def from_quest(graph, reading, names=None):
    """The Group of what a quest (`core.encounter.quests.QuestGraph`) needs standing,
    from the project's `reading` (`quests.Reading`: each weenie's facts)."""
    from .encounter import quests as Q
    facts = reading.facts
    made_by = {}
    given = set()
    for f in facts.values():
        for w in f.generates:
            made_by.setdefault(w, []).append(f.wcid)
        given.update(f.gives)
        given.update(f.drops)

    def name_of(wcid):
        f = facts.get(wcid)
        if f is not None and f.name:
            return f.name
        box = reading.boxes.get(wcid) if hasattr(reading, "boxes") else None
        return getattr(box, "name", "") or (names or {}).get(wcid, "")

    rows, listed, none = [], set(), {}

    def add(wcid, kind, line, sure=True):
        if wcid not in listed:
            listed.add(wcid)
            rows.append(Row(wcid, name_of(wcid), kind, line, sure))

    def stand(wcid, kind, what, nothing):
        gens = made_by.get(wcid, [])
        for g in gens:
            add(g, GENERATOR, f"A generator. It makes {name_of(wcid) or wcid}, {what}. Place it where "
                              f"that should appear.")
        if gens:
            k = CREATURES if kind == CREATURE else (ITEMS if kind == ITEM else NPC)
            none[k] = none.get(k, 0) + 1
        elif wcid in given:
            none[ITEMS if kind == ITEM else CREATURES] = none.get(ITEMS if kind == ITEM else CREATURES, 0) + 1
        else:
            add(wcid, kind, nothing, kind == NPC)

    for wcid, kind in Q.boxes_of(graph):
        if not wcid:
            continue
        if kind == Q.NPC:
            stand(wcid, NPC, "the quest's NPC",
                  "The quest's NPC. Place it where players will find it.")
        elif kind == Q.CREATURE:
            stand(wcid, CREATURE, "which the quest needs killed",
                  "A creature the quest needs killed. Nothing in the project makes it: place it, or put it "
                  "under a generator.")
        elif kind == Q.ITEM:
            timer = (" Placed loose, its pick-up timer is never checked." if graph.item_timer else "")
            stand(wcid, ITEM, "which the player brings",
                  "The item the player brings. Nothing in the project gives, drops or makes it: place it, "
                  "or put it under a generator." + timer)
        else:
            none[ITEMS] = none.get(ITEMS, 0) + 1          # a reward: the NPC gives it
    return Group(QUEST, graph.name or name_of(graph.npc) or str(graph.npc), rows, none, "a quest")


# ---- what stands: the project's landblock files -------------------------------------------

@dataclass
class Spot:
    landblock: int
    cell: int
    path: str = ""
    saved: bool = True


def _landblocks_named(folder):
    """The landblocks the files in a landblocks folder are named for (their first four
    hex digits), as ACE's /import-sql reads them (`landblockfiles` docstring)."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    out = set()
    for n in names:
        head = n[:4]
        if n.casefold().endswith(landblockfiles.SQL) and len(head) == 4:
            try:
                out.add(int(head, 16))
            except ValueError:
                continue
    return sorted(out)


def read_placed(folder, cache=None, project_name=""):
    """{WCID: [Spot]} of every instance standing in a project's landblocks folder: each
    landblock's version as the Landblock editor takes it. `cache` {path: (stamp,
    Reading)} is `landblockfiles.read_version`'s, so a file not changed is not read
    again. No widget: safe on a worker thread."""
    out = {}
    if not folder or not os.path.isdir(folder):
        return out
    for lb in _landblocks_named(folder):
        for path in landblockfiles.candidates(folder, lb):
            got = landblockfiles.read_version(project_name, lb, path, cache)
            if got is None:
                continue
            for r in landblockfiles.rows_on(got.reading, lb)[0]:
                wcid = r.value("weenie_Class_Id")
                if isinstance(wcid, int):
                    out.setdefault(wcid, []).append(Spot(lb, r.value("obj_Cell_Id", 0) or 0, path))
            break
    return out


def with_live(placed, live):
    """`placed` with the landblock open in the editor as it stands now: `live` is
    (landblock, [(WCID, cell)], saved) - `saved` False while it has edits not saved - or
    None. Its things replace the files' on that landblock, so a thing placed there ticks
    at once and one deleted unticks."""
    if live is None:
        return placed
    lb, things = live[0], live[1]
    saved = bool(live[2]) if len(live) > 2 else False
    out = {w: [s for s in spots if s.landblock != lb] for w, spots in placed.items()}
    for wcid, cell in things:
        out.setdefault(wcid, []).append(Spot(lb, cell or 0, "", saved=saved))
    return {w: s for w, s in out.items() if s}


@dataclass
class State:
    """One row's state: done, where (the Spots counted for it), and words."""
    done: bool
    spots: list
    words: str
    taken_off: bool = False


def _where(spots):
    lbs = []
    for s in spots:
        if s.landblock not in lbs:
            lbs.append(s.landblock)
    text = " and ".join(f"0x{lb:04X}" for lb in lbs[:3]) + (" and more" if len(lbs) > 3 else "")
    if len(spots) == 1 and spots[0].cell and (spots[0].cell & 0xFFFF) >= 0x100:
        text += f", cell 0x{spots[0].cell:08X}"
    return text


def status(groups, placed, live=None, saved_placed=None):
    """[[State] per row] per group. A WCID's spots are handed out in list order, one a
    row, so a WCID wanted twice needs two instances. `saved_placed` (the files alone)
    tells a row that is off the open landblock but still in its file ("taken off").
    """
    now = with_live(placed, live)
    left = {w: list(s) for w, s in now.items()}
    files = saved_placed if saved_placed is not None else placed
    out = []
    for g in groups:
        states = []
        for r in g.rows:
            got = left.get(r.wcid) or []
            if got:
                spots = [got.pop(0)]
                if _last_wanted(groups, r):
                    spots += got                         # every other one stands for the last row wanting it
                    got.clear()
                words = f"On {_where(spots)}" + ("" if all(s.saved for s in spots) else ", not saved yet") + "."
                states.append(State(True, spots, f"{_short(r)} {words}"))
                continue
            off = live is not None and not (len(live) > 2 and live[2]) and any(s.landblock == live[0] for s in files.get(r.wcid, ()))
            if off:
                states.append(State(False, [], f"{r.line} Taken off 0x{live[0]:04X}: not saved yet.", True))
            else:
                states.append(State(False, [], r.line))
        out.append(states)
    return out


def _last_wanted(groups, r):
    """Whether no row after this one, in this group or a later one, wants the same WCID:
    then every spot left is shown on it."""
    after = False
    for gg in groups:
        for rr in gg.rows:
            if after and rr.wcid == r.wcid:
                return False
            if rr is r:
                after = True
    return True


def _short(r):
    return {GENERATOR: "A generator.", BLOCK: "A building block.", LEVER: "A lever.",
            NPC: "The quest's NPC.", CREATURE: "A creature.", ITEM: "An item."}.get(r.kind, "")


def counts(groups, states):
    """(done, total) over every row."""
    total = sum(len(g.rows) for g in groups)
    return sum(1 for ss in states for s in ss if s.done), total


# ---- kept per project ---------------------------------------------------------------------

def _file():
    return os.path.join(settings.data_dir(), FILE)


def _read():
    return keptfile.read(_file(), VERSION)


def load(project):
    """[Group] kept for this project; a group that does not read is left out."""
    out = []
    for b in _read().get(project or "") or ():
        try:
            out.append(from_blob(b))
        except ValueError:
            continue
    return out


def save(project, groups):
    """Keep the project's list (none: the project's entry goes). OSError when it cannot be kept
    (`core/keptfile.py`): not written, or the file there does not read."""
    projects = keptfile.read_to_save(_file(), VERSION)
    if groups:
        projects[project or ""] = [g.blob() for g in groups]
    else:
        projects.pop(project or "", None)
    keptfile.write(_file(), VERSION, projects)


def put_first(groups, group):
    """`groups` with `group` first, in place of one with the same key (the one whose Place button
    opened the tab; his item 30, Dec 20)."""
    return [group] + [g for g in groups if g.key != group.key]


def put(groups, group):
    """`groups` with `group` in place of one with the same key, else added at the end."""
    out = list(groups)
    for i, g in enumerate(out):
        if g.key == group.key:
            out[i] = group
            return out
    out.append(group)
    return out
