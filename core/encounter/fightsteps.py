"""A scripted fight in the order it happens: the steps of the Scripted fight tab's "In order" view
(`panels/encounters/fightorder.py`), worked out from what the builder already keeps. No Qt here, and
nothing written: **this is a second way of looking at the same draft and tree**.

Measured on Dec 17: a finished fight is 12 or more boxes in a tree of who spawns whom, and its order -
what starts it, each wave, the boss, what ends it - could only be found by matching signal names box to
box. Here it is read back from three things the builder keeps already, and no new record:

* **which template made each part, and with what answers** (`Draft.made_by`, kept for the project as a
  draft is written and read back with `links.load_made`): the waves' holder, coordinator and each wave's
  generator ("Waves with a coordinator", `waves.py`, roles "holder", "coordinator", "wave N"), the
  arrival pair ("A generator that starts when a player arrives"), a signal generator and a reward;
* **the tree**: every weenie the top box makes, row by row down (`fightsignals.fight_wcids`), and each
  generator's spawn rows (its creatures and how many);
* **who sends and hears each signal, and who starts each event** (`model.Encounter.signals`, `.events`).

**Which fights have steps** (`qualifies`): the tree's top box is the holder of a "Waves with a
coordinator" (its record's template "waves", role "holder") and at least one wave generator of that same
group is in the tree. That covers a fight made by piece 2's form ("From its parts", `fightparts.py`),
before and after it is written and opened again, a saved encounter made from one (its records come with
it), and one built by hand whose first box is "Waves with a coordinator". A fight read from files the
toolkit never recorded (its records live in the toolkit's own data, not in the SQL) has none: the tab
shows today's boxes alone.

**The steps** (`work_out`), numbered in order:

1. "Starts": what starts it, from the gate's record when the fight was made with another start than a player
   arriving (`fightstarts.read`: "It hears <signal>", "The event <event> is on", "<lever> is used", its parts
   accounted for, the lever aside as it stands outside the tree); else a player arrives, when an arrival pair under
   the holder sends the waves' start signal (its line said under it), else "on the signal <start>", who sends it
   named. The fight's Where (`fightstarts.where_of`) is the top line's, and so is its way in (`fightgate.read`, the
   portal or door he places, outside the tree: the top line's "Way in" and a line of the step, `gate`).
2. A step a wave, "Wave N": its generator's creatures and how many (its spawn rows); when it comes - the
   start, or the wave before it dead - and the waves' seconds. A wave's further groups (piece 10,
   `fightgroups.read`: records of role "group k B") are on the same card, "Scratch Mite ×3, then ×2 after
   10 s" (a group of another creature named), their generators among what runs it.
3. "Boss", when a signal generator under the holder hears the waves' finished signal: its creature.
4. "Ends": what ends it (the boss's death, else the last wave's), what appears then (a reward under the
   holder hearing that signal) and which events start (from the model: an event started by a set that
   hears it). Piece 7 (`fightcredit.read`): the way on (a portal or a chest appearing and for how long, a door
   opening, the key the boss drops) on its head beside the reward, and what is stamped, on whom, on its second line;
   its parts (the way on's generator and timer, its weenie) accounted for. The fight's `credit` is the top line's.
A step that goes on to one of two (`fighteither.steps_of`): "One of two", its controller, its ways' generators and what
   they bring, before "Ends" (after it when it hears the end), its head the choice and its ways' lines on its card.
5. "Resets", for a fight made with piece 6 (`fightends.read`: its records): when it is ready again and what ends it
   early, its parts (the event generator, the ender, the player check, the time limit, the lockout and what they
   make) accounted for. The boss's generator and the creatures' controllers of such a fight hang under its event
   generator, so "under the holder" above reads that generator's rows too.

What the view counts to a step besides (piece 5's controller and generators, `account`) is said by the view.
Every other weenie of the tree is listed as "added by hand" (`Fight.by_hand`): one added after, or made
by a template these steps do not know. None is ever dropped. The holder and its coordinator run the
waves: they are the waves' steps' "What runs this step", the coordinator named as shared.
"""
from dataclasses import dataclass, field

from . import fightall as FA
from . import fightcount as FCT
from . import fightcredit as FCR
from . import fighteither as FEI
from . import fightends as FE
from . import fightgate as FGATE
from . import fightgroups as FG
from . import fightsignals as FS
from . import fightstarts as FSTART
from . import model as M
from . import waves as W

START, WAVE, BOSS, END, RESETS, EITHER = "start", "wave", "boss", "end", "resets", "either"
ARRIVES = "A player arrives"
ON_SIGNAL = "On the signal {signal}"
SAYS = "says \"{text}\""
SAYS_NOTHING = "says nothing"
SEES = "the first player within {sight:g} m"
FIRST_WHEN = "when it starts, after {s:g} s"
NEXT_WHEN = "when wave {k} is dead, after {s:g} s"
BOSS_WHEN = "when the last wave is dead"
ENDS_BOSS, ENDS_WAVES = "the boss dies", "the last wave is dead"
ENDS_ALL = FA.ENDS_ALL
APPEARS = "{what} appears"
NOTHING_APPEARS = "nothing appears"
STARTS_EVENT = "starts {events}"
STARTS_SIGNAL = "a player arrives"
NO_CREATURE = "no creature yet"
THEN_GROUP = "then {what} after {s:g} s"        # a wave's further group on its card (piece 10)
GROUP_LINE = "group {letter}, {s:g} s after group {before}"


@dataclass
class Step:
    kind: str                       # START, WAVE, BOSS or END
    number: int
    title: str                      # "2 · Wave 1"
    head: str                       # its first line: "Scratch Mite ×3"
    when: str                       # its second line, in plain words
    subjects: list = field(default_factory=list)   # [(wcid, how many)]: its creatures, or what appears
    runs: list = field(default_factory=list)       # [wcid]: the generators and controllers it uses
    shared: list = field(default_factory=list)     # [wcid] of `runs` that other steps use too
    wcids: set = field(default_factory=set)        # every weenie of the tree it accounts for
    placeholders: list = field(default_factory=list)  # [wcid] of its subjects that are placeholders
    wave: int = 0                   # its wave's number (WAVE)
    row_of: dict = field(default_factory=dict)     # subject wcid -> (parent wcid, its spawn row)
    group_of: dict = field(default_factory=dict)   # subject wcid -> its group's words, a wave's further group's (piece 10)
    delay: float = None             # a wave's own seconds after its signal (`waves.wave_delay`, `fightwaves.py`)
    gen: int = None                 # a wave's own generator
    groups: list = field(default_factory=list)     # [(j, generator, seconds after the group before)]: its further groups
    ways: list = field(default_factory=list)       # a step that goes on to one of two: its ways' lines (`fighteither`)
    controller: int = None                         # ... and its controller
    gate: str = ""                                 # "Starts": the way in's line (`fightgate.head_words`), "" with none


@dataclass
class Fight:
    root: int
    name: str
    starts: str                     # "a player arrives", or "on the signal X"
    ends: str                       # "the boss dies" / "the last wave is dead"
    signals: list                   # [name]: this fight's signals
    events: list                    # [name]: this fight's events
    steps: list
    by_hand: list                   # [wcid] the steps do not account for, in tree order
    credit: str = ""                # piece 7: the quest stamped and on whom, "" with none (`fightcredit.top_words`)
    where: int = None               # the landblock it stands in (`fightstarts.where_of`), None: not set
    start_kind: str = FSTART.ARRIVES  # what starts it (`fightstarts.KINDS`); the arrival or a start not of this module
    way_in: str = ""                # the way in, for the top line (`fightgate.top_words`), "" with none


def _rec(made, wcid):
    r = made.get(wcid) if made else None
    return r if isinstance(r, dict) else {}


def qualifies(enc, root, made):
    """Whether the steps can be worked out: the top box is a waves holder with at least one of its wave
    generators in the tree (module docstring)."""
    if enc is None or root is None or enc.part(root) is None:
        return False
    rec = _rec(made, root)
    if rec.get("template") != "waves" or rec.get("role") != W.HOLDER:
        return False
    tree = FS.fight_wcids(enc, root)
    return any(_rec(made, w).get("template") == "waves" and _rec(made, w).get("group") == rec.get("group")
               and str(_rec(made, w).get("role", "")).startswith(W.WAVE + " ") for w in tree)


def _order(enc, root):
    """The tree's WCIDs in the order of its rows, top down (each once)."""
    out, seen, stack = [], set(), [root]
    while stack:
        w = stack.pop(0)
        if w in seen:
            continue
        seen.add(w)
        out.append(w)
        p = enc.part(w)
        stack[0:0] = [s.wcid for s in (p.spawns if p is not None else ()) if not s.treasure and s.wcid is not None]
    return out


def _rows(enc, wcid):
    p = enc.part(wcid)
    return [s for s in (p.spawns if p is not None else ()) if not s.treasure and s.wcid is not None]


def count_of(spawn):
    """How many a spawn row keeps: its max, else its init."""
    n = spawn.max if spawn.max and spawn.max > 0 else spawn.init
    return max(int(n or 0), 1)


def _names(name_of, subjects):
    if not subjects:
        return NO_CREATURE
    return ", ".join(f"{name_of(w) or w} \u00d7{n}" for w, n in subjects)


def _hears(enc, wcid, name):
    s = enc.signals.get(M.signal_key(name)) if name else None
    return s is not None and any(u.wcid == wcid for u in s.hearers)


def work_out(enc, root, made, name_of=None, placeholders=()):
    """The fight's steps (`Fight`), or None when it does not qualify. `name_of(wcid)`: a weenie's name
    (the encounter's, else Base ACE's); `placeholders`: the WCIDs that are placeholders now."""
    if not qualifies(enc, root, made):
        return None
    name_of = name_of or (lambda w: enc.part(w).name if enc.part(w) is not None else "")
    holder = _rec(made, root)
    values = holder.get("values") or {}
    group = holder.get("group")
    start_sig, finished = values.get("start_signal", ""), values.get("finished_signal", "")
    order = _order(enc, root)
    tree = set(order)
    under_holder = [s.wcid for s in _rows(enc, root)]
    running = FE.parts(made, root).get(FE.RUNNING)           # piece 6: what hangs under the fight's event generator
    if running is not None and running in under_holder:
        under_holder += [s.wcid for s in _rows(enc, running) if s.wcid not in under_holder]
    mine = {w for w in tree if _rec(made, w).get("template") == "waves" and _rec(made, w).get("group") == group}
    coordinator = [w for w in order if w in mine and _rec(made, w).get("role") == W.COORDINATOR]
    waves = sorted(((int(str(_rec(made, w)["role"]).split()[-1]), w) for w in order if w in mine
                    and str(_rec(made, w).get("role", "")).startswith(W.WAVE + " ")))
    steps = []

    # 1 · Starts
    arrival = next((w for w in under_holder if _rec(made, w).get("template") == "arrival"
                    and (_rec(made, w).get("values") or {}).get("signal", "") == start_sig), None)
    gate = FSTART.read(made, root)
    kind = FSTART.ARRIVES
    if gate is not None:                                      # "It hears a signal", "An event is on", "A lever is used"
        start, gv = gate
        kind = start.kind
        sp = FSTART.parts(made, root)
        lever = sp.get(FSTART.LEVER_ROLE)
        lever_name = (name_of(lever) or str(lever)) if lever is not None else ""
        runs = [w for w in order if w in sp.values()]
        text = str(gv.get("text") or "").strip()
        sig = enc.signals.get(M.signal_key(gv.get("hears", ""))) if kind == FSTART.SIGNAL else None
        when = " \u00b7 ".join(x for x in ((FS.sent_words(enc, sig) if sig is not None else ""),
                                            SAYS.format(text=text) if text else SAYS_NOTHING) if x)
        st = Step(START, 0, "", FSTART.head(start, gv, lever_name), when, runs=runs,
                  wcids=set(sp.values()) - ({lever} if lever is not None else set()))
        starts = FSTART.top(start, gv, lever_name)
    elif arrival is not None:
        av = _rec(made, arrival).get("values") or {}
        pair = [w for w in order if _rec(made, w).get("template") == "arrival"
                and _rec(made, w).get("group") == _rec(made, arrival).get("group")]
        text = str(av.get("text") or "").strip()
        st = Step(START, 0, "", ARRIVES, SAYS.format(text=text) if text else SAYS_NOTHING, runs=pair,
                  wcids=set(pair))
        starts = STARTS_SIGNAL
    else:
        sig = enc.signals.get(M.signal_key(start_sig)) if start_sig else None
        who = FS.sent_words(enc, sig) if start_sig else ""
        st = Step(START, 0, "", ON_SIGNAL.format(signal=start_sig or "?"), who)
        starts = ON_SIGNAL.format(signal=start_sig).lower() if start_sig else ""
    way_gate = FGATE.read(made, root)                             # the way in: a line of "Starts", outside the tree
    grec = FGATE.kept(made, root)
    gname = values.get("name") or name_of(root) or str(root)
    st.gate = FGATE.head_words(way_gate, grec, gname, name_of)
    way_in = FGATE.top_words(way_gate, grec, gname, name_of)
    steps.append(st)

    # a step a wave
    shared = list(coordinator) + [root]
    groups = FG.read(made, group)                            # piece 10: a wave's further groups
    for k, gen in waves:
        rows = _rows(enc, gen)
        subjects = [(s.wcid, count_of(s)) for s in rows]
        secs = W.wave_delay(made, gen)                       # each wave's own seconds (`fightwaves.py`)
        when = FIRST_WHEN.format(s=secs) if k == 1 else NEXT_WHEN.format(k=k - 1, s=secs)
        head, gens, row_of, group_of = _names(name_of, subjects), [gen], {s.wcid: (gen, s.row) for s in rows}, {}
        names_a = {name_of(w) for w, _n in subjects}
        own_groups = []
        for j, ggen, after in groups.get(k, ()):
            if ggen not in tree:
                continue
            grows = _rows(enc, ggen)
            got = [(s.wcid, count_of(s)) for s in grows]
            same = len(got) == 1 and names_a == {name_of(got[0][0])} and len(subjects) == 1
            what = f"\u00d7{got[0][1]}" if same else _names(name_of, got)
            head += ", " + THEN_GROUP.format(what=what, s=after)
            gens.append(ggen)
            own_groups.append((j, ggen, after))
            for s_ in grows:
                row_of.setdefault(s_.wcid, (ggen, s_.row))
                group_of.setdefault(s_.wcid, GROUP_LINE.format(letter=FG.letter(j), s=after, before=FG.letter(j - 1)))
            subjects += [x for x in got if x[0] not in [w for w, _n in subjects]]
        steps.append(Step(WAVE, 0, "", head, when, subjects=subjects,
                          runs=gens + shared, shared=list(shared), wcids={*gens, *(w for w, _n in subjects)},
                          placeholders=[w for w, _n in subjects if w in placeholders], wave=k,
                          row_of=row_of, group_of=group_of, delay=secs, gen=gen, groups=own_groups))
    for w in shared:
        if w in tree:
            for s in steps:
                if s.kind == WAVE:
                    s.wcids.add(w)

    # Boss
    boss_gen = next((w for w in under_holder if _rec(made, w).get("template") == "signal"
                     and _hears(enc, w, finished)), None) if finished else None
    boss = None
    counter = FA.counter_of(made, root)                     # all of these are dead: the bosses' counter, a row too
    if boss_gen is not None:
        rows = [s for s in _rows(enc, boss_gen) if s.wcid != counter]
        subjects = [(s.wcid, count_of(s)) for s in rows]
        boss = subjects[0][0] if subjects else None
        steps.append(Step(BOSS, 0, "", _names(name_of, subjects), BOSS_WHEN, subjects=subjects,
                          runs=[boss_gen] + ([counter] if counter in tree else []),
                          wcids={boss_gen, *(w for w, _n in subjects)} | ({counter} & tree),
                          placeholders=[w for w, _n in subjects if w in placeholders],
                          row_of={s.wcid: (boss_gen, s.row) for s in rows}))

    # Ends: the boss's death (the signal it sends), else the waves' end
    done = finished
    if boss is not None:
        bp = enc.part(boss)
        deaths = [n for n in (bp.death_signals if bp is not None else ()) if M.signal_key(n) != M.signal_key(finished)]
        done = deaths[0] if deaths else ""
    ends = ENDS_BOSS if boss_gen is not None else ENDS_WAVES
    if boss_gen is not None and counter in tree:
        done, ends = FA.done_of(made, root), ENDS_ALL
    by_count = FCT.ending(made, root)                       # a count reaches a number: its controller ends it
    if by_count is not None and by_count[0] in tree:
        done = by_count[1].get("reached", "")
        ends = FCT.ENDS_STEP.format(name=by_count[1].get("name", ""), n=by_count[1].get("reach", ""))
    reward = next((w for w in under_holder if _rec(made, w).get("template") == "reward"
                   and done and (_rec(made, w).get("values") or {}).get("signal", "") == done), None)
    subjects, runs, wc = [], [], set()
    if by_count is not None and by_count[0] in tree:
        runs, wc = [by_count[0]], {by_count[0]}
    if reward is not None:
        rows = _rows(enc, reward)
        subjects = [(s.wcid, count_of(s)) for s in rows]
        runs, wc = runs + [reward], wc | {reward, *(w for w, _n in subjects)}
    events = []
    own = set(FE.parts(made, root).values())                  # piece 6's ender starts the fight's own event, not on the end
    if done:
        for _k, ev in sorted(enc.events.items()):
            if any(u.wcid in tree and u.wcid not in own and _hears(enc, u.wcid, done) for u in ev.starts):
                events.append(ev.spellings[0] if ev.spellings else ev.key)
    head = APPEARS.format(what=_names(name_of, subjects)) if subjects else NOTHING_APPEARS
    row_of = {s.wcid: (reward, s.row) for s in (_rows(enc, reward) if reward is not None else ())}
    # piece 7: the way on and the credit (`fightcredit.py`), read from the ender's record
    then = FCR.read(made, root)
    fight_name = values.get("name") or name_of(root) or str(root)
    rec = FCR.kept(made, root)
    way_w = rec.get("wcid") if then is not None and then.way else None
    way_head, stamp = FCR.step_words(then, fight_name, (name_of(way_w) or str(way_w)) if way_w is not None else "")
    if way_head:
        head = way_head if not subjects else f"{head}; {way_head}"
        cparts = FCR.parts(made, root)
        wc |= set(cparts.values()) | {way_w}
        runs = runs + [w for w in order if w in cparts.values()]
        gen = cparts.get(FCR.WAY_GEN)
        for s_ in (_rows(enc, gen) if gen is not None else []) + ([] if gen is not None else _rows(enc, root)):
            if s_.wcid == way_w:
                row_of[way_w] = (gen if gen is not None else root, s_.row)
        if way_w not in [w for w, _n in subjects]:
            subjects = subjects + [(way_w, 1)]
    when = " · ".join(([STARTS_EVENT.format(events=", ".join(events))] if events else []) + ([stamp] if stamp else []))
    end = Step(END, 0, "", head, when, subjects=subjects, runs=runs, wcids=wc, row_of=row_of)
    end.placeholders = [w for w, _n in subjects if w in placeholders]
    steps.append(end)

    # A step that goes on to one of two (`fighteither.py`): before "Ends", or after it when it hears the end
    for ctl, ev in FEI.steps_of(made, root):
        if ctl not in tree:
            continue
        gens = FEI.gens_of(made, ctl)
        brought = {k: [s_ for s_ in _rows(enc, g)] for k, g in gens.items() if g in tree}
        cname = (_rec(made, ev.get("count")).get("values") or {}).get("name", "") if ev.get("count") else ""
        head_e, when_e, ways = FEI.step_words(
            ev, lambda k: ", ".join(f"{name_of(s_.wcid) or s_.wcid}" for s_ in brought.get(k, ())), cname)
        subjects = [(s_.wcid, count_of(s_)) for k in sorted(brought) for s_ in brought[k]]
        own_gens = [gens[k] for k in sorted(brought)]
        es = Step(EITHER, 0, "", head_e, when_e, subjects=subjects, runs=[ctl] + own_gens,
                  wcids={ctl, *own_gens, *(w for w, _n in subjects)},
                  placeholders=[w for w, _n in subjects if w in placeholders], ways=ways, controller=ctl,
                  row_of={s_.wcid: (gens[k], s_.row) for k in brought for s_ in brought[k]})
        at = steps.index(end) + (1 if done and M.signal_key(ev.get("hears", "")) == M.signal_key(done) else 0)
        steps.insert(at, es)

    # Resets (piece 6): a fight made with it, from its records; one made before has none
    resets = FE.read(made, root)
    if resets is not None:
        head, when = FE.step_words(resets, FE.what_of(made, root))
        mine = FE.wcids(enc, made, root) & tree
        parts = FE.parts(made, root)
        runs = [w for w in order if w in mine and w in parts.values()]
        steps.append(Step(RESETS, 0, "", head, when, runs=runs, wcids=mine))

    for i, s in enumerate(steps, 1):
        s.number = i
        word = {START: "Starts", BOSS: "Boss", END: "Ends", RESETS: FE.STEP_TITLE,
                EITHER: FEI.STEP_WORD}.get(s.kind) or f"Wave {s.wave}"
        s.title = f"{i} \u00b7 {word}"
    accounted = {root}
    for s in steps:
        accounted |= s.wcids
    own_signals = [n for n, _w in FS.picks(enc, root, "signal")[0]]
    own_events = [n for n, _w in FS.picks(enc, root, "event")[0]]
    fight = Fight(root, name_of(root) or str(root), starts, ends, own_signals, own_events, steps,
                  [w for w in order if w not in accounted], FCR.top_words(then, fight_name),
                  FSTART.where_of(made, root), kind)
    fight.way_in = way_in                                     # the way in, the top line's (`fightgate.top_words`)
    return fight


def account(fight, step, wcids, runs=(), brought=()):
    """Count more parts to a step (piece 5: a creature's controller and generators, and what they and the boss's
    own rows bring), so they are no longer "added by hand": `runs` among "What runs this step", `wcids` only
    accounted for, `brought` accounted for but another step's too (a wave's creature brought again), so neither its
    signals nor `step_of` count it here. Changes `fight` in place."""
    for w in runs:
        if w not in step.runs:
            step.runs.append(w)
    step.wcids |= set(wcids) | set(runs) | set(brought)
    for w in brought:
        if w not in step.shared:
            step.shared.append(w)
    fight.by_hand = [w for w in fight.by_hand if w not in step.wcids]
    return fight


def step_of(fight, wcid):
    """The step that accounts for a weenie, or None (added by hand, or the holder alone)."""
    for s in fight.steps if fight is not None else ():
        if wcid in s.wcids and wcid not in s.shared:
            return s
    return None


def _where(fight, enc, wcid, own, name_of):
    s = step_of(fight, wcid)
    if s is not None and s is not own:
        return s.title
    return name_of(wcid) or str(wcid)


def signals_of(fight, enc, step, name_of=None):
    """(hears, sends) of a step, each [(signal, words)]: what it hears and from which step (or weenie),
    what it sends and to which, from the model. Each signal once a list."""
    name_of = name_of or (lambda w: enc.part(w).name if enc.part(w) is not None else "")
    own = set(step.wcids) - set(step.shared)
    hears, sends = [], []
    for _k, sig in sorted(enc.signals.items()):
        if any(u.wcid in own for u in sig.hearers):
            who = list(dict.fromkeys(_where(fight, enc, u.wcid, step, name_of) for u in sig.senders))
            hears.append((sig.name, ("from " + ", ".join(who)) if who else "sent by nothing in the project"))
        if any(u.wcid in own for u in sig.senders):
            who = list(dict.fromkeys(_where(fight, enc, u.wcid, step, name_of) for u in sig.hearers))
            sends.append((sig.name, ("to " + ", ".join(who)) if who else "heard by nothing in the project"))
    return hears, sends
