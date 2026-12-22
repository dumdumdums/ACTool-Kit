"""A count these raise and those lower, and a fight that ends when it reaches a number. No Qt
here; the widgets are section 4 of "From its parts" (`panels/encounters/fightform.py`), and "In order" says the end in
words (`fightsteps.py`).

**The shape**: each crystal sends "Plus1" when
it first shouts and "Minus1" when it dies; one unseen controller stamps a count on Plus1, takes one off on Minus1, and
sends "Kill" when the count reaches 3. Built here the same way (the design; only the button was
drawn): **one unseen controller a count**, "<Fight> <Count> Count", with the Taunt Controller's look
(`fightends.unseen_controller`, hearing within 200 m), hung under the fight's event generator (`fightends.holder_of`),
so it is made when the fight starts and goes when it stops: a fresh count each fight, and no reset needed. It hears two
signals, `<Stem><Count>Up` and `<Stem><Count>Down` ("PitArenaCrystalsUp"); the creatures ticked "+1 when these die" or
"-1 when these die" send one of them on death through today's "When it dies, send a signal"
(`templates.death_send`, the same bytes), and any creature's when can raise or lower it with a row sending one of them
(a signal row, picked from the fight's own signals, `fightsignals.picks`). When the count reaches the number it sends
`<Stem><Count>Reached`, once a fight; offered as the fight's end, that is the signal piece 6's ender and everything
after hang on, in place of the boss's death (`fightends.build`'s `done`), and the boss sends nothing then.

**The controller's sets** (`build`, quest `<Stem><Count>`, "PitArenaCrystals"; N the number):

* on `...Up`: StampMyQuest `PitArenaCrystals`, then InqMyQuestSolves `PitArenaCrystals@Reach` min N (a count that moves one at a time is N
  before it is more, and it is sent once, so no upper bound is needed);
* on `...Down`: InqMyQuestSolves `PitArenaCrystals@Down` min 1; its QuestSuccess: DecrementMyQuest `PitArenaCrystals`
  by 1, then the same test `@Reach` (so a count that goes down to N reaches it too, and never goes below 0);
* QuestSuccess `PitArenaCrystals@Reach`: InqMyQuestSolves `PitArenaCrystalsSent@Once` max 0; its QuestSuccess:
  LocalSignal `<Stem><Count>Reached`, StampMyQuest `PitArenaCrystalsSent` (so it is sent once a fight).

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`,
`EmoteManager.cs` under `WorldObjects/Managers/`):

* **The count is the controller's own, in memory**: StampMyQuest and DecrementMyQuest act on the emoting creature
  itself (`EmoteManager.cs:304-311, 1266-1279`, its target `:1864-1880`); a creature's quests are a list in memory
  (`Managers/QuestManager.cs:138-160`). Stamp is Update: a new entry at 1, then one more each time, refused only at a
  quest row's MaxSolves (`QuestManager.cs:173-215, 282-292, 485-489`): the names must not be quests in the server's
  table. Decrement takes the amount off an entry that exists, with no floor, and does nothing to one that does not
  (`QuestManager.cs:377-405`): so a "-1" first asks for at least 1 (`@Down`), and the count never goes below 0.
* **The test**: InqMyQuestSolves passes when min <= the count <= max, an unset bound no limit, a missing entry 0
  (`QuestManager.cs:508-522`), and runs the QuestSuccess or QuestFailure set of its own message, nested
  (`EmoteManager.cs:667-677`). The name before "@" is the count (`QuestManager.cs:495-505`); the set is found by the
  whole message, any case (`EmoteManager.cs:1513-1527`): so `@Reach`, `@Down` and `@Once` are three sets on one count.
* **Never busy when a signal comes**: a hearer running a set hears nothing (`EmoteManager.cs:1585`); these sets hold
  no wait (`ExecuteEmote` waits only for motions, turns and casts, `:66, 1507`), so each runs through at once with its
  nested sets and IsBusy is false again before the next signal (`:1594-1691`). Signals sent together are counted in turn.
* **A signal** is heard on the sender's landblock, within the hearer's radius, never by the sender
  (`EmoteManager.cs:855-862`, `Entity/Landblock.cs:986-1000`): the controller hears within 200 m.
* **A creature's death sends its signal at once** at no delay after its set's own rows (`templates.death_send`,
  `draft.add_actions`; a Death set's waits are cut off by the corpse, `Creature_Death.cs:96-140`).
* **Made with the fight, gone with it**: the event generator's rows are made when the event starts and destroyed when
  it stops (`fightends.py`, `WorldObject_Generators.cs:476-498, 511-515, 538-559`).

the design; the names ("<Fight> <Count> Count", `<Stem><Count>Up`, `...Down`,
`...Reached`, the quests); one controller a count; the count reached at the number, after a raise or a lowering, sent once a fight; never below 0; a number from 1 to 100; on the form, the creatures' deaths ticked (a wave's
own creatures, each boss), and a when's rows by the signal; the count offered on the form as the fight's end only (a
count that ends nothing, and board 2's "+ a count" under the strip, not built here).
"""
from dataclasses import asdict, dataclass, field

from ..weenie.identity import camel
from . import draft as D
from . import fightends as FE
from . import fightgroups as FG
from . import model as M
from . import templates as tm

KEY = "count"
END = "count"                       # what "It ends when" holds for a count (`fightall.END_COUNT`)
CONTROLLER = "controller"
LEAST, MOST = 1, 100
DECREMENT_MY = M.ENUMS["EmoteType"]["DecrementMyQuest"]

# what the screen says
ENDS_WORDS = "a count reaches a number"
ENDS_STEP = "the count {name} reaches {n}"
COUNT_ROW = ("the count", "reaches")
UP_ROW, DOWN_ROW = "+1 when these die:", "\u22121 when these die:"
COUNT_NOTE = ("An unseen controller keeps the count, made with the fight. A creature's when can raise or lower it too: "
              "a row sending {up} or {down}. It is sent once a fight, when the count is the number.")
NEED_NAME = "Give the count a name with letters: its signals are named from it."
NEED_RANGE = f"The number is {LEAST} to {MOST}."


@dataclass
class Count:
    """A count: its name, the number, and the creatures whose deaths raise and lower it ("wave K", "boss",
    "boss K" on the form)."""
    name: str = "Kills"
    reach: int = 3
    up: list = field(default_factory=list)
    down: list = field(default_factory=list)


def names(fight, count):
    """Every name a count is given, from the fight's and its own."""
    s = camel(str(fight or "").strip()) + camel(str(count or "").strip())
    return {"controller": f"{str(fight or '').strip()} {str(count or '').strip()} Count", "quest": s,
            "up": f"{s}Up", "down": f"{s}Down", "reached": f"{s}Reached", "sent": f"{s}Sent"}


def problems(c):
    """{"count": words} when the count cannot be made, else {}."""
    stem = camel(str(c.name or "").strip())
    if not stem or not stem[0].isalpha():
        return {"count": NEED_NAME}
    if not LEAST <= int(c.reach) <= MOST:
        return {"count": NEED_RANGE}
    return {}


def sources(waves, boss, more):
    """[(key, words)] of the creatures a count can be ticked to: each wave's, the boss, each boss after it."""
    out = [(f"wave {k}", f"wave {k}") for k in range(1, int(waves) + 1)]
    if boss:
        out.append(("boss", "the boss" if not more else "boss 1"))
        out += [(f"boss {k}", f"boss {k}") for k in range(2, int(more) + 2)]
    return out


def resolve(d, refs, key):
    """The WCIDs a source key stands for in the draft: a wave's creatures (the rows of its own generator, group A, and
    of every further group's generator, `("group", k, j)`: Dec 20, "Test Big", group B's creature sent nothing), a boss."""
    parts = str(key).split()
    if parts[0] == "wave":
        k = int(parts[1])
        gens = [refs.get(("wave", k))] + [refs[r] for r in sorted(
            (r for r in refs if isinstance(r, tuple) and len(r) == 3 and r[0] == "group" and r[1] == k),
            key=lambda r: r[2])]
        out = []
        for gen in gens:
            if gen is not None:
                out += [r.get("weenie_Class_Id") for r in d.peek(gen).rows(D.GENERATOR)]
        return list(dict.fromkeys(out))
    ref = "boss" if len(parts) == 1 else ("boss", int(parts[1]))
    w = refs.get(ref)
    return [w] if w is not None else []


NOT_SENT = ("{fight}: the count \"{count}\" counts wave {k}'s group {group}, but {creature} does not send \"{signal}\" "
            "when it dies, so it is not counted. Save the fight again to write it.")


def lacking(made, root, weenie_of, label=None):
    """[(creature WCID, words)] for each creature in a further group of a saved fight's wave that does not send a
    count's signal on death while the wave's own creature (group A) does: a fight saved before every group was counted.
    The record keeps the signals, not the ticks, so a wave counts when its own group sends one. Said on Problems;
    nothing is written until the next Save. `made`: the records (`Draft.made_by`); `weenie_of(wcid)`: the weenie as
    the draft or the folder has it, or None."""
    label = label or (lambda w: str(w))
    rec = (made or {}).get(root)
    fight = ((rec or {}).get("values") or {}).get("name") or "The fight"
    groups = FG.read(made, root)

    def creatures(gen):
        w = weenie_of(gen)
        return [c for c in dict.fromkeys(r.get("weenie_Class_Id") for r in (w.rows(D.GENERATOR) if w else ()))
                if c is not None and weenie_of(c) is not None]

    def sends(c, sig):
        return D.has_action(weenie_of(c), tm.DEATH, None, tm.LOCAL_SIGNAL, sig)
    out = []
    for _w, v in counts(made, root):
        for sig in (v.get("up"), v.get("down")):
            for k, further in sorted(groups.items()):
                own = [g for g, r in made.items() if isinstance(r, dict) and r.get("group") == root
                       and r.get("role") == f"wave {k}"]
                if not any(sends(c, sig) for g in own for c in creatures(g)):
                    continue                                    # this wave is not counted
                for j, gen, _after in further:
                    for c in creatures(gen):
                        if not sends(c, sig):
                            out.append((c, NOT_SENT.format(fight=fight, count=v.get("name"), k=k, group=FG.letter(j),
                                                           creature=label(c), signal=sig)))
    return out


# ---- writing ------------------------------------------------------------------------------------

def controller_sets(w, n, reach):
    """The controller's sets, written afresh (module docstring)."""
    q, at = n["quest"], int(reach)
    test = D.action(0, tm.INQ_MY_SOLVES, message=f"{q}@Reach", min=at)
    sets = []

    def add(category, quest, actions):
        es = D.emote_set(w, category, quest)
        es.actions = [dict(a, order=i) for i, a in enumerate(actions)]
        sets.append(es)
    add(tm.RECEIVE, n["up"], [D.action(0, tm.STAMP_MY, message=q), test])
    add(tm.RECEIVE, n["down"], [D.action(0, tm.INQ_MY_SOLVES, message=f"{q}@Down", min=1)])
    add(tm.QUEST_SUCCESS, f"{q}@Down", [D.action(0, DECREMENT_MY, message=q, amount=1), test])
    add(tm.QUEST_SUCCESS, f"{q}@Reach", [D.action(0, tm.INQ_MY_SOLVES, message=f"{n['sent']}@Once", max=0)])
    add(tm.QUEST_SUCCESS, f"{n['sent']}@Once", [D.action(0, tm.LOCAL_SIGNAL, message=n["reached"]),
                                               D.action(0, tm.STAMP_MY, message=n["sent"])])
    w.emotes = sets


def build(d, root, count, refs, end=False):
    """The count of a fight made with piece 6: its controller under the fight's event generator, and each ticked
    creature's death sending the count's signal. `refs`: the form's boxes ("boss", ("wave", k), ...). One step."""
    if problems(count):
        raise ValueError(next(iter(problems(count).values())))
    made = d.made_by
    rec = made.get(root) or {}
    if rec.get("template") != "waves" or rec.get("role") != "holder":
        raise ValueError(f"{d.label(root)} is not a fight's waves holder.")
    if FE.read(made, root) is None:
        raise ValueError(f"{d.label(root)} was made before fights ended and reset: make it again to give it a count.")
    name = (rec.get("values") or {}).get("name") or d.name_of(root)
    n = names(name, count.name)
    under = FE.holder_of(made, root)
    w = FE.unseen_controller(d, n["controller"])
    controller_sets(w, n, count.reach)
    said = [f"A new unseen controller {d.label(w.class_id)} keeps the count \"{count.name}\": on \"{n['up']}\" one "
            f"more, on \"{n['down']}\" one less (never below 0); when it is {int(count.reach)} it sends "
            f"\"{n['reached']}\", once a fight."]
    said += D.add_spawn(d, under, w.class_id, 1)
    for keys, sig in ((count.up, n["up"]), (count.down, n["down"])):
        for key in keys:
            for c in resolve(d, refs, key):
                said += tm.death_send(d, c, sig)
    d.made_by[w.class_id] = {"template": KEY, "role": CONTROLLER, "group": root,
                             "values": dict(asdict(count), end=bool(end), **n)}
    return said


# ---- reading ------------------------------------------------------------------------------------

def counts(made, root):
    """[(wcid, values)] of the fight's counts, in WCID order."""
    return sorted((w, dict(r.get("values") or {})) for w, r in (made or {}).items()
                  if isinstance(r, dict) and r.get("template") == KEY and r.get("role") == CONTROLLER
                  and r.get("group") == root)


def ending(made, root):
    """(wcid, values) of the count that ends the fight, or None."""
    return next(((w, v) for w, v in counts(made, root) if v.get("end")), None)
