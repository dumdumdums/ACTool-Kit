"""A draft: new and changed weenies kept in memory over a folder already read,
so a tree can be built and checked before anything is written.

The folder is never touched until `Draft.write`, and that writes only what the
user said yes to. A draft holds whole `Weenie` objects for the weenies it makes
or changes, and nothing for the rest: the folder's own reading (`model.Encounter`,
which keeps a few facts per weenie and no parsed file) stays as it was, and
`applied()` lays the draft over it - each draft weenie read into a `Part` as the
folder's files are, then `model.link` - so the tree, the Signals, Events and
Problems pages and the wiring check all see the folder with the draft applied.
Undo is a stack of copies of the draft's own state (the folder's reading is
shared, not copied), and Redo the states Undo stepped back from; a new step drops
Redo, and past `UNDO_LIMIT` steps the oldest goes (a weenie tab's 200,
`core/history.py`; his "b", Dec 2).

What ACE does with what a draft writes, read in ACE's source (fork
ACEmulator/ACE @ 212e05e, paths under `Source/ACE.Server/` unless said):

* **A generator's counts.** One pick of a row makes `init_Create` (1 when either
  count is -1), cut to the generator's free slots and the row's own
  (`WorldObjects/WorldObject_Generators.cs:281-314`); rows with probability -1
  are all picked in one pass while there is room (`:108-178`, `:157-176`), and
  picking stops at `CurrentCreate >= MaxCreate` (MaxGeneratedObjects, int 81)
  and, while powering up, at InitGeneratedObjects (int 82) (`:319-338`, `:655-677`).
  So `fit_counts` keeps Max at least what the always-made rows want at once,
  lowers it with them when it was exactly that, and keeps Init equal to Max for a
  generator that makes everything when it starts, or at most Max otherwise (a
  generator whose Init is above Max has Max raised to Init, `:56-68`). Max also
  holds each always-made row's max_Create past one pick (`surplus`): every pick is
  cut to the generator's free places, MaxGeneratedObjects less what is alive
  (fork 7aab12b, `:298-306`), so a row of 3 at a time and at most 18 under a Max
  of 3 never has more than 3 alive; Init stays one pass's, so it still starts
  with 3 and a signal's Generate still makes 3 more.
* **Where a new row's spawn appears.** `where_Create` Specific (4) with cell 0 and
  a zero offset puts it at the generator's own position, facing as the row's
  own angles say (north, as written here) unless the generator's GeneratorType
  is Relative, when it is turned with the generator
  (`Entity/GeneratorProfile.cs:285-286, 320-350`); moving it is the placement
  map's work. `when_Create` Destruction (1): the slot is freed when what it made
  is destroyed or dies, and refilled at the next regeneration
  (`GeneratorProfile.cs:526-564`). `delay` 0: no cooldown after a spawn.
* **An emote set of a category is picked, not run in full.** For one category
  (and quest), ACE keeps the sets whose probability beats one roll and runs the
  first, lowest probability first (`WorldObjects/Managers/EmoteManager.cs:1512-1553`).
  So a template never adds a second Death or ReceiveLocalSignal set beside one a
  weenie already has for the same signal: it adds its actions to the end of each
  such set (`add_actions`), or adds a set of probability 1 when there is none.

New weenies get the next free WCID of the draft's project: the registry's own
`next_free` (the lowest number in the project's ranges no assigned folder, stock
weenie or other project's range has), told every number the draft has handed out
and every number in the folder read, so two new weenies never share one and a
file the registry has not scanned yet is still passed over. A template says what
kind of thing it makes (a creature, an item, a generator, a controller), so in a
project whose range is divided into bands the number comes from that kind's band. It is never worked
out from the folder's highest number. (A draft given a first WCID and no project
counts up from it past every number taken, `levers.taken_reason`: the lever
maker's rule.) A placeholder (`Draft.stubs`) is an ordinary new weenie the draft
remembers as a stub, so the page can mark it. Every new weenie of a generator's,
controller's or lever's kind carries hand label in its Template (string 5),
"Generator", "Controller" or "Lever" (`LABELS`), and a placeholder "Placeholder", so
The Project panel tells its kind from the label (`core/projects.py`); a weenie of
his is never given one. In ACE the Template is sent to a player who appraises the
object and read only by emote text's `%mt` / `%tt` (`core/weenie/index.py`). The
class name `<WCID>-<NameInCamelCase>`
(`identity.suggest_class_name`), the file `<WCID> <Name>.sql`; they are written
by the toolkit's `WeenieWriter`. What a creature drops on death is a create-list
row (`add_drop`; `model.py`, "What a creature drops"). A weenie already in the folder is rewritten only
if its file comes back byte for byte when read and written unchanged
(`roundtrip_problem`); if not, the user is asked first. Its `last_Modified` is
left as it was, as the Weenie panel leaves it. An event file is the one `event`
row ACE's EventSQLWriter writes (`ACE.Database/SQLFormatters/World/EventSQLWriter.cs:24-44`), and a
quest file the one `quest` row (`core.questevent.quest_sql`), in the project's quests folder; a
quest file of that name already there is read, never replaced (`add_quest`): the block that wanted
the row is told what it holds.
"""
import copy
import datetime
import os
from dataclasses import dataclass

from ..counting import counted
from ..propmeta import ENUMS
from .. import emotefiles, safewrite
from ..weenie import sqlread
from ..weenie.csfmt import enum_get_name, fmt_n0, sql_string
from ..weenie.identity import filename_for, safe_filename, suggest_class_name
from ..weenie.model import EmoteSet, Weenie
from ..weenie.sqlwrite import WeenieWriter
from .. import projectfolders
from ..projectfolders import kind_of_sql
from ..projects import CONTROLS, GENERATORS, LEVERS
from . import levers as lv
from . import model as M
from .wiring import need_at_once

_PI, _PB, _PF = ENUMS["PropertyInt"], ENUMS["PropertyBool"], ENUMS["PropertyFloat"]
_PS, _PD = ENUMS["PropertyString"], ENUMS["PropertyDataId"]
INT, BOOL, FLOAT, STRING, DID = ("weenie_properties_int", "weenie_properties_bool",
                                 "weenie_properties_float", "weenie_properties_string",
                                 "weenie_properties_d_i_d")
GENERATOR = "weenie_properties_generator"
SPECIFIC = ENUMS["RegenLocationType"]["Specific"]           # 4
DESTRUCTION = ENUMS["RegenerationType"]["Destruction"]      # 1
TEMPLATE = _PS["Template"]                                  # 5: hand label
# the label a new weenie of each kind is given (`core.weenie.index.TEMPLATES`)
LABELS = {GENERATORS: "Generator", CONTROLS: "Controller", LEVERS: "Lever"}

NEW, CHANGED, EVENT, QUEST = "new weenie", "changed weenie", "new event file", "new quest file"
FIGHT = "fight file"           # a Scripted fight tab's fight file, one more file of the write (`fightfile.py`, `Draft.also`)

_EMOTE_FIELDS = ("weenie_Class_Id", "style", "substyle", "quest", "vendor_Type", "min_Health",
                 "max_Health")


def stamp(when=None):
    return (when or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M:%S")


# ---- small pieces of a weenie ----------------------------------------------

def get_prop(w, table, type_id):
    for r in w.rows(table):
        if r.get("type") == type_id:
            return r.get("value")
    return None


def set_prop(w, table, type_id, value):
    """Set one (type, value) property, adding the row in type order if absent."""
    rows = w.tables.setdefault(table, [])
    for r in rows:
        if r.get("type") == type_id:
            r["value"] = value
            return
    rows.append({"object_Id": w.class_id, "type": type_id, "value": value})
    rows.sort(key=lambda r: r.get("type", 0))


def action(order, etype, **cols):
    """One emote action with every column ACE writes, unset ones None."""
    a = {c: None for c in lv._ACTION_COLS}
    a.update(order=order, type=etype, delay=0, extent=1)
    a.update(cols)
    return a


def emote_set(w, category, quest=None, probability=1):
    return EmoteSet(fields=dict({"object_Id": w.class_id, "category": category,
                                 "probability": probability},
                                **{k: (quest if k == "quest" else None) for k in _EMOTE_FIELDS}))


def sets_for(w, category, quest=None):
    """The weenie's emote sets of this category (and quest, ignoring case, as
    ACE matches it: `EmoteManager.cs:1525-1526`)."""
    out = []
    for es in w.emotes:
        if es.fields.get("category") != category:
            continue
        if quest is not None and M.signal_key(es.fields.get("quest") or "") != M.signal_key(quest):
            continue
        out.append(es)
    return out


def add_actions(w, category, quest, actions):
    """Add these actions (dicts from `action`) to every set the weenie already
    has for the category and quest, after its own; or a new set of probability
    1 holding them. Returns "added to N existing set(s)" or "a new set"."""
    have = sets_for(w, category, quest)
    if not have:
        es = emote_set(w, category, quest)
        for i, a in enumerate(actions):
            es.actions.append(dict(a, order=i))
        w.emotes.append(es)
        return "a new set"
    for es in have:
        top = max((a.get("order") or 0 for a in es.actions), default=-1)
        for i, a in enumerate(actions, top + 1):
            es.actions.append(dict(a, order=i))
    return f"added to its {counted(len(have), 'existing set')}"


def has_action(w, category, quest, etype, message=None):
    for es in sets_for(w, category, quest):
        for a in es.actions:
            if a.get("type") == etype and (message is None or
                                           M.signal_key(a.get("message") or "") == M.signal_key(message)):
                return True
    return False


# ---- generator rows ----------------------------------------------------------

def row_comment(row, name):
    """The comment ACE's writer puts after a generator row, with this name."""
    return (f"Generate {name} ({row['weenie_Class_Id']}) (x{fmt_n0(row['init_Create'])} up to max "
            f"of {fmt_n0(row['max_Create'])}) - Regenerate upon "
            f"{enum_get_name('RegenerationType', row['when_Create'])} - Location to (re)Generate: "
            f"{enum_get_name('RegenLocationType', row['where_Create'])}")


def gen_row(owner, wcid, count=1, probability=-1):
    count = int(count)
    return {"object_Id": owner, "probability": probability, "weenie_Class_Id": int(wcid), "delay": 0,
            "init_Create": count, "max_Create": count, "when_Create": DESTRUCTION,
            "where_Create": SPECIFIC, "stack_Size": -1, "palette_Id": 0, "shade": 0, "obj_Cell_Id": 0,
            "origin_X": 0, "origin_Y": 0, "origin_Z": 0, "angles_W": 1, "angles_X": 0, "angles_Y": 0,
            "angles_Z": 0}


def _spawn(r, i=0):
    where = r.get("where_Create") or 0
    wcid = r.get("weenie_Class_Id")
    return M.Spawn(wcid, r.get("init_Create"), r.get("max_Create"), r.get("probability"), where, i,
                   treasure=bool(where & M.TREASURE), placeholder=wcid == M.PLACEHOLDER,
                   delay=r.get("delay"))


def want(w):
    """What the generator's always-made rows (probability -1) want alive at once."""
    return sum(need_at_once(s) for s in (_spawn(r) for r in w.rows(GENERATOR))
               if not s.placeholder and s.probability == -1)


def surplus(w):
    """How many more the always-made rows may hold than one pass makes: each row's
    max_Create past what one pick of it makes (`want`), -1 (no limit of its own)
    counting nothing. The generator's MaxGeneratedObjects must hold these too, or ACE
    cuts every pick to its free places and "3 at a time, at most 18" never has more
    than 3 alive (`WorldObject_Generators.cs:298-306, 325-331`, 7aab12b)."""
    return sum(max(0, s.max - need_at_once(s)) for s in (_spawn(r) for r in w.rows(GENERATOR))
               if not s.placeholder and s.probability == -1 and s.max is not None and s.max > 0)


def room(w):
    """(`want`, `surplus`): what a step passes to `fit_counts` as `before`."""
    return want(w), surplus(w)


def counts_of(w):
    return get_prop(w, INT, M.MAX_GENERATED) or 0, get_prop(w, INT, M.INIT_GENERATED) or 0


# ---- the draft ---------------------------------------------------------------

@dataclass
class EventFile:
    name: str
    state: int
    path: str
    by_row: bool = False       # written for a when's or an outcome's row: goes when no row needs it (fightsignals)

    @property
    def sql(self):
        return event_sql(self.name, self.state)


@dataclass
class QuestFile:
    name: str
    min_delta: int
    max_solves: int
    path: str


def event_sql(name, state, when=None):
    """An event file as ACE's EventSQLWriter writes it, no start or end time."""
    q = sql_string(name)
    return (f"DELETE FROM `event` WHERE `name` = {q};\n\n"
            "INSERT INTO `event` (`name`, `start_Time`, `end_Time`, `state`, `last_Modified`)\n"
            f"VALUES ({q}, -1, -1, {int(state)} /* GameEventState.{enum_get_name('GameEventState', state)} */, "
            f"'{stamp(when)}');\n")


UNDO_LIMIT = 200               # steps kept: as a weenie tab's (`core.history.LIMIT`)


@dataclass
class Change:
    kind: str                  # NEW, CHANGED, EVENT, QUEST or FIGHT
    path: str
    sql: str
    wcid: int = None
    name: str = ""
    problem: str = ""          # a changed file that does not read back unchanged
    exists: bool = False       # a new file whose name is already taken


class Draft:
    """New and changed weenies over a folder's reading. Change it only through
    `apply` (one undo step each) or inside a template run by it."""

    def __init__(self, base, folder, lookups=None, projects=None, first_wcid=None,
                 own_project=None, start=None, when=None, by_kind=None):
        self.base = base
        self.folder = folder
        # a `core.projects.Project`: new files go into its folders by kind
        # (`core/projectfolders.py`) - weenies by what they are, placeholders, events -
        # instead of `folder`, its Placeholders subfolder and `event_folder`'s rules
        self.by_kind = by_kind
        self.lookups = lookups
        self.projects = projects
        self.first_wcid = first_wcid
        self.own_project = own_project
        self.start = start
        self.hold_key = None       # the key the user lends `held()` under (`Projects.hold`): its own are not skipped
        # the AoE page's WCIDs set by hand (`patterns.build_numbered`): numbers `take_wcid` passes by, and by call
        # the number the Nth new weenie takes (None: counted as ever); `wcid_log`, a list: every number given
        self.reserved = set()
        self.wcid_queue = []
        self.wcid_log = None
        self.when = when
        self.stock = getattr(lookups, "weenie_names", {}) or {}
        self.weenies = {}          # wcid -> Weenie, new or changed
        self.new = set()           # the wcids the draft made
        self.full = {}             # wcid -> True: makes everything when it starts
        self.events = {}           # event key -> EventFile
        self.quests = {}           # quest name folded -> QuestFile (`add_quest`)
        self.origin = {}           # wcid -> (path, bytes read) of a changed weenie's file
        self.written = {}          # wcid -> the SQL `write_one` (or a write that stopped part-way, `settle`) wrote for it: not listed again until it changes
        self.put = {}              # an event's or quest's file this draft wrote -> its SQL: not listed again until it changes, and its own to go over
        self.also_due = False      # the one more file (`also`) was not written the last time
        self.stubs = {}            # wcid -> "creature" or "item": a placeholder the draft made
        self.off = {}              # wcid -> [links.Entry] switched off and remembered (links.py)
        self.copies = {}           # wcid -> the stock WCID it is the project's copy of (copies.py)
        self.made_by = {}          # wcid -> {"template", "values", "role", "group", ...}: the template that
        #                            made it, with its answers (templates.call; kept for the project, links.py)
        self.also = None           # (draft) -> [Change] the user writes with the draft's files: a Scripted fight tab's
        #                            fight file (`fightfile.change`), worked out from the draft as it stands, so Undo needs nothing
        self._undo = []
        self._redo = []            # the states Undo stepped back from, latest last (`redo`)
        self._group = None         # the group of the last step, when it may take in the next (`apply`)
        self._applied = None

    # -- state and undo ----------------------------------------------------
    def _state(self):
        return copy.deepcopy((self.weenies, self.new, self.full, self.events, self.start, self.stubs,
                              self.off, self.copies, self.made_by, self.quests))

    def _restore(self, st):
        (self.weenies, self.new, self.full, self.events, self.start, self.stubs, self.off, self.copies,
         self.made_by, self.quests) = st
        self._applied = None

    def apply(self, fn, *args, group=None, **kw):
        """Run one edit (`fn(draft, ...)`) as one undo step. If it raises, the
        draft is left as it was and the error goes on to the caller.

        `group`: a step given the same group as the step just before it joins
        that step's Undo instead of making one of its own - the script pane's
        typing, applied as he pauses, is one Undo for a burst of typing, not one
        a pause. Any step with another group, or none, ends the group.

        After the edit the draft's keepers run inside the same step: the
        creatures under a coordinator's waves are kept reporting to it
        (`waves.sync`); what they changed is said after the edit's own words."""
        before = self._state()
        try:
            out = fn(self, *args, **kw)
            from . import waves
            kept = waves.sync(self)
        except Exception:
            self._restore(before)
            raise
        if group is None or group != self._group or not self._undo:
            self._undo.append(before)
            del self._undo[:-UNDO_LIMIT]          # the oldest steps go past the limit
        self._redo = []                    # a new step after an Undo drops what Redo had
        self._group = group
        self._applied = None
        if kept and isinstance(out, list):
            out = out + kept
        return out

    @property
    def group(self):
        """The group of the last step (`apply`), or None: a pane that put its own text on
        the draft knows by it that nothing has changed the weenie since."""
        return self._group

    @property
    def can_undo(self):
        return bool(self._undo)

    def undo(self):
        self._group = None
        if self._undo:
            self._redo.append(self._state())
            self._restore(self._undo.pop())
            return True
        return False

    @property
    def can_redo(self):
        return bool(self._redo)

    def redo(self):
        """Step forward again past the last Undo (a Scripted fight tab's Edit ▸ Redo)."""
        self._group = None
        if self._redo:
            self._undo.append(self._state())
            self._restore(self._redo.pop())
            return True
        return False

    @property
    def empty(self):
        return not self.weenies and not self.events

    # -- reading -----------------------------------------------------------
    def applied(self):
        """The folder's reading with the draft laid over it."""
        if self._applied is not None:
            return self._applied
        b = self.base
        e = M.Encounter(list(b.folders), files=b.files, complete=b.complete)
        e.parts = dict(b.parts)
        e.duplicates = b.duplicates
        e.unread = b.unread
        e.events_read = list(b.events_read) + [
            M.EventDef(f.name, f.state, -1, -1, f.path) for f in self.events.values()]
        for wcid, w in self.weenies.items():
            e.parts[wcid] = M.part_of(w, self.path_of(wcid))
        M.link(e)
        self._applied = e
        return e

    def rebase(self, base):
        """The folder read again under the draft: the draft's changes laid over the new reading."""
        self.base = base
        self._applied = None

    def kind_of(self, wcid):
        """What kind of weenie a new one is, for its folder, told from its SQL as
        the folder index tells a file (`core.projects.weenie_kind`): a placeholder
        the draft made carries the Template "Placeholder", so it is one."""
        w = self.weenies[wcid]
        return kind_of_sql(self.writer().write(w), w.type)

    def path_of(self, wcid):
        if wcid in self.new and self.by_kind is not None:
            w = self.weenies[wcid]
            return os.path.join(projectfolders.folder_for(self.by_kind, projectfolders.WEENIES,
                                                          self.kind_of(wcid)),
                                filename_for(wcid, w.name))
        if wcid in self.new:
            return os.path.join(self.folder, filename_for(wcid, self.weenies[wcid].name))
        if wcid in self.origin:
            return self.origin[wcid][0]
        p = self.base.part(wcid)
        return p.path if p is not None else None

    def name_of(self, wcid):
        w = self.weenies.get(wcid)
        if w is not None:
            return w.name
        p = self.base.part(wcid)
        if p is not None:
            return p.name
        return self.stock.get(wcid, "")

    def label(self, wcid):
        name = self.name_of(wcid)
        return f"{wcid} {name}" if name else str(wcid)

    def editable(self, wcid):
        return wcid in self.weenies or self.base.part(wcid) is not None

    def peek(self, wcid):
        """The weenie as the draft has it, to read only: nothing is marked changed."""
        if wcid in self.weenies:
            return self.weenies[wcid]
        p = self.base.part(wcid)
        if p is None:
            raise ValueError(f"WCID {wcid} is not in this folder.")
        return sqlread.parse_file(p.path)

    def weenie(self, wcid):
        """The weenie to change: the draft's own, or the folder's file read now
        and kept (with the bytes read, for the round-trip check)."""
        if wcid in self.weenies:
            return self.weenies[wcid]
        p = self.base.part(wcid)
        if p is None:
            raise ValueError(f"WCID {wcid} is not in this folder, so it cannot be changed here.")
        if wcid not in self.origin:
            with open(p.path, "rb") as fh:
                raw = fh.read()
            self.origin[wcid] = (p.path, raw)
        w = sqlread.parse_file(p.path)
        self.weenies[wcid] = w
        return w

    def is_full(self, w, mx=None):
        """Whether the generator makes as many as it may hold when it starts: as
        a template made it, or with Init (above 0) at least its Max (`mx`: its
        Max less its rows' surplus, `fit_counts`)."""
        if w.class_id in self.full:
            return self.full[w.class_id]
        have, init = counts_of(w)
        mx = have if mx is None else mx
        return init > 0 and init >= mx

    # -- new weenies -------------------------------------------------------
    def take_wcid(self, kind=None, also=()):
        """The next free WCID for a new weenie (module docstring). `kind` is what
        is being made (one of `core.projects.KINDS`): where the project has a band
        of that kind the number comes from it, and without one from its ranges.
        A number waiting in `wcid_queue` for this call is taken as it is; `reserved`
        numbers are never counted to."""
        c = self.wcid_queue.pop(0) if self.wcid_queue else None
        if c is None:
            c = self._next_wcid(kind, also)
        if self.wcid_log is not None:
            self.wcid_log.append(c)
        return c

    def _next_wcid(self, kind, also):
        if self.first_wcid is None:
            if self.projects is None or not self.own_project:
                raise ValueError("New weenies need a project with a WCID range: pick one, or give "
                                 "the first WCID.")
            c = self.projects.next_free(self.own_project, taken=set(self.weenies) | set(self.base.parts)
                                        | set(also) | self.reserved, kind=kind, by=self.hold_key)
            if c is None:
                raise ValueError(f"The project \"{self.own_project}\" has no free WCID left in its "
                                 f"ranges: give it another range on the Project tab.")
            return c
        c = int(self.first_wcid)
        while (c in self.weenies or c in also or c in self.reserved
               or lv.taken_reason(c, self.projects, self.base, self.own_project)):
            c += 1
        return c

    def held(self):
        """The WCIDs of the draft's new weenies that are not written: held for it, as far as
        every other panel's "next free" goes (`Projects.hold`)."""
        return set(self.new)

    def renumber(self, wcids=None):
        """Give new weenies (`wcids`, else every new one) the next free numbers, as one undo
        step, and make everything of the draft that names the old numbers name the new: the
        weenie's own rows and class name, every `weenie_Class_Id` of the other weenies' rows and
        emotes (their comments again), what the draft keeps by number (`full`, `stubs`, `off`,
        `copies`, `made_by` and the numbers in its values, `start`). Returns {old: new}, in
        order. A weenie that is not new is never moved (the Encounters write
        question's "Renumber the draft")."""
        olds = [w for w in sorted(self.new if wcids is None else set(wcids) & self.new)]
        if not olds:
            return {}

        def go(d):
            from .saved import retarget_refs
            from ..weenie.identity import retarget_class_name
            moved = {}
            for old in olds:
                kind = d.kind_of(old)
                moved[old] = d.take_wcid(kind, also=set(moved.values()) | set(olds))
            for old, new in moved.items():
                w = d.weenies.pop(old)
                w.retarget(new)
                name = retarget_class_name(w.class_name, new)
                if name is not None:
                    w.class_name = name
                d.weenies[new] = w
                d.new.discard(old)
                d.new.add(new)
                for dic in (d.full, d.stubs, d.off, d.copies, d.made_by, d.origin, d.written):
                    if old in dic:
                        dic[new] = dic.pop(old)
            for w in d.weenies.values():
                retarget_refs(w, moved)
                for r in w.rows(GENERATOR):
                    _refresh_comment(d, r)
            if d.start in moved:
                d.start = moved[d.start]

            def fix(v):
                if isinstance(v, bool):
                    return v
                if isinstance(v, int):
                    return moved.get(v, v)
                if isinstance(v, dict):
                    return {k: fix(x) for k, x in v.items()}
                if isinstance(v, list):
                    return [fix(x) for x in v]
                return v
            for k in list(d.made_by):
                d.made_by[k] = fix(d.made_by[k])
            for es in d.off.values():
                for e in es:
                    e.wcid = moved.get(e.wcid, e.wcid)
            d._applied = None
            return moved
        return self.apply(go)

    def new_weenie(self, name, wtype, full=None, kind=None, label=None):
        """A new weenie under the next free WCID of `kind`, carrying the author's
        label (`label`, else the kind's from LABELS; "" for none)."""
        name = str(name).strip()
        if not name:
            raise ValueError("A new weenie needs a name.")
        wcid = self.take_wcid(kind)
        w = Weenie(class_id=wcid, class_name=suggest_class_name(None, wcid, name), type=wtype,
                   last_modified=stamp(self.when))
        set_prop(w, STRING, _PS["Name"], name)
        label = LABELS.get(kind, "") if label is None else label
        if label:
            set_prop(w, STRING, TEMPLATE, label)
        self.weenies[wcid] = w
        self.new.add(wcid)
        if full is not None:
            self.full[wcid] = bool(full)
        self._applied = None
        return w

    def event_defined(self, name):
        """The path of the event file that already defines this event (case
        ignored, as the server keys events): the draft's own, else one in the
        folders read; None when there is none."""
        key = M.event_key(name)
        if key in self.events:
            return self.events[key].path
        return next((e.path for e in self.base.events_read if M.event_key(e.name) == key), None)

    def beside_events(self):
        """The folder most of the event files read are in (the first, on a
        tie), or None when the folders read hold no event file."""
        count = {}
        for e in self.base.events_read:
            where = os.path.dirname(e.path)
            count[where] = count.get(where, 0) + 1
        return max(count, key=lambda k: count[k]) if count else None

    def event_folder(self):
        """Where a new event file goes: a draft by kind puts it in the project's
        events folder (`core/projectfolders.py`) whatever the folders hold; any
        other beside the event files the folders already have, else in the
        folder new weenies go into."""
        if self.by_kind is not None:
            return projectfolders.folder_for(self.by_kind, projectfolders.EVENTS)
        beside = self.beside_events()
        if beside is not None:
            return beside
        return self.folder

    def add_event(self, name, state):
        key = M.event_key(name)
        path = os.path.join(self.event_folder(), (safe_filename(M.event_name(name)) or "event") + ".sql")
        self.events[key] = EventFile(M.event_name(name), int(state), path)
        self._applied = None
        return self.events[key]

    def quest_folder(self):
        """Where a new quest file goes: the project's quests folder for a draft by kind
        (`core/projectfolders.py`), else the folder new weenies go into."""
        if self.by_kind is not None:
            where = projectfolders.folder_for(self.by_kind, projectfolders.QUESTS)
            if where:
                return where
        return self.folder

    def add_quest(self, name, min_delta, max_solves):
        """A quest row for the draft to write (`<name>.sql`, `core.questevent.file_name`), or
        the one already there: (the row as it will stand - a `core.questevent.Quest` -, True
        when the draft writes it). A file of that name already in the quests folder is read
        and kept as it is, never replaced; one the draft already has is made again the same."""
        from .. import questevent as qe
        key = str(name).casefold()
        path = os.path.join(self.quest_folder(), qe.file_name(qe.Quest(name)))
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8-sig") as fh:
                    return qe.read_quest(fh.read()), False
            except (OSError, UnicodeDecodeError, qe.RowError):
                return None, False
        self.quests[key] = QuestFile(str(name), int(min_delta), int(max_solves), path)
        self._applied = None
        return qe.Quest(str(name), int(min_delta), int(max_solves)), True

    # -- what would be written -----------------------------------------------
    def writer(self):
        return WeenieWriter(self.lookups)

    def sql_of(self, wcid):
        return self.writer().write(self.weenies[wcid])

    def changes(self):
        """Every file the draft would create or change, new first."""
        out = []
        wr = self.writer()
        for wcid in sorted(self.weenies, key=lambda k: (k not in self.new, k)):
            w = self.weenies[wcid]
            path = self.path_of(wcid)
            sql = wr.write(w)
            if wcid in self.written and wcid not in self.new and sql == self.written[wcid]:
                continue                    # written on its own (`write_one`) and not changed since
            if wcid in self.new:
                out.append(Change(NEW, path, sql, wcid, w.name, exists=os.path.exists(path)))
            else:
                out.append(Change(CHANGED, path, sql, wcid, w.name,
                                  problem=roundtrip_problem(path, self.origin[wcid][1], self.lookups)))
        for key in sorted(self.events):
            f = self.events[key]
            self._list_row(out, EVENT, f, event_sql(f.name, f.state, self.when))
        if self.quests:
            from .. import questevent as qe
            for key in sorted(self.quests):
                f = self.quests[key]
                self._list_row(out, QUEST, f, qe.quest_sql(qe.Quest(f.name, f.min_delta, f.max_solves, "",
                                                                    stamp(self.when))))
        if (out or self.also_due) and self.also is not None:   # one more file of the same write, never one alone
            out += self.also(self)
        return out

    def _list_row(self, out, kind, f, sql):
        """An event's or a quest's file for `changes`, unless this draft wrote it so already."""
        had = self.put.get(_file_key(f.path))
        if had != sql:
            out.append(Change(kind, f.path, sql, None, f.name, exists=had is None and os.path.exists(f.path)))

    def settle(self, written):
        """After a write that left files out: each weenie whose file is in `written` is treated
        as `write_one` treats its own - no longer new nor a placeholder, its file the one the
        draft read - so the draft that is kept lists only what is still to be written."""
        keys = {_file_key(p) for p in written}
        wr = self.writer()
        for wcid in list(self.weenies):
            path = self.path_of(wcid)
            if path is None or _file_key(path) not in keys:
                continue
            try:
                with open(path, "rb") as fh:
                    raw = fh.read()
            except OSError:
                continue                    # gone since: still to be written
            self.new.discard(wcid)
            self.stubs.pop(wcid, None)
            self.origin[wcid] = (path, raw)
            self.written[wcid] = wr.write(self.weenies[wcid])
        self._applied = None

    def write_one(self, wcid):
        """Write one new weenie's file, and nothing else: the rest of the draft stays
        to be written and listed. Returns (path, the stub kind it was or None, None), or
        (None, None, why) when nothing was written: it is not new, or a file of that
        name is already there (never written over, and not asked about: it is not the
        draft's own), or the disk refused.

        After it the draft treats the weenie as written: it is no longer new, a placeholder
        no longer (`stubs`), its file is the one the draft read (`origin`), and it is
        listed again only once it is changed. The caller records the stub and the
        template that made it, as a full write does (`Builder.edit`)."""
        if wcid not in self.new or wcid not in self.weenies:
            return None, None, f"{self.label(wcid)} is not a new weenie of this draft."
        path = self.path_of(wcid)
        if os.path.exists(path):
            return None, None, (f"A file named {os.path.basename(path)} is already there; it is not "
                                f"the draft's own, so it was left alone.")
        sql = self.writer().write(self.weenies[wcid])
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            safewrite.write_text(path, sql, "utf-8", "\n")
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError as err:
            return None, None, f"{os.path.basename(path)} could not be written: {err.strerror or err}"
        emotefiles.sync_files([path])        # its EmoteScript copy (core/emotefiles.py)
        self.new.discard(wcid)
        kind = self.stubs.pop(wcid, None)
        self.origin[wcid] = (path, raw)
        self.written[wcid] = sql
        self._applied = None
        return path, kind, None

    def reread_written(self):
        """A file written by `write_one` that has been changed on disk since (the Weenie panel
        saved it) is read again and is the draft's weenie, unless the draft has changed
        the weenie since: its changes stand then, and the file changed on disk is asked
        about at the write as ever. Returns the WCIDs read again."""
        out = []
        wr = None
        for wcid in list(self.written):
            path, raw = self.origin.get(wcid, (None, None))
            w = self.weenies.get(wcid)
            if path is None or w is None or wcid in self.new:
                continue
            try:
                with open(path, "rb") as fh:
                    now = fh.read()
            except OSError:
                continue
            if now == raw:
                continue
            wr = wr or self.writer()
            if wr.write(w) != self.written[wcid]:
                continue
            try:
                fresh = sqlread.parse_file(path)
            except (OSError, ValueError, sqlread.SqlParseError):
                continue
            if fresh.class_id != wcid:
                continue
            self.weenies[wcid] = fresh
            self.origin[wcid] = (path, now)
            self.written[wcid] = wr.write(fresh)
            out.append(wcid)
        if out:
            self._applied = None
        return out

    def write(self, ask):
        """Write every change. `ask(question)` -> bool is put for each file that
        is not plainly safe: a new file whose name is taken, a changed file that
        does not come back unchanged, or one changed on disk since it was read.
        Returns (written paths, [(path, why)] not written)."""
        written, skipped = [], []
        for c in self.changes():
            if c.kind == CHANGED:
                path, raw = self.origin[c.wcid]
                try:
                    with open(path, "rb") as fh:
                        now = fh.read()
                except OSError as err:
                    skipped.append((path, err.strerror or str(err)))
                    continue
                if now != raw and not ask(f"{path} has changed on disk since the draft read it. "
                                          f"Replace it with the draft's version?"):
                    skipped.append((path, "changed on disk; not replaced"))
                    continue
                if c.problem and not ask(f"{path} does not come back byte for byte when read and "
                                         f"written unchanged ({c.problem}). Rewrite it anyway?"):
                    skipped.append((path, "does not read back unchanged; not rewritten"))
                    continue
                nl = self.weenies[c.wcid].newline or "\n"
                bom = raw.startswith(b"\xef\xbb\xbf")
            else:
                # the fight's own file is written over without a question: it is worked out from these files
                # and an event's or quest's this draft wrote itself, before a write that stopped part-way
                if c.kind != FIGHT and _file_key(c.path) not in self.put and os.path.exists(c.path) \
                        and not ask(f"{c.path} is already there. Replace it? What it holds now is lost."):
                    skipped.append((c.path, "a file of that name is already there"))
                    continue
                nl, bom = "\n", False
            try:
                if c.kind != CHANGED:
                    os.makedirs(os.path.dirname(c.path), exist_ok=True)      # an event subfolder not made yet
                safewrite.write_text(c.path, c.sql, "utf-8-sig" if bom else "utf-8", nl)
            except OSError as err:
                skipped.append((c.path, err.strerror or str(err)))
                if c.kind == FIGHT:
                    self.also_due = True
                continue
            if c.kind == FIGHT:
                self.also_due = False
            elif c.kind in (EVENT, QUEST):
                self.put[_file_key(c.path)] = c.sql
            written.append(c.path)
        # Each weenie's EmoteScript copy, once its file is written (core/emotefiles.py); one
        # he edited by hand is kept, and said with the files passed by.
        skipped += emotefiles.passed_by(emotefiles.sync_files(written))
        return written, skipped


def _file_key(path):
    return os.path.normcase(os.path.abspath(path))


def roundtrip_problem(path, raw, lookups=None):
    """'' when the file's bytes come back exactly when read and written
    unchanged by the toolkit's writer; otherwise what went wrong."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as err:
        return f"not UTF-8: {err}"
    nl = sqlread.detect_newline(text)
    try:
        w = sqlread.parse(text.replace("\r\n", "\n"), path)
    except sqlread.SqlParseError as err:
        return f"cannot be read: {getattr(err, 'said', None) or err}"
    out = WeenieWriter(lookups).write(w).replace("\n", nl).encode("utf-8")
    if raw.startswith(b"\xef\xbb\xbf"):
        out = b"\xef\xbb\xbf" + out
    if out == raw:
        return ""
    a, b = raw.decode("utf-8-sig", "replace").splitlines(), out.decode("utf-8-sig", "replace").splitlines()
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return f"line {i} would read {y.strip()[:80]!r}"
    return f"{len(a)} lines become {len(b)}"


# ---- editing the tree ----------------------------------------------------------

def fit_counts(d, w, before):
    """Keep MaxGeneratedObjects and InitGeneratedObjects consistent with the
    rows (module docstring). `before` is what the always-made rows wanted
    before the edit, `room(w)` (a plain number: `want` alone, no surplus).
    Returns a plain sentence of what changed, or ''.

    The rule is worked on one pass's numbers, then the rows' surplus is added to
    Max: a Max that already held the surplus before the edit has it taken off
    first, one that did not (written before this rule) is read as one pass's."""
    before, extra = before if isinstance(before, tuple) else (before, 0)
    mx_all, init = counts_of(w)
    mx = mx_all - extra if extra and mx_all - extra >= before else mx_all
    full = d.is_full(w, mx) if mx != mx_all else d.is_full(w)
    cap = init if init > 0 and (mx <= 0 or mx < init) else mx
    after = want(w)
    live = [r for r in w.rows(GENERATOR) if r.get("weenie_Class_Id") != M.PLACEHOLDER]
    new_mx = cap
    if after > cap:
        new_mx = after
    elif cap == before and after < before:
        new_mx = after
    if live and new_mx <= 0:
        new_mx = 1
    new_init = new_mx if full else min(init, new_mx)
    new_mx += surplus(w)
    said = []
    for pid, label, old, new in ((M.MAX_GENERATED, "MaxGeneratedObjects", mx_all, new_mx),
                                 (M.INIT_GENERATED, "InitGeneratedObjects", init, new_init)):
        if old != new or (get_prop(w, INT, pid) is None and new):
            set_prop(w, INT, pid, new)
            if old != new:
                said.append(f"{label} {old} -> {new}")
    return ", ".join(said)


def _refresh_comment(d, row):
    row["_comment"] = row_comment(row, d.name_of(row["weenie_Class_Id"]) or "")
    row.pop("_comments", None)


def add_spawn(d, parent, child, count=1, probability=-1):
    """`parent` spawns `count` of `child` (a row of its own). Returns sentences."""
    count = int(count)
    if count < 1:
        raise ValueError("How many must be 1 or more.")
    if probability != -1 and not 0 < float(probability) <= 1:
        raise ValueError("The chance is -1 (always) or a number above 0 up to 1.")
    w = d.weenie(parent)
    before = room(w)
    r = gen_row(parent, child, count, probability)
    _refresh_comment(d, r)
    w.tables.setdefault(GENERATOR, []).append(r)
    said = [f"{d.label(parent)} spawns {d.label(child)}: {count} at a time, at most {count} alive"
            + (", every time it has room (probability -1)." if probability == -1
               else f", on a roll (probability {probability}).")]
    fit = fit_counts(d, w, before)
    if fit:
        said.append(f"{d.label(parent)}: {fit}.")
    return said


def _row(w, row):
    rows = w.rows(GENERATOR)
    if not 0 <= row < len(rows):
        raise ValueError(f"{w.class_id} has no row {row + 1}.")
    return rows


def remove_spawn(d, parent, row):
    w = d.weenie(parent)
    rows = _row(w, row)
    before = room(w)
    gone = rows.pop(row)
    if not rows:
        w.tables.pop(GENERATOR, None)
    said = [f"{d.label(parent)} no longer spawns {d.label(gone['weenie_Class_Id'])} (row {row + 1})."]
    fit = fit_counts(d, w, before)
    if fit:
        said.append(f"{d.label(parent)}: {fit}.")
    return said


def set_counts(d, parent, row, init, mx, probability=None):
    init, mx = int(init), int(mx)
    if init < -1 or mx < -1 or init == 0:
        raise ValueError("How many at a time is 1 or more (or -1, one at a time); at most is "
                         "1 or more (or -1, no limit of its own).")
    if mx != -1 and init != -1 and init > mx:
        raise ValueError("How many at a time cannot be more than at most.")
    w = d.weenie(parent)
    rows = _row(w, row)
    before = room(w)
    r = rows[row]
    r["init_Create"], r["max_Create"] = init, mx
    if probability is not None:
        if probability != -1 and not 0 < float(probability) <= 1:
            raise ValueError("The chance is -1 (always) or a number above 0 up to 1.")
        r["probability"] = probability
    _refresh_comment(d, r)
    # as the "How many" window says it: the probability itself only in brackets
    chance = r["probability"]
    said = [f"{d.label(parent)} row {row + 1} ({d.label(r['weenie_Class_Id'])}): {init} at a time, "
            f"at most {mx}, " + ("every time it has room (probability -1)." if float(chance) == -1
                                 else f"a {_percent(float(chance))} chance each time (the row's probability {chance}).")]
    fit = fit_counts(d, w, before)
    if fit:
        said.append(f"{d.label(parent)}: {fit}.")
    return said


# ---- what a creature drops, and taking a node away ------------------------------

CREATE_LIST = M.CREATE_LIST
CONTAIN_TREASURE = ENUMS["DestinationType"]["ContainTreasure"]     # 9


NEW_ROLL, JOIN_ROLL = "new roll", "join the roll"


def _percent(v):
    return f"{v * 100:.6g}%"


def open_roll(d, parent):
    """What the creature's last rolled set is left at when it is open (above 0
    and under 1), with the rows in it as [(name, real chance)]; else (0, [])."""
    rows = d.peek(parent).rows(CREATE_LIST)
    real, left = M.drop_chances(rows)
    if not 0 < left < 1:
        return 0.0, []
    members, total = [], 0.0
    for i in range(len(rows) - 1, -1, -1):          # back from the end to where the open set began
        dest = rows[i].get("destination_Type") or 0
        if not (M.on_corpse(dest) and dest & M.TREASURE_DEST and (rows[i].get("shade") or 0) != 0):
            continue
        members.insert(0, (d.name_of(rows[i].get("weenie_Class_Id")) or "nothing", real[i]))
        total += real[i]
        if total >= left - 1e-6:
            break
    return left, members


def drop_choices(d, parent, child, chance=1.0):
    """The two ways a drop can follow an open rolled set, each in plain words
    with the chances it gives: [(NEW_ROLL, words), (JOIN_ROLL, words)]; [] when
    no set is open (module docstring of `model`, "What a creature drops")."""
    left, members = open_roll(d, parent)
    if not left:
        return []
    name = d.name_of(child) or str(child)
    last = f"the {_percent(members[-1][1])} {members[-1][0]}" if members else "the roll above"
    joined = max(0.0, min(left + float(chance), 1.0) - left)
    return [(NEW_ROLL, f"Start a new roll (adds a closing \"nothing\" row after {last}, {_percent(1 - left)} of "
                       f"that roll, so this drop is rolled on its own: {name} {_percent(float(chance))})"),
            (JOIN_ROLL, "Join the roll above (at most one of them drops: "
                        + ", ".join(f"{n} {_percent(c)}" for n, c in members + [(name, joined)]) + ")")]


def add_drop(d, parent, child, chance=1.0, stack=1, close=False):
    """The creature `parent` drops `child` on death: a create-list row with the
    destination ContainTreasure, its shade the chance (module docstring). With
    `close`, a rolled set left open before it is first ended by a "nothing" row
    (WCID 0) that takes the rest of that roll, so this drop is rolled on its own."""
    chance, stack = float(chance), int(stack)
    if not 0 < chance <= 1:
        raise ValueError("The chance is above 0 up to 1 (1: always).")
    if stack < 1:
        raise ValueError("How many must be 1 or more.")
    w = d.weenie(parent)
    if w.type not in M.CREATURE_TYPES:
        raise ValueError(f"{d.label(parent)} is not a Creature: only a creature leaves a corpse.")
    rows = w.tables.setdefault(CREATE_LIST, [])
    left_open = M.drop_chances(rows)[1]
    closed = []
    if close and 0 < left_open < 1:
        rest = round(1 - left_open, 6)
        rows.append(
            {"object_Id": parent, "destination_Type": CONTAIN_TREASURE, "weenie_Class_Id": 0,
             "stack_Size": 0, "palette": 0, "shade": rest, "try_To_Bond": False,
             "_comment": "Create nothing for ContainTreasure"})      # ACE's own comment for a row of WCID 0
        closed = [f"A \"nothing\" row is added before it (WCID 0, ContainTreasure, shade {rest:g}): it ends the "
                  f"roll above, whose chances added up to {left_open:.6g}, by taking the other "
                  f"{_percent(rest)} of that roll, on which nothing drops. The rows above keep their chances, "
                  f"and this drop is rolled on its own. In the SQL it is the row ACE comments \"Create nothing "
                  f"for ContainTreasure\"."]
        left_open = 0.0
    rows.append(
        {"object_Id": parent, "destination_Type": CONTAIN_TREASURE, "weenie_Class_Id": int(child),
         "stack_Size": stack if stack > 1 else 0, "palette": 0, "shade": chance, "try_To_Bond": False,
         "_comment": f"Create {d.name_of(child)} ({int(child)}) for ContainTreasure"})
    real = M.drop_chances(rows)[0][len(rows) - 1]
    said = [f"{d.label(parent)} drops {d.label(child)} on death"
            + (f", {stack} in a stack" if stack > 1 else "")
            + (": always" if real >= 1 else f": {real * 100:.6g}% of the time")
            + f" (a create-list row, destination ContainTreasure, shade {chance:g}: it is made as the "
              f"creature dies and put on its corpse)."] + closed
    if left_open:
        said.append(f"The rolled rows before it are a set whose chances add up to {left_open:.6g}, not "
                    f"1, and ACE rolls the rows of a set together and makes at most one: this row "
                    f"joins that set, so it is never made together with them"
                    + (f", and is made {real * 100:.6g}% of the time, not {chance * 100:g}%" if
                       abs(real - chance) > 1e-6 else "")
                    + f". To have it rolled on its own, close the set before it with a \"nothing\" row "
                      f"(WCID 0, ContainTreasure, shade {1 - left_open:.6g}) in the create list on its weenie "
                      f"tab.")
    return said


def remove_drop(d, parent, row):
    w = d.weenie(parent)
    rows = w.rows(CREATE_LIST)
    if not 0 <= row < len(rows):
        raise ValueError(f"{parent} has no create-list row {row + 1}.")
    gone = rows.pop(row)
    if not rows:
        w.tables.pop(CREATE_LIST, None)
    return [f"{d.label(parent)} no longer drops {d.label(gone['weenie_Class_Id'])} on death "
            f"(create-list row {row + 1})."]


def forget_unused(d, wcid):
    """Take out of the draft a weenie the draft itself made, when nothing spawns
    or drops it any more, and then whatever it alone brought. A weenie that has a
    file is never touched. Returns the labels of what was forgotten."""
    gone, todo = [], [wcid]
    while todo:
        c = todo.pop()
        if c not in d.new or c == d.start:
            continue
        d._applied = None
        enc = d.applied()
        if any(c in [s.wcid for s in p.spawns] + [x.wcid for x in p.drops if x.wcid]
               for w, p in enc.parts.items() if w != c):
            continue
        part = enc.part(c)
        todo += [s.wcid for s in part.spawns] + [x.wcid for x in part.drops if x.wcid]
        gone.append(d.label(c))
        for store in (d.weenies, d.full, d.stubs, d.off, d.made_by):
            store.pop(c, None)
        d.new.discard(c)
    d._applied = None
    return gone


def remove_node(d, parent, link, row, wcid):
    """Remove on a box: the row that makes it goes (a generator row, or a
    create-list row for a drop); with no parent, the tree no longer starts at it.
    A weenie the draft made that nothing brings any more leaves the draft with
    it; no file is ever deleted."""
    if parent is None:
        said = [f"The tree no longer starts at {d.label(wcid)}."]
        d.start = None
    elif link == "drop":
        said = remove_drop(d, parent, row)
    else:
        said = remove_spawn(d, parent, row)
    gone = forget_unused(d, wcid)
    if gone:
        said.append("Made in this draft and no longer used, so not written: " + ", ".join(gone) + ".")
    elif d.path_of(wcid) and wcid not in d.new:
        said.append(f"The file of {d.label(wcid)} is left as it is.")
    return said


def set_emotes(d, wcid, sets):
    """The script pane's text, applied as he types: the weenie's emotes become these sets, compiled
    from its EmoteScript and already checked to have no error. Every set is
    keyed to the weenie by the compiling (`emotescript.parse(object_id=wcid)`);
    what it had before is replaced whole."""
    w = d.weenie(wcid)
    before = len(w.emotes)
    w.emotes = list(sets)
    d._applied = None
    return [f"{d.label(wcid)}: its emotes are replaced from the script, {counted(before, 'set')} by {len(w.emotes)}. "
            f"Not written yet."]


def set_weenie(d, wcid, weenie):
    """The SQL pane's text, applied as he types: the weenie becomes this one, read from
    the SQL he typed (`sqlread.parse`, so it is one weenie or the parser said why not).
    Refused, in words: text that gives it another WCID, which would be another
    weenie and not an edit of this one, and text with a row for another
    weenie's id, which the writer would quietly re-key to this one. The file's line ends are kept (a file
    written on Windows is not rewritten with LF), and what it was read from stays
    the origin the round-trip check compares against."""
    if weenie.class_id != wcid:
        raise ValueError(f"The SQL's weenie is numbered {weenie.class_id}, not {wcid}: "
                         f"the number cannot be changed here, as that would make a different weenie.")
    for table, rows in weenie.tables.items():
        for r in rows:
            if r.get("object_Id", wcid) != wcid:
                raise ValueError(f"A row of {table} is for weenie {r['object_Id']}, not {wcid}: "
                                 f"this is the SQL of one weenie.")
    for es in weenie.emotes:
        if es.fields.get("object_Id", wcid) != wcid:
            raise ValueError(f"An emote set is for weenie {es.fields['object_Id']}, not {wcid}: "
                             f"this is the SQL of one weenie.")
    old = d.weenie(wcid)
    weenie.newline = old.newline
    d.weenies[wcid] = weenie
    return [f"{d.label(wcid)}: replaced by the SQL typed. Not written yet."]
