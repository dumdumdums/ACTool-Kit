"""A scripted fight that ends when all of these are dead: two bosses or more, the fight's end sent only when every one
is dead. No Qt here; the widgets are section 3 and 4 of "From its parts" (`panels/encounters/fightform.py`),
and the bosses are shown together on the step "Boss" of "In order" (`fightsteps.py`), each with its own "What it does,
and when" (`fightwhen.py`), as the one boss is today.

**Today's own step, nothing new written** (the design; only the buttons were drawn). Section 3
gains "+ another boss"; a second boss makes section 4's end "all of these are dead". "Next: look it over" runs, for
each boss, today's "A creature" under the boss's generator (one generator, a row a boss: they all come when the last
wave is dead, as the one boss does), and in place of "When it dies, send a signal" on the boss, today's "Counts
deaths" step under that same generator (`templates.count_deaths`, run through `templates.call` as "+ Add" runs it, so
the same bytes and the same `count_deaths` record): an unseen counter, "<Fight> Bosses", counting every boss's death
and sending the fight's end, `<Fight>BossDead`, when each has died, which piece 6's ender, the way on and everything
after hang on, as they do on the one boss's death (`build`). Its record gains three keys, "fight" (the holder),
"piece" ("all") and "hears" (the bosses' death signals), which is how "In order" finds it (`counter_of`) and how the
when list keeps those signals off the boss's rows (`machinery`): they are the fight's machinery, as a wave's two
reports are. A fight made with one boss has no counter and writes what it wrote before.

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`,
`EmoteManager.cs` under `WorldObjects/Managers/`):

* **Every boss comes at once**: the bosses' generator makes its rows on hearing the waves' end (Generate,
  `EmoteManager.cs:370-374`), and each of its rows has probability -1, so one pass enqueues every row, the counter's
  too (`WorldObject_Generators.cs:110-178`, `:657-688`; `draft.add_spawn` writes -1).
* **Each boss's death is one signal, sent at once**: a Death set runs from `Creature_Death.cs:125`
  (`EmoteManager.OnDeath`); its first action at no delay runs there and then (`EmoteManager.cs:1594-1640`, run at once
  when its delay is 0, `:1626-1640`), and a LocalSignal is given to each hearer at once, in turn
  (`EmoteManager.cs:855-862`, `Entity/Landblock.cs:986-1000`). Delayed actions of a Death set are cut off when the
  corpse is made (piece 6's reading, `fightends.py`: `Creature_Death.cs:96-140`, `WorldObject_Tick.cs:146-165`), so
  the signal is written at no delay after the set's own rows (`draft.add_actions`); a boss whose Death set already
  waits before it is said in the step's words (`late`), as that signal would never go.
* **The counter is never busy when a death comes**: a hearer running a set does not hear (`EmoteManager.cs:1585`), but
  the counter's sets hold only StampMyQuest, InqMyQuestSolves, EraseMyQuest and LocalSignal, none of which waits
  (`ExecuteEmote` sets a delay only for motions, turns and casts, `EmoteManager.cs:66, 1507`): each set and the
  QuestSuccess sets it asks run through at once (nested, `:1594-1691`), and IsBusy is false again before the next
  death can be dealt (`:1686-1691`). Two bosses dying together are dealt in turn, each counted.
* **The count** is `templates.wait_for_deaths`'s (cited there): StampMyQuest adds one to the counter's own count of
  that boss (`EmoteManager.cs:1266-1279`, `Managers/QuestManager.cs:173-215, 485-489`), InqMyQuestSolves passes when it
  is at least the number made (`QuestManager.cs:508-522`), the last sends the end and erases every count
  (`QuestManager.cs:408-430`). Counts are kept on the counter alone, in memory (`QuestManager.cs:138-160`).
* **A fresh count each fight**: the counter is a row of the bosses' generator, so it is made with them; piece 6 gives
  that generator GeneratorDestructionType Destroy, and when the fight's event stops everything it made goes, the
  counter too (`fightends.py`, `WorldObject_Generators.cs:511-515, 538-559`). No reset signal is needed.

What remains possible, said here so the in-game try can look for it: a boss's "When it dies" rows that wait are cut
off as before (each boss's list says so); a boss that never dies (left behind, out of the counter's hearing, 200 m)
holds the end until the fight's time limit or nobody-left row ends it early; credit "to the killer" and "the boss drops
a key" name one boss, so with several they are refused on the form (`problems`).

the design; the counter's name "<Fight> Bosses"; it hangs under the bosses'
generator; it hears within 200 m (the ender's, `fightends.HEARS`); the bosses' death signals hidden from their lists;
at most 4 bosses; credit to the killer and the key refused with several.
"""
from dataclasses import dataclass

from . import draft as D
from . import fightcredit as FCR
from . import model as M
from . import templates as tm

KEY = "all"
END_BOSS, END_ALL, END_COUNT = "boss", "all", "count"      # what "It ends when" holds (a count: `fightcount.py`)
MOST_BOSSES = 4
HEARS = tm.COUNT_HEARS            # the counter's HearLocalSignalsRadius: the ender's, 200

# what the screen says
ENDS_ALL = "all of these are dead"
ADD_BOSS, TAKE_OUT_TIP = "+ another boss", "Take this boss out"
BOSS_ROW = "Boss {k}"
ALL_NOTE = ("With two bosses or more the fight ends when all of them are dead: each boss's death is counted by an "
            "unseen counter, which then sends the fight's end.")
NEED_BOSS = "Choose this boss, or take it out."
NEED_CREDIT_ALL = "With several bosses there is no one killer: give the credit to each player who goes through the way on."
NEED_KEY_ALL = "With several bosses no one boss drops the key: choose another way on."
LATE = ("{label}: its \"When it dies\" waits before \"{signal}\", and a death's waiting rows are cut off when the corpse "
        "is made: its death would never be counted. Take the wait out of its first rows.")


@dataclass
class Boss:
    """A boss after the first, on the form (the first is `fightparts.Answers.boss_pick`)."""
    pick: tuple = None
    copy: bool = False


def names(name):
    return {"counter": f"{str(name or '').strip()} Bosses"}


def ends_all(answers):
    """Whether the form's answers end the fight on all of these dead: a boss and at least one more, and no count
    chosen as the end (`fightcount.py`)."""
    return bool(answers.boss and answers.more) and getattr(answers, "end", "") != END_COUNT


def problems(answers):
    """{field: words}: each boss after the first without its creature (("boss", k), k from 2), and the credit and
    the way on that name one boss (`fightcredit`'s keys, "credit" and "way")."""
    out = {}
    if not answers.boss:
        return out
    for k, b in enumerate(answers.more, 2):
        if b.pick is None:
            out[("boss", k)] = NEED_BOSS
    if answers.more:
        t = answers.then
        if t.credit and t.to == FCR.KILLER:
            out["credit"] = NEED_CREDIT_ALL
        if t.way and t.kind == FCR.DROP:
            out["way"] = NEED_KEY_ALL
    return out


# ---- writing ------------------------------------------------------------------------------------

def _counter_sets(w):
    return [es for es in w.emotes if es.fields.get("category") == tm.RECEIVE]


def late(d, bosses, hears):
    """[words] for each boss whose Death set waits before its counted signal (module docstring)."""
    out = []
    for wcid in dict.fromkeys(bosses):
        w = d.peek(wcid)
        for es in D.sets_for(w, tm.DEATH, None):
            waited = 0.0
            for a in sorted(es.actions, key=lambda a: a.get("order") or 0):
                waited += float(a.get("delay") or 0)
                if a.get("type") == tm.LOCAL_SIGNAL and M.signal_key(a.get("message") or "") in hears:
                    if waited > 0:
                        out.append(LATE.format(label=d.label(wcid), signal=a.get("message")))
                    break
    return out


def build(d, root, boss_gen, bosses, done):
    """Today's "Counts deaths" under the bosses' generator, counting `bosses` (their WCIDs, a boss made twice
    counted twice by its rows) and sending `done`. One step of the draft (run with `Draft.apply`)."""
    rec = d.made_by.get(root) or {}
    if rec.get("template") != "waves" or rec.get("role") != "holder":
        raise ValueError(f"{d.label(root)} is not a fight's waves holder.")
    if counter_of(d.made_by, root) is not None:
        raise ValueError(f"{d.label(root)} already ends when all of its bosses are dead.")
    bosses = [int(b) for b in bosses]
    if len(bosses) < 2:
        raise ValueError("All of these are dead needs two bosses or more.")
    name = (rec.get("values") or {}).get("name") or d.name_of(root)
    before = set(d.new)
    said = tm.call(d, "count_deaths", boss_gen, {"name": names(name)["counter"], "done_signal": done,
                                                 "children": bosses, "reset_signal": "", "radius": HEARS})
    counter = min(w for w in set(d.new) - before if w not in d.stubs and w not in d.copies)
    hears = [es.fields.get("quest") for es in _counter_sets(d.peek(counter))]
    d.made_by[counter].update({"fight": root, "piece": KEY, "hears": hears})
    keys = {M.signal_key(h) for h in hears}
    said += late(d, bosses, keys)
    said.append(f"{d.label(counter)} hangs under {d.label(boss_gen)}, so it comes with the bosses and goes when the "
                f"fight ends; it sends \"{done}\", the fight's end, once every boss is dead.")
    return said


# ---- reading ------------------------------------------------------------------------------------

def counter_of(made, root):
    """The WCID of the fight's counter of its bosses, or None for a fight with one boss (or none)."""
    for w, r in (made or {}).items():
        if isinstance(r, dict) and r.get("piece") == KEY and r.get("fight") == root:
            return w
    return None


def done_of(made, root):
    """The signal the counter sends when all are dead, or ""."""
    w = counter_of(made, root)
    return str((((made or {}).get(w) or {}).get("values") or {}).get("done_signal") or "") if w is not None else ""


def machinery(made):
    """{(Death category, signal key)} of the bosses' death signals each counter counts: never a row of a boss's
    list (`fightwhens.machinery`)."""
    out = set()
    for r in (made or {}).values():
        if isinstance(r, dict) and r.get("piece") == KEY:
            out |= {(tm.DEATH, M.signal_key(h)) for h in r.get("hears") or () if h}
    return out
