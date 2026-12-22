"""Each wave's own seconds, and "+ wave" on a fight already made. No Qt here: "From its parts" asks a wave's seconds on its row
(`panels/encounters/fightform.py`), "In order" on its step, with "+ wave" and "Take out wave N" under the strip
(`panels/encounters/fightwaverows.py`).

**A wave's seconds** ("when wave 1 is dead, after [20] s"). Until now one number served every wave (piece 2's
"Seconds before a wave appears", held on row 1). Each wave's generator already waits on its own: on hearing its
signal it runs `Generate` with that Delay (`waves.wave_generator`), so a wave's own seconds are that one Delay, and
nothing else of the fight changes. Read in ACE (ACEmulator/ACE @ 7aab12b, `Source/ACE.Server/`, `EmoteManager.cs`
under `WorldObjects/Managers/`):

* **The delay stays on the wave's generator, never on the coordinator's signal.** A set's action with a Delay is run
  later from an action chain, and the weenie stays busy until the set's last action has run
  (`EmoteManager.cs:1594-1640`, `IsBusy` set at `:1604`, cleared only at `:1664-1690`); a busy weenie starts no other
  set (`:1585`, reached from every signal heard, `:2055-2059` and `Entity/Landblock.cs:986-1000`). A Delay on the
  coordinator's `LocalSignal <Stem>WaveN` would keep it busy for those seconds and lose every "Spawned" and "Killed"
  report sent meanwhile: the count would be wrong and the wave never end. The wave's generator is the one kept busy
  (it hears nothing else that matters while it waits but the self-destruct, as today), so the count and the
  coordinator are untouched by any wave's seconds.
* **At least 1 s** (`MIN_DELAY`). With no Delay, `Generate` runs inside the same call as the
  coordinator's set that sent the signal (`:1621-1640`; Generate at once, `:370-373`; each creature's Generation set as
  it enters the world, `WorldObject.cs:712-717, 719-736`, `:1934-1937`), so each "Spawned" reaches a coordinator still
  busy in that set and is lost (`:1585`); the deaths still add one each, the count never comes back to 0, and the
  fight stops at that wave. Any Delay above 0 runs the Generate from an action chain after that call; the form and
  "In order" offer 1 s up. (Today's "Waves with a coordinator" on "+ Add" still takes 0: not changed here.)
* **A wave's groups** (`fightgroups.py`) wait their wave's own seconds, then each group's after the one before, added
  up: changing a wave's seconds or a group's rewrites those groups' Generate delays too.
* **What it writes.** Equal seconds write what they wrote before, byte for byte, records too: the template's one number
  (`values["delay"]`, the first wave's on the form) and nothing more. A wave whose seconds differ keeps them on its own
  record (`"delay"` beside its role, `waves.wave_delay`), so the fight file and a saved encounter carry them.

**"+ wave" on a fight already made** (`add_wave`, one step of the draft; the creature it asks for joins that step's
Undo, `group`). Offered on a fight made with piece 6 or later (its records name `<Fight> Running`); one made before
is not offered it (greyed, saying why: its waves hang under the holder and nothing there ends or resets it). It
writes what the waves template writes for one more wave:

* "<Fight> Wave N+1", made as every wave's generator (`waves.wave_generator`), its spawn row under "<Fight> Running"
  just after wave N's (where the form puts it);
* the coordinator: "are N waves passed?" after a wave becomes "are N+1?"; the success for N, which sent the finished
  signal, now sends `<Stem>WaveN+1`; and the success and failure for N+1 go in just before it, the success sending the
  finished signal - the sets in the order the template writes them;
* the records: every record of the waves (holder, coordinator, each wave, each group) has `waves` N+1, and the new
  wave its role "wave N+1" (and its seconds, when they differ).
Nothing else changes: the boss's generator, the reward, the ender and a Hot Spot's stopper hear the finished signal or
the boss's death, which now come after the new last wave.

A 2-wave fight plus "+ wave" (and its creature) writes the same files as the same 3-wave fight made by the form, but
for the WCIDs: the new wave's generator and its creature take the project's next free numbers, after every weenie the
fight already has, where the form would have numbered them among the others (`tests/test_fight_wave_more.py` maps the
numbers and holds the rest byte for byte).

**"Take out wave N"** (`take_out_wave`): the last wave taken back, the same in reverse - its generator and its
groups' generators removed as Remove on a box does (what the draft made and nothing else uses goes with them; a file
already written is left), the coordinator's sets for it taken out and the success before it sending the finished
signal again, without the places it held for that wave's groups. A fight keeps one wave at least.
"""
from ..weenie.identity import camel
from . import draft as D
from . import fightends as FE
from . import fightgroups as FG
from . import model as M
from . import waves as W

MIN_DELAY = 1.0
NOT_MADE_HERE = "Made before its ends and resets were built: make it again with the form to add or take out a wave."
MOST = f"A fight has {W.MOST_WAVES} waves at most."
ONE_LEFT = "A fight keeps one wave at least."


def _holder(d, root):
    rec = d.made_by.get(root) or {}
    if rec.get("template") != W.KEY or rec.get("role") != W.HOLDER:
        raise ValueError(f"{d.label(root)} is not a fight's waves holder.")
    return rec


def _too_soon(seconds):
    if float(seconds) < MIN_DELAY:
        raise ValueError(f"A wave comes at least {MIN_DELAY:g} s after its signal: with none, its creatures appear "
                         f"while the coordinator is still sending it, it never hears them, and the wave never ends.")


def _group_waits(d, group, k):
    """Each further group of wave `k` given its Generate Delay again: the wave's seconds, then each group's added up."""
    gen = W.wave_of(d.made_by, group, k)
    wait = W.wave_delay(d.made_by, gen)
    said = []
    for j, g, after in FG.read(d.made_by, group).get(k, ()):
        wait += after
        w = d.weenie(g)
        for es in D.sets_for(w, W.RECEIVE, None):
            for a in es.actions:
                if a.get("type") == W.GENERATE and float(a.get("delay") or 0) != wait:
                    a["delay"] = wait
                    said.append(f"{d.label(g)} makes its creatures {wait:g} s after the wave's signal now.")
    return said


def set_delay(d, root, k, seconds):
    """Wave `k`'s own seconds after its signal (module docstring), one step of the draft. Returns sentences."""
    rec = _holder(d, root)
    group = rec.get("group", root)
    seconds = float(seconds)
    _too_soon(seconds)
    gen = W.wave_of(d.made_by, group, k)
    if gen is None:
        raise ValueError(f"{d.label(root)} has no wave {k}.")
    w = d.weenie(gen)
    done = 0
    for es in D.sets_for(w, W.RECEIVE, None):
        for a in es.actions:
            if a.get("type") == W.GENERATE:
                a["delay"] = seconds
                done += 1
    if not done:
        raise ValueError(f"{d.label(gen)} has no Generate on its signal: its seconds cannot be changed here.")
    wrec = d.made_by[gen]
    every = float((wrec.get("values") or {}).get("delay", W.DELAY))
    if seconds == every:
        wrec.pop("delay", None)
    else:
        wrec["delay"] = seconds
    d._applied = None
    return [f"Wave {k}: {d.label(gen)} makes its creatures {seconds:g} s after its signal."] + _group_waits(d, group, k)


def set_after(d, root, k, j, seconds):
    """Wave `k`'s group `j` (1 for B): its seconds after the group before it, one step of the draft."""
    rec = _holder(d, root)
    group = rec.get("group", root)
    seconds = float(seconds)
    if seconds < 0:
        raise ValueError("A group's seconds after the group before it cannot be below 0.")
    g = next((gw for jj, gw, _a in FG.read(d.made_by, group).get(k, ()) if jj == j), None)
    if g is None:
        raise ValueError(f"Wave {k} of {d.label(root)} has no group {FG.letter(j)}.")
    d.made_by[g]["after"] = seconds
    d._applied = None
    return ([f"Wave {k}, group {FG.letter(j)}: {seconds:g} s after group {FG.letter(j - 1)}."]
            + _group_waits(d, group, k))


def why_not(made, root, adding=True):
    """Why "+ wave" (or, `adding` False, "Take out wave N") is not offered on this fight, or "" when it is."""
    rec = (made or {}).get(root) or {}
    if rec.get("template") != W.KEY or rec.get("role") != W.HOLDER:
        return NOT_MADE_HERE
    if FE.parts(made, root).get(FE.RUNNING) is None:
        return NOT_MADE_HERE
    n = int((rec.get("values") or {}).get("waves") or 0)
    if adding and n >= W.MOST_WAVES:
        return MOST
    if not adding and n <= 1:
        return ONE_LEFT
    return ""


def _ctx(d, root):
    rec = _holder(d, root)
    group = rec.get("group", root)
    v = rec.get("values") or {}
    name = v.get("name") or d.name_of(root)
    coord = FG._coordinator(d, group)
    if coord is None:
        raise ValueError(f"{d.label(root)} has no coordinator.")
    return group, v, name, W.signals(camel(name), int(v.get("waves") or 0)), coord


def _renumber(d, group, v, n):
    """Every record of the waves told how many waves there are now (one dict, as the template shares it)."""
    nv = dict(v, waves=n)
    for r in d.made_by.values():
        if isinstance(r, dict) and r.get("template") == W.KEY and r.get("group") == group:
            r["values"] = nv
    return nv


def _set_index(w, category, quest):
    return next((i for i, es in enumerate(w.emotes) if es.fields.get("category") == category
                 and M.signal_key(es.fields.get("quest") or "") == M.signal_key(quest)), None)


def _signals_in(es, old, new):
    for a in es.actions:
        if a.get("type") == W.LOCAL_SIGNAL and M.signal_key(a.get("message") or "") == M.signal_key(old):
            a["message"] = new


def _ask_again(w, armed, passed, frm, to):
    for es in D.sets_for(w, W.QUEST_SUCCESS, armed):
        for a in es.actions:
            if a.get("type") == W.INQ_MY_SOLVES and a.get("message") == f"{passed}@{frm}-{frm}":
                a.update(W.ask_passed(passed, to), order=a.get("order"))


def add_wave(d, root, delay=None):
    """"+ wave" (module docstring), one step of the draft: the new last wave, with no creature yet (the page adds
    it at once, in the same Undo). `delay`: its seconds, else the last wave's. Returns sentences."""
    why = why_not(d.made_by, root)
    if why:
        raise ValueError(why)
    group, v, name, sig, coord = _ctx(d, root)
    n = int(v.get("waves") or 0)
    last = W.wave_of(d.made_by, group, n)
    if last is None:
        raise ValueError(f"{d.label(root)} has no wave {n}.")
    seconds = float(delay) if delay is not None else W.wave_delay(d.made_by, last)
    _too_soon(seconds)
    k = n + 1
    stem = camel(name)
    new_sig = f"{stem}Wave{k}"
    finished = v.get("finished_signal") or ""
    passed, armed = sig["passed"], sig["armed"]
    parent = FE.holder_of(d.made_by, root)
    g = W.wave_generator(d, name, k, new_sig, seconds, int(v.get("radius") or W.RADIUS),
                         v.get("destruct_signal") or "")
    said = D.add_spawn(d, parent, g.class_id, 1)
    rows = d.weenie(parent).rows(D.GENERATOR)
    at = next((i for i, r in enumerate(rows) if r.get("weenie_Class_Id") == last), None)
    if at is not None:                               # just after wave N's row, where the form puts it
        rows.insert(at + 1, rows.pop())
    w = d.weenie(coord)
    i = _set_index(w, W.QUEST_SUCCESS, f"{passed}@{n}-{n}")
    if i is None:
        raise ValueError(f"{d.label(coord)} has no \"{passed}@{n}-{n}\": a wave cannot be added to it here.")
    _signals_in(w.emotes[i], finished, new_sig)
    _ask_again(w, armed, passed, n, k)
    win = D.emote_set(w, W.QUEST_SUCCESS, f"{passed}@{k}-{k}")
    win.actions = [W._act(W.LOCAL_SIGNAL, message=finished)]
    lose = D.emote_set(w, W.QUEST_FAILURE, f"{passed}@{k}-{k}")
    lose.actions = [dict(W.ask_passed(passed, n), order=0)]
    w.emotes[i:i] = [win, lose]
    nv = _renumber(d, group, v, k)
    d.made_by[g.class_id] = {"template": W.KEY, "values": nv, "role": f"{W.WAVE} {k}", "group": group}
    if seconds != float(nv.get("delay", W.DELAY)):
        d.made_by[g.class_id]["delay"] = seconds
    d._applied = None
    return said + [f"Wave {k}: {d.label(coord)} sends \"{new_sig}\" when wave {n} is dead (no longer \"{finished}\"), "
                   f"and {d.label(g.class_id)} makes its creatures {seconds:g} s later.",
                   f"After wave {k}: when its last creature is dead the coordinator sends \"{finished}\"."]


def take_out_wave(d, root):
    """"Take out wave N": the last wave taken back (module docstring), one step of the draft. Returns sentences."""
    why = why_not(d.made_by, root, adding=False)
    if why:
        raise ValueError(why)
    group, v, name, sig, coord = _ctx(d, root)
    n = int(v.get("waves") or 0)
    gen = W.wave_of(d.made_by, group, n)
    finished = v.get("finished_signal") or ""
    passed, armed = sig["passed"], sig["armed"]
    wave_sig = sig["waves"][n - 1]
    parent = FE.holder_of(d.made_by, root)
    said = []
    for g in [gw for _j, gw, _a in FG.read(d.made_by, group).get(n, ())] + ([gen] if gen is not None else []):
        rows = d.peek(parent).rows(D.GENERATOR)
        i = next((x for x, r in enumerate(rows) if r.get("weenie_Class_Id") == g), None)
        if i is not None:
            said += D.remove_node(d, parent, "spawn", i, g)
        d.made_by.pop(g, None)
    w = d.weenie(coord)
    w.emotes = [es for es in w.emotes if not (es.fields.get("category") in (W.QUEST_SUCCESS, W.QUEST_FAILURE)
                                              and M.signal_key(es.fields.get("quest") or "")
                                              == M.signal_key(f"{passed}@{n}-{n}"))]
    before = D.sets_for(w, W.QUEST_SUCCESS, f"{passed}@{n - 1}-{n - 1}")
    for es in before:
        acts = sorted(es.actions, key=lambda a: a.get("order") or 0)
        keep = [a for a in acts if a.get("type") != W.DECREMENT_MY]    # the places held for that wave's groups
        es.actions = [dict(a, order=x) for x, a in enumerate(keep)]
        _signals_in(es, wave_sig, finished)
    _ask_again(w, armed, passed, n, n - 1)
    _renumber(d, group, v, n - 1)
    d._applied = None
    return said + [f"Wave {n} is taken out: {d.label(coord)} sends \"{finished}\" when wave {n - 1} is dead."]
