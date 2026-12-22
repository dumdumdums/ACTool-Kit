"""Where a scripted fight stands, and the ways it can start: the Scripted fight builder's "Where" and the three starts
beside "A player arrives". No Qt here; the widgets are the form's top and section 1 (`panels/encounters/
fightform.py`), "In order"'s top line (`fightorder.py`) and Problems (`fighttab.py`).

**Where** (`where_of`, `set_where`, `spread`). A landblock, optional, kept on the holder's own record
(`Draft.made_by[holder]["landblock"]`), so it is saved with the builder's records and goes wherever they go; empty, the
record is as before. "Place in the Landblock editor…" hands it on (`core.handoff.send_to_place`'s "landblock"), and the
window opens that landblock's tab rather than asking which. Problems warns, by `spread`, of a part of the fight placed
in another landblock than the rest (than Where when there is one, else than the holder), since its signals would not
arrive there. Picking the landblock is the window that asks which landblock to open (`core/landblock/landblockpick.py`),
with words of its own: no Landblock editor work was needed.

**The starts** (`Start`, `build`). "A player arrives" is today's step, "A generator that starts when a player arrives"
(`templates.arrival_start`), and writes what it wrote before: the form runs no step of this module for it unless Where
is given, and then one that only keeps the landblock (`tests/test_fight_starts.py` holds the files to those of the same
fight built before this piece). The other three end in the same signal, the waves' start `<Fight>Start`, sent once by a
**gate** that piece 6's ender and the coordinator hear exactly as they hear the arrival's (`fightends.py`):

* **the gate**, "<Fight> Start": piece 6's unseen controller (`fightends.unseen_controller`: no Visibility, drawn at a
  hundredth of its size, UiHidden, hearing within 200 m), under the holder as the arrival's generator is. On hearing
  what starts it, it asks itself whether the fight is started (InqMyQuest `<Fight>StartStarted`, the arrival's own
  mark); not yet, it says the line if one is typed, sends `<Fight>Start` and marks itself started (StampMyQuest);
  started, nothing. On hearing `<Fight>Reset` (sent by piece 6's ender when a row of "It also ends, and resets" is
  ticked) it forgets it (EraseMyQuest). Built as the arrival's generator's sets are, without its checker.
* **"It hears a signal"**: the gate hears the signal picked or typed. Armed again: after the reset the next time the
  signal is sent starts it; one sent while the fight runs does nothing.
* **"An event is on"**: today's "An event generator" (`templates.event_generator`, the same bytes), "<Fight> Start
  Event Gen", under the holder, following the event picked, makes "<Fight> Start Event Seen" (today's controller,
  `templates.controller`), whose Generation set sends `<Fight>EventOn` 5 s after it is made; the gate hears that.
  The event's file is written Off with the fight when neither the project nor Base ACE has one. Armed again: **only
  when the event goes off and on again**: the helper is made once
  each time the event starts and stays until it stops, so after a reset the fight waits for the next start of the
  event, not the one still on. A landblock loaded while the event is on makes the helper again, so the fight starts
  then too.
* **"A lever is used"**: a lever, made as the lever maker makes one (`levers.make_lever`, kind "Send a signal", a Switch
  with a Use set), named "<Fight> Lever", seen by players (not admin vision only) and not test-only, sending
  `<Fight>LeverUsed`, which the gate hears. Nothing makes it: he places it (To place lists it, as a lever standing on its
  own joined by the signal the fight hears). Armed again: it can be used at any time (no ResetInterval), and a use
  counts again after the reset; a use while the fight runs does nothing.

Every part's record (`Draft.made_by`): template "starts", its role, the holder as its group; the gate's holds the
answers (`Start`, the line) and the signal it hears, and is what `read` reads back.

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`,
`EmoteManager.cs` under `WorldObjects/Managers/`):

* **A signal stays in its landblock**: LocalSignal is `CurrentLandblock.EmitSignal` (`EmoteManager.cs:855-862`), which
  goes through that landblock's own objects alone, skipping the sender, to each that hears within its own
  HearLocalSignalsRadius (`Entity/Landblock.cs:986-1000`; the distance between the two objects' cylinders,
  `WorldObjects/WorldObject_Use.cs:50-64`); a hearer runs its ReceiveLocalSignal set for it (`EmoteManager.cs:2056-2059`).
  So the whole fight, and whatever sends the signal that starts it or the lever, stands in one landblock, within 200 m
  of the gate.
* **An event generator** looks at its event every heartbeat and acts when two looks agree (`WorldObjects/
  WorldObject_Generators.cs:400-418, 438-469`); one newly made decides at its first look (`:633-650`); starting, one
  with RegenerationInterval 0 makes its rows at once (`:476-498`); stopping, GeneratorEndDestructionType Destroy
  removes what it made (`:511-515, 538-559`). A generator made by another whose children are all gone destroys itself
  (`:564-583`), so the helper never deletes itself: it would take its generator with it, the holder would make the
  generator again, and the helper would start the fight again while the event stays on. A generator that never sees
  its event stop (started again within a heartbeat or two) is not re-armed (`fightends.py`, "Re-arming too soon").
* **Generation** runs when a generator makes the weenie (`WorldObjects/WorldObject.cs:712-717`,
  `EmoteManager.cs:1934-1937`); a set's delays run one after another (`EmoteManager.cs:1623-1640`). The 5 s lets the
  holder's other rows (the gate, the ender) stand first when the landblock loads.
* **A Switch** used plays its animation, then, unless within its ResetInterval (none here), runs the ordinary activation
  (`WorldObjects/Switch.cs:41-79`), whose Use sets send the signal (`levers.py`'s docstring, the same reading).
* **The gate's mark** is the arrival's: InqMyQuest, StampMyQuest and EraseMyQuest on the weenie itself (`templates.py`,
  "Starts when a player arrives"); a hearer busy with a set hears nothing (`fightends.py`, "A signal").

the gate as piece 6's unseen controller, hearing within 200 m; the names; the
helper's 5 s; the event's file written Off when nowhere; the lever's name and that players see it; the line offered for
every start; Where kept on the holder's record; the landblock picked through the "Open which landblock?" window; Where
changed from "In order" as a step of the draft; a part placed off Where (or off the holder's landblock) warned of, the
holder placed in two landblocks not.
"""
from dataclasses import asdict, dataclass

from ..weenie.identity import camel
from . import draft as D
from . import fightends as FE
from . import levers as lv
from . import model as M
from . import templates as tm

KEY = "starts"
ARRIVES, SIGNAL, EVENT, LEVER = "arrives", "signal", "event", "lever"
KINDS = (ARRIVES, SIGNAL, EVENT, LEVER)
GATE, EVENT_GEN, EVENT_SEEN, LEVER_ROLE = "gate", "event gen", "event seen", "lever"
HEARS = FE.HEARS                 # the gate hears within 200 m, as the ender does
EVENT_WAIT = 5.0                 # the helper's Generation set: the start this long after it is made
GENERATION = FE.GENERATION
WHERE_KEY = "landblock"          # on the holder's record

# what the screen says
KIND_WORDS = {ARRIVES: "A player arrives", SIGNAL: "It hears a signal", EVENT: "An event is on", LEVER: "A lever is used"}
WHERE_NOTE = ("The whole fight stands in one landblock: a signal does not cross its edge. The spots can wait; the "
              "landblock is asked first.")
WHERE_NONE = "not set"
PICK_SAYS = ("Choose the landblock the whole fight stands in: a dungeon by its name or number, or any landblock of "
             "Dereth's surface by its four-digit number (A9B4). The project's own files come first.")
NEED_SIGNAL = "Pick or type the signal that starts it."
NEED_EVENT = "Pick or type the event that starts it."
BAD_NAME = "A {what}'s name has no spaces."
OWN_SIGNAL = "That is one of this fight's own signals: pick one something else sends."
OWN_EVENT = "That is this fight's own event: pick another."
LEVER_NOTE = ("Made with the fight, \"{lever}\": you place it, within {hears} m of {holder} and on its landblock. "
              "Used while the fight runs, it does nothing.")
SIGNAL_NOTE = "Something else sends it, within {hears} m of {holder} and on its landblock. Sent again while the fight runs, nothing happens."
EVENT_NOTE = ("When the event starts (about 10 s later); to start it again after it ends, the event must go off and "
              "on again.")
STEP_HEAD = {ARRIVES: "A player arrives", SIGNAL: "It hears {signal}", EVENT: "The event {event} is on",
             LEVER: "{lever} is used"}
TOP = {ARRIVES: "a player arrives", SIGNAL: "it hears {signal}", EVENT: "the event {event} is on",
       LEVER: "{lever} is used"}
OFF_WHERE = ("{part} is placed on {there}, but the fight stands in {where}: a signal does not cross a landblock's edge, "
             "so its signals would not arrive.")


@dataclass
class Start:
    """What starts the fight: the kind and, for a signal or an event, its name."""
    kind: str = ARRIVES
    signal: str = ""
    event: str = ""


def names(name):
    """Every name this module gives, from the fight's own."""
    name = str(name or "").strip()
    s = camel(name)
    return {"gate": f"{name} Start", "event gen": f"{name} Start Event Gen", "event seen": f"{name} Start Event Seen",
            "lever": f"{name} Lever", "lever signal": f"{s}LeverUsed", "event on": f"{s}EventOn",
            "start": f"{s}Start", "reset": f"{s}Reset", "running": f"{s}Running"}


def heard(start, name):
    """The signal the gate hears, or "" for a player arriving."""
    n = names(name)
    return {SIGNAL: str(start.signal or "").strip(), EVENT: n["event on"], LEVER: n["lever signal"]}.get(start.kind, "")


def problems(start, name, own_signals=()):
    """{"start": words} when the start cannot be made from these answers; empty when it can. `own_signals`: the
    signals the fight makes for itself (`fightparts.signals_of`)."""
    if start.kind == SIGNAL:
        sig = str(start.signal or "").strip()
        if not sig:
            return {"start": NEED_SIGNAL}
        try:
            tm.check_name("signal", sig)
        except ValueError:
            return {"start": BAD_NAME.format(what="signal")}
        own = {M.signal_key(s) for s in own_signals} | {M.signal_key(s) for s in names(name).values()}
        if M.signal_key(sig) in own:
            return {"start": OWN_SIGNAL}
    if start.kind == EVENT:
        ev = str(start.event or "").strip()
        if not ev:
            return {"start": NEED_EVENT}
        try:
            tm.check_name("event", ev)
        except ValueError:
            return {"start": BAD_NAME.format(what="event")}
        if M.event_key(ev) == M.event_key(names(name)["running"]):
            return {"start": OWN_EVENT}
    return {}


def new_weenies(start):
    """How many weenies a start makes: the arrival's pair, the gate, its event generator and helper, the lever."""
    return {ARRIVES: 2, SIGNAL: 1, EVENT: 3, LEVER: 2}.get(start.kind, 2)


def own_signals(start, name):
    """The signals a start uses beside `<Fight>Start` and `<Fight>Reset`: the arrival's checker's, the helper's, the
    lever's, or the one picked."""
    if start.kind == ARRIVES:
        return [camel(f"{str(name or '').strip()} Start Seen")]
    return [heard(start, name)] if heard(start, name) else []


# ---- reading ------------------------------------------------------------------------------------

def parts(made, root):
    """{role: wcid} of this fight's start parts (their records), empty for an arrival or a fight made before."""
    out = {}
    for w, r in (made or {}).items():
        if isinstance(r, dict) and r.get("template") == KEY and r.get("group") == root and r.get("role"):
            out.setdefault(r["role"], w)
    return out


def read(made, root):
    """(Start, values) of a fight started by the gate, from its record; None for an arrival or a fight made before."""
    p = parts(made, root)
    if GATE not in p:
        return None
    v = dict((made[p[GATE]].get("values") or {}))
    known = Start.__dataclass_fields__
    return Start(**{k: x for k, x in v.items() if k in known}), v


def where_of(made, root):
    """The landblock the fight stands in (a number), or None when not set."""
    r = (made or {}).get(root)
    lb = r.get(WHERE_KEY) if isinstance(r, dict) else None
    return int(lb) if isinstance(lb, int) and not isinstance(lb, bool) else None


# ---- writing ------------------------------------------------------------------------------------

def check_where(lb):
    if lb is None:
        return None
    lb = int(lb)
    if not 0 <= lb <= 0xFFFF:
        raise ValueError("A landblock is four hex digits, 0x0000 to 0xFFFF.")
    return lb


def _keep_where(d, root, lb):
    rec = d.made_by.get(root)
    if not isinstance(rec, dict) or rec.get("template") != "waves" or rec.get("role") != "holder":
        raise ValueError(f"{d.label(root)} is not a fight's waves holder.")
    rec = dict(rec)
    if lb is None:
        rec.pop(WHERE_KEY, None)
        d.made_by[root] = rec
        return [f"{d.label(root)}: the landblock it stands in is no longer kept."]
    rec[WHERE_KEY] = lb
    d.made_by[root] = rec
    return [f"{d.label(root)}: the fight stands in landblock 0x{lb:04X} (kept with the fight; nothing is written for "
            f"it)."]


def set_where(d, root, lb):
    """Where changed on "In order": one step of the draft."""
    return _keep_where(d, root, check_where(lb))


def build(d, root, start, says="", where=None):
    """The start's parts (module docstring), under the holder the form's steps made: one step of the draft. For a
    player arriving it only keeps Where (the arrival is today's own step)."""
    if start.kind not in KINDS:
        raise ValueError(f"Not a way to start: {start.kind}")
    where = check_where(where)
    rec = d.made_by.get(root) or {}
    if rec.get("template") != "waves" or rec.get("role") != "holder":
        raise ValueError(f"{d.label(root)} is not a fight's waves holder.")
    said = _keep_where(d, root, where) if where is not None else []
    if start.kind == ARRIVES:
        return said
    if parts(d.made_by, root):
        raise ValueError(f"{d.label(root)} already has a start.")
    wv = rec.get("values") or {}
    name = wv.get("name") or d.name_of(root)
    n = names(name)
    start_sig = wv.get("start_signal") or n["start"]
    hears = tm.check_name("signal", heard(start, name))
    if M.signal_key(hears) in {M.signal_key(start_sig), M.signal_key(n["reset"])}:
        raise ValueError("What starts the fight must be another signal than its own start and reset.")
    mark = f"{start_sig}Started"
    asked = f"{mark}@NotYet"
    says = str(says or "").strip()
    values = dict(asdict(start), hears=hears, text=says, start=start_sig, reset=n["reset"])

    gate = FE.unseen_controller(d, n["gate"])
    tm._set(gate, tm.RECEIVE, hears, [D.action(0, tm.INQ_MY, message=asked)])
    tm._set(gate, tm.QUEST_FAILURE, asked, ([D.action(0, tm.LOCAL_BROADCAST, message=says)] if says else [])
            + [D.action(0, tm.LOCAL_SIGNAL, message=start_sig), D.action(0, tm.STAMP_MY, message=mark)])
    tm._set(gate, tm.RECEIVE, n["reset"], [D.action(0, tm.ERASE_MY, message=mark)])
    said += D.add_spawn(d, root, gate.class_id, 1)
    d.made_by[gate.class_id] = {"template": KEY, "role": GATE, "group": root, "values": values}
    said.append(f"A new gate {d.label(gate.class_id)}: an unseen controller (no Visibility, DefaultScale 0.01, UiHidden) "
                f"hearing within {HEARS} m. On hearing \"{hears}\" it asks itself whether the fight is started "
                f"(InqMyQuest \"{mark}\"). Not yet: "
                + (f"players near it are told \"{says}\" (LocalBroadcast), " if says else "")
                + f"it sends \"{start_sig}\" and marks itself started (StampMyQuest). Started already: nothing. On "
                  f"hearing \"{n['reset']}\" it forgets that it started (EraseMyQuest). {tm._quest_note(mark)}")

    if start.kind == EVENT:
        event = tm.check_name("event", start.event)
        if not d.event_defined(event) and not any(M.event_key(e.name) == M.event_key(event)
                                                  for e in d.base.events_read):
            from . import fightsignals as FS
            if M.event_key(event) not in FS.base_events(d):
                f = d.add_event(event, M.EVENT_STATES["Off"])
                said.append(f"A new event file {f.path}: \"{event}\", Off when the server starts: ACE does nothing "
                            f"with an event it has no file for.")
        before = set(d.new)
        said += tm.event_generator(d, root, n["event gen"], event, regen=0.0, end="Destroy")
        eg = min(set(d.new) - before)
        d.made_by[eg] = {"template": KEY, "role": EVENT_GEN, "group": root, "values": {"event": event}}
        seen = tm.controller(d, n["event seen"])
        tm._set(seen, GENERATION, None, [D.action(0, tm.LOCAL_SIGNAL, message=hears, delay=EVENT_WAIT)])
        said += D.add_spawn(d, eg, seen.class_id, 1)
        d.made_by[seen.class_id] = {"template": KEY, "role": EVENT_SEEN, "group": root, "values": {}}
        said.append(f"A new controller {d.label(seen.class_id)}, made by {d.label(eg)} each time \"{event}\" starts: "
                    f"{EVENT_WAIT:g} s after it is made (its Generation set) it sends \"{hears}\". It stays until the "
                    f"event stops, so the fight starts once each time the event goes on.")
    if start.kind == LEVER:
        from ..projects import LEVERS
        wcid = d.take_wcid(LEVERS)
        made = lv.make_lever(lv.SIGNAL, [hears], wcid, name=n["lever"], admin_only=False, when=_when(d),
                             lookups=d.lookups)
        d.weenies[wcid] = made.weenie
        d.new.add(wcid)
        d.made_by[wcid] = {"template": KEY, "role": LEVER_ROLE, "group": root, "values": {"signal": hears}}
        d._applied = None
        said.append(f"A new lever {wcid} {made.name}: sends \"{hears}\" when used, seen by players. Nothing makes it: "
                    f"place it on the fight's landblock, within {HEARS} m of {d.label(root)} (To place lists it).")
    return said


def _when(d):
    import datetime
    return d.when or datetime.datetime.now()


# ---- the words ----------------------------------------------------------------------------------

def head(start, values, lever_name=""):
    """The step "Starts"'s first line for a start by the gate."""
    return STEP_HEAD[start.kind].format(signal=values.get("hears") or start.signal, event=start.event,
                                        lever=lever_name or "The lever")


def top(start, values, lever_name=""):
    """The top line's "Starts"."""
    return TOP[start.kind].format(signal=values.get("hears") or start.signal, event=start.event,
                                  lever=lever_name or "the lever")


def own_landblocks(project):
    """The project's own landblock files' numbers (listed first in the window that asks), [] with none."""
    import os
    from ..landblock import landblockfiles
    from ..landblock.landblockfolder import is_landblock_name
    folder = landblockfiles.folder_of(project) if project is not None else None
    try:
        return sorted({int(f[:4], 16) for f in os.listdir(folder) if is_landblock_name(f)}) if folder else []
    except OSError:
        return []


_NAMES = None


def landblock_label(lb):
    """"0x01C9 Mite Maze", the landblock's id with its shipped name where one is known."""
    global _NAMES
    if lb is None:
        return WHERE_NONE
    if _NAMES is None:
        from .. import dungeonnames
        _NAMES = dungeonnames.Names()
    return _NAMES.label(int(lb))


def spread(rows, states, root, where=None, label=None):
    """[(wcid, words)] for each part placed in another landblock than the fight: than Where when set, else than the
    landblocks the holder (`root`) stands on; nothing when neither is known. `rows`/`states`: To place's rows for the
    fight and their states (`toplace.status`)."""
    label = label or (lambda w: str(w))
    placed = [(r, sorted({s.landblock for s in st.spots})) for r, st in zip(rows or (), states or ()) if st.done]
    if where is not None:
        home = {int(where)}
    else:
        home = {lb for r, lbs in placed if r.wcid == root for lb in lbs}
    if not home:
        return []
    there = " and ".join(landblock_label(h) for h in sorted(home))
    out = []
    for r, lbs in placed:
        off = [lb for lb in lbs if lb not in home]
        if off:
            out.append((r.wcid, OFF_WHERE.format(part=label(r.wcid), there=" and ".join(landblock_label(x) for x in off),
                                                 where=there)))
    return out
