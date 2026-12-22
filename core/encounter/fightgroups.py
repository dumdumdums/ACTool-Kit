"""Groups in a wave: piece 10 of the scripted fight rebuild. No Qt here; the rows are on "From its parts"
(`panels/encounters/fightform.py`'s waves table), and "In order" says them on the wave's card (`fightsteps.py`).

A wave's first group (A) is today's wave: its generator, made by "Waves with a coordinator" (`waves.build`), its
creature by today's "A creature" step. **A wave with one group is written exactly as today**: this module is not run
for it and nothing of the fight changes (`tests/test_fight_groups.py` holds the bytes). Each further group (B, C...)
is built here, one step of the draft (`build`), after the waves' creature steps; its creature then by today's "A
creature" step at the group's generator, a copy of its own (as each wave's is: `fightparts.plan`).

**The shape** ("Pit Arena", stem `PitArena`, wave 1 with a group B 10 s after A, the waves' seconds 5):

* "Pit Arena Wave 1 B", a generator made as each wave's is (`templates.new_generator`, InitGeneratedObjects and
  MaxGeneratedObjects 0, GeneratorDestructionType Destroy, hearing within the waves' radius), spawned by the holder
  beside the waves' own (piece 6's step then moves it under the fight's event generator with them: its record is the
  waves' template's, role "group 1 B"). On hearing the wave's own signal `PitArenaWave1` it runs one set:
  `Generate` with Delay 5 + 10 = 15 (its wave's seconds - each wave's own since `fightwaves.py` - then each group's
  own seconds after the group before it, added up), then at once `LocalSignal PitArenaKilled`.
* The coordinator's set that sends `PitArenaWave1` (the start's, or for a later wave the `<Stem>Passed@k-k` success
  before it) gains, just before that signal, `DecrementMyQuest PitArenaCount` by the number of further groups.

**Why the wave cannot end early** (the heart of the piece: group A all dead before group B is made). The coordinator
passes a wave when its count is 0 at two heartbeats in a row (`waves.py`). Each further group is counted as one
creature that is alive before it exists: the decrement, sent in the same set as the wave's signal, holds the count
below 0 by one per group still to come. Group A's creatures take one off as each is made and add one as each dies, so
with all of A dead the count is still below 0, and the heartbeat's InqMyQuestSolves `<Count>@0-0` fails (it erases the
"armed" mark, as today). Group B's generator makes its creatures - each reporting `<Stem>Spawned`, taking one off -
and then sends `<Stem>Killed`, the stand-in's death, adding back the one held for it. Only when B's creatures are dead
too is the count 0 again. Read in ACE (ACEmulator/ACE @ 7aab12b, `Source/ACE.Server/`, `EmoteManager.cs` under
`WorldObjects/Managers/`):

* Generate in a set is `Generator_Generate` at once (`EmoteManager.cs:370-373`), which selects a profile and
  processes each row's spawn queue in the same call (`WorldObjects/WorldObject_Generators.cs:657-685`,
  `Entity/GeneratorProfile.cs:191-229`); a spawn is `EnterWorld` (`GeneratorProfile.cs:237-350`), which runs
  `OnGeneration` when the object has a generator (`WorldObjects/WorldObject.cs:719-736`, `:712-717`), its Generation
  set (`EmoteManager.cs:1934-1937`). So every creature of the group has reported "Spawned" before Generate returns.
* The next action of the set runs straight after when its delay is 0 (`EmoteManager.cs:1594-1640`, the following
  action `:1664-1667`), so `LocalSignal <Stem>Killed` comes after those reports, in the same call; a signal is heard by
  each hearer at once (`:855-861`, `Entity/Landblock.cs:986-1000`).
* `DecrementMyQuest` takes `amount` off (`EmoteManager.cs:304-311`, `Managers/QuestManager.cs:377-400`), below 0 too,
  on a count that exists: in the start's set it comes after `SetMyQuestCompletions` has made it.

**What remains possible** (said in the Encounters notes): the coordinator hears nothing while it is busy
(`EmoteManager.cs:1585`); its sets have no delays, so it is busy only inside the call that runs them, but a stand-in's
"Killed" lost that way would leave the wave waiting for ever, as a lost death report does today. A group's generator
taken out by hand, or its set changed, leaves the coordinator holding a place for it: the wave never ends. A group's
generator is busy for its whole wait (15 s above), so a second wave signal in that time is not heard by it; the run
already waiting stands in for it (the count still balances). A creature that fails to be placed sends no report and
is not counted, as today.

**Each group's creature is a copy of its own**: the same creature in groups A and B could share
one copy safely - both carry the same two reports to the same coordinator - but a copy each is what each wave has
today, and keeps "What it does, and when" for each group its own.
"""
from ..counting import counted
from ..weenie.identity import camel
from . import draft as D
from . import model as M
from . import templates as tm
from . import waves as W

KEY = "groups"
LETTERS = "ABCDEF"
MOST_GROUPS = len(LETTERS)          # A, the wave's own, and B to F
AFTER = 10.0                        # a new group's seconds after the group before it (the drawing's)


def letter(j):
    """The letter of a wave's group `j`, counted from 0 (A, the wave's own)."""
    return LETTERS[j]


def role(k, j):
    """The record's role of wave `k`'s group `j` (1 for B)."""
    return f"{W.GROUP} {int(k)} {letter(j)}"


def parse_role(r):
    """(wave, j) of a group's role, or None."""
    parts = str(r or "").split()
    if len(parts) == 3 and parts[0] == W.GROUP and parts[1].isdigit() and parts[2] in LETTERS[1:]:
        return int(parts[1]), LETTERS.index(parts[2])
    return None


def _coordinator(d, group):
    return next((w for w, r in d.made_by.items() if r.get("template") == W.KEY and r.get("group") == group
                 and r.get("role") == W.COORDINATOR), None)


def _hold(d, coord, wave_sig, count, n):
    """Put `DecrementMyQuest count n` just before each LocalSignal of `wave_sig` in the coordinator's sets."""
    w = d.weenie(coord)
    done = 0
    for es in w.emotes:
        acts = sorted(es.actions, key=lambda a: a.get("order") or 0)
        at = next((i for i, a in enumerate(acts) if a.get("type") == W.LOCAL_SIGNAL
                   and M.signal_key(a.get("message") or "") == M.signal_key(wave_sig)), None)
        if at is None:
            continue
        acts.insert(at, D.action(0, W.DECREMENT_MY, message=count, amount=int(n)))
        es.actions = [dict(a, order=i) for i, a in enumerate(acts)]
        done += 1
    return done


def build(d, root, groups):
    """The further groups (module docstring), one step of the draft. `groups`: [[wave k, [seconds after the group
    before, for B, C...]], ...]; a wave with none is left out. Returns sentences."""
    rec = d.made_by.get(root) or {}
    if rec.get("template") != W.KEY or rec.get("role") != W.HOLDER:
        raise ValueError(f"{d.label(root)} is not a fight's waves holder.")
    group = rec.get("group", root)
    v = rec.get("values") or {}
    name = v.get("name") or d.name_of(root)
    stem = camel(name)
    waves = int(v.get("waves") or 0)
    delay = float(v.get("delay") if v.get("delay") is not None else W.DELAY)
    radius = int(v.get("radius") or W.RADIUS)
    destruct = v.get("destruct_signal") or ""
    coord = _coordinator(d, group)
    if coord is None:
        raise ValueError(f"{d.label(root)} has no coordinator: its waves cannot be given groups.")
    crec = d.made_by[coord]
    killed = crec.get("killed")
    sig = W.signals(stem, waves)
    have = {(r.get("wave"), r.get("role")) for r in d.made_by.values() if r.get("group") == group}
    said = []
    for k, afters in groups:
        k, afters = int(k), [float(a) for a in afters]
        if not afters:
            continue
        if not 1 <= k <= waves:
            raise ValueError(f"{d.label(root)} has no wave {k}.")
        if len(afters) > MOST_GROUPS - 1:
            raise ValueError(f"A wave has {MOST_GROUPS} groups at most (A to {LETTERS[-1]}).")
        if any(a < 0 for a in afters):
            raise ValueError("A group's seconds after the group before it cannot be below 0.")
        if any(parse_role(r) is not None and kk == k for kk, r in have):
            raise ValueError(f"Wave {k} of {d.label(root)} has its groups already.")
        wave_sig = sig["waves"][k - 1]
        own = W.wave_of(d.made_by, group, k)
        wait = W.wave_delay(d.made_by, own) if own is not None else delay    # the wave's own seconds (`fightwaves.py`)
        for j, after in enumerate(afters, 1):
            wait += after
            g = tm.new_generator(d, f"{name} Wave {k} {letter(j)}", False, 0)
            D.set_prop(g, D.INT, M.INIT_GENERATED, 0)
            D.set_prop(g, D.INT, M.MAX_GENERATED, 0)
            D.set_prop(g, D.INT, tm.DESTROY_TYPE, tm.DESTRUCT["Destroy"])
            tm.hear(d, g, radius, new=True)
            W._set(g, W.RECEIVE, wave_sig, [W._act(W.GENERATE, delay=wait), W._act(W.LOCAL_SIGNAL, message=killed)])
            if destruct:
                W._set(g, W.RECEIVE, destruct, [W._act(W.DELETE_SELF)])
            said += D.add_spawn(d, root, g.class_id, 1)
            d.made_by[g.class_id] = {"template": W.KEY, "values": v, "role": role(k, j), "group": group,
                                     "wave": k, "after": after}
            said.append(f"Wave {k}, group {letter(j)}: {d.label(g.class_id)} makes its creatures {after:g} s after group "
                        f"{letter(j - 1)} ({wait:g} s after \"{wave_sig}\"), then sends \"{killed}\" for the place the "
                        f"coordinator held for them.")
        if not _hold(d, coord, wave_sig, sig["count"], len(afters)):
            raise ValueError(f"{d.label(coord)} sends no \"{wave_sig}\": its waves cannot be given groups.")
        said.append(f"{d.label(coord)}: as it sends \"{wave_sig}\" it holds {counted(len(afters), 'place')} in its "
                    f"count "
                    f"(DecrementMyQuest {sig['count']} {len(afters)}), so wave {k} is not over until every group's "
                    f"creatures are made and dead.")
    d._applied = None
    return said


def read(made, group):
    """{wave k: [(j, gen WCID, seconds after the group before)]} of a fight's further groups, from the records."""
    out = {}
    for w, r in (made or {}).items():
        if not isinstance(r, dict) or r.get("template") != W.KEY or r.get("group") != group:
            continue
        got = parse_role(r.get("role"))
        if got is not None:
            out.setdefault(got[0], []).append((got[1], w, float(r.get("after") or 0)))
    return {k: sorted(v) for k, v in out.items()}


NEED_MORE = ("{fight}: wave {k} holds a place for {n} in its count, but the generator of group "
             "{gone} {is_} not there, so the wave would never end. Put {it} back, or take the group out on the form "
             "so the count is written again.")


def _coordinator_in(made, group):
    return next((w for w, r in made.items() if isinstance(r, dict) and r.get("template") == W.KEY
                 and r.get("group") == group and r.get("role") == W.COORDINATOR), None)


def _held(w, sig):
    """{wave k: places held} in a coordinator: each `DecrementMyQuest <Count> n` straight before a `LocalSignal` of a
    wave's signal (`_hold` writes it; nothing else of the waves' template does)."""
    out = {}
    for es in w.emotes:
        acts = sorted(es.actions, key=lambda a: a.get("order") or 0)
        for i in range(1, len(acts)):
            a, before = acts[i], acts[i - 1]
            if a.get("type") != W.LOCAL_SIGNAL or before.get("type") != W.DECREMENT_MY \
                    or before.get("message") != sig["count"]:
                continue
            key = M.signal_key(a.get("message") or "")
            for k, s in enumerate(sig["waves"], 1):
                if M.signal_key(s) == key:
                    out[k] = out.get(k, 0) + int(before.get("amount") or 0)
    return out


def missing(made, weenie_of):
    """[(wave k, [letters], coordinator WCID, words)]: each wave of a fight made with groups whose coordinator holds a
    place for more further groups than have a generator (K213: one taken out by hand leaves the wave stuck for
    ever). `made`: the records (`Draft.made_by`); `weenie_of(wcid)`: the weenie as the draft or the folder has it,
    or None. A group counts when its record's weenie is still there; a fight with no groups gives nothing."""
    out = []
    for root, rec in sorted((made or {}).items()):
        if not isinstance(rec, dict) or rec.get("template") != W.KEY or rec.get("role") != W.HOLDER:
            continue
        group = rec.get("group", root)
        coord = _coordinator_in(made, group)
        w = weenie_of(coord) if coord is not None else None
        if w is None:
            continue
        v = rec.get("values") or {}
        sig = W.signals(camel(v.get("name") or ""), int(v.get("waves") or 0))
        have = read(made, group)
        for k, n in sorted(_held(w, sig).items()):
            there = {j for j, g, _a in have.get(k, ()) if weenie_of(g) is not None}
            gone = [letter(j) for j in range(1, n + 1) if j not in there]
            if gone:
                out.append((k, gone, coord, NEED_MORE.format(
                    fight=v.get("name") or "The fight", k=k, n=counted(n, "further group"),
                    gone=", ".join(gone[:-1]) + " and " + gone[-1] if len(gone) > 1 else gone[0],
                    is_="is" if len(gone) == 1 else "are", it="it" if len(gone) == 1 else "them")))
    return out
