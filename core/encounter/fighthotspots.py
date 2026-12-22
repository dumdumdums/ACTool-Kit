"""A Hot Spot row on a scripted fight's "In order" view: "a Hot Spot starts" or "a Hot Spot stops", with "after N s"
like the other rows. No Qt here; the row's
widgets are `panels/encounters/fighthotspot.py`, offered in a when's rows (`fightwhen.py`) and in an outcome of "one
of these, by chance" (`fightoutcomes.py`): room 1's fire draws `Hot Spot [Fire Ring ▾] [starts ▾]`.

**The row is a signal row, nothing new is stored.** A Hot Spot is one of the project's AoE patterns (the AoE Hot
Spots Generators page, `patterns.py`), picked by name from the list today's "Starts or stops an AoE" step offers
(`patterns.found`). A pattern made "From a signal" starts when its building block hears its start signal and stops
when its run hears `<Name>Stop` (`patterns.py`, "Start, stop, again"); today's "aoe" step is a weenie that, on hearing
a signal, sends one of those two (`templates.aoe`, `_aoe_set`, the signal from `templates.aoe_signal`). The creature
(or the Taunt Controller, for an outcome) can send it itself, so the row writes **the very action that step's block
writes** - LocalSignal of the pattern's start or stop signal - into the when's set or the outcome's rows, through the
when list's and the chance's own writers (`fightwhens.add_row`, `fightchance.put`; a row in "When it dies", always,
after 0 s, goes through "When it dies, send a signal" as every signal row there does). It is read back the same way:
a signal row whose signal is an offered pattern's start or stop is shown as the Hot Spot row (`spot_of`). The suite
holds the bytes against the "aoe" step's own (`tests/test_fight_hot_spot.py`).

**What it makes is gone when the fight ends** (piece 6, `fightends.py`). The Hot Spot is not one of the fight's
weenies: its run is made by the pattern's own building block, which he placed himself. So it cannot be hung under
"<Fight> Running" without moving his placed block, and stopping it on `<Fight>Reset` alone would miss
a boss's death with no "and N minutes after" row, which sends no reset. It is **stopped on the fight's end**: for each
pattern the fight starts, one "Stops an AoE" block made by today's "aoe" step (`templates.call("aoe")`, the step's own
record kept, with `FIGHT` added) under the fight's holder (always there), hearing within the ender's 200 m
(`fightends.HEARS`) every signal that ends the fight - the boss's death (`<Fight>BossDead`; with No boss the waves'
end), and with their rows ticked `<Fight>NobodyLeft` and `<Fight>TimeUp` - and on each sending the pattern's stop
signal at once and again `AGAIN` (15) s later. `sync` keeps those blocks to what the fight starts and what its rows
end on, after every write of a when, an outcome or the step "Resets" (`then`, one step of the draft with the write).

Read in ACE (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`, `EmoteManager.cs`
under `WorldObjects/Managers/`):

* **The signal**: LocalSignal is heard on the sender's own landblock by each listener within the listener's own
  HearLocalSignalsRadius, never by the sender (`EmoteManager.cs:855-862`, `Entity/Landblock.cs:986-1000`). The
  pattern's building block and its run hear within the pattern's own reach (70 m as the page writes it,
  `patterns.START_HEARING`): the creature (or its Taunt Controller, which stands at the fight's holder) and the
  stopper (at the holder too) must be within that of the pattern's building block, on the same landblock.
* **Why again 15 s later**: the end's StopEvent is seen by the event generator 5 to 10 s later, and only then are
  the fight's creatures destroyed (`WorldObject_Generators.cs:345-361, 400-416, 438-469, 511-515, 538-559`, read for
  piece 6); a creature still standing in those seconds can attack and start the Hot Spot again. A destroyed
  creature's waiting rows are dropped (`WorldObject_Tick.cs:146-165`), so after 15 s nothing of the fight is left to
  start it. A set's delays run one after another (`EmoteManager.cs:1623-1640`); the stopper is busy for those 15 s
  (`:1585`), when no other end comes (the end has come).
* **The stop**: the run is never busy and deletes itself on its stop signal, its steps, ring generators and spots
  with it; a stop heard when no run stands does nothing; a start heard while the run stands makes nothing
  (`patterns.py`, "Start, stop, again", read at aadedb3).

A fight saved before piece 6 (no `<Fight>Running`, `fightends.read` None) has no end to stop a Hot Spot at - nothing
there sends a reset or stops anything - so the row is not offered on it (`fits`), said so in the row's menu; and a
pattern that cannot be both started and stopped by a signal (one a boss starts, one written before patterns could be
stopped) is not offered, since nothing could stop it at the fight's end.

stopping on the end signals rather than hanging anything under "<Fight> Running"
or stopping on the reset; the second stop 15 s later; one stopper a pattern a fight, named as the "aoe" step names it
("<Pattern> Stopper"); hearing within 200 m; a fight saved before piece 6 not offered the row; a pattern that cannot
be stopped not offered; the words.
"""
from dataclasses import dataclass

from . import draft as D
from . import fightends as FE
from . import fightsignals as FS
from . import model as M
from . import patterns as PT
from . import templates as tm

FIGHT = "fight"                 # the key added to the "aoe" step's record of a stopper: the fight's holder
AGAIN = 15.0                    # the stop sent again, after the fight's creatures are gone (module docstring)
HEARS = FE.HEARS                # the stopper's HearLocalSignalsRadius: the ender's 200

# what the screen says
WORD = "Hot Spot"
STARTS, STOPS = "starts", "stops"
MENU = "a Hot Spot starts or stops"
MENU_NOTE = "One of this project's AoE patterns; it is stopped when the fight ends"
NONE_NOTE = ("No AoE pattern here that a signal starts and stops: make one on the AoE hot spots tab (Tools \u25b8 AoE "
             "hot spots), \"From a signal\", and pick it here.")
OLD_NOTE = ("This fight was made before fights ended and reset: nothing would stop a Hot Spot at its end. Make the "
            "fight again to get this row.")
NO_FIGHT_NOTE = ("Only on a Scripted fight's tree, made with its end and resets: nothing here would stop a Hot Spot. "
                 "Add it on the fight's \"In order\".")
TIP = ("Sends the pattern's {what} signal \"{signal}\". Its building block must stand on this landblock within {m} m of "
       "{who}. When the fight ends it is stopped (and again 15 s later), so nothing of it is left.")


@dataclass
class Spot:
    """An offered pattern: its name and its two signals."""
    name: str
    start: str
    stop: str


def offered(enc):
    """[Spot] of the project's patterns (`patterns.found`, the draft laid over) that a signal starts and stops."""
    out = []
    for f in (PT.found(enc) if enc is not None else ()):
        if f.start and f.stop:
            out.append(Spot(f.name, f.start, f.stop))
    return out


def signal_for(spot, starts):
    """The signal the row sends: the pattern's start or stop, as today's "aoe" step finds it (`templates.aoe_signal`)."""
    return tm.aoe_signal(PT.Found(spot.name, 0, "", run=1, block=1, start=spot.start, stop=spot.stop), bool(starts))


def spot_of(value, spots):
    """(Spot, starts) when a signal row's signal is an offered pattern's start or stop, else None."""
    k = M.signal_key(value or "")
    for s in spots:
        if M.signal_key(s.start) == k:
            return s, True
        if M.signal_key(s.stop) == k:
            return s, False
    return None


def words(value, spots):
    """"Hot Spot Fire Ring starts" for a signal row that is one, else None."""
    got = spot_of(value, spots)
    return f"{WORD} {got[0].name} {STARTS if got[1] else STOPS}" if got else None


def fits(made, root):
    """Whether the fight at `root` can take the row: made with piece 6, so it has an end to stop it at."""
    return root is not None and FE.read(made or {}, root) is not None


def tip(value, spots, who):
    got = spot_of(value, spots)
    if got is None:
        return ""
    return TIP.format(what="start" if got[1] else "stop", signal=value, m=PT.START_HEARING, who=who)


# ---- the stoppers ------------------------------------------------------------------------------

def stoppers(made, root):
    """{pattern name casefolded: WCID} of the stoppers this fight's rows asked for (their records)."""
    out = {}
    for w, r in (made or {}).items():
        if isinstance(r, dict) and r.get("template") == "aoe" and r.get(FIGHT) == root:
            out.setdefault(str((r.get("values") or {}).get("pattern") or "").casefold(), w)
    return out


def end_signals(made, root):
    """The signals that end the fight now, from the ender's record and its rows: [end, nobody left?, time up?]."""
    e = FE.read(made, root)
    if e is None:
        return []
    v = made[FE.parts(made, root)[FE.ENDER]]["values"]
    return [v["done"]] + ([v["nobody"]] if e.gone else []) + ([v["time up"]] if e.time else [])


def started(enc, made, root, spots):
    """{pattern name casefolded} the fight's own weenies start: a LocalSignal of its start signal sent by any weenie of
    the fight's tree but today's "aoe" blocks (a block added by hand starts or stops it on its own terms)."""
    keys = {M.signal_key(s.start): s.name.casefold() for s in spots}
    out = set()
    for w in FS.fight_wcids(enc, root):
        if ((made or {}).get(w) or {}).get("template") == "aoe":
            continue
        p = enc.part(w)
        for u in (p.sends if p is not None else ()):
            k = keys.get(M.signal_key(u.name or ""))
            if k is not None:
                out.add(k)
    return out


def _again(w, stop):
    """The stop sent again `AGAIN` s later in every set of the stopper that sends it once."""
    for es in w.emotes:
        if es.fields.get("category") != tm.RECEIVE:
            continue
        sends = [a for a in es.actions if a.get("type") == tm.LOCAL_SIGNAL]
        if len(sends) == 1 and M.signal_key(sends[0].get("message") or "") == M.signal_key(stop):
            top = max((a.get("order") or 0 for a in es.actions), default=-1)
            es.actions.append(dict(D.action(0, tm.LOCAL_SIGNAL, message=stop, delay=AGAIN), order=top + 1))


def _hears(w):
    return {M.signal_key(es.fields.get("quest") or ""): es for es in w.emotes if es.fields.get("category") == tm.RECEIVE}


def make_stopper(d, root, spot, ends):
    """The stopper for one pattern: today's "aoe" step (stop, on the first end signal, 200 m) under the holder, then
    the same step's set for each other end signal, then each stop sent again `AGAIN` s later."""
    before = set(d.new)
    said = tm.call(d, "aoe", root, {"pattern": spot.name, "action": tm.AOE_STOP, "signal": ends[0], "radius": HEARS})
    w = d.weenie(min(set(d.new) - before))
    for sig in ends[1:]:
        tm._aoe_set(d, w, False, spot.name, sig)
    _again(w, spot.stop)
    d.made_by[w.class_id][FIGHT] = root
    said.append(f"{d.label(w.class_id)} stops the Hot Spot {spot.name} when the fight ends (on "
                f"{', '.join(chr(34) + s + chr(34) for s in ends)}): it sends \"{spot.stop}\" at once and again "
                f"{AGAIN:g} s later, after the fight's creatures are gone.")
    return said


def _rehear(d, w, spot, ends):
    """A stopper's sets made to hear exactly `ends`: a set added through today's step, a set no longer sent taken out."""
    have = _hears(w)
    want = {M.signal_key(s): s for s in ends}
    said = []
    gone = [k for k in have if k not in want]
    if gone:
        w.emotes = [es for es in w.emotes if M.signal_key(es.fields.get("quest") or "") not in gone
                    or es.fields.get("category") != tm.RECEIVE]
        said.append(f"{d.label(w.class_id)} no longer hears {', '.join(chr(34) + (have[k].fields.get('quest') or '') + chr(34) for k in gone)}.")
    new = [s for k, s in want.items() if k not in have]
    if new:
        for sig in new:
            tm._aoe_set(d, w, False, spot.name, sig)
        _again(w, spot.stop)
        said.append(f"{d.label(w.class_id)} also stops the Hot Spot on {', '.join(chr(34) + s + chr(34) for s in new)}.")
    return said


def sync(d, root):
    """The stoppers made, kept or taken out to match what the fight starts and what ends it (module docstring). Inside
    a step of the draft; nothing for a fight made before piece 6."""
    made = d.made_by
    if not fits(made, root):
        return []
    d._applied = None
    enc = d.applied()
    spots = {s.name.casefold(): s for s in offered(enc)}
    want = started(enc, made, root, list(spots.values()))
    have = stoppers(made, root)
    ends = end_signals(made, root)
    said = []
    for key, w in sorted(have.items()):
        if key not in want:
            name = (made.get(w) or {}).get("values", {}).get("pattern") or key
            said += FE._take_out(d, root, w)
            made.pop(w, None)
            said.append(f"Nothing of the fight starts the Hot Spot {name} any more: its stopper is taken out.")
        else:
            said += _rehear(d, d.weenie(w), spots[key], ends)
    for key in sorted(want - set(have)):
        said += make_stopper(d, root, spots[key], ends)
    d._applied = None
    return said


def then(d, root, fn, *args, **kw):
    """`fn` (a write of a when, an outcome or the step "Resets"), then `sync`: one step of the draft."""
    said = fn(d, *args, **kw)
    return list(said or []) + sync(d, root)
