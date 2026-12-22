"""A scripted fight from its parts: the answers of the Scripted fight tab's form ("From its parts",
`panels/encounters/fightform.py`) turned into today's own builder steps, in order, with the names
made for him.

No widget here, and nothing of its own written: **the form only collects answers**, and this module
says which of today's steps (`links.STEPS`, each a template of `templates.py`) would build that fight
by hand, in what order, at which box, with what answers. The page runs them one by one through its
own `step_values` and `apply_step`, as "+ Add" and "Signal" do, so the draft holds exactly what those
steps write: the same files byte for byte and the same `made_by` records.

**The fight, as today's steps build it** (`plan`), from the name "Pit Arena" (stem `PitArena`):

1. "Waves with a coordinator" as the tree's first node (`waves.build`): the holder "Pit Arena" (it
   makes everything else and makes again what is gone), its coordinator and a generator a wave;
   it starts on "PitArenaStart" and, when the last wave is dead, sends "PitArenaWavesDone"; each
   wave comes its own seconds after its signal (`fightwaves.py`, at least 1 s): equal seconds are the
   template's one number, as before, and seconds that differ go to the template as `delays` (each
   wave's generator's Generate Delay, kept on that wave's record).
2. "A generator that starts when a player arrives" under the holder (`templates.arrival_start`):
   the checker "Pit Arena Start" and its generator; the first player within "sees" metres sends
   "PitArenaStart", once, saying the line given; "PitArenaReset" arms it again (sent by piece 6's
   ender when a row of "It also ends, and resets" is ticked, `fightends.py`). That is "A player
   arrives"; the other starts ("It hears a signal", "An event is on", "A lever is used") are one step of
   their own in its place (`Step` "starts", `fightstarts.build`: a gate sending "PitArenaStart" once,
   armed again by "PitArenaReset"), and so is "Where" with a player arriving (it only keeps the
   landblock): with neither, the steps are as before.
3. "A creature" under each wave's generator, with how many: a Base ACE creature is copied into the
   project, a copy for each wave (today's "Make a copy for this project": a creature under a wave
   must be the project's own, since it is given the reports the coordinator counts), a new one is
   today's placeholder. A wave with further groups (piece 10, `fightgroups.build`): one step of its own
   for every such wave's group generators and the coordinator's held places, then "A creature" under
   each group's generator, a copy for each group as for each wave. A fight with no wave of two groups
   has no such step, and writes what it wrote before.
4. With a boss: "A signal generator" "Pit Arena Boss Gen" under the holder, hearing "PitArenaWavesDone",
   and "A creature" under it, the boss (a Base ACE boss copied as a wave's creature is).
5. The end: with a boss, "When it dies, send a signal" on the boss, "PitArenaBossDead", always; without one, the waves' own "PitArenaWavesDone". With bosses after
   the first (`Answers.more`, `fightall.py`): "A creature" a boss under the bosses' generator, and in place of the
   death send a step of its own, today's "Counts deaths" sending "PitArenaBossDead" once all are dead. Ending on a
   count (`Answers.end`, `fightcount.py`): the boss sends nothing, and after the ends a step of its own makes the
   count's controller; the end's signal is the count reached. Then,
   each if ticked:
   "A reward that appears on a signal" under the holder (a Base ACE item used as it is: it is given
   nothing), and "On hearing a signal, start an event" on the holder, with "A new event" for its file
   when the project has none of that name.
6. How it ends and resets (piece 6, `fightends.build`): not one of today's steps but one step of its
   own (`Step` "ends", its values the three rows, `fightends.Ends`): the fight's event generator,
   the ender and each ticked row's parts. Its weenies, event file and signals are counted by `summary`.
7. Credit and the way on (piece 7, `fightcredit.build`), when either row is ticked: one step of its own, last
   (`Step` "credit", its values `fightcredit.Then`); the page works out how the way on's weenie is had (picked,
   copied or a placeholder) as it runs it. Counted by `summary` too.
8. The way in (`fightgate.build`), when ticked: one step of its own, after everything (`Step` "way in", its values
   `fightgate.Gate`): a portal or a door he places on the way into the room, nothing of the fight's tree touched, so
   every start writes the same bytes with it and without. Unticked, there is no such step.

**A creature another fight already uses**: the project's own creature that a fight of
the project already spawns (`used_by`) is asked about when picked, as a Base ACE weenie is at "+ Add":
"Make a copy for this project" (`Wave.copy`, `Answers.boss_copy`: its creature step runs on a copy,
`copies.PROJECT`, so the other fight's weenie is left as it is), "Use it as it is" (today's way: it is
given this fight's signals beside its own) or Cancel. One that no fight uses is used as it is, unasked.

`refs_of` finds, after each step, the box the next steps hang from (the holder, a wave's generator,
the boss's generator, the boss): what the step made, read from the draft, never guessed. `summary`
works out the one line of what Next will make from the answers alone.
"""
from dataclasses import asdict, dataclass, field

from ..weenie.identity import camel
from . import fightall as FA
from . import fightcount as FCT
from . import fightcredit as FCR
from . import fightends as FE
from . import fightgate as FGATE
from . import fightgroups as FG
from . import fightstarts as FS
from . import fightwaves as FWV
from . import links as lk
from . import templates as tm
from . import waves as W

HOLDER, BOSS_GEN, BOSS = "holder", "boss gen", "boss"
COPY, OWN = "copy", "own"           # what a Base ACE weenie becomes: `copies.COPY` / `copies.OWN`
WCID, STUB = "wcid", "placeholder"  # a pick, as the page's weenie list gives it back
MOST_WAVES = W.MOST_WAVES
SIGHT = 10.0                        # "Starts when a player arrives": its "Sees players within"
DELAY = W.DELAY                     # "Seconds before a wave appears"
REWARD_SECONDS = 60.0               # the Reward template's "Gone after (seconds)"

NEED_NAME = "Give the fight a name: its weenies and signals are named from it."
NEED_LETTERS = "The name needs letters: its signals are made from it."
NEED_CREATURE = "Choose a creature, or take the wave out."
NEED_GROUP = "Choose a creature, or take the group out."
NEED_BOSS = "Choose the boss, or No boss."
NEED_ITEM = "Choose what appears, or untick it."
NEED_EVENT = "Give the event a name, with no spaces."
NEED_WAVE = "A fight needs a wave."
NEED_SECONDS = f"At least {FWV.MIN_DELAY:g} s: with none, the coordinator never hears the wave appear."


@dataclass
class Group:
    """A wave's further group (piece 10, `fightgroups.py`): B, C... after the wave's own, A."""
    pick: tuple = None
    count: int = 1
    copy: bool = False
    after: float = FG.AFTER         # seconds after the group before it, in the same wave


@dataclass
class Wave:
    pick: tuple = None              # (WCID, wcid) or (STUB, name); None: not chosen yet
    count: int = 1
    copy: bool = False              # a creature another fight uses, answered "Make a copy" (`used_by`)
    groups: list = field(default_factory=list)   # [Group]: B, C...; none, a wave of one group as today
    delay: float = None             # its own seconds after its signal (`fightwaves.py`); None: `Answers.delay`


@dataclass
class Answers:
    """What the form holds."""
    name: str = ""
    sight: float = SIGHT
    says: str = ""
    waves: list = field(default_factory=lambda: [Wave()])
    delay: float = DELAY
    boss: bool = True
    boss_pick: tuple = None
    boss_copy: bool = False         # the boss: another fight's creature, answered "Make a copy"
    reward: bool = False
    reward_pick: tuple = None
    reward_count: int = 1
    reward_seconds: float = REWARD_SECONDS
    event: bool = False
    event_name: str = ""            # empty: <Stem>Cleared
    ends: FE.Ends = field(default_factory=FE.Ends)   # "It also ends, and resets" (piece 6, `fightends.py`)
    then: FCR.Then = field(default_factory=FCR.Then)  # the way on and credit (piece 7, `fightcredit.py`)
    more: list = field(default_factory=list)          # [fightall.Boss]: bosses after the first; any, it ends when all are dead
    end: str = ""                                     # "" (the boss, all of these, the last wave) or a count (`fightcount.END`)
    count: FCT.Count = field(default_factory=FCT.Count)   # the count that ends it (`fightcount.py`)
    start: FS.Start = field(default_factory=FS.Start)  # what starts it (`fightstarts.py`): a player arriving by default
    where: int = None               # the landblock the fight stands in (`fightstarts.py`), None: not asked
    gate: FGATE.Gate = field(default_factory=FGATE.Gate)   # the way in (`fightgate.py`): unticked by default


@dataclass
class Step:
    key: str                        # `links.STEPS`
    at: object                      # None (the tree's first node), HOLDER, ("wave", k), ("group", k, j), BOSS_GEN or BOSS
    values: dict                    # the answers its small form would give back, for `step.ask` alone
    picked: tuple = None            # (what, value, count): the weenie list's answer, for a step that searches
    stock: str = ""                 # COPY or OWN: the answer for a Base ACE weenie picked
    makes: str = ""                 # the name the box it makes is known by afterwards (`refs_of`)
    own_copy: bool = False          # the project's own creature picked, copied (`copies.PROJECT`): another fight uses it


def stem_of(name):
    return camel(str(name or "").strip())


def names(name):
    """Every name the fight is given, from its own: {what: name}."""
    name = str(name or "").strip()
    s = stem_of(name)
    return {"holder": name, "start gen": f"{name} Start", "boss gen": f"{name} Boss Gen",
            "start": f"{s}Start", "reset": f"{s}Reset", "seen": camel(f"{name} Start Seen"),
            "finished": f"{s}WavesDone", "boss dead": f"{s}BossDead", "event": f"{s}Cleared",
            **{k: v for k, v in W.signals(s, 1).items() if k in ("spawned", "killed")}}


def delays_of(a):
    """Each wave's seconds after its signal: its own, else the form's one number (`Answers.delay`)."""
    return [float(a.delay if w.delay is None else w.delay) for w in a.waves]


def event_of(a):
    return str(a.event_name or "").strip() or names(a.name)["event"]


def problems(a, type_of=None):
    """{field: words} for what cannot be left empty: "name", ("wave", i) (0-based), "waves", "boss",
    "reward", "event", and piece 7's "way" and "credit" (`fightcredit.problems`; `type_of(wcid)`: a weenie's
    WeenieType, or None). Empty when Next may go on."""
    out = {}
    name = str(a.name or "").strip()
    if not name:
        out["name"] = NEED_NAME
    elif not stem_of(name) or not stem_of(name)[0].isalpha():
        out["name"] = NEED_LETTERS
    if not a.waves:
        out["waves"] = NEED_WAVE
    for i, w in enumerate(a.waves):
        if w.pick is None:
            out[("wave", i)] = NEED_CREATURE
        if delays_of(a)[i] < FWV.MIN_DELAY:
            out[("seconds", i)] = NEED_SECONDS
        for j, g in enumerate(w.groups, 1):
            if g.pick is None:
                out[("group", i, j)] = NEED_GROUP
    if a.boss and a.boss_pick is None:
        out["boss"] = NEED_BOSS
    if a.reward and a.reward_pick is None:
        out["reward"] = NEED_ITEM
    if a.event:
        try:
            tm.check_name("event", event_of(a))
        except ValueError:
            out["event"] = NEED_EVENT
    out.update(FCR.problems(a.then, a.boss, type_of, name or "Fight"))
    out.update(FA.problems(a))                   # all of these are dead (`fightall.py`)
    if ends_on_count(a):
        out.update(FCT.problems(a.count))        # a count reaches a number (`fightcount.py`)
    out.update(FS.problems(a.start, name or "Fight", signals_of(a, mine=True)))
    credit = FCR.quest_of(a.then, name or "Fight") if a.then.credit else ""
    out.update(FGATE.problems(a.gate, name or "Fight", type_of, credit))   # the way in (`fightgate.py`)
    return out


def _defaults(key, values):
    """The values a step's small form gives back: its questions' own defaults, then the answers."""
    step = lk.STEPS[key]
    t = tm.BY_KEY[step.template]
    got = {p.key: p.default for p in t.params if p.key in step.ask}
    got.update(values)
    return got


def ends_on_count(a):
    return a.end == FCT.END


def after_words(a):
    """What the fight's end waits for, in the words after "minutes after" (`fightends.what_is`): the count reached, all
    of the bosses dead, the boss's death, or the last wave. Only the words on the form change; nothing written does."""
    if ends_on_count(a):
        return FE.AFTER_COUNT
    return FE.AFTER_ALL if a.more else FE.what_is(bool(a.boss))


def done_signal(a):
    """The signal the end hears: the boss's death, or the last wave's end, or the count reached."""
    n = names(a.name)
    if ends_on_count(a):
        return FCT.names(a.name, a.count.name)["reached"]
    return n["boss dead"] if a.boss else n["finished"]


def plan(a, event_there=False):
    """The steps, in order (`Step`), that build the fight of these answers by hand. `event_there`: the
    project's folders already hold an event of that name, so no new event file."""
    n = names(a.name)
    steps = [Step("waves", None, _defaults("waves", {
        "name": n["holder"], "waves": len(a.waves), "start_signal": n["start"],
        "finished_signal": n["finished"], "destruct_signal": "", "delay": float(a.delay)}), makes=HOLDER)]
    if a.start.kind == FS.ARRIVES:                           # today's step, the same bytes as before
        steps.append(Step("arrival", HOLDER, _defaults("arrival", {
            "stem": n["start gen"], "signal": n["start"], "off_signal": n["reset"],
            "text": str(a.says or "").strip(), "sight": float(a.sight)})))
    if a.start.kind != FS.ARRIVES or a.where is not None:   # not one of today's steps (`fightstarts.build`)
        steps.append(Step(FS.KEY, HOLDER, {"start": asdict(a.start), "says": str(a.says or "").strip(),
                                           "where": a.where}))
    each = delays_of(a)                                      # each wave's own seconds (`fightwaves.py`)
    if each and len(set(each)) > 1:
        steps[0].values.update(delay=each[0], delays=each)
    elif each:
        steps[0].values["delay"] = each[0]
    for k, w in enumerate(a.waves, 1):
        steps.append(Step("creature", ("wave", k), {}, (w.pick[0], w.pick[1], int(w.count)), COPY,
                          own_copy=bool(w.copy and w.pick[0] == WCID)))
    groups = [[k, [float(g.after) for g in w.groups]] for k, w in enumerate(a.waves, 1) if w.groups]
    if groups:                                               # piece 10: not one of today's steps (`fightgroups.build`)
        steps.append(Step(FG.KEY, HOLDER, {"groups": groups}))
        for k, w in enumerate(a.waves, 1):
            for j, g in enumerate(w.groups, 1):
                steps.append(Step("creature", ("group", k, j), {}, (g.pick[0], g.pick[1], int(g.count)), COPY,
                                  own_copy=bool(g.copy and g.pick[0] == WCID)))
    if a.boss:
        steps.append(Step("signal", HOLDER, _defaults("signal", {
            "name": n["boss gen"], "signal": n["finished"], "stop_signal": ""}), makes=BOSS_GEN))
        steps.append(Step("creature", BOSS_GEN, {}, (a.boss_pick[0], a.boss_pick[1], 1), COPY, makes=BOSS,
                          own_copy=bool(a.boss_copy and a.boss_pick[0] == WCID)))
        for k, b in enumerate(a.more, 2):                    # every boss a row of the bosses' generator
            steps.append(Step("creature", BOSS_GEN, {}, (b.pick[0], b.pick[1], 1), COPY, makes=(BOSS, k),
                              own_copy=bool(b.copy and b.pick[0] == WCID)))
        if FA.ends_all(a):                                   # all of these are dead: the count of their deaths
            steps.append(Step(FA.KEY, BOSS_GEN, {"bosses": 1 + len(a.more), "done": n["boss dead"]}))
        elif not ends_on_count(a):                           # a count's end: the boss's death ends nothing
            steps.append(Step("death send", BOSS, _defaults("death send", {"signal": n["boss dead"]})))
    done = done_signal(a)
    if a.reward:
        steps.append(Step("reward", HOLDER, _defaults("reward", {
            "gen_name": "", "signal": done, "seconds": float(a.reward_seconds)}),
            (a.reward_pick[0], a.reward_pick[1], int(a.reward_count)), OWN))
    if a.event:
        event = event_of(a)
        steps.append(Step("hear start event", HOLDER, _defaults("hear start event", {"signal": done, "event": event})))
        if not event_there:
            steps.append(Step("new event", HOLDER, _defaults("new event", {"event": event, "state": "Off"})))
    steps.append(Step(FE.KEY, HOLDER, asdict(a.ends)))      # piece 6: not one of today's steps (`fightends.build`)
    if ends_on_count(a):                                     # a count reaches a number (`fightcount.build`)
        steps.append(Step(FCT.KEY, HOLDER, asdict(a.count)))
    if a.then.way or a.then.credit:                          # piece 7: nor this (`fightcredit.build`)
        steps.append(Step(FCR.KEY, HOLDER, asdict(a.then)))
    if a.gate.on:                                            # the way in: nor this, and last (`fightgate.build`)
        steps.append(Step(FGATE.KEY, HOLDER, asdict(a.gate)))
    return steps


def refs_of(step, d, made):
    """{name: WCID} for the boxes this step made that later steps hang from: the holder and each
    wave's generator (read from `Draft.made_by`), the boss's generator, the boss. `made`: the WCIDs
    new in the draft since the step began; a creature step that made nothing used the weenie picked."""
    if step.key == "waves":
        out = {}
        for w in made:
            role = (d.made_by.get(w) or {}).get("role", "")
            if role == W.HOLDER:
                out[HOLDER] = w
            elif role.startswith(W.WAVE + " "):
                out[("wave", int(role.split()[-1]))] = w
        return out
    if step.key == FG.KEY:
        out = {}
        for w in made:
            got = FG.parse_role((d.made_by.get(w) or {}).get("role"))
            if got is not None:
                out[("group", got[0], got[1])] = w
        return out
    if not step.makes:
        return {}
    if made:
        return {step.makes: made[0]}
    if step.picked is not None and step.picked[0] == WCID:
        return {step.makes: int(step.picked[1])}
    return {}


def _new(pick, stock, copies, own_copy=False):
    """How many new weenies a pick makes: a placeholder 1, a Base ACE weenie copied 1, another fight's
    creature copied 1, else 0."""
    if pick is None:
        return 0
    if pick[0] == STUB or own_copy:
        return 1
    return 1 if copies and stock(int(pick[1])) else 0


def signals_of(a, mine=False):
    """The signals the fight uses, each once, in the order they are made. `mine`: only those it makes for itself
    (not a signal picked to start it, which something else sends)."""
    n = names(a.name)
    s = stem_of(a.name)
    start = [] if mine and a.start.kind == FS.SIGNAL else FS.own_signals(a.start, a.name)
    out = [n["start"], n["reset"]] + start + W.signals(s, max(1, len(a.waves)))["waves"] + [
        n["spawned"], n["killed"], n["finished"]]
    if a.boss and not ends_on_count(a):
        out.append(n["boss dead"])
    if ends_on_count(a):
        c = FCT.names(a.name, a.count.name)
        out += [c["up"], c["down"], c["reached"]]
    e = FE.names(a.name)
    out += ([e["seen"], e["nobody"]] if a.ends.gone else []) + ([e["time up"]] if a.ends.time else [])
    if FCR.appears(a.then):
        out.append(FCR.names(a.name)["gone"])
    return out


def summary(a, stock=lambda _w: False, event_there=False, running_there=False, start_event_new=False):
    """(new weenies, new event files, signals) Next makes from these answers. `stock(wcid)`: whether a
    WCID picked is a Base ACE weenie, not the project's; `running_there`: the fight's <Stem>Running has a file;
    `start_event_new`: "An event is on" names an event neither the project nor Base ACE has (its file is written)."""
    weenies = len(a.waves) + 2 + FS.new_weenies(a.start)   # the holder, coordinator and waves; the start's
    weenies += 2 + 2 * (int(a.ends.gone) + int(a.ends.time) + int(a.ends.after))   # piece 6's (`fightends`)
    weenies += sum(_new(w.pick, stock, True, w.copy) for w in a.waves)
    weenies += sum(1 + _new(g.pick, stock, True, g.copy) for w in a.waves for g in w.groups)   # piece 10's
    if a.boss:
        weenies += 1 + _new(a.boss_pick, stock, True, a.boss_copy)
        weenies += sum(_new(b.pick, stock, True, b.copy) for b in a.more)   # each boss after the first, if copied
        weenies += int(FA.ends_all(a))       # the counter of their deaths (`fightall`)
    weenies += int(ends_on_count(a))         # the count's controller (`fightcount`)
    if a.reward:
        weenies += 1 + _new(a.reward_pick, stock, False)
    t = a.then                               # piece 7's (`fightcredit`): the generator and its timer, a weenie made
    if t.way:
        weenies += 2 if FCR.appears(t) else 0
        weenies += 1 if t.kind == FCR.CLICK else 0     # the door clicked through, made (its look only read)
        if t.pick is not None and t.pick[0] == STUB:
            weenies += 1
        elif t.pick is not None and FCR.changes_weenie(t) and stock(int(t.pick[1])):
            weenies += 1
    g = a.gate                               # the way in's (`fightgate`): a Base ACE portal or door copied (a key is
    if g.on and g.kind in FGATE.BUILT and g.pick is not None and stock(int(g.pick[1])):   # copied only lacking a code)
        weenies += 1
    events = (1 if a.event and not event_there else 0) + (0 if running_there else 1) + (
        1 if start_event_new and a.start.kind == FS.EVENT else 0)
    signals = len(signals_of(a)) + ((1 + len(a.more)) if FA.ends_all(a) else 0)   # each boss's death, counted
    return weenies, events, signals


def used_by(enc, wcid, project_folders):
    """The fights of the project that already use this weenie: [(top WCID, its name)], in WCID order, empty
    when none does. The rule: a fight uses a weenie when a weenie in the project's folders
    spawns it by a generator row (not treasure, not a placeholder: `model.link`'s `spawned_by`), and the
    fight is the top of that chain - climbed through spawners in the project's folders to one nothing there
    spawns, as Explorer ▸ Scripted fights lists a fight by its top generator. Read from the folders as read
    (`enc`), so a fight still unsaved in another tab is not seen."""
    if enc is None or wcid is None:
        return []

    def ours(w):
        part = enc.part(w)
        return part is not None and lk.within(part.path, project_folders)

    def spawners(w):
        return sorted({p for p, _s in enc.spawned_by.get(w, ()) if ours(p)})

    tops, seen, stack = set(), {int(wcid)}, spawners(int(wcid))
    while stack:
        w = stack.pop()
        if w in seen:
            continue
        seen.add(w)
        up = spawners(w)
        if up:
            stack.extend(p for p in up if p not in seen)
        else:
            tops.add(w)
    if not tops and len(seen) > 1:              # a ring of generators spawning each other: its lowest, as the tree
        tops.add(min(seen - {int(wcid)}))
    return [(w, enc.part(w).name) for w in sorted(tops)]
