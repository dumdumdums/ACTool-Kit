"""A step that goes on to one of two: on a signal of the fight, one of two ways, each sending a signal of its own and
bringing what it brings. Stock's cases
(the Dec 17 review): Geraine 45708 at 75% sends a signal and deletes itself, the boss replaced; a coordinator choosing
by a count. No Qt here; the window is `panels/encounters/fighteitherform.py`, offered on "In order" beside "+ wave"
(`fightorder.py`), and "In order" shows it as a step of its own (`fightsteps.py`, "One of two").

**The shape** (the design; only the button was drawn). Fight "Pit Arena", the step named "Choice"
(stem `PitArenaChoice`):

* **"Pit Arena Choice"**, an unseen controller with the Taunt Controller's look, hearing within 200 m
  (`fightends.unseen_controller`), a row of the fight's event generator (`fightends.holder_of`): made when the fight
  starts, gone when it stops, so a fresh one each fight and no reset needed (as the count's controller).
* It hears **one signal of the fight** (`Either.hears`: one the fight already has - the waves' end, a wave's signal,
  a count's - or a new name, which a creature's when can then send) and goes **once a fight**: on hearing it,
  InqMyQuestSolves `PitArenaChoiceWent@Once` max 0; its QuestSuccess stamps `PitArenaChoiceWent` and makes the choice:
  * **by chance**: InqMyQuestSolves `PitArenaChoiceWent@Roll` min 1 (just stamped, so it passes) and two QuestSuccess
    sets of that name, way A's probability its chance over 100 and way B's 1: one roll, A when it is under A's chance
    (the running totals piece 5 writes, `fightchance.ladder`);
  * **by an event**: InqEvent `<event>`; EventSuccess `<event>` is way A (the event on), EventFailure way B;
  * **by the count**: the count is kept on the count's own controller (`fightcount.py`) and InqMyQuestSolves reads
    only the emoter's own quests, so the choice sends `PitArenaChoiceAsk` and **the count's controller answers**:
    two more sets on it, on hearing `PitArenaChoiceAsk` InqMyQuestSolves `<Count>@Choice` min N, its QuestSuccess way
    A (at least N), its QuestFailure way B.
* **Each way** sends its signal: `PitArenaChoiceA` / `PitArenaChoiceB`, or, for "the fight ends", the fight's end
  itself (the ender's `done`: `<Fight>BossDead`, the count reached...), so everything that hangs on the end runs. What
  a way brings:
  * "nothing more" - its signal only, for a creature's when that hears it ("it hears a signal", `fightwhens.py`);
  * "the fight ends" - above;
  * "a creature comes" - today's "A signal generator" (`templates.signal_generator` through `templates.call`, the same
    bytes as "+ Add" writes), "Pit Arena Choice A", hearing its way's signal, a row of the event generator, given
    GeneratorDestructionType Destroy (as piece 6 gives the boss's), and under it today's "A creature" (run by the page
    as "+ wave" runs it: a Base ACE creature copied); ticked "its death ends the fight", today's "When it dies, send a
    signal" with the fight's end (`templates.death_send`): the boss replaced, stock's own case.

Records (`Draft.made_by`): the controller's, template "either", role "controller", the holder its group, the answers
(`Either`) and the names; each way's generator keeps the "signal" record `templates.call` makes, with "fight",
"piece" ("either"), "either" (the controller) and "way" ("A", "B") added, as `fightall.py` adds to its counter's.
Carried by the fight file with the rest (`fightfile.py`: every record of the tree's weenies, every WCID in it moved).
A fight without the step has none of this and writes what it wrote before.

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`,
`EmoteManager.cs` under `WorldObjects/Managers/`):

* **A signal heard**: OnLocalSignal runs the ReceiveLocalSignal set of the whole message (`EmoteManager.cs:2056-2059`);
  LocalSignal goes to every object of the sender's landblock hearing within its own radius, never the sender, at once
  (`EmoteManager.cs:855-862`, `Entity/Landblock.cs:986-1000`). A hearer running a set hears nothing
  (`EmoteManager.cs:1585`): no set here holds a wait (`ExecuteEmote` waits only for motions, turns and casts,
  `:66, 1507`), so each runs through at once with its nested sets (`:1594-1691`), and nothing is busy when the next
  signal comes.
* **The pick by chance**: InqMyQuestSolves runs the QuestSuccess or QuestFailure sets of its own message, nested
  (`EmoteManager.cs:666-677`), through `GetEmoteSet` (`:1513-1555`): the sets of that category and whole message, any
  case (`:1525-1526`), one roll in [0, 1) (`:1549`), the sets whose probability is above it, lowest first, the first
  taken (`:1550, 1554`). So A (probability c/100) runs when the roll is under c/100 and B (probability 1) otherwise:
  c% and (100 - c)%.
* **The marks**: StampMyQuest on the emoter itself (`EmoteManager.cs:1266-1279`, `:1864-1880`), kept in memory on the
  controller (`Managers/QuestManager.cs:138-160, 173-215`); InqMyQuestSolves passes when min <= the count <= max, a
  missing entry 0 (`QuestManager.cs:508-522`), the name before "@" the count (`:495-505`): `@Once` and `@Roll` are
  two sets on one mark, and a mark on a controller made fresh each fight is fresh each fight.
* **By an event**: InqEvent asks `EventManager.IsEventStarted` and runs EventSuccess (on) or EventFailure (otherwise)
  of its own message (`EmoteManager.cs:478-481`); an event the server's table lacks is not on
  (`Managers/EventManager.cs:100-112`), the name before "@" the event (`:171-179`); asking an event with a start time
  due may start or stop it there and then (`:114-127`): the toolkit writes none with times (a new one, Off,
  `fightsignals.write_events`).
* **By the count**: the count's controller's sets are `fightcount.py`'s (read there): a count held in memory on it,
  InqMyQuestSolves against its own count (`QuestManager.cs:508-522`); the ask is a LocalSignal heard within its 200 m.
* **A creature that comes**: Generate makes every -1 row (`EmoteManager.cs:370-374`, `WorldObject_Generators.cs:110-178,
  657-688`); a generator destroyed with its event takes what it made with Destroy (`WorldObject_Generators.cs:511-515,
  538-559`, `fightends.py`); a Death set's signal at no delay goes at once (`templates.death_send`, `fightall.py`).

What remains possible, said here so the in-game try can look for it: the signal heard sent before the controller is
made (in the first 5 to 10 s of the fight, while the event generator follows the event, `fightends.py`) is not heard;
a boss replaced by a when's "kills itself" dies (`fightwhens.py`, KillSelf): its own death signal ends the fight; its
"deletes itself" (`fightwhens.py`, DeleteSelf) removes it with no death, so no death signal is sent.

the whole design; the names ("<Fight> <Name>", "<Fight> <Name> A",
`<Stem><Name>A`, `...B`, `...Ask`, `...Went`); one controller a step, under the event generator; once a fight; chance 1
to 99 for way A; by the count "at least N", 0 to 100; the event's file written Off when neither the project nor Base ACE
has it; the three things a way brings; a creature that comes asked after the window, as "+ wave" asks its own; offered
on "In order" only (not on the form); a fight made before piece 6 not offered it; two such steps a fight at most;
"Take this step out" on its card.
"""
from dataclasses import asdict, dataclass, field

from ..weenie.identity import camel
from . import draft as D
from . import fightcount as FCT
from . import fightends as FE
from . import fightsignals as FSG
from . import model as M
from . import templates as tm

KEY = "either"
CONTROLLER = "controller"
CHANCE, COUNT, EVENT = "chance", "count", "event"
SIGNAL, ENDS, CREATURE = "signal", "end", "creature"
WAYS = ("A", "B")
MOST = 2                                  # such steps a fight
INQ_EVENT = M.ENUMS["EmoteType"]["InqEvent"]
EVENT_SUCCESS = M.ENUMS["EmoteCategory"]["EventSuccess"]
EVENT_FAILURE = M.ENUMS["EmoteCategory"]["EventFailure"]

# what the screen says
ADD = "+ a step that goes on to one of two"
ADD_TIP = ("On a signal of the fight, one of two ways - by chance, by a count or by an event - each sending its own "
           "signal and bringing a creature, the fight's end, or nothing more")
STEP_WORD = "One of two"
BY_WORDS = {CHANCE: "by chance", COUNT: "by the count", EVENT: "by an event"}
KIND_WORDS = {SIGNAL: "nothing more (its signal only)", ENDS: "the fight ends", CREATURE: "a creature comes"}
HEAD = {CHANCE: "by chance: A {a}%, B {b}%", COUNT: "by the count {count}: A at least {n}, else B",
        EVENT: "by the event {event}: A while it is on, else B"}
WHEN = "when it hears {signal}, once a fight"
WAY_LINE = "{k}: sends {signal}, {what}"
BRINGS = "{what} comes"
BRINGS_ENDS = "{what} comes; its death ends the fight"
NOTHING_MORE = "nothing more"
THE_END = "the fight ends"
TAKE_OUT = "Take this step out"
NEED_NAME = "Give the step a name with letters: its signals are named from it."
NEED_HEARS = "Pick the signal it goes on."
NEED_CHANCE = "Way A's chance is 1 to 99%: way B has the rest."
NEED_COUNT = "Pick the count it reads: the fight has none (a count is made on the form, with \"a count reaches a number\")."
NEED_AT_LEAST = "The count's number is 0 to 100."
NEED_EVENT = "Give the event a name, with no spaces."
NEED_OWN = "It cannot go on a signal of its own."
NEED_TAKEN = "This fight already has a step named so: give it another name."
NEED_MOST = f"A fight has at most {MOST} such steps."
NOT_PIECE_6 = "{label} was made before fights ended and reset: make it again to give it a step that goes on to one of two."


@dataclass
class Way:
    """What a way brings (SIGNAL, ENDS or CREATURE) and, for a creature, whether its death ends the fight."""
    kind: str = SIGNAL
    ends: bool = False


@dataclass
class Either:
    name: str = "Choice"
    hears: str = ""
    by: str = CHANCE
    chance: int = 50                      # way A's, in percent; B has the rest
    count: int = None                     # the count's controller (`fightcount.counts`)
    at_least: int = 1
    event: str = ""
    a: Way = field(default_factory=Way)
    b: Way = field(default_factory=Way)


def from_values(v):
    """An `Either` from its record's values (the names it also holds left out)."""
    v = dict(v or {})
    known = Either.__dataclass_fields__
    e = Either(**{k: x for k, x in v.items() if k in known and k not in ("a", "b")})
    e.a, e.b = Way(**dict(v.get("a") or {})), Way(**dict(v.get("b") or {}))
    return e


def names(fight, step):
    """Every name a step is given, from the fight's and its own."""
    f, s = str(fight or "").strip(), str(step or "").strip()
    stem = camel(f) + camel(s)
    return {"controller": f"{f} {s}", "A gen": f"{f} {s} A", "B gen": f"{f} {s} B", "stem": stem,
            "A": f"{stem}A", "B": f"{stem}B", "ask": f"{stem}Ask", "went": f"{stem}Went"}


def problems(e, own=(), taken=()):
    """{field: words} for what cannot be made: "name", "hears", "chance", "count", "at_least", "event". `own`: the
    signals the step would send; `taken`: the stems of the fight's other such steps."""
    out = {}
    stem = camel(str(e.name or "").strip())
    if not stem or not stem[0].isalpha():
        out["name"] = NEED_NAME
    elif stem in taken:
        out["name"] = NEED_TAKEN
    hears = str(e.hears or "").strip()
    try:
        tm.check_name("signal", hears)
        if M.signal_key(hears) in {M.signal_key(x) for x in own}:
            out["hears"] = NEED_OWN
    except ValueError:
        out["hears"] = NEED_HEARS
    if e.by == CHANCE and not 1 <= int(e.chance) <= 99:
        out["chance"] = NEED_CHANCE
    if e.by == COUNT:
        if e.count is None:
            out["count"] = NEED_COUNT
        if not 0 <= int(e.at_least) <= 100:
            out["at_least"] = NEED_AT_LEAST
    if e.by == EVENT:
        try:
            tm.check_name("event", e.event)
        except ValueError:
            out["event"] = NEED_EVENT
    return out


# ---- reading ------------------------------------------------------------------------------------

def steps_of(made, root):
    """[(controller wcid, values)] of the fight's steps that go on to one of two, in WCID order."""
    return sorted((w, dict(r.get("values") or {})) for w, r in (made or {}).items()
                  if isinstance(r, dict) and r.get("template") == KEY and r.get("role") == CONTROLLER
                  and r.get("group") == root)


def gens_of(made, controller):
    """{"A"/"B": wcid} of a step's ways' generators."""
    return {r.get("way"): w for w, r in (made or {}).items()
            if isinstance(r, dict) and r.get("piece") == KEY and r.get("either") == controller and r.get("way")}


def taken_of(made, root):
    """The CamelCase names of the fight's steps that go on to one of two (a new one may not share one)."""
    return {camel(str(v.get("name") or "").strip()) for _w, v in steps_of(made, root)}


def why_not(made, root):
    """Why the step cannot be added to this fight, or ""."""
    if FE.read(made, root) is None:
        return NOT_PIECE_6.format(label=str(root))
    if len(steps_of(made, root)) >= MOST:
        return NEED_MOST
    return ""


def way_signal(v, k):
    """The signal way `k` sends: the fight's end for "the fight ends", else its own."""
    way = (v.get(k.lower()) or {})
    return v.get("done", "") if way.get("kind") == ENDS else v.get(k, "")


def step_words(v, name_of, count_name=""):
    """(head, when, [way lines]) of a step for "In order"."""
    e = from_values(v)
    head = HEAD[e.by].format(a=int(e.chance), b=100 - int(e.chance), count=count_name or "?", n=int(e.at_least),
                             event=e.event)
    lines = []
    for k, way in (("A", e.a), ("B", e.b)):
        what = NOTHING_MORE if way.kind == SIGNAL else THE_END
        if way.kind == CREATURE:
            who = name_of(k) or "no creature yet"
            what = (BRINGS_ENDS if way.ends else BRINGS).format(what=who)
        lines.append(WAY_LINE.format(k=k, signal=way_signal(v, k), what=what))
    return head, WHEN.format(signal=e.hears), lines


# ---- writing ------------------------------------------------------------------------------------

def _set(w, category, quest, actions, probability=1):
    es = D.emote_set(w, category, quest, probability)
    es.actions = [dict(a, order=i) for i, a in enumerate(actions)]
    w.emotes.append(es)


def controller_sets(w, e, n, sig_a, sig_b):
    """The controller's sets (module docstring), written afresh."""
    w.emotes = []
    went = n["went"]
    if e.by == CHANCE:
        choice = D.action(0, tm.INQ_MY_SOLVES, message=f"{went}@Roll", min=1)
    elif e.by == EVENT:
        choice = D.action(0, INQ_EVENT, message=str(e.event).strip())
    else:
        choice = D.action(0, tm.LOCAL_SIGNAL, message=n["ask"])
    _set(w, tm.RECEIVE, str(e.hears).strip(), [D.action(0, tm.INQ_MY_SOLVES, message=f"{went}@Once", max=0)])
    _set(w, tm.QUEST_SUCCESS, f"{went}@Once", [D.action(0, tm.STAMP_MY, message=went), choice])
    if e.by == CHANCE:
        _set(w, tm.QUEST_SUCCESS, f"{went}@Roll", [D.action(0, tm.LOCAL_SIGNAL, message=sig_a)],
             round(int(e.chance) / 100.0, 2))
        _set(w, tm.QUEST_SUCCESS, f"{went}@Roll", [D.action(0, tm.LOCAL_SIGNAL, message=sig_b)])
    elif e.by == EVENT:
        ev = str(e.event).strip()
        _set(w, EVENT_SUCCESS, ev, [D.action(0, tm.LOCAL_SIGNAL, message=sig_a)])
        _set(w, EVENT_FAILURE, ev, [D.action(0, tm.LOCAL_SIGNAL, message=sig_b)])


def _ask_key(n, count_quest):
    return f"{count_quest}@{n['stem']}"


def count_sets(w, n, count_quest, at_least, sig_a, sig_b):
    """The count's controller's two more sets: it answers the ask (module docstring)."""
    q = _ask_key(n, count_quest)
    _set(w, tm.RECEIVE, n["ask"], [D.action(0, tm.INQ_MY_SOLVES, message=q, min=int(at_least))])
    _set(w, tm.QUEST_SUCCESS, q, [D.action(0, tm.LOCAL_SIGNAL, message=sig_a)])
    _set(w, tm.QUEST_FAILURE, q, [D.action(0, tm.LOCAL_SIGNAL, message=sig_b)])


def _drop_count_sets(w, n, count_quest):
    keys = {M.signal_key(n["ask"]), M.signal_key(_ask_key(n, count_quest))}
    w.emotes = [es for es in w.emotes if M.signal_key(es.fields.get("quest") or "") not in keys]


def build(d, root, e):
    """The step (module docstring): its controller, the count's two sets if by the count, and each "a creature
    comes" way's generator (its creature is the page's next step, `ends_on`). One step of the draft."""
    made = d.made_by
    rec = made.get(root) or {}
    if rec.get("template") != "waves" or rec.get("role") != "holder":
        raise ValueError(f"{d.label(root)} is not a fight's waves holder.")
    if FE.read(made, root) is None:
        raise ValueError(NOT_PIECE_6.format(label=d.label(root)))
    if len(steps_of(made, root)) >= MOST:
        raise ValueError(NEED_MOST)
    name = (rec.get("values") or {}).get("name") or d.name_of(root)
    n = names(name, e.name)
    taken = taken_of(made, root)
    ender = FE.parts(made, root).get(FE.ENDER)
    done = ((made.get(ender) or {}).get("values") or {}).get("done", "")
    sig = {k: (done if way.kind == ENDS else n[k]) for k, way in (("A", e.a), ("B", e.b))}
    bad = problems(e, [n["A"], n["B"], n["ask"]], taken)
    if e.by == COUNT and e.count is not None and e.count not in dict(FCT.counts(made, root)):
        bad["count"] = NEED_COUNT
    if bad:
        raise ValueError(next(iter(bad.values())))
    under = FE.holder_of(made, root)
    w = FE.unseen_controller(d, n["controller"])
    controller_sets(w, e, n, sig["A"], sig["B"])
    said = [f"A new unseen controller {d.label(w.class_id)}: on hearing \"{e.hears}\", once a fight, it goes "
            f"{BY_WORDS[e.by]} to way A (\"{sig['A']}\") or way B (\"{sig['B']}\")."]
    said += D.add_spawn(d, under, w.class_id, 1)
    if e.by == COUNT:
        cv = dict(FCT.counts(made, root))[e.count]
        count_sets(d.weenie(e.count), n, cv.get("quest", ""), e.at_least, sig["A"], sig["B"])
        said.append(f"{d.label(e.count)} answers \"{n['ask']}\": at least {int(e.at_least)} on its count, way A, "
                    f"else way B.")
    if e.by == EVENT:
        said += FSG.write_events(d, [e.event])
    d.made_by[w.class_id] = {"template": KEY, "role": CONTROLLER, "group": root,
                             "values": dict(asdict(e), done=done, **n)}
    for k, way in (("A", e.a), ("B", e.b)):
        if way.kind != CREATURE:
            continue
        before = set(d.new)
        said += tm.call(d, "signal", under, {"name": n[f"{k} gen"], "signal": sig[k], "stop_signal": ""})
        gen = min(x for x in set(d.new) - before if x not in d.stubs and x not in d.copies)
        D.set_prop(d.weenie(gen), D.INT, tm.DESTROY_TYPE, tm.DESTRUCT["Destroy"])
        d.made_by[gen].update({"fight": root, "piece": KEY, "either": w.class_id, "way": k})
        said.append(f"{d.label(gen)} brings way {k}'s creature on \"{sig[k]}\" and, with GeneratorDestructionType "
                    f"Destroy, takes it away when the fight stops.")
    return said


def ends_on(d, root, controller, k):
    """Way `k`'s creature (its generator's rows), ticked "its death ends the fight": today's "When it dies, send a
    signal" with the fight's end. One step of the draft (joined to the step's own by the page)."""
    v = (d.made_by.get(controller) or {}).get("values") or {}
    gen = gens_of(d.made_by, controller).get(k)
    if gen is None:
        raise ValueError(f"Way {k} brings no creature.")
    said = []
    for r in d.peek(gen).rows(D.GENERATOR):
        c = r.get("weenie_Class_Id")
        if c is not None and c != M.PLACEHOLDER:
            said += tm.death_send(d, c, v.get("done", ""))
    return said


def take_out(d, root, controller):
    """"Take this step out": the controller, its ways' generators and what they alone made, and the count's sets.
    One step of the draft."""
    rec = d.made_by.get(controller) or {}
    if rec.get("template") != KEY or rec.get("group") != root:
        raise ValueError(f"{d.label(controller)} is not a step of this fight that goes on to one of two.")
    v = rec.get("values") or {}
    under = FE.holder_of(d.made_by, root)
    said = []
    for k, gen in sorted(gens_of(d.made_by, controller).items()):
        said += FE._take_out(d, under, gen)
        d.made_by.pop(gen, None)
    if v.get("by") == COUNT and v.get("count") in d.made_by:
        cv = (d.made_by.get(v["count"]) or {}).get("values") or {}
        _drop_count_sets(d.weenie(v["count"]), v, cv.get("quest", ""))
    said += FE._take_out(d, under, controller)
    d.made_by.pop(controller, None)
    d._applied = None
    return said + [f"The step \"{v.get('name', '')}\" that went on to one of two is taken out."]
