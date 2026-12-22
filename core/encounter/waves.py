"""Waves with a coordinator: the encounter builder's template after ACE-World's
own Colosseum, and the rule that keeps its creatures reporting to it.

Read in
ACE-World-16PY-Patches (`9 WeenieDefaults`): 71701 Colo Room Coordinator, the
wave generators that hear its signals (71546 Colo Arena Linkable Wave 1 A
Generator: on hearing "SpawnWave1A", `Delay 5, Generate`), and the creatures
they make (35133 Gotrok Juggernaut: `Generation: LocalSignal ColoCritterSpawned`,
`Death: LocalSignal ColoCritterKilled`). Its design, kept here:

* a **coordinator** (a Creature controller) hears a start signal and sends wave
  1's own signal; **each wave has its own generator** that hears only its own
  signal; **every creature tells the coordinator when it spawns and when it
  dies**; the coordinator keeps a running count and, when it is back at zero,
  adds one to "waves passed" and sends the next wave's signal; after the last
  wave it sends a finished signal; a self-destruct signal deletes every wave
  generator (and what it made) and the coordinator.

What ACE does with each piece (ACEmulator/ACE @ 212e05e; paths under
`Source/ACE.Server/`; `EmoteManager.cs` is under `WorldObjects/Managers/`,
`QuestManager.cs` under `Managers/`):

* **A creature's Generation set runs when its generator makes it.** A generator
  row sets the object's `Generator` as it spawns it (`Entity/GeneratorProfile.cs:278-281`);
  entering the world, an object with a generator runs `OnGeneration`
  (`WorldObjects/WorldObject.cs:718-731, 711-716`), which runs its Generation (9)
  emote set (`EmoteManager.cs:1933-1936`). An object placed by hand (a landblock
  instance) has no generator and never runs it. So the creatures under a wave
  must carry the two reports themselves: **the template adds them to each
  creature placed under a wave** - `Generation: LocalSignal <Name>Spawned` and
  `Death: LocalSignal <Name>Killed` (the Death set runs as it dies,
  `WorldObjects/Creature_Death.cs:123`).
* **Signals are heard at once, in the same call.** `EmitSignal` runs every
  hearer's set while the sender's is still running (`Entity/Landblock.cs:985-999`),
  and a weenie already running a set starts no other (`EmoteManager.cs:1580-1584`,
  `IsBusy`): a creature made while the coordinator is still in the set that sent
  the wave's signal would report to a busy coordinator, and the report would be
  lost. A set with no delay runs to its end at once (`EmoteManager.cs:1603-1640`);
  an action with a delay is run later from an action chain (`:1621-1634`). So a
  wave generator waits before it generates, as the Colosseum's do (Delay 5): the
  "Seconds before a wave appears" question, 5 to begin with. A scripted fight gives each
  wave seconds of its own (`delays`, kept on that wave's record when they differ:
  `wave_delay`; `fightwaves.py` says why they stay on the wave generator).
* **The count.** The *My* quest emotes act on the coordinator itself
  (`EmoteManager.cs:1860-1880`). SetMyQuestCompletions (86) with amount 0 sets the
  count to 0, making it (`QuestManager.cs:220-262`: with no quest-table row the
  limit is 0, so any number given is made at most 0); DecrementMyQuest (84) takes
  `amount` (1) off a count that exists, below zero too (`EmoteManager.cs:303-311`,
  `QuestManager.cs:376-400`); StampMyQuest (81) adds one (`QuestManager.cs:172-215,
  484-488`; with no quest-table row there is no limit, `:283-296`). So each creature
  made takes one off and each killed adds one back, and the count is 0 again when
  every creature made has died. InqMyQuestSolves (82) compares it with the
  action's `min` and `max` (`QuestManager.cs:507-522`) and runs the QuestSuccess
  or QuestFailure set named for the whole message, `@` comment and all
  (`EmoteManager.cs:666-677`), nested, so never lost to a busy set (`:1584`).
* **When a wave is over.** The coordinator's HeartBeat (5) set runs every
  HeartbeatInterval (float 1, 5 seconds here; `WorldObject_Tick.cs:40-66`,
  `Creature_Tick.cs:14-35`). As the Colosseum's, it asks three things in turn:
  whether a creature of this wave has died at all ("<Name>InProgress", stamped
  on every death: InqMyQuest succeeds when it is stamped and cannot be solved
  now, `EmoteManager.cs:620-634`, which with no quest-table row is always,
  `QuestManager.cs:266-276, 333-339`), whether the count is 0, and whether it
  was 0 at the heartbeat before too ("<Name>Armed": a wave is passed only after
  two heartbeats at 0 in a row, as the Colosseum waits, so a creature made a
  moment late is not missed). Then it stamps "<Name>Passed", clears the two
  marks and asks how many waves are passed, from the last wave down
  (InqMyQuestSolves, `min` = `max`): the last sends the finished signal, any
  other the next wave's signal. EraseMyQuest (83) clears a mark
  (`QuestManager.cs:407-430`).
* **Starting again.** The start signal sets the count to 0 and clears every
  mark, "waves passed" too, so a start heard again runs from wave 1. (The
  Colosseum relies on rows in ACE-World's quest table, `8 QuestDefDB/ColoWavesPassed.sql`
  with a solve limit of 4; these names must have no row in the server's quest
  table, or its limit and timer would change the counting: the template says so.)
* **Self-destruct.** DeleteSelf (77) on hearing it; a wave generator's
  GeneratorDestructionType Destroy removes what it made that is still alive
  (`WorldObject.cs:882-888`, `WorldObject_Generators.cs:527-556`). The holder
  that makes the coordinator and the waves makes them again at its next
  regeneration (60 seconds), ready for another start.

**Keeping the creatures reporting** (`sync`, run by `Draft.apply` after every
step, as part of that step and its Undo). The draft remembers which weenies this
template made and what each is (`Draft.made_by`: the holder, the coordinator
with its two report signals, and each wave); after any step - a creature added
under a wave with "+ Add", a copy of ACE's own made, a box removed, a saved
encounter made again - every creature that a wave's generator rows make (a wave's further groups' generators too, role
"group k B", `fightgroups.py`) is given
the two reports where it lacks them, and a creature that no wave makes any more,
and that was given them here, has them taken out again. A creature under a wave
must be the project's own (a file in its folders, a copy, or the draft's): ACE's
own cannot be given the reports, and adding one under a wave is refused, saying
so. The reports are added to the project's weenies only, never to ACE's.
"""
from ..counting import counted
from ..propmeta import ENUMS
from ..weenie.identity import camel
from . import draft as D
from . import model as M

_ET, _CAT = ENUMS["EmoteType"], ENUMS["EmoteCategory"]
GENERATION = _CAT["Generation"]                          # 9
HEARTBEAT = _CAT["HeartBeat"]                            # 5
DEATH = _CAT["Death"]                                    # 3
RECEIVE = _CAT["ReceiveLocalSignal"]                     # 37
QUEST_SUCCESS, QUEST_FAILURE = _CAT["QuestSuccess"], _CAT["QuestFailure"]     # 12, 13
LOCAL_SIGNAL = _ET["LocalSignal"]                        # 88
GENERATE = _ET["Generate"]                               # 72
DELETE_SELF = _ET["DeleteSelf"]                          # 77
INQ_MY = _ET["InqMyQuest"]                               # 80
STAMP_MY = _ET["StampMyQuest"]                           # 81
INQ_MY_SOLVES = _ET["InqMyQuestSolves"]                  # 82
ERASE_MY = _ET["EraseMyQuest"]                           # 83
DECREMENT_MY = _ET["DecrementMyQuest"]                   # 84
SET_MY_COMPLETIONS = _ET["SetMyQuestCompletions"]        # 86
KEY = "waves"
HOLDER, COORDINATOR, WAVE = "holder", "coordinator", "wave"
GROUP = "group"                                          # a wave's further group's generator: "group 1 B" (`fightgroups.py`)
MOST_WAVES = 20
DELAY = 5.0                                              # the Colosseum's wave generators' Delay
BEAT = 5.0                                               # the Colosseum's coordinator's HeartbeatInterval
RADIUS = 40
HOLDER_REGEN = 60.0


def signals(stem, waves):
    """The names the template makes from the encounter's name (CamelCase)."""
    return {"waves": [f"{stem}Wave{k}" for k in range(1, int(waves) + 1)],
            "spawned": f"{stem}Spawned", "killed": f"{stem}Killed",
            "count": f"{stem}Count", "progress": f"{stem}InProgress", "armed": f"{stem}Armed",
            "passed": f"{stem}Passed"}


def _act(etype, **cols):
    return D.action(0, etype, **cols)


def _set(w, category, quest, actions):
    es = D.emote_set(w, category, quest)
    es.actions = [dict(a, order=i) for i, a in enumerate(actions)]
    w.emotes.append(es)


def timeline(waves, delay, beat, start, finished, delays=None):
    """The timeline put in the status tooltip: when each thing happens. `delays`: each wave's own seconds (a
    scripted fight's, `fightwaves.py`), else `delay` for every wave."""
    each = list(delays) if delays else [delay] * waves
    lines = [f"0 s: \"{start}\" heard - the count is set to 0 and wave 1's signal is sent.",
             f"{each[0]:g} s: wave 1 appears."]
    for k in range(2, waves + 1):
        lines.append(f"wave {k - 1}'s last creature killed, then {beat:g}-{2 * beat:g} s (two heartbeats at 0): "
                     f"wave {k}'s signal; {each[k - 1]:g} s later wave {k} appears.")
    lines.append(f"wave {waves}'s last creature killed, then {beat:g}-{2 * beat:g} s: \"{finished}\" is sent.")
    return lines


def wave_generator(d, name, k, wave_sig, delay, radius, destruct=""):
    """Wave `k`'s generator, as the template makes it (and "+ wave" on a fight already made, `fightwaves.py`):
    nothing made by itself, Destroy, hearing its own signal and making its creatures `delay` seconds later."""
    from . import templates as tm
    g = tm.new_generator(d, f"{name} Wave {k}", False, 0)
    D.set_prop(g, D.INT, M.INIT_GENERATED, 0)
    D.set_prop(g, D.INT, M.MAX_GENERATED, 0)
    D.set_prop(g, D.INT, tm.DESTROY_TYPE, tm.DESTRUCT["Destroy"])
    tm.hear(d, g, radius, new=True)
    _set(g, RECEIVE, wave_sig, [_act(GENERATE, delay=delay)])
    if destruct:
        _set(g, RECEIVE, destruct, [_act(DELETE_SELF)])
    return g


def ask_passed(passed, k):
    """The coordinator's question "are `k` waves passed?" (InqMyQuestSolves, `min` = `max`)."""
    return _act(INQ_MY_SOLVES, message=f"{passed}@{k}-{k}", min=k, max=k)


def build(d, at, name, waves=3, start_signal="", finished_signal="", destruct_signal="", delay=DELAY,
          radius=RADIUS, delays=None):
    """The template (module docstring): a holder generator, under `at` or as the
    tree's first node, making a coordinator and one generator per wave. `delays`:
    each wave's own seconds (a scripted fight's, `fightwaves.py`), else `delay` for
    every wave; a wave whose seconds differ from `delay` keeps them on its record."""
    from . import templates as tm
    name = str(name or "").strip()
    if not name:
        raise ValueError("Give the waves a name.")
    stem = camel(name)
    if not stem:
        raise ValueError("The name needs letters or digits: the signals are made from it.")
    waves = int(waves)
    if not 1 <= waves <= MOST_WAVES:
        raise ValueError(f"Waves with a coordinator has 1 to {MOST_WAVES} waves.")
    start = tm.check_name("signal", start_signal)
    finished = tm.check_name("signal", finished_signal)
    destruct = tm.check_name("signal", destruct_signal) if str(destruct_signal or "").strip() else ""
    delay, radius = float(delay), int(radius)
    each = [float(x) for x in delays] if delays else [delay] * waves
    if len(each) != waves:
        raise ValueError(f"{waves} waves need {waves} wave seconds, not {len(each)}.")
    if delay < 0 or min(each) < 0:
        raise ValueError("The seconds before a wave appears cannot be below 0.")
    if radius < 1:
        raise ValueError("Hears within must be at least 1.")
    sig = signals(stem, waves)
    named = [start, finished] + ([destruct] if destruct else [])
    made = sig["waves"] + [sig["spawned"], sig["killed"]]
    keys = [M.signal_key(s) for s in named + made]
    if len(set(keys)) != len(keys):
        raise ValueError(f"The start, finished and self-destruct signals must differ from each other and from "
                         f"the ones made from the name ({', '.join(made)}).")

    holder = tm.new_generator(d, name, True, HOLDER_REGEN)
    coord = tm.controller(d, f"{name} Coordinator")
    D.set_prop(coord, D.FLOAT, tm._PF["HeartbeatInterval"], BEAT)
    tm.hear(d, coord, radius)
    gens = []
    for k, wave_sig in enumerate(sig["waves"], 1):
        gens.append(wave_generator(d, name, k, wave_sig, each[k - 1], radius, destruct))

    count, progress, armed, passed = sig["count"], sig["progress"], sig["armed"], sig["passed"]
    _set(coord, RECEIVE, start, [_act(SET_MY_COMPLETIONS, message=count, amount=0),
                                 _act(ERASE_MY, message=progress), _act(ERASE_MY, message=armed),
                                 _act(ERASE_MY, message=passed),
                                 _act(LOCAL_SIGNAL, message=sig["waves"][0])])
    _set(coord, RECEIVE, sig["spawned"], [_act(DECREMENT_MY, message=count, amount=1)])
    _set(coord, RECEIVE, sig["killed"], [_act(STAMP_MY, message=count), _act(STAMP_MY, message=progress)])
    if destruct:
        _set(coord, RECEIVE, destruct, [_act(DELETE_SELF)])
    zero = f"{count}@0-0"
    _set(coord, HEARTBEAT, None, [_act(INQ_MY, message=progress)])
    _set(coord, QUEST_SUCCESS, progress, [_act(INQ_MY_SOLVES, message=zero, min=0, max=0)])
    _set(coord, QUEST_SUCCESS, zero, [_act(INQ_MY, message=armed)])
    _set(coord, QUEST_FAILURE, zero, [_act(ERASE_MY, message=armed)])

    def ask(k):
        return ask_passed(passed, k)
    _set(coord, QUEST_SUCCESS, armed, [_act(STAMP_MY, message=passed), _act(ERASE_MY, message=progress),
                                       _act(ERASE_MY, message=armed), ask(waves)])
    _set(coord, QUEST_FAILURE, armed, [_act(STAMP_MY, message=armed)])
    for k in range(waves, 0, -1):
        then = finished if k == waves else sig["waves"][k]
        _set(coord, QUEST_SUCCESS, f"{passed}@{k}-{k}", [_act(LOCAL_SIGNAL, message=then)])
        if k > 1:
            _set(coord, QUEST_FAILURE, f"{passed}@{k}-{k}", [ask(k - 1)])

    said = [f"A new generator {d.label(holder.class_id)} holds the waves: as soon as it is in the world it makes "
            f"the coordinator and the {counted(waves, 'wave generator')}, and makes again any that are gone every "
            f"{HOLDER_REGEN:g} seconds."]
    for w in [coord] + gens:
        said += D.add_spawn(d, holder.class_id, w.class_id, 1)
    said.append(f"The coordinator {d.label(coord.class_id)}: a Creature nobody sees or can attack. On hearing "
                f"\"{start}\" within {radius} of it, it sets its count to 0 and sends \"{sig['waves'][0]}\".")
    for k, g in enumerate(gens, 1):
        if k == 1:
            when = f"on \"{start}\""
        else:
            when = f"when every creature of wave {k - 1} is dead"
        said.append(f"Wave {k}: {when} the coordinator sends \"{sig['waves'][k - 1]}\", and "
                    f"{d.label(g.class_id)} makes its creatures {each[k - 1]:g} seconds later.")
    said.append(f"After wave {waves}: when its last creature is dead the coordinator sends \"{finished}\".")
    said.append(f"Add the creatures of each wave under its generator with \"+ Add\": each is given "
                f"\"Generation: LocalSignal {sig['spawned']}\" and \"Death: LocalSignal {sig['killed']}\" so the "
                f"coordinator can count them, and loses them again when no wave makes it any more. It must be the "
                f"project's own (a copy of a Base ACE weenie, not the Base ACE weenie as it is), and stay within {radius} of the "
                f"coordinator, or its report is not heard and the wave never ends.")
    if destruct:
        said.append(f"On \"{destruct}\" every wave generator deletes itself and what it made, and the coordinator "
                    f"deletes itself; the holder makes them again {HOLDER_REGEN:g} seconds later.")
    else:
        said.append("No self-destruct signal: the coordinator and the waves stay until their landblock unloads.")
    said.append(f"The marks \"{count}\", \"{progress}\", \"{armed}\" and \"{passed}\" are in the coordinator's "
                f"memory only and must not be quests in the server's quest table.")
    said.append("Timeline: " + " ".join(timeline(waves, delay, BEAT, start, finished, each)))

    values = {"name": name, "waves": waves, "start_signal": start, "finished_signal": finished,
              "destruct_signal": destruct, "delay": delay, "radius": radius}
    g = holder.class_id
    d.made_by[g] = {"template": KEY, "values": values, "role": HOLDER, "group": g}
    d.made_by[coord.class_id] = {"template": KEY, "values": values, "role": COORDINATOR, "group": g,
                                 "spawned": sig["spawned"], "killed": sig["killed"], "reported": []}
    for k, w in enumerate(gens, 1):
        d.made_by[w.class_id] = {"template": KEY, "values": values, "role": f"{WAVE} {k}", "group": g}
        if each[k - 1] != delay:         # its own seconds (`wave_delay`); equal to every wave's, nothing more
            d.made_by[w.class_id]["delay"] = each[k - 1]
    if at is None:
        d.start = holder.class_id
        return said
    return said + tm._attach(d, at, holder)


def wave_delay(made, wcid):
    """A wave generator's seconds from its record: its own (a scripted fight's wave given seconds of its own,
    `fightwaves.py`), else the waves' one number."""
    rec = (made or {}).get(wcid) or {}
    if rec.get("delay") is not None:
        return float(rec["delay"])
    v = rec.get("values") or {}
    return float(v.get("delay") if v.get("delay") is not None else DELAY)


def wave_of(made, group, k):
    """The WCID of wave `k`'s generator of a waves group, or None."""
    return next((w for w, r in (made or {}).items() if isinstance(r, dict) and r.get("template") == KEY
                 and r.get("group") == group and r.get("role") == f"{WAVE} {int(k)}"), None)


# ---- keeping the creatures reporting --------------------------------------------------

def _children(d, wcid):
    try:
        w = d.peek(wcid)
    except (ValueError, OSError):
        return []
    return [r.get("weenie_Class_Id") for r in w.rows(D.GENERATOR) if r.get("weenie_Class_Id")]


def _is_creature(d, wcid):
    if d.editable(wcid):
        try:
            return d.peek(wcid).type in M.CREATURE_TYPES
        except (ValueError, OSError):
            return False
    return None                         # ACE's own, or not read: not known here


def _drop_action(w, category, message):
    """Take out the LocalSignal `message` from the weenie's sets of `category`."""
    gone = 0
    for es in list(D.sets_for(w, category, None)):
        keep = [a for a in es.actions if not (a.get("type") == LOCAL_SIGNAL
                                               and M.signal_key(a.get("message") or "") == M.signal_key(message))]
        if len(keep) != len(es.actions):
            gone += len(es.actions) - len(keep)
            for i, a in enumerate(sorted(keep, key=lambda a: a.get("order") or 0)):
                a["order"] = i
            es.actions = keep
            if not keep:
                w.emotes.remove(es)
    return gone


def under_waves(d, group):
    """The WCIDs a group's wave generators make, a wave's further groups' (`fightgroups.py`) too."""
    out = []
    for wcid, rec in d.made_by.items():
        if rec.get("group") == group and str(rec.get("role", "")).startswith((WAVE, GROUP + " ")):
            for c in _children(d, wcid):
                if c not in out:
                    out.append(c)
    return out


def sync(d):
    """Give every creature under a wave its two reports, and take them from one
    no wave makes any more (module docstring). Raises ValueError, so the step is
    not made, when a creature newly under a wave is not the project's own.
    Returns sentences for what it changed."""
    said = []
    for wcid, rec in list(d.made_by.items()):
        if rec.get("template") != KEY or rec.get("role") != COORDINATOR:
            continue
        if not d.editable(wcid) and wcid not in d.weenies:
            continue                     # the coordinator is gone: nothing to keep
        spawned, killed = rec.get("spawned"), rec.get("killed")
        had = list(rec.get("reported") or [])
        now = []
        for c in under_waves(d, rec.get("group")):
            kind = _is_creature(d, c)
            if kind is False:
                continue                 # an item or a generator under a wave is not counted
            if kind is None:
                if c in had:
                    continue
                raise ValueError(f"{d.label(c)} is a Base ACE weenie: under a wave a creature must tell the coordinator "
                                 f"when it spawns and dies, and a Base ACE weenie cannot be given that. Add it "
                                 f"again and pick \"Make a copy for this project\". Nothing was changed.")
            now.append(c)
            w = d.peek(c)
            need = [(cat, sig) for cat, sig in ((GENERATION, spawned), (DEATH, killed))
                    if not D.has_action(w, cat, None, LOCAL_SIGNAL, sig)]
            if need:
                w = d.weenie(c)
                for cat, sig in need:
                    D.add_actions(w, cat, None, [D.action(0, LOCAL_SIGNAL, message=sig)])
                said.append(f"{d.label(c)} reports to {d.label(wcid)}: \"Generation: LocalSignal {spawned}\" "
                            f"and \"Death: LocalSignal {killed}\".")
        for c in had:
            if c in now or not d.editable(c):
                continue
            w = d.weenie(c)
            if _drop_action(w, GENERATION, spawned) + _drop_action(w, DEATH, killed):
                said.append(f"{d.label(c)} is under no wave of {d.label(wcid)} any more: its reports to it are "
                            f"taken out.")
        if sorted(now) != sorted(had):
            rec["reported"] = sorted(now)
    if said:
        d._applied = None
    return said
