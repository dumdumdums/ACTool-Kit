"""How a scripted fight ends and resets: piece 6 of the scripted fight rebuild. No Qt here; the widgets are `panels/encounters/fightresets.py`,
under section 4 of "From its parts" (`fightform.py`) and as the step "Resets" of "In order" (`fightorder.py`).

S: the boss's death always sends `<Fight>BossDead` and ends the fight (with No boss, the last
wave's end); the fight runs under an event, `<Fight>Running`, its file written with the fight and Off at server start,
started when a player arrives and stopped at the end, and what the fight made is removed when it stops; one thing to
place, the holder, always there, with the event's generator and the start under it; three rows, none ticked on a new
form - "if no player is left for [60] s", "if time runs out after [30] minutes" with a room message, "and [10]
minutes after the boss dies"; an early end (nobody left, time ran out) leaves the fight ready again at once, only the
boss's death waits its minutes; the reset `<Fight>Reset` is sent three times a second apart by something that does
not die; a fight saved before this piece is never mended (`read` finds nothing, and nothing here rewrites it).

**The shape written** (`build`, one step of the draft after the form's own steps; "Pit Arena", stem `PitArena`):

* **"Pit Arena"**, the waves' holder (the one thing placed, `waves.build`): its RegenerationInterval goes from 60 to
  10 s, so the event generator is back within 10 s of going (below). It keeps the start ("Pit Arena Start Gen", the
  arrival pair, unchanged: it sends `PitArenaStart` once, `PitArenaReset` arms it again), the reward if ticked, and
  gains:
* **"Pit Arena Running"**, today's "An event generator" (`templates.event_generator`, the same bytes): GeneratorEvent
  `PitArenaRunning`, RegenerationInterval 0, GeneratorEndDestructionType Destroy, the event's file written Off. The
  coordinator and every wave's generator move from the holder to it, and so does the boss's generator, which is given
  GeneratorDestructionType Destroy; under it too, each when ticked, the player check and the time limit.
* **"Pit Arena Ends"**, the ender: an unseen controller with the Taunt Controller's values (`fightchance`'s: no
  Visibility, so its room message reaches players; DefaultScale 0.01, UiHidden, Setup 0x02000D79), hearing within
  200 m. Its sets: on Generation, StopEvent `PitArenaRunning` (a landblock loaded again never finds the fight's
  event left on); on hearing `PitArenaStart` (the arrival's), StartEvent `PitArenaRunning` and, 15 s later,
  `PitArenaStart` again, which the coordinator, made by then, hears; on hearing the end (`PitArenaBossDead`, with No
  boss `PitArenaWavesDone`), StopEvent `PitArenaRunning` and, with the third row, `PitArenaReset` after its minutes,
  then twice more a second apart; with the first row, on hearing `PitArenaNobodyLeft`, `PitArenaReset` 20 s later and
  twice more; with the second, on hearing `PitArenaTimeUp`, the room message if typed, then the same.
* **"if no player is left"**: today's player check ("A player check", `templates.player_check`, the same bytes) under
  the event generator, "Pit Arena Players" and its generator: sees within 25 m, a heartbeat every 5 s, gives up after
  the seconds over 5 rounded up heartbeats, stopping `PitArenaRunning` and sending `PitArenaNobodyLeft` three times;
  its generator is given GeneratorDestructionType Destroy so its checkers go with it.
* **"if time runs out"**: "Pit Arena Time Limit", the stopgap's creature (`templates.stopgap`'s, its values) whose
  HeartBeat set waits the minutes, then stops `PitArenaRunning` and sends `PitArenaTimeUp` three times a second apart;
  and the stopgap's keep-alive holder ("Pit Arena Time Limit Keep Alive", ACE's 80007 under a holder with a Lifespan,
  the same bytes as `templates.stopgap` writes) under the event generator, so the landblock stays loaded until then.
* **"and N minutes after the boss dies"**: today's "A signal generator", "Pit Arena Lockout", under the holder,
  hearing the end and making a keep-alive holder ("Pit Arena Lockout Keep Alive", Lifespan the minutes and 60 s), so
  the landblock stays loaded until the reset.

Every part's record (`Draft.made_by`): template "ends", its role, the holder as its group; the ender's holds the
answers (`Ends`) and the names, and is what `read` reads back.

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`,
`EmoteManager.cs` under `WorldObjects/Managers/`, `EventManager.cs` under `Managers/`):

* **The event**: StartEvent and StopEvent (`EmoteManager.cs:1288-1296`) change only the state kept in memory for an
  event the server's table has (`EventManager.cs:27-40, 50-51, 79-80`); starting one already on, or stopping one
  already off, changes nothing (`:57-66, 86-95`). It is global, not the landblock's (`:18`), so it outlives a landblock
  unloading; at a restart each event is its file's state again (`:35-36`): the file says Off.
* **The event generator follows it 5 to 10 s late**: every generator is looked at every 5 s
  (`WorldObject_Tick.cs:74-76, 115-122`, `Entity/Landblock.cs:474-490`), and a change is applied only at the second look
  (`WorldObject_Generators.cs:345-361, 400-416, 438-469`); one newly made decides at its first look (`:633-650`). On
  start, with RegenerationInterval 0 it makes its rows at once (`:476-498`, `:492-493`). So the start signal cannot be
  sent with the StartEvent: the coordinator does not exist yet. The ender sends it again 15 s later.
* **On stop, Destroy reaches only its own children** (`:511-515, 538-559`, `Entity/GeneratorProfile.cs:604-615`; dead
  creatures are left, `:610`), and each child that is a generator runs its own GeneratorDestructionType
  (`WorldObject.cs:883-889`, `WorldObject_Generators.cs:527-531`): the waves' generators have Destroy already
  (`waves.build`), the boss's and the player check's are given it here, the keep-alive holder has it. No emote runs on
  being destroyed (no Death set: `GeneratorProfile.cs:604-615`). Corpses are in no row (`Creature_Death.cs:133-137`).
* **The event generator then destroys itself**: a generated generator that is not a Container, its
  InitGeneratedObjects above 0 and nothing of it left (`WorldObject_Generators.cs:564-583`, run from
  `WorldObject.cs:880-881`); the holder's row is freed and the holder makes a new one at its next regeneration
  (`WorldObject_Tick.cs:127-139`; every 10 s now), which stays disabled while the event is off. The coordinator lives
  the whole fight, so the event generator does not go before the stop.
* **Re-arming too soon**: an event started again before the event generator has seen it stop is never seen stopped,
  and nothing is removed (`WorldObject_Generators.cs:455-463`). So the reset after an early end is sent 20 s after it:
  the stop seen at 5 to 10 s, the generator gone and made again by the holder within 10 s more. That is the true
  "at once": about 20 s.
* **A signal**: a LocalSignal is heard only on the sender's own landblock, within each hearer's own radius, never by
  the sender (`EmoteManager.cs:855-862`, `Entity/Landblock.cs:986-1000`); a hearer running another set does not hear it
  and nothing is kept for later (`EmoteManager.cs:2055-2059, 1585`). The ender runs a set only on what it hears, so it
  is busy only during its own waits: the 15 s after a start, and the wait for the reset, when nothing else can come.
* **A Death set is cut off when the corpse is made**: its delayed actions are dropped once the creature is destroyed
  (`Creature_Death.cs:96-140`, `WorldObject_Tick.cs:146-165`). So the boss sends one signal on death, at once
  (today's "When it dies, send a signal"), and the ender, which does not die, sends the three resets. The delays of a
  set run one after another, each from the one before (`EmoteManager.cs:1623-1640`).
* **Generation** runs when a generator makes the weenie (`WorldObject.cs:728-729, 712-717`, `EmoteManager.cs:1934-1937`):
  the ender's StopEvent runs each time the holder makes it, which is when its landblock loads.
* **The landblock**: dormant after a minute with no player and unloaded after 5 (`Entity/Landblock.cs:114, 119,
  533-551`), unless it holds ACE's Landblock KeepAlive 80007 (`:648-651, 673-678`); unloading destroys what was made and
  clears the waiting actions (`:1131-1158`) but leaves the event as it is. A Lifespan ends a weenie at its heartbeat
  (`WorldObject_Tick.cs:105-106, 211-223`; from its creation, `WorldObject.cs:116`). So the time limit and the lockout
  keep the landblock loaded (a timer with nobody near would otherwise go at 5 minutes), and "no player left" is offered
  up to 240 s (it gives up within 5 s more, well inside the 5 minutes). With none of the rows ticked, after the boss
  dies the fight is not fought again until the landblock unloads, 5 minutes after the last player has left it
  (outdoors, the landblocks around it too: `Entity/Landblock.cs:1112-1125`).

the names; the ender as its own weenie, with the Taunt Controller's look; the
holder's 10 s; the 15 s and the 20 s; the ender hearing within 200 m;
the player check seeing within 25 m (its template's own), its seconds rounded up to heartbeats; the keep-alive's
margin of 60 s (the stopgap's), the time limit's Lifespan counting 15 s more for the start; the lockout as a signal
generator under the holder; the record read back, not the weenies. A creature's own "keeps coming" rows go with it by its
GeneratorDestructionType, which `fightchance.destroy_with` gives it.
"""
import math
from dataclasses import asdict, dataclass

from ..weenie.identity import camel
from . import draft as D
from . import model as M
from . import templates as tm

KEY = "ends"
RUNNING, ENDER, PLAYERS, CHECKER, TIMER, TIME_KEEP, LOCKOUT, LOCK_KEEP = (
    "running", "ender", "players", "players checker", "timer", "time keep alive", "lockout", "lockout keep alive")
HOLDER_REGEN = 10.0              # the holder's RegenerationInterval, so the event generator is back within 10 s
START_AFTER = 15.0               # the start signal again, after the StartEvent: the generator takes 5 to 10 s
RESET_AFTER = 20.0               # the reset after an early end: the stop seen, the generator made again
HEARS = tm.COUNT_HEARS           # the ender's HearLocalSignalsRadius: 200, his counting controller's
SIGHT = 25.0                     # the player check's "Sees players within": its template's own
BEAT = 5.0                       # the player check's heartbeat
MARGIN = 60.0                    # a keep-alive's Lifespan past its wait: the stopgap's margin
LEAST_GONE, MOST_GONE = 30, 240  # "no player left": seconds offered (under the landblock's 5 minutes)
MOST_MINUTES = 600

# what the screen says
SECTION = "It also ends, and resets"
GONE_ROW = ("if no player is left for", "s")
TIME_ROW = ("if time runs out after", "minutes, saying")
AFTER_ROW = ("and", "minutes after {what}")
AFTER_BOSS, AFTER_WAVES = "the boss dies", "the last wave"
AFTER_COUNT, AFTER_ALL = "the count is reached", "all of these are dead"      # the fight ends on a count / on several bosses
SAYS_HINT = "a room message (optional)"
GONE_TIP = ("A player check under the fight's generator: within {sight:g} m, a heartbeat every {beat:g} s. It stops the "
            "fight {lo:g} to {hi:g} s after the last player is seen there.")
TIME_TIP = ("It stops the fight this long after it starts (up to 15 s more); the landblock is kept loaded until then. "
            "The message is shown to the players near.")
AFTER_TIP = "The fight can be fought again this long after it ends; the landblock is kept loaded until then."
STARTS_LINE = ("It runs under its event {event}: wave 1's signal goes 15 s after a player arrives, while the fight's "
               "generator takes its 5 to 10 s to see the event start. When it ends, everything it made is removed.")
EARLY_LINE = ("Ended early, it is ready again about 20 s later, not at once: ACE's event generator needs up to 10 s to see "
              "its event stop, and a fight started sooner would never be removed.")
AFTER_LINE = "After {what} it is ready again {n:g} minute{s} later."
ONCE_LINE = ("After {what} it is not fought again until its landblock unloads: 5 minutes after the last player has left "
             "it (outdoors, the landblocks around it too).")
STEP_TITLE = "Resets"
READY_AFTER = "ready {n:g} min after {what}"
READY_ONCE = "runs once"
ENDS_GONE = "nobody left {n:g} s"
ENDS_TIME = "{n:g} min at most"


@dataclass
class Ends:
    """The three rows."""
    gone: bool = False
    gone_seconds: int = 60
    time: bool = False
    time_minutes: int = 30
    time_says: str = ""
    after: bool = False
    after_minutes: int = 10


def check(e):
    if not LEAST_GONE <= int(e.gone_seconds) <= MOST_GONE:
        raise ValueError(f"\"No player left\" is {LEAST_GONE} to {MOST_GONE} s: past that the landblock unloads first.")
    for n, what in ((e.time_minutes, "The time limit"), (e.after_minutes, "The minutes after the end")):
        if not 1 <= int(n) <= MOST_MINUTES:
            raise ValueError(f"{what} is 1 to {MOST_MINUTES} minutes.")


def names(name):
    """Every name piece 6 gives, from the fight's own."""
    name = str(name or "").strip()
    s = camel(name)
    return {"running gen": f"{name} Running", "ender": f"{name} Ends", "players": f"{name} Players",
            "timer": f"{name} Time Limit", "lockout": f"{name} Lockout",
            "event": f"{s}Running", "nobody": f"{s}NobodyLeft", "seen": f"{s}PlayersSeen", "time up": f"{s}TimeUp"}


def beats(seconds):
    return max(1, int(math.ceil(float(seconds) / BEAT - 1e-9)))


def gone_range(seconds):
    """(least, most) seconds after the last player is seen that the player check gives up: beats to beats + 1."""
    k = beats(seconds)
    return k * BEAT, (k + 1) * BEAT


def what_is(boss):
    """What the fight's end waits for, in the words after "minutes after": `boss` is a bool (the boss's death, or the
    last wave) or already these words (`what_of`, `fightparts.after_words`)."""
    if isinstance(boss, str):
        return boss
    return AFTER_BOSS if boss else AFTER_WAVES


def lines(e, boss=True, event=""):
    """The truthful words under the rows: when it starts, when it is ready again."""
    what = what_is(boss)
    out = [STARTS_LINE.format(event=event or "<Fight>Running")]
    if e.gone or e.time:
        out.append(EARLY_LINE)
    if e.after:
        out.append(AFTER_LINE.format(what=what, n=e.after_minutes, s="" if e.after_minutes == 1 else "s"))
    else:
        out.append(ONCE_LINE.format(what=what))
    return out


def step_words(e, boss=True):
    """(head, when) of the step "Resets"."""
    what = what_is(boss)
    head = READY_AFTER.format(n=e.after_minutes, what=what) if e.after else READY_ONCE
    when = " \u00b7 ".join(([ENDS_GONE.format(n=e.gone_seconds)] if e.gone else [])
                           + ([ENDS_TIME.format(n=e.time_minutes)] if e.time else []))
    return head, (f"ends early: {when}" if when else "")


# ---- reading ------------------------------------------------------------------------------------

def parts(made, root):
    """{role: wcid} of this fight's piece 6 parts (its records), empty for a fight made before."""
    out = {}
    for w, r in (made or {}).items():
        if isinstance(r, dict) and r.get("template") == KEY and r.get("group") == root and r.get("role"):
            out.setdefault(r["role"], w)
    return out


def read(made, root):
    """The `Ends` of a fight made with this piece, from its ender's record; None for one made before (never mended)."""
    p = parts(made, root)
    if ENDER not in p or RUNNING not in p:
        return None
    v = (made[p[ENDER]].get("values") or {})
    known = Ends.__dataclass_fields__
    e = Ends(**{k: x for k, x in v.items() if k in known})
    e.gone, e.time, e.after = PLAYERS in p and e.gone, TIMER in p and e.time, LOCKOUT in p and e.after
    return e


def boss_of(made, root):
    p = parts(made, root)
    return bool(((made or {}).get(p.get(ENDER)) or {}).get("values", {}).get("boss", True))


def what_of(made, root):
    """What this fight's end waits for, in the words of `what_is`, from its records alone: a count's `end` (piece 8's
    controller), else the bosses' counter (`fightall`, record piece "all"), else the boss's death or the last wave
    (`boss_of`). Written nowhere: the SQL is the same."""
    for r in (made or {}).values():
        if isinstance(r, dict) and r.get("template") == "count" and r.get("group") == root \
                and (r.get("values") or {}).get("end"):
            return AFTER_COUNT
    for r in (made or {}).values():
        if isinstance(r, dict) and r.get("piece") == "all" and r.get("fight") == root:
            return AFTER_ALL
    return what_is(boss_of(made, root))


def holder_of(made, root):
    """What a fight's controllers and generators hang under: its event generator for a fight made with this piece,
    else the holder (piece 5's `fightchance.Ctx.holder`)."""
    return parts(made, root).get(RUNNING, root)


def wcids(enc, made, root):
    """Every weenie of the tree piece 6 accounts for: its parts and what they make (a checker, ACE's 80007)."""
    p = parts(made, root)
    out = set(v for k, v in p.items())
    stack = [v for k, v in p.items() if k != RUNNING]
    while stack:
        w = stack.pop()
        part = enc.part(w) if enc is not None else None
        for s in (part.spawns if part is not None else ()):
            if s.wcid is not None and not s.treasure and s.wcid not in out:
                out.add(s.wcid)
                stack.append(s.wcid)
    return out


# ---- writing ------------------------------------------------------------------------------------

def unseen_controller(d, name):
    """The Taunt Controller's weenie (`fightchance.make_controller`'s values) under another name, no rows, no sets."""
    bools = [b for b in tm.CHECK_GEN_BOOLS if b[0] != "Visibility"] + [("UiHidden", True)]
    w = tm._creature(d, name,
                     tm._BOTH_INTS + [("CreatureType", 31), ("Mass", 120), ("Level", 15), ("ShowableOnRadar", 0),
                                      ("PlayerKillerStatus", 16)],
                     bools, tm._BOTH_FLOATS + [("HeartbeatInterval", 5.0), ("DefaultScale", 0.01)],
                     tm.CHECK_GEN_SKILLS, [b[0] for b in tm._BODY], True)
    D.set_prop(w, D.DID, tm._PD["Setup"], 0x02000D79)
    tm.hear(d, w, HEARS, new=True)
    return w


def keep_alive(d, name, seconds):
    """The stopgap's keep-alive holder (`templates.stopgap`, the same bytes): ACE's 80007 at its own spot, the
    holder destroyed after `seconds` (Lifespan) and the 80007 with it."""
    holder = tm.new_generator(d, f"{name} Keep Alive", True, tm.HOLDER_REGEN)
    D.set_prop(holder, D.INT, tm.DESTROY_TYPE, tm.DESTRUCT["Destroy"])
    D.set_prop(holder, D.INT, tm.LIFESPAN, int(round(seconds)))
    D.add_spawn(d, holder.class_id, tm.KEEP_ALIVE, 1)
    return holder


def timer(d, name, seconds, event, send):
    """The stopgap's creature (`templates.stopgap`'s values, not its Template) whose HeartBeat set waits `seconds`,
    stops `event` and sends `send` three times a second apart."""
    w = tm._creature(d, name, tm._BOTH_INTS + [("CreatureType", 31), ("Mass", 120), ("Level", 15),
                                               ("ShowableOnRadar", 0), ("PlayerKillerStatus", 16)],
                     tm.CHECK_GEN_BOOLS, tm._BOTH_FLOATS + [("HeartbeatInterval", 5)], tm.CHECK_GEN_SKILLS,
                     [b[0] for b in tm._BODY], True, kind=tm.GENERATORS)
    for n, v in tm.CHECK_STRINGS:
        D.set_prop(w, D.STRING, tm._PS[n], v)
    tm._set(w, tm.HEARTBEAT, None, [D.action(0, tm.STOP_EVENT, delay=float(seconds), message=event)] + _three(send, 0),
            tm.NON_COMBAT, tm.READY)
    return w


def _three(signal, first):
    return [D.action(0, tm.LOCAL_SIGNAL, message=signal, delay=float(first) if i == 0 else 1.0) for i in range(3)]


def ender_sets(w, v, e):
    """The ender's sets, written afresh from the names (`v`) and the rows (`e`)."""
    sets = []

    def add(category, quest, actions):
        es = D.emote_set(w, category, quest)
        es.actions = [dict(a, order=i) for i, a in enumerate(actions)]
        sets.append(es)
    add(GENERATION, None, [D.action(0, tm.STOP_EVENT, message=v["event"])])
    add(tm.RECEIVE, v["start"], [D.action(0, tm.START_EVENT, message=v["event"]),
                                 D.action(0, tm.LOCAL_SIGNAL, message=v["start"], delay=START_AFTER)])
    add(tm.RECEIVE, v["done"], [D.action(0, tm.STOP_EVENT, message=v["event"])]
        + (_three(v["reset"], e.after_minutes * 60.0) if e.after else []))
    if e.gone:
        add(tm.RECEIVE, v["nobody"], _three(v["reset"], RESET_AFTER))
    if e.time:
        says = str(e.time_says or "").strip()
        add(tm.RECEIVE, v["time up"], ([D.action(0, tm.LOCAL_BROADCAST, message=says)] if says else [])
            + _three(v["reset"], RESET_AFTER))
    w.emotes = sets


GENERATION = tm._CAT["Generation"]


def _record(d, wcid, role, root, values=None):
    d.made_by[wcid] = {"template": KEY, "role": role, "group": root, "values": dict(values or {})}


def _row_of(d, parent, wcid):
    return next((i for i, r in enumerate(d.peek(parent).rows(D.GENERATOR)) if r.get("weenie_Class_Id") == wcid), None)


def _move(d, frm, to, wcid):
    i = _row_of(d, frm, wcid)
    if i is None:
        return []
    D.remove_spawn(d, frm, i)
    return D.add_spawn(d, to, wcid, 1)


def _take_out(d, parent, wcid):
    i = _row_of(d, parent, wcid)
    return D.remove_node(d, parent, "spawn", i, wcid) if i is not None else []


def set_beats(d, gen, k):
    """The player check's give-up count changed in place: the heartbeats with no player before it gives up, written
    as `templates.player_check` writes them (the count's quest "Timer@K-100" and InqMyQuestSolves' min)."""
    w = d.weenie(gen)
    timer_q = f"{tm.TIMER}@{k}-{tm.TIMER_MAX}"
    for es in w.emotes:
        q = es.fields.get("quest") or ""
        if q.startswith(f"{tm.TIMER}@"):
            es.fields["quest"] = timer_q
        for a in es.actions:
            if a.get("type") == tm.INQ_MY_SOLVES and str(a.get("message") or "").startswith(f"{tm.TIMER}@"):
                a["message"], a["min"] = timer_q, int(k)
    d._applied = None
    return [f"{d.label(gen)}: it gives up after {k} heartbeats with no player now."]


def _lifespan(d, wcid, seconds):
    D.set_prop(d.weenie(wcid), D.INT, tm.LIFESPAN, int(round(seconds)))
    return [f"{d.label(wcid)}: Lifespan {int(round(seconds))} s now."]


def build(d, root, boss_gen, ends, done=""):
    """The shape (module docstring), written over the fight the form's steps made: one step of the draft. `boss_gen`:
    the boss's generator, None with No boss; `done`: the end's signal when it is not the boss's death or the waves'
    (a count reached, `fightcount.py`)."""
    check(ends)
    rec = d.made_by.get(root) or {}
    if rec.get("template") != "waves" or rec.get("role") != "holder":
        raise ValueError(f"{d.label(root)} is not a fight's waves holder.")
    if parts(d.made_by, root):
        raise ValueError(f"{d.label(root)} already ends and resets.")
    wv = rec.get("values") or {}
    name = wv.get("name") or d.name_of(root)
    n = names(name)
    stem = camel(name)
    holder = d.weenie(root)
    under = [r.get("weenie_Class_Id") for r in holder.rows(D.GENERATOR)]
    arrival = next((w for w in under if (d.made_by.get(w) or {}).get("template") == "arrival"), None)
    reset = ((d.made_by.get(arrival) or {}).get("values") or {}).get("off_signal") or f"{stem}Reset"
    boss = boss_gen is not None
    v = {"name": name, "event": n["event"], "start": wv.get("start_signal") or f"{stem}Start", "reset": reset,
         "done": done or (f"{stem}BossDead" if boss else (wv.get("finished_signal") or f"{stem}WavesDone")),
         "nobody": n["nobody"], "seen": n["seen"], "time up": n["time up"], "boss": boss}
    said = []
    before = set(d.new)
    said += tm.event_generator(d, root, n["running gen"], n["event"], regen=0.0, end="Destroy", event_file=True)
    eg = min(set(d.new) - before)
    _record(d, eg, RUNNING, root, {"name": name})
    group = rec.get("group", root)
    moved = [w for w in under if (d.made_by.get(w) or {}).get("template") == "waves"
             and (d.made_by.get(w) or {}).get("group") == group and w != root]
    if boss:
        moved.append(boss_gen)
        D.set_prop(d.weenie(boss_gen), D.INT, tm.DESTROY_TYPE, tm.DESTRUCT["Destroy"])
    for w in moved:
        _move(d, root, eg, w)
    said.append(f"The coordinator, the waves' generators{' and the boss' + chr(39) + 's generator' if boss else ''} "
                f"now hang under {d.label(eg)}: when \"{n['event']}\" stops, everything they made is removed"
                + (" (the boss's generator given GeneratorDestructionType Destroy)." if boss else "."))
    old = D.get_prop(holder, D.FLOAT, tm._PF["RegenerationInterval"])
    D.set_prop(holder, D.FLOAT, tm._PF["RegenerationInterval"], HOLDER_REGEN)
    said.append(f"{d.label(root)}: RegenerationInterval {old or 0:g} -> {HOLDER_REGEN:g}, so {d.label(eg)} is made "
                f"again within {HOLDER_REGEN:g} s of going.")
    ender = unseen_controller(d, n["ender"])
    said += D.add_spawn(d, root, ender.class_id, 1)
    _record(d, ender.class_id, ENDER, root, dict(v, **asdict(Ends())))
    said += _put(d, root, Ends(), ends)
    return said


def put(d, root, ends):
    """The rows changed on "In order": the parts added, taken out or their numbers changed, the ender written afresh.
    One step of the draft."""
    check(ends)
    have = read(d.made_by, root)
    if have is None:
        raise ValueError(f"{d.label(root)} was made before fights ended and reset: make it again to get them.")
    return _put(d, root, have, ends)


def _put(d, root, have, e):
    p = parts(d.made_by, root)
    eg, ender = p[RUNNING], p[ENDER]
    v = dict(d.made_by[ender]["values"])
    name = v["name"]
    n = names(name)
    said = []
    # the player check: added or taken out with its tick; its seconds changed in place (its heartbeats' count)
    if have.gone and not e.gone:
        said += _take_out(d, eg, p[PLAYERS])
        for role in (PLAYERS, CHECKER):
            d.made_by.pop(p.get(role), None)
    elif e.gone and not have.gone:
        before = set(d.new)
        said += tm.player_check(d, eg, n["players"], v["seen"], v["nobody"], SIGHT, beats(e.gone_seconds), BEAT,
                                (v["event"],), True)
        new = sorted(set(d.new) - before)
        gen = next(w for w in new if d.peek(w).rows(D.GENERATOR))
        D.set_prop(d.weenie(gen), D.INT, tm.DESTROY_TYPE, tm.DESTRUCT["Destroy"])
        _record(d, gen, PLAYERS, root)
        for w in new:
            if w != gen:
                _record(d, w, CHECKER, root)
        said.append(f"{d.label(gen)}: GeneratorDestructionType Destroy, so its checkers go with it.")
    elif e.gone and have.gone_seconds != e.gone_seconds:
        said += set_beats(d, p[PLAYERS], beats(e.gone_seconds))
    # the time limit
    secs = e.time_minutes * 60.0
    if have.time and not e.time:
        for role in (TIMER, TIME_KEEP):
            if role in p:
                said += _take_out(d, eg, p[role])
                d.made_by.pop(p[role], None)
    elif e.time and not have.time:
        t = timer(d, n["timer"], secs, v["event"], v["time up"])
        said += D.add_spawn(d, eg, t.class_id, 1)
        _record(d, t.class_id, TIMER, root)
        k = keep_alive(d, n["timer"], secs + START_AFTER + MARGIN)
        said += D.add_spawn(d, eg, k.class_id, 1)
        _record(d, k.class_id, TIME_KEEP, root)
        said.append(f"{d.label(t.class_id)}: {e.time_minutes:g} minutes after it appears it stops \"{v['event']}\" "
                    f"and sends \"{v['time up']}\" three times; {d.label(k.class_id)} keeps the landblock loaded until "
                    f"then.")
    elif e.time and have.time_minutes != e.time_minutes:
        t = d.weenie(p[TIMER])
        for es in D.sets_for(t, tm.HEARTBEAT, None):
            first = min(es.actions, key=lambda a: a.get("order") or 0)
            first["delay"] = secs
        said.append(f"{d.label(p[TIMER])}: it waits {e.time_minutes:g} minutes now.")
        if TIME_KEEP in p:
            said += _lifespan(d, p[TIME_KEEP], secs + START_AFTER + MARGIN)
    # the lockout
    if have.after and not e.after:
        said += _take_out(d, root, p[LOCKOUT])
        for role in (LOCKOUT, LOCK_KEEP):
            d.made_by.pop(p.get(role), None)
    elif e.after and not have.after:
        before = set(d.new)
        said += tm.signal_generator(d, root, n["lockout"], v["done"])
        gen = min(set(d.new) - before)
        _record(d, gen, LOCKOUT, root)
        k = keep_alive(d, n["lockout"], e.after_minutes * 60.0 + MARGIN)
        said += D.add_spawn(d, gen, k.class_id, 1)
        _record(d, k.class_id, LOCK_KEEP, root)
    elif e.after and have.after_minutes != e.after_minutes and LOCK_KEEP in p:
        said += _lifespan(d, p[LOCK_KEEP], e.after_minutes * 60.0 + MARGIN)
    ender_sets(d.weenie(ender), v, e)
    d.made_by[ender]["values"] = dict(v, **asdict(e))
    d._applied = None
    what = "the boss dies" if v.get("boss", True) else "the last wave is dead"
    said.append(f"{d.label(ender)}: when a player arrives it starts \"{v['event']}\" and sends \"{v['start']}\" "
                f"{START_AFTER:g} s later; when {what} it stops the event"
                + (f" and sends \"{v['reset']}\" {e.after_minutes:g} minutes later, three times" if e.after else "")
                + (f"; on \"{v['nobody']}\"" if e.gone else "") + (f"{' and' if e.gone else '; on'} \"{v['time up']}\""
                                                                    if e.time else "")
                + (f" it sends \"{v['reset']}\" {RESET_AFTER:g} s later, three times" if e.gone or e.time else "")
                + ". On being made (its landblock loading) it stops the event.")
    return said
