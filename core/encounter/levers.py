"""Test levers: a Switch weenie that, when used, sends a local signal, starts an
event, stops an event, or stops several.

The look and feel is the author's own design, from his Lever Generator page: its
Setup, MotionTable, SoundTable, Icon and PhysicsEffectTable, the "twitch" on use,
a UseRadius of 2.5. Each value was checked against ACE (ACEmulator/ACE @ aadedb3,
commit 212e05e, under `Source/`) and the toolkit's generated enums:

* WeenieType 26 is Switch (`Factories/WorldObjectFactory.cs:91-92`). Using one
  plays its UseTargetAnimation (DID 24; Twitch1 when absent) if it has a
  MotionTable, then, unless it is within its ResetInterval, runs the ordinary
  activation (`WorldObjects/Switch.cs:41-77`).
* That activation does nothing when the int Active (119) is 0 - absent reads 1 -
  and with ActivationResponse (int 83) absent it is Use (2), which runs the
  weenie's Use (7) emote set (`WorldObject_Use.cs:71-125`,
  `WorldObject_Properties.cs:2875-2888`, `ACE.Entity/Enum/ActivationResponse.cs`).
  So the lever's work is one Use emote set holding the action, and the twitch is the
  Switch's own, from its UseTargetAnimation.
* LocalSignal (88), StartEvent (23) and StopEvent (24) carry the signal or event
  name in the action's `message` (`Managers/EmoteManager.cs:854-861, 1287-1295`).
  A signal is heard only by objects with HearLocalSignals within their radius of
  the lever (`Entity/Landblock.cs:985-999`), so a lever is placed beside what it
  tests.
* ItemType 128 is Misc; ItemUseable 48 is ViewedRemote. ACE itself never reads
  ItemUseable for a use from the ground (`Player_Use.cs:176-229`); it is sent to
  the client (`WorldObject_Networking.cs:103, 733`), which decides what a click does.
* PhysicsState 20 is Ethereal (4) and IgnoreCollisions (16): it can be walked
  through. Stuck (bool 1) keeps it from being picked up; GravityStatus (bool 14)
  False, no gravity.
* **Visibility (bool 18) True does not mean visible.** An object with it is never
  sent to a player's client unless that player has `/adminvision` on
  (`WorldObjects/Player_Tracking.cs:58-60`, `Command/Handlers/AdminCommands.cs:50`).
  His template sets it, so his levers are seen only in admin vision; the lever
  maker keeps that as the default ("Seen only in admin vision") and can leave it out.
* His old template also put a Motion Twitch1 action first in the Use set, which
  played the twitch a second time after the Switch's own (`EmoteManager.cs:879-…`).
  It is left out: a lever twitches once.
* Its Template (string 5) is "Lever", hand label, so the Project panel tells
  it from a controller by the label (`core/projects.py`). ACE sends the Template to a
  player who appraises the object and reads it only for emote text's `%mt` / `%tt`
  (`ACE.Entity/Enum/Properties/PropertyString.cs:5-7, 19-20`,
  `WorldObjects/Managers/EmoteManager.cs:1802-1805`).

The class name is `<WCID>-<NameInCamelCase>` (`core.weenie.identity.suggest_class_name`),
the file name `<WCID> <Name>.sql` (`identity.filename_for`); names and messages are
escaped by the toolkit's writer (`csfmt.sql_string`), so an apostrophe survives.
Nothing here writes a file but `write_levers`, into the folder the user picked,
and it never replaces a file that is there - but the one stop-all lever, below.

**New signals and events, and the stop-all lever**. A lever in the
folder is a weenie the Project panel calls a Lever (`projects.weenie_kind`: labelled
Lever, or a Switch); what it does is what its Use sets do, the sets a Switch runs when
used (read at the fork's head `aadedb3`: `Switch.cs:41-80` runs the ordinary
activation, `WorldObject_Use.cs:71-125` runs `EmoteManager.OnUse`, which runs the Use
sets, `EmoteManager.cs:1916-1919`; LocalSignal, StartEvent and StopEvent carry the name
in `message`, `:854-861, 1287-1295`; an event's name is matched ignoring case and up to
an `@`, `EventManager.cs:20-23, 169-177`, as `model.event_key` does). "Already has a
lever" goes by the action (`new_names`): a signal has one when a lever sends it; an
event has a start lever when a lever starts it, a stop lever when a lever stops it,
and a lever of the other kind does not count. The stop-all lever (`find_stop_all`) is
the lever named as "Stop several events" names one (`<prefix>Stop Events`), every
action of its Use sets a StopEvent; it does not count as a stop lever for each event. Its actions run one after another with no delay
(`EmoteManager.cs:1615-1669`), and StopEvent sets an event that is On (or Enabled)
Off, leaving a Disabled one alone (`EventManager.cs:69-96`); an event the server has
no row for is passed over (`:76-77`). It is rewritten only by `stop_all`, when he
picks that choice and writes: its file is read and parsed, a StopEvent added to its
first Use set for each event of the folder it does not stop yet, everything else of
the file kept, and `write_levers` puts it back only if the file is still what was read.
"""
import datetime
import os
from dataclasses import dataclass, field

from ..propmeta import ENUMS
from .. import projects as _pj
from .. import emotefiles, safewrite
from ..weenie import sqlread
from ..weenie.identity import filename_for, suggest_class_name
from ..weenie.model import EmoteSet, Weenie
from ..weenie.sqlwrite import WeenieWriter
from . import model as M

SIGNAL, START, STOP, STOP_SEVERAL = "signal", "start", "stop", "stop several"
KINDS = (SIGNAL, START, STOP, STOP_SEVERAL)
KIND_LABEL = {SIGNAL: "Send a signal", START: "Start an event", STOP: "Stop an event",
              STOP_SEVERAL: "Stop several events"}
PREFIX = "Lever - "
LABEL = "Lever"          # its Template (string 5): the Project panel tells a lever by it

_PI, _PB, _PF = ENUMS["PropertyInt"], ENUMS["PropertyBool"], ENUMS["PropertyFloat"]
_PS, _PD = ENUMS["PropertyString"], ENUMS["PropertyDataId"]
SWITCH = ENUMS["WeenieType"]["Switch"]                       # 26
USE = ENUMS["EmoteCategory"]["Use"]                          # 7
TWITCH1 = ENUMS["MotionCommand"]["Twitch1"]                  # 0x10000051
STOP_EVENT_TYPE = M.STOP_EVENT
ACTION = {SIGNAL: M.LOCAL_SIGNAL, START: M.START_EVENT, STOP: M.STOP_EVENT,
          STOP_SEVERAL: M.STOP_EVENT}

# his template, property by ACE name
INTS = [("ItemType", ENUMS["ItemType"]["Misc"]),                         # 1 = 128
        ("ItemUseable", ENUMS["Usable"]["ViewedRemote"]),                # 16 = 48
        ("PhysicsState", ENUMS["PhysicsState"]["Ethereal"]
         | ENUMS["PhysicsState"]["IgnoreCollisions"]),                   # 93 = 20
        ("Active", 1)]                                                   # 119
BOOLS = [("Stuck", True), ("GravityStatus", False)]
VISIBILITY = ("Visibility", True)                                        # bool 18: admin vision only
FLOATS = [("UseRadius", 2.5)]                                            # 54
DIDS = [("Setup", 0x02000261), ("MotionTable", 0x0900006E), ("SoundTable", 0x20000044),
        ("Icon", 0x060010E8), ("PhysicsEffectTable", 0x3400002B),
        ("UseTargetAnimation", TWITCH1)]                                 # 24

_ACTION_COLS = ["order", "type", "delay", "extent", "motion", "message", "test_String", "min",
                "max", "min_64", "max_64", "min_Dbl", "max_Dbl", "stat", "display", "amount",
                "amount_64", "hero_X_P_64", "percent", "spell_Id", "wealth_Rating",
                "treasure_Class", "treasure_Type", "p_Script", "sound", "destination_Type",
                "weenie_Class_Id", "stack_Size", "palette", "shade", "try_To_Bond", "obj_Cell_Id",
                "origin_X", "origin_Y", "origin_Z", "angles_W", "angles_X", "angles_Y", "angles_Z"]


@dataclass
class Lever:
    kind: str
    targets: list
    wcid: int
    name: str
    class_name: str
    filename: str
    weenie: Weenie = field(repr=False)
    sql: str = field(repr=False, default="")
    path: str = ""              # an update's file; a new lever's is its folder's join
    before: str = None          # an update: the file's text as read (None: a new file)
    added: list = field(default_factory=list)   # an update: the events it now stops too

    @property
    def what(self):
        if self.before is not None:
            return f"updated: now stops also {', '.join(self.added)}"
        joined = ", ".join(self.targets)
        return {SIGNAL: f"sends the signal \"{joined}\"", START: f"starts the event \"{joined}\"",
                STOP: f"stops the event \"{joined}\"",
                STOP_SEVERAL: f"stops the events {joined}"}[self.kind]


def default_name(kind, targets, prefix=PREFIX):
    if kind == SIGNAL:
        return f"{prefix}{targets[0]}"
    if kind == START:
        return f"{prefix}Start {targets[0]}"
    if kind == STOP:
        return f"{prefix}Stop {targets[0]}"
    return f"{prefix}Stop Events"


def _action(order, etype, motion=None, message=None):
    a = {c: None for c in _ACTION_COLS}
    a.update(order=order, type=etype, delay=0, extent=1, motion=motion, message=message)
    return a


def make_lever(kind, targets, wcid, name=None, prefix=PREFIX, admin_only=True, when=None,
               lookups=None):
    """One lever, built as a Weenie and written by the toolkit's writer."""
    if kind not in KINDS:
        raise ValueError(f"not a kind of lever: {kind}")
    targets = [str(t).strip() for t in ([targets] if isinstance(targets, str) else targets)
               if str(t).strip()]
    if not targets:
        raise ValueError("A lever needs a signal or event name.")
    if kind != STOP_SEVERAL and len(targets) != 1:
        raise ValueError("This kind of lever takes one name.")
    wcid = int(wcid)
    name = (name or default_name(kind, targets, prefix)).strip()
    w = Weenie(class_id=wcid, class_name=suggest_class_name(None, wcid, name), type=SWITCH,
               last_modified=(when or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M:%S"))

    def rows(table, owner, pairs):
        w.tables[table] = sorted(({"object_Id": wcid, "type": owner[n], "value": v} for n, v in pairs),
                                 key=lambda r: r["type"])

    rows("weenie_properties_int", _PI, INTS)
    rows("weenie_properties_bool", _PB, BOOLS + ([VISIBILITY] if admin_only else []))
    rows("weenie_properties_float", _PF, FLOATS)
    rows("weenie_properties_string", _PS, [("Name", name), ("Template", LABEL)])
    rows("weenie_properties_d_i_d", _PD, DIDS)
    es = EmoteSet(fields={"object_Id": wcid, "category": USE, "probability": 1,
                          "weenie_Class_Id": None, "style": None, "substyle": None, "quest": None,
                          "vendor_Type": None, "min_Health": None, "max_Health": None})
    for i, t in enumerate(targets):
        es.actions.append(_action(i, ACTION[kind], message=t))
    w.emotes.append(es)
    sql = WeenieWriter(lookups).write(w)
    return Lever(kind, targets, wcid, name, w.class_name, filename_for(wcid, name), w, sql)


# ---- many at once ----------------------------------------------------------

@dataclass
class Plan:
    levers: list
    skipped: list            # [(wcid, why)] numbers passed over
    start: int
    folder: str = ""         # where the panel will write them
    passed: list = field(default_factory=list)   # [(name, why)] signals or events that have their lever


def taken_reason(wcid, projects=None, encounter=None, own_project=None, taken=None):
    """Why a WCID may not be used for a new lever, or None if it is free: a file
    in an assigned folder or in the encounter's folder has it (or one written since
    the folder was read, `taken`: {wcid: label}), a stock weenie has it, it is
    inside another project's range, or ACE's recipes read it as a stock dye or
    tinkering item (`projects.recipe_alias`)."""
    if encounter is not None and wcid in encounter.parts:
        return f"{encounter.label(wcid)} in this folder"
    if taken and wcid in taken:
        return f"{taken[wcid]} in this folder"
    if projects is not None:
        who = projects.who_has(wcid)
        if who:
            return f"{who[0].found.name} ({os.path.basename(who[0].found.path)})"
        stock = projects.stock_name(wcid)
        if stock:
            return f"the Base ACE weenie {stock}"
        others = [p for p, _r in projects.range_of(wcid)
                  if own_project is None or p.lower() != own_project.lower()]
        if others:
            return f"inside {others[0]}'s range"
    low = _pj.recipe_alias(wcid)
    if low is not None:
        stock = (projects.stock_name(low) if projects is not None else None) or f"WCID {low}"
        return f"ACE's recipes read it as the stock {stock} ({low})"
    return None


def plan(kind, names, start, projects=None, encounter=None, own_project=None, prefix=PREFIX,
         admin_only=True, when=None, lookups=None, taken=None):
    """One lever per name (for "stop several", one lever for all of them), WCIDs
    counting up from `start`, past every taken number (each lever takes the
    next number, so two never share one)."""
    levers, skipped = [], []
    wcid = int(start)
    groups = [list(names)] if kind == STOP_SEVERAL else [[n] for n in names]
    for group in groups:
        while True:
            why = taken_reason(wcid, projects, encounter, own_project, taken)
            if why is None:
                break
            skipped.append((wcid, why))
            wcid += 1
        levers.append(make_lever(kind, group, wcid, prefix=prefix, admin_only=admin_only,
                                 when=when, lookups=lookups))
        wcid += 1
    return Plan(levers, skipped, int(start))


def every_signal(enc):
    """Each distinct signal sent or heard in the encounter, as first written."""
    return [s.name for s in sorted(enc.signals.values(), key=lambda s: s.key)]


def sent_only_unsaved(enc, names, unsaved):
    """The names among `names` that are signals only weenies not yet written send: every one of
    the signal's senders is among `unsaved` (the draft's new WCIDs) and it has at least one.
    A lever for one makes the signal fire, but nothing on the server sends it until the draft
    is written."""
    unsaved = set(unsaved)
    out = []
    for n in names:
        sig = enc.signals.get(M.signal_key(n)) if unsaved else None
        if sig is not None and sig.senders and all(u.wcid in unsaved for u in sig.senders):
            out.append(n)
    return out


def every_event(enc):
    """Each distinct event named in the encounter (started, stopped, asked,
    followed or defined), as first written."""
    return [e.name for e in sorted(enc.events.values(), key=lambda e: e.key)]


def fight_names(enc, wcid):
    """([signal names], [event names]) that the spawn tree of the top generator `wcid` names, as
    the Events and signals tab's rows show them for its weenies (a signal its weenies send or
    hear; an event they follow, start, stop or ask about), each as first written, in key order.
    Both empty when `wcid` is no root of the folder."""
    tree = set()
    for root in enc.roots:
        if root.wcid == wcid:
            tree |= {n.wcid for n in M.walk([root])}
    signals = [s.name for _k, s in sorted(enc.signals.items())
               if any(u.wcid in tree for u in s.senders + s.hearers)]
    events = [e.name for _k, e in sorted(enc.events.items())
              if tree.intersection(e.bound) or any(u.wcid in tree for u in e.starts + e.stops + e.asks)]
    return signals, events


# ---- what the folder's levers already do ---------------------------------------

def is_lever(part):
    """A weenie the Project panel calls a Lever: labelled Lever, or a Switch."""
    return _pj.weenie_kind(part.type, part.facts) == _pj.LEVERS


def lever_parts(enc, extra=()):
    """The folder's levers, and `extra` (Parts of levers written since it was read),
    one a WCID, the folder's first."""
    out = {}
    for p in list((enc.parts if enc is not None else {}).values()) + list(extra):
        if p.wcid not in out and is_lever(p):
            out[p.wcid] = p
    return [out[w] for w in sorted(out)]


def _on_use(uses):
    return [u for u in uses if u.category == USE]


def works(part):
    """[(is_signal, name)] a lever's Use sets start or stop (events) or send (signals), in that
    order, one each; [] for a weenie that is not a lever or works none (the weenie tree's right
    click, and Explorer ▸ Scripted fights')."""
    if part is None or not is_lever(part):
        return []
    out, seen = [], set()
    for uses, is_signal in ((part.starts, False), (part.stops, False), (part.sends, True)):
        for u in _on_use(uses):
            key = (is_signal, (M.signal_key if is_signal else M.event_key)(u.name))
            if key not in seen:
                seen.add(key)
                out.append((is_signal, u.name))
    return out


def find_stop_all(levers, prefix=PREFIX):
    """The stop-all lever among `levers` (module docstring), or None: the lowest
    numbered lever named `<prefix>Stop Events` whose Use sets do nothing but stop
    events, at least one."""
    name = default_name(STOP_SEVERAL, ["-"], prefix).strip().casefold()
    for p in levers:
        if (p.name or "").strip().casefold() != name:
            continue
        stops = _on_use(p.stops)
        if stops and not _on_use(p.sends) and not _on_use(p.starts):
            return p
    return None


def new_names(enc, kind, extra=(), prefix=PREFIX):
    """The signals (kind SIGNAL) or events (START, STOP) of the folder with no lever
    of that action yet, and [(name, why)] those passed over (module docstring)."""
    levers = lever_parts(enc, extra)
    stop_all = find_stop_all(levers, prefix)
    have = {}
    for p in levers:
        if kind == SIGNAL:
            uses, key = _on_use(p.sends), M.signal_key
        elif kind == START:
            uses, key = _on_use(p.starts), M.event_key
        elif kind == STOP:
            uses, key = ([] if p is stop_all else _on_use(p.stops)), M.event_key
        else:
            raise ValueError("Only a signal, a start or a stop has new names.")
        for u in uses:
            have.setdefault(key(u.name), p)
    names = every_signal(enc) if kind == SIGNAL else every_event(enc)
    key = M.signal_key if kind == SIGNAL else M.event_key
    words = {SIGNAL: "a lever", START: "a lever that starts it", STOP: "a lever that stops it"}[kind]
    out, skipped = [], []
    for n in names:
        p = have.get(key(n))
        if p is None:
            out.append(n)
        else:
            skipped.append((n, f"{n} already has {words}: {p.wcid} {p.name}"))
    return out, skipped


def not_stopped(enc, extra=(), prefix=PREFIX):
    """(the stop-all lever's Part, [events of the folder it does not stop]), or
    (None, []) when the folder has no stop-all lever."""
    p = find_stop_all(lever_parts(enc, extra), prefix)
    if p is None:
        return None, []
    have = {M.event_key(u.name) for u in _on_use(p.stops)}
    return p, [n for n in every_event(enc) if M.event_key(n) not in have]


def update_stop_all(part, events, when=None, lookups=None):
    """The stop-all lever's file with a StopEvent added to its first Use set for each
    of `events`, everything else kept: a Lever whose `before` is the text read."""
    with open(part.path, "rb") as fh:
        bom = fh.read(3) == b"\xef\xbb\xbf"
    text, newline = sqlread.read_text(part.path)
    w = sqlread.parse(text, part.path)
    use = next((es for es in w.emotes if es.fields.get("category") == USE), None)
    if use is None:
        raise ValueError(f"{part.wcid} {part.name} has no Use set to add to.")
    nxt = max([a.get("order") or 0 for a in use.actions] + [-1]) + 1
    for i, e in enumerate(events):
        use.actions.append(_action(nxt + i, STOP_EVENT_TYPE, message=e))
    w.last_modified = (when or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    sql = WeenieWriter(lookups).write(w)
    if newline == "\r\n":
        sql = sql.replace("\n", "\r\n")
    if bom:
        sql = "\ufeff" + sql
    targets = [u.name for u in _on_use(part.stops)] + list(events)
    return Lever(STOP_SEVERAL, targets, part.wcid, part.name, w.class_name,
                 os.path.basename(part.path), w, sql, path=part.path,
                 before=_raw(part.path), added=list(events))


def _raw(path):
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8")


def stop_all(enc, start, extra=(), projects=None, own_project=None, prefix=PREFIX, admin_only=True,
             when=None, lookups=None, taken=None):
    """"One lever to stop all events": a Plan with the stop-all lever updated (when the
    folder has one and some event it does not stop), made (when it has none), or no
    lever at all (it already stops every event). Raises ValueError with no events."""
    events = every_event(enc)
    if not events:
        raise ValueError("The folder has no events.")
    part, missing = not_stopped(enc, extra, prefix)
    if part is not None:
        levers = [update_stop_all(part, missing, when, lookups)] if missing else []
        return Plan(levers, [], int(start))
    return plan(STOP_SEVERAL, events, start, projects, enc, own_project, prefix=prefix,
                admin_only=admin_only, when=when, lookups=lookups, taken=taken)


def start_number(projects, folder, kind=None):
    """The next free WCID of the project the folder belongs to, and its name:
    (wcid or None, project name or None). `kind` is what is being made (one of
    `core.projects.KINDS`): the number comes from that kind's band where the
    project has one."""
    if projects is None or not folder:
        return None, None
    owner = projects.registry.folder_owner(folder)
    if owner is None:
        key = os.path.normcase(os.path.abspath(folder))
        for pname, f in projects.registry.all_folders():
            base = os.path.normcase(os.path.abspath(f)).rstrip(os.sep) + os.sep
            if key.startswith(base):
                owner = projects.registry.find(pname)
                break
    if owner is None:
        return None, None
    try:
        return projects.next_free(owner.name, kind=kind), owner.name
    except Exception:
        return None, owner.name


def write_levers(levers, folder):
    """Write each lever's file into `folder`. Never replaces a file: one already
    there is skipped and said - but the stop-all lever's update (`before` set), which
    is written over its own file only while that file is still the text read.
    Returns (written paths, [(path, why)] skipped)."""
    written, skipped = [], []
    for lv in levers:
        if lv.before is not None:
            try:
                same = _raw(lv.path) == lv.before
            except (OSError, UnicodeDecodeError):
                same = False
            if not same:
                skipped.append((lv.path, "it changed on disk since the preview"))
                continue
            try:
                safewrite.write_text(lv.path, lv.sql, "utf-8", "")
            except OSError as err:
                skipped.append((lv.path, err.strerror or str(err)))
                continue
            written.append(lv.path)
            continue
        path = os.path.join(folder, lv.filename)
        if os.path.exists(path):
            skipped.append((path, "a file of that name is already there"))
            continue
        try:
            safewrite.write_text(path, lv.sql, "utf-8", "\n", exclusive=True)
        except OSError as err:
            skipped.append((path, err.strerror or str(err)))
            continue
        written.append(path)
    # each lever's EmoteScript copy (core/emotefiles.py): one edited by hand kept, and said
    skipped += emotefiles.passed_by(emotefiles.sync_files(written))
    return written, skipped
