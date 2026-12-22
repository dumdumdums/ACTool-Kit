"""The wiring check: what in an encounter's folder will not do what it looks like.

Each finding is a plain sentence naming the weenies and files involved, with the
ACE code it comes from (ACEmulator/ACE @ 212e05e, under `Source/`).
Findings are reports: nothing here changes a file. The facts the rules stand on
are set out in `model.py`'s docstring; what each rule adds is cited beside it.

Only the folder is known. A signal sent by something in another folder, or an
event defined in the server's database and not in an event file here, is outside
what this can see, so those findings say "nothing here" and how ACE behaves if
the server has none either.

Names: signals and events are compared ignoring case, as ACE compares them
(`EmoteManager.cs:1526`, `EventManager.cs:22`), so names that differ only in case
are one signal or one event, not a fault; they are noted only so the spelling
can be made consistent.

The generator's own counts reuse `core.weenie.genrules` (the rules the Weenie
panel's Generator tab shows), and add what only the rows and the counts together
say. What MaxGeneratedObjects (int 81) and InitGeneratedObjects (int 82) mean,
read from `WorldObject_Generators.cs`:

* Max is how many of everything the generator makes may be alive (or queued) at
  once, across all its rows: profile selection stops at `CurrentCreate >= MaxCreate`
  (`:319-338`), and each pick is cut to the slots left (`:299-303`).
* Init is how many it makes when it starts: while powering up it picks until
  `CurrentCreate >= InitCreate` (`:331-334, 655-677`). When Init is above 0 and Max
  is 0 or below Init, Max is raised to Init (`:56-68`).
* A row's own `init_Create` is what one pick makes and `max_Create` its own limit.

So neither "Max must equal the number of rows" nor "Max is the sum of the rows'
max_Create" is a rule ACE has. What does matter: rows with probability -1 are
picked every time they have room, in the order written (`:122-176`), so when such
rows together want more than Max allows, the later ones make nothing while the
earlier ones' spawn lives - and when one of those dies, its row is free again at
once unless the row has a `delay` (`GeneratorProfile.cs:106-125, 563`), so it is
picked first again and the later rows stay empty. That is often what was meant
("only so many alive at a time"), so it is a note, said in plain words with the
technical sentence on hover. Init or Max above what the rows can ever hold is
harmless (`:96-98` AllProfilesMaxed only stops the picking) and is not said.

Severity: an error or a warning is something that will not do what it looks like;
a note is a fact that is often meant. The Problems page counts and lists errors and
warnings, and shows notes only when asked ("Show notes").
"""
import os
from dataclasses import dataclass, field

from ..counting import counted
from ..weenie.findings import ERROR, NOTE, WARNING
from . import model as M

# the kinds, as the Problems view and the check tool name them
UNHEARD = "signal nobody here hears"
UNSENT = "signal nobody here sends"
DEAF = "cannot hear signals"
RADIUS = "hears only what touches it"
NAMELESS = "listens for no name"
IGNORED_EVENT = "event binding ignored"
NO_EVENT = "event time type with no event"
NOT_STARTED = "event nothing here starts"
DISABLED = "event disabled"
UNUSED_EVENT = "event started, used by nothing here"
COUNTS = "generator counts"
MISSING = "spawns a weenie that is nowhere"
DUPLICATE = "WCID in two files"
FOREIGN_ROWS = "rows written for another weenie"
UNREAD_FILE = "weenie file that could not be read"
SPELLING = "name written two ways"
ON_DEMAND = "spawns only when told"
DEATH_ROLL = "death emote that may not run"
DEATH_SIGNAL = "death signal not in every Death set"
DEATH_SHADOWED = "death emote set that can never run"
TOO_FEW = "deaths counter that waits for too few"
NEVER_REACHED = "deaths counter that waits for more than are ever made"
ONCE_KEPT = "deaths counter whose generator is not removed"
INIT_SHORT = "deaths counter that waits for more than are made at the start"
DELAY_STOPS = "event generator a delay stops"
COUNTS_NOTHING = "deaths counter that counts nothing"       # the Build page's draft (`links.idle_findings`)
NEEDS_FILLING = "still to fill in"                          # the Build page's draft (`needs.findings`)
LIFESPAN = "lifespan cut that could reach a player"

KINDS = [LIFESPAN, DEAF, NAMELESS, IGNORED_EVENT, DISABLED, MISSING, UNHEARD, UNSENT, RADIUS,
         FOREIGN_ROWS, UNREAD_FILE,
         NO_EVENT, NOT_STARTED, UNUSED_EVENT, COUNTS, DEATH_SIGNAL, DEATH_ROLL, DEATH_SHADOWED, TOO_FEW, NEVER_REACHED, INIT_SHORT, ONCE_KEPT, DELAY_STOPS, DUPLICATE,
         ON_DEMAND, SPELLING,
         COUNTS_NOTHING, NEEDS_FILLING]
_ORDER = {ERROR: 0, WARNING: 1, NOTE: 2}

# the weenie types whose class is a Switch or a plain WorldObject, read in
# `Factories/WorldObjectFactory.cs:91-92`, `Switch.cs:13`, `GenericObject.cs:9`;
# a creature (a Container) is any of `model.CREATURE_TYPES`
SWITCH = M.ENUMS["WeenieType"]["Switch"]
GENERIC = M.ENUMS["WeenieType"]["Generic"]


@dataclass
class Finding:
    level: str
    kind: str
    text: str
    wcids: list = field(default_factory=list)
    files: list = field(default_factory=list)
    source: str = ""
    tip: str = ""           # the ACE words, on hover, where `text` is plain (else the text is its own hover)

    def __str__(self):
        return f"[{self.level}] {self.kind}: {self.text}"


def _who(enc, wcid):
    p = enc.part(wcid)
    return f"{wcid} {p.name}".strip() if p else str(wcid)


def _names(enc, wcids):
    seen = []
    for w in wcids:
        if w not in seen:
            seen.append(w)
    return ", ".join(_who(enc, w) for w in seen)


def _files(enc, wcids):
    out = []
    for w in wcids:
        p = enc.part(w)
        if p is not None and p.path not in out:
            out.append(p.path)
    return out


def _f(enc, level, kind, text, wcids, source, files=None):
    wcids = list(dict.fromkeys(wcids))
    return Finding(level, kind, text, wcids, files if files is not None else _files(enc, wcids), source)


def unread_findings(enc):
    """One row for each file that could not be read, named with the reader's message in one
    line; `files` holds its path, which is how the Problems tab opens it. A file that is
    not a weenie's (a quest, a treasure table, a recipe, a landblock) is not among them."""
    return [Finding(WARNING, UNREAD_FILE, f"{os.path.basename(path)}: {M.one_line(why)}", [], [path],
                    "the toolkit's SQL reader") for path, why in enc.unread]


def check(enc, stock=None, unread=False):
    """Every finding for the encounter, worst first. `stock` is {WCID: name} of
    ACE-World's own weenies (the `lookups` service's weenie_names). With `unread`, a file
    that could not be read is a finding too (the Encounters panel asks for them)."""
    stock = stock or {}
    out = unread_findings(enc) if unread else []
    out += _signals(enc)
    out += _hearing(enc)
    out += _events(enc)
    out += _generators(enc, stock)
    out += _duplicates(enc)
    out += _foreign_rows(enc)
    out += _deaths(enc)
    out += _counters(enc)
    out += _lifespan(enc)
    return sorted(out, key=lambda f: (_ORDER.get(f.level, 3), KINDS.index(f.kind)
                                      if f.kind in KINDS else 99, f.wcids[:1]))


# ---- a Lifespan changed on whatever it turns to (`model.lifespan_cuts`) -----------

LIFESPAN_WORDS = ("{who} changes the lifespan of what it acts on without first making sure that is a summoned pet. "
                  "A player has no lifespan; one written on him removes him from the world at his next heartbeat, "
                  "as a pet's ends. Remove it, or make the block again with Building block ▸ Keeps a place clear "
                  "▸ \"Removes summons\".")
LIFESPAN_TIP = ("A DecrementIntStat or SetIntStat on Lifespan (int 267) outside the TestSuccess set of an InqIntStat "
                "on Lifespan from 1, or with a TestNoQuality set of that test's name (EmoteManager.cs:553-567, "
                "1180-1187, 1743; WorldObject_Tick.cs:103-104, fork aadedb3).")


def _lifespan(enc):
    """An error for each weenie with a Lifespan cut that is not behind the summon test: the
    summon remover's own sets are written so it never is (`templates.summon_remover`)."""
    out = []
    for wcid, p in sorted(enc.parts.items()):
        if any(not guarded for _si, guarded in p.lifespan_cuts):
            f = _f(enc, ERROR, LIFESPAN, LIFESPAN_WORDS.format(who=_who(enc, wcid)), [wcid],
                   "EmoteManager.cs:553-567, 1180-1187, 1743")
            f.tip = LIFESPAN_TIP
            out.append(f)
    return out


# ---- a creature's Death sets -------------------------------------------------

def death_rolls(probabilities):
    """How often each Death set runs, and how often none does, as ACE picks one:
    a roll in [0, 1), the sets whose probability is above it, the lowest of
    those (the first written, of equals) - `EmoteManager.cs:1546-1553`."""
    order = sorted(range(len(probabilities)), key=lambda i: (float(probabilities[i] or 0), i))
    runs, below = [0.0] * len(probabilities), 0.0
    for i in order:
        top = min(max(float(probabilities[i] or 0), 0.0), 1.0)
        if top > below:
            runs[i] = round(top - below, 6)
            below = top
    return runs, round(1.0 - below, 6)


def _deaths(enc):
    """Warnings, never refusals, for a creature whose death does not always do
    the same: one Death set runs a death, picked by roll."""
    out = []
    for wcid in sorted(enc.parts):
        p = enc.parts[wcid]
        if not p.death_sets:
            continue
        runs, none = death_rolls([prob for _si, prob in p.death_sets])
        where = {si: n for n, (si, _prob) in enumerate(p.death_sets, 1)}

        def named(nums):
            return ", ".join(f"{n} (probability {p.death_sets[n - 1][1]:g})" for n in nums)
        if none > 0:
            out.append(_f(enc, WARNING, DEATH_ROLL,
                          f"{enc.label(wcid)}: its Death set{'s reach' if len(runs) > 1 else ' has'} a probability "
                          f"of {1 - none:g}, not 1. ACE picks one Death set by a roll from 0 to 1, so on "
                          f"{none * 100:.6g}% of its deaths none runs, and nothing they do happens: no signal, "
                          f"no count.", [wcid], "EmoteManager.GetEmoteSet (:1546-1553)"))
        order = sorted(range(len(p.death_sets)), key=lambda i: (float(p.death_sets[i][1] or 0), i))
        for j in range(len(runs)):
            top = min(max(float(p.death_sets[j][1] or 0), 0.0), 1.0)
            if runs[j] == 0 and top > 0:
                first = next(i for i in order
                             if min(max(float(p.death_sets[i][1] or 0), 0.0), 1.0) == top)
                out.append(_f(enc, WARNING, DEATH_SHADOWED,
                              f"{enc.label(wcid)}: Death set {named([j + 1])} can never run. ACE runs, of the "
                              f"sets whose probability is above the roll, the one with the lowest probability, "
                              f"the first written of equals, so Death set {named([first + 1])} always wins "
                              f"first and nothing it holds happens.", [wcid],
                              "EmoteManager.GetEmoteSet (:1546-1553)"))
        sent = {}
        for u in p.sends:
            if u.category == M.DEATH and u.set_index in where:
                sent.setdefault(M.signal_key(u.name), (u.name, set()))[1].add(where[u.set_index])
        for _key, (name, have) in sorted(sent.items()):
            lack = [n for n in range(1, len(p.death_sets) + 1) if n not in have and runs[n - 1] > 0]
            if lack:
                missed = sum(runs[n - 1] for n in lack)
                out.append(_f(enc, WARNING, DEATH_SIGNAL,
                              f"{enc.label(wcid)} sends \"{name}\" on death from its Death set "
                              f"{named(sorted(have))} but not from Death set {named(lack)}. ACE runs one Death "
                              f"set a death, picked by roll, so on {missed * 100:.6g}% of its deaths \"{name}\" "
                              f"is not sent.", [wcid], "EmoteManager.GetEmoteSet (:1546-1553)"))
    return out


# ---- a deaths counter ------------------------------------------------------

QUEST_SUCCESS = M.ENUMS["EmoteCategory"]["QuestSuccess"]


def _counters(enc):
    """A warning for a deaths counter (`templates.wait_for_deaths`: a Creature
    that stamps a mark on hearing a creature's death signal) that waits for
    fewer deaths of a creature than the rows make of it (`model.made_alive`,
    in the counter's own spawn tree, or the folder when it is in none). Its
    check passes once the mark has `min` stamps (InqMyQuestSolves,
    `QuestManager.cs:507-522`, fork aadedb3), and a pass clears the marks
    (`:407-430`), so with 2 made and `min` 1 the first death sends the signal
    and the second sends it again (as "Counts deaths" wrote it before Nov 18;
    since Nov 21 a number he may choose, so the warning says how to change it).
    And one for a counter that waits for more deaths than its creatures'
    generators can ever make (`model.never_reached`, the sentence the Build
    page refuses such a number with): it never sends."""
    out = []
    for wcid in sorted(enc.parts):
        p = enc.parts[wcid]
        if p.type not in M.CREATURE_TYPES or not p.marks:
            continue
        tree = None
        mins = {}
        for mark, low in p.solves:
            mins.setdefault(M.signal_key(mark), low)
        done = next((u.name for u in p.sends if u.category == QUEST_SUCCESS), None)
        once = M.counter_once(enc, wcid)
        if once is not None:
            out += _once_kept(enc, wcid, once, done)
        for heard, mark in p.marks:
            wait = mins.get(M.signal_key(mark))
            s = enc.signals.get(M.signal_key(heard))
            kids = list(dict.fromkeys(u.wcid for u in (s.senders if s else ()) if u.category == M.DEATH))
            if wait is None or not kids:
                continue
            if tree is None:
                tree = M.tree_of(enc, wcid) or False
            where = "in its spawn tree" if tree else "in this folder"
            made, gens = 0, []
            for kid in kids:
                n, by = M.made_alive(enc, kid, tree or None)
                made += n
                gens += [g for g, _rows, _n in by]
            no = M.never_reached(enc, kids, int(wait), tree or None)
            if no:
                out.append(_f(enc, WARNING, NEVER_REACHED,
                              f"{enc.label(wcid)} counts deaths, and waits for {int(wait)} "
                              f"{'death' if int(wait) == 1 else 'deaths'} of {_names(enc, kids)} (it hears "
                              f"\"{heard}\"): {no} So it never sends "
                              f"{chr(34) + done + chr(34) if done else 'its signal'}. To change the number: on the "
                              f"Scripted fight tab, on the counter's box, Open weenie ▸ \"Deaths to wait "
                              f"for…\".",
                              [wcid] + kids, "GeneratorProfile.NotifyGenerator (:524-563), "
                                             "QuestManager.HasQuestSolves (:507-522)"))
                continue
            short = _init_short(enc, kids, int(wait), tree or None)
            if short:
                start, gens_short = short
                found = _f(enc, WARNING, INIT_SHORT,
                           f"{enc.label(wcid)} counts deaths, and the number it waits for, {int(wait)} deaths "
                           f"of {_names(enc, kids)} (it hears \"{heard}\"), is more than "
                           f"{_names(enc, gens_short)} will make: only {start} of them as "
                           f"{'it starts' if len(gens_short) == 1 else 'they start'} "
                           f"(InitGeneratedObjects), and nothing tells "
                           f"{'it' if len(gens_short) == 1 else 'them'} to make more. So it waits for deaths "
                           f"that never come, and never sends "
                           f"{chr(34) + done + chr(34) if done else 'its signal'}. Choose {start} for it (on "
                           f"the Scripted fight tab, on the counter's box, Open weenie ▸ \"Deaths to wait for…\"), "
                           f"or raise InitGeneratedObjects to MaxGeneratedObjects.",
                           [wcid] + kids + gens_short,
                           "WorldObject_Generators.Generator_Generate (:661-677)")
                found.tip = ("Starting, a generator picks rows only until CurrentCreate reaches InitGeneratedObjects "
                             "(WorldObject_Generators.cs:661-677, the stop at :319-335); after that it picks again "
                             "only at a regeneration (RegenerationInterval above 0) or on a Generate emote. The "
                             "counter's number is the one chosen in its \"Deaths to wait for\" form, which starts "
                             "at every row full, up to MaxGeneratedObjects (model.made_alive). "
                             "A pick makes its row's init_Create, so the start can pass Init: counted here.")
                out.append(found)
                continue
            got = made_at_start(enc, kids, tree or None)
            if got is not None and got[2]:          # its generators make only the start's, never the rest
                made = got[0]
            if made <= 1 or made <= int(wait) or once is not None:    # "Once…": the rest are meant to stay
                continue
            who = _names(enc, kids)
            out.append(_f(enc, WARNING, TOO_FEW,
                          f"{enc.label(wcid)} counts deaths, and waits for {int(wait)} "
                          f"{'death' if int(wait) == 1 else 'deaths'} of {who} (it hears \"{heard}\"), "
                          f"but {made} of {who} are made {where}, by {_names(enc, gens)}. So it sends "
                          f"{chr(34) + done + chr(34) if done else 'its signal'} after the first {int(wait)} "
                          f"die, while others are still alive, and again when {int(wait)} more die. To make it "
                          f"wait for every one: on the Scripted fight tab, on the counter's box, Open weenie ▸ "
                          f"\"Deaths to wait for…\", and set {made}.",
                          [wcid] + kids, "QuestManager.HasQuestSolves (:507-522), Erase (:407-430)"))
    return out


def made_at_start(enc, kids, near=None):
    """(how many of `kids` their generators make as they start, how many their rows hold
    when full - `model.made_alive`'s number -, [the generators that make fewer at the
    start than when full]), or None where that is not judged.

    Read in ACE (fork aadedb3, `Source/ACE.Server/WorldObjects/`): starting, a generator
    picks rows only until CurrentCreate reaches InitGeneratedObjects
    (`WorldObject_Generators.cs:661-677`, stop at `:319-335`); the rest come only at a
    regeneration or on a Generate emote (`model._makes_again`). Said for an event generator
    alone: at RegenerationInterval 0 the start is what makes its rows (`:490-491`), where a
    Generic one with no event makes nothing (`_on_demand`). A generator that makes again,
    or one that rolls a row, is not judged: None. Used by the deaths counter's form
    (`templates.deaths_params`) and its warning (`_init_short`)."""
    start, full, short = 0, 0, []
    for kid in kids:
        made, again, by = M.ever_made(enc, kid, near)
        if again or not by:
            return None
        full += made
        for g, rows, n in by:
            gen = enc.part(g)
            if gen is None or n <= 0:
                continue
            live = [s for s in gen.spawns if not (s.treasure or s.placeholder)]
            if any(s.probability != -1 for s in live):
                return None
            if gen.event and not (gen.regen_interval or 0):
                each = _made_at_start(gen, live)
                first = sum(k for s, k in zip(live, each) if s.wcid == kid)
            else:
                first = n
            if first < n:
                short.append(g)
            start += min(first, n)
    return start, full, short


def _init_short(enc, kids, wait, near=None):
    """(how many of `kids` their generators make as they start, [those generators])
    when that is fewer than the `wait` deaths he chose though the rows hold enough when
    full, or None (`made_at_start`). The number is his: it starts at every row full
    (`model.made_alive`) and is changed in the counter's "Deaths to wait for" form."""
    got = made_at_start(enc, kids, near)
    if got is None:
        return None
    start, full, short = got
    if not short or wait <= start or wait > full:
        return None
    return start, short


def _made_at_start(gen, rows):
    """How many each of the always-made `rows` of the generator `gen` makes as it starts (a
    list, a number a row): picks until
    CurrentCreate reaches InitGeneratedObjects or the generator's cap
    (`WorldObject_Generators.cs:319-335, 661-677`), each pick going down the rows in order,
    skipping a row at its max_Create, each row making its init_Create (1 where either count
    is -1) cut to the generator's free places and the row's own (`:108-178, 281-306`)."""
    cap, init = M.generator_cap(gen), gen.init_generated or 0
    cur, have = 0, [0] * len(rows)
    while cur < cap and cur < init:
        before = cur
        for i, s in enumerate(rows):
            top = s.max if s.max is not None else 0
            if top != -1 and have[i] >= top:
                continue
            k = 1 if s.init == -1 or top == -1 else (s.init or 0)
            k = min(k, cap - cur) if top == -1 else min(k, cap - cur, top - have[i])
            have[i] += k
            cur += k
            if cur >= cap or cur >= init:
                break
        if cur == before:
            break
    return have


def _once_kept(enc, wcid, once, done):
    """A warning for a deaths counter written "Once, then remove the generator"
    (`model.counter_once`) where a generator in its spawn tree that makes what it
    counts (`model.made_alive`) does not delete itself on the counter's signal: a
    ReceiveLocalSignal set of it holding DeleteSelf, and HearLocalSignals on
    (`EmoteManager.cs:313-322`, `Landblock.cs:985-999`, fork aadedb3). That
    generator goes on making them after the counter has sent and removed itself."""
    remove, removers = once
    c = M.counter_counts(enc, wcid)
    tree = M.tree_of(enc, wcid)
    gens = []
    for _heard, kids, _n in (c[1] if c else ()):
        for kid in kids:
            gens += [g for g, _rows, n in M.made_alive(enc, kid, tree)[1] if n > 0 and g not in gens]
    kept = [g for g in gens if g not in removers]
    if not kept:
        return []
    one = len(kept) == 1
    return [_f(enc, WARNING, ONCE_KEPT,
               f"{enc.label(wcid)} counts deaths once: after sending "
               f"{chr(34) + done + chr(34) if done else 'its signal'} it sends \"{remove}\" to remove its "
               f"generators and deletes itself, but {_names(enc, kept)} {'does' if one else 'do'} not delete "
               f"{'itself' if one else 'themselves'} on hearing it (a ReceiveLocalSignal set of DeleteSelf, "
               f"with HearLocalSignals on), so {'it goes' if one else 'they go'} on making what it counted. To "
               f"write it again: on the Scripted fight tab, on the counter's box, Open weenie \u25b8 "
               f"\"Deaths to wait for\u2026\", and OK.", [wcid] + kept, "EmoteManager DeleteSelf (:313-322), "
               "Landblock.EmitSignal (:985-999)")]


# ---- signals ---------------------------------------------------------------

def _signals(enc):
    out = []
    for s in sorted(enc.signals.values(), key=lambda s: s.key):
        senders = [u.wcid for u in s.senders]
        hearers = [u.wcid for u in s.hearers]
        if senders and not hearers:
            # in plain words with a next step; the ACE words on hover
            found = _f(enc, WARNING, UNHEARD,
                       f"\"{s.name}\" is sent by {_names(enc, senders)}, but nothing listens for it yet: "
                       f"add something that waits for this signal.", senders,
                       "EmoteManager.OnLocalSignal / GetEmoteSet")
            found.tip = (f"Nothing in this folder has a ReceiveLocalSignal emote for \"{s.name}\", so here it "
                         f"does nothing (EmoteManager.OnLocalSignal / GetEmoteSet).")
            out.append(found)
        if hearers and not senders:
            out.append(_f(enc, WARNING, UNSENT,
                          f"{_names(enc, hearers)} listens for \"{s.name}\", but nothing in "
                          f"this folder sends it (a LocalSignal emote, or a Gem's "
                          f"UseSendsSignal).", hearers, "Landblock.EmitSignal"))
        if len(s.spellings) > 1:
            who = senders + hearers
            out.append(_f(enc, NOTE, SPELLING,
                          f"the signal is written {', '.join(repr(n) for n in s.spellings)}; "
                          f"ACE ignores case, so they are one signal.",
                          who, "EmoteManager.GetEmoteSet (OrdinalIgnoreCase)"))
    return out


def _hearing(enc):
    """Hearing is HearLocalSignals (int 290) not 0, and the sender within
    HearLocalSignalsRadius (int 291) of the hearer, measured between their
    outsides by CylinderDistance (`Landblock.cs:989-993`, `WorldObject_Use.cs:47-61`).
    A radius left out reads 0 (`WorldObject_Properties.cs:3068-3072`)."""
    out = []
    for w in sorted(enc.parts):
        p = enc.parts[w]
        if not p.hears:
            continue
        nameless = [u for u in p.hears if not u.name]
        if nameless:
            out.append(_f(enc, ERROR, NAMELESS,
                          f"{_who(enc, w)} has {counted(len(nameless), 'ReceiveLocalSignal emote set')} "
                          f"with no quest: a signal is matched against the set's quest, so a "
                          f"set without one never runs.", [w], "EmoteManager.GetEmoteSet"))
        heard = sorted({u.name for u in p.hears if u.name}, key=str.casefold)
        if not heard:
            continue
        if not p.hear_on:
            out.append(_f(enc, ERROR, DEAF,
                          f"{_who(enc, w)} listens for {', '.join(repr(n) for n in heard)} but "
                          f"HearLocalSignals (int 290) is not set, so it never hears a signal.",
                          [w], "Landblock.EmitSignal"))
        elif not p.hear_radius or p.hear_radius <= 0:
            what = "is 0" if p.hear_radius is not None else "is not set (read as 0)"
            out.append(_f(enc, WARNING, RADIUS,
                          f"{_who(enc, w)} hears signals, but HearLocalSignalsRadius (int 291) "
                          f"{what}: the distance is measured between the two objects' "
                          f"outsides, so it hears only a sender touching it.",
                          [w], "Landblock.EmitSignal / WorldObject.IsWithinUseRadiusOf"))
    return out


# ---- events ----------------------------------------------------------------

def _events(enc):
    out = []
    for w in sorted(enc.parts):
        p = enc.parts[w]
        if p.event and p.time_type != M.TIME_EVENT:
            out.append(_f(enc, ERROR, IGNORED_EVENT,
                          f"{_who(enc, w)} names the event \"{p.event}\" (GeneratorEvent, string "
                          f"34) but its GeneratorTimeType (int 142) is not Event (3), so ACE "
                          f"never looks at the event and the generator runs all the time.",
                          [w], "WorldObject_Generators.CheckGeneratorStatus"))
        if p.time_type == M.TIME_EVENT and not p.event:
            out.append(_f(enc, WARNING, NO_EVENT,
                          f"{_who(enc, w)} has GeneratorTimeType Event (int 142 = 3) but no "
                          f"GeneratorEvent (string 34), so it follows no event and runs all "
                          f"the time.", [w], "WorldObject_Generators.CheckEventStatus"))
    for e in sorted(enc.events.values(), key=lambda e: e.key):
        starters = [u.wcid for u in e.starts]
        defs = e.defined
        disabled = [d for d in defs if d.state == M.EVENT_STATES["Disabled"]]
        if disabled and (e.bound or e.starts):
            out.append(_f(enc, ERROR, DISABLED,
                          f"the event \"{e.name}\" is Disabled in "
                          f"{', '.join(d.path for d in disabled)}: StartEvent does nothing to a "
                          f"Disabled event and generators bound to it never run"
                          + (f" ({_names(enc, e.bound)})" if e.bound else "") + ".",
                          e.bound + starters, "EventManager.StartEvent / IsEventEnabled",
                          files=[d.path for d in disabled] + _files(enc, e.bound + starters)))
        if e.bound and not starters and not any(d.starts_itself for d in defs):
            if not defs:
                text = (f"{_names(enc, e.bound)} follows the event \"{e.name}\", but nothing in "
                        f"this folder starts it and no event file here defines it. If the "
                        f"server's event table has no \"{e.name}\" either, ACE ignores the "
                        f"binding and the generator runs from the start.")
                level = WARNING
            else:
                text = (f"{_names(enc, e.bound)} follows the event \"{e.name}\", which is "
                        f"{defs[0].state_name} in {defs[0].path} with no start time, and nothing "
                        f"in this folder starts it: it stays off until something elsewhere "
                        f"(or an admin command) starts it.")
                level = WARNING
            out.append(_f(enc, level, NOT_STARTED, text, e.bound,
                          "WorldObject_Generators.CheckEventStatus / EventManager.Initialize"))
        if starters and not e.bound and not e.asks:
            out.append(_f(enc, WARNING, UNUSED_EVENT,
                          f"{_names(enc, starters)} starts the event \"{e.name}\", but no "
                          f"generator in this folder follows it and no InqEvent asks about it."
                          + (" Nothing here defines it either, and StartEvent does nothing to an "
                             "event the server's table lacks." if not defs else ""),
                          starters, "EventManager.StartEvent"))
        if len(e.spellings) > 1:
            out.append(_f(enc, NOTE, SPELLING,
                          f"the event is written {', '.join(repr(n) for n in e.spellings)}; ACE "
                          f"ignores case (and anything after an @), so they are one event.",
                          e.named + starters + [u.wcid for u in e.stops + e.asks],
                          "EventManager.Events (OrdinalIgnoreCase), GetEventName",
                          files=[d.path for d in defs] + _files(enc, e.named + starters)))
    return out


# ---- generators ------------------------------------------------------------

def need_at_once(s):
    """What one pick of this row makes, before the generator's own cap
    (`WorldObject_Generators.GetSpawnObjectsForProfile`, `:288-306`)."""
    if s.init == -1 or s.max == -1:
        return 1
    return max(0, min(s.init, s.max))


def _generators(enc, stock):
    out = []
    for w in sorted(enc.parts):
        p = enc.parts[w]
        if not p.is_generator:
            continue
        for g in p.gen_findings:
            if g.level in (ERROR, WARNING):
                row = "" if g.row is None else f" (row {g.row + 1})"
                out.append(_f(enc, g.level, COUNTS, f"{_who(enc, w)}{row}: {g.text}", [w], g.source))
        out += _counts_against_rows(enc, p, stock)
        for s in p.spawns:
            if s.treasure or s.placeholder or s.wcid in enc.parts or s.wcid in stock:
                continue
            out.append(_f(enc, WARNING, MISSING,
                          f"{_who(enc, w)} row {s.row + 1} spawns WCID {s.wcid}, which is not in "
                          f"this folder and is not a Base ACE weenie. If the server has no such "
                          f"weenie, nothing is made.", [w], "GeneratorProfile.Spawn"))
        if _delay_stops(p):
            found = _f(enc, WARNING, DELAY_STOPS,
                       f"{_who(enc, w)} never spawns what its rows list: it is an event generator with no "
                       f"regeneration time (RegenerationInterval 0) and a delay ({p.initial_delay:g} s, "
                       f"GeneratorInitialDelay). Without the delay it would make its rows when the event "
                       f"starts; with it, the start only schedules a regeneration it never gets. Set the "
                       f"delay to 0, or give it a RegenerationInterval.", [w],
                       "WorldObject_Generators.StartGenerator (:483-504)")
            found.tip = ("StartGenerator with a GeneratorInitialDelay sets the next regeneration's time and re-sorts "
                         "it in the landblock's list (WorldObject_Generators.cs:483-487), and skips the at-once "
                         "making an event generator at interval 0 gets (:490-491); at RegenerationInterval 0 it is "
                         "never in that list (WorldObject_Tick.cs:77-78, Landblock.cs:647, 756-757, 787-794).")
            out.append(found)
        if _on_demand(p):
            delay = (p.initial_delay or 0) > 0
            found = _f(enc, NOTE, ON_DEMAND,
                       f"{_who(enc, w)} never spawns what its rows list: it has no regeneration time "
                       f"(RegenerationInterval 0) and no event, and none of its emotes and not its "
                       f"activation says Generate, so nothing ever tells it to."
                       + (f" Its first-spawn delay ({p.initial_delay:g} s) does not start it: the "
                          f"delay only puts off a regeneration, and with RegenerationInterval 0 there "
                          f"is none." if delay else "")
                       + (CREATURE_FIX if creature_waits(p) else ""), [w],
                       "WorldObject_Tick.InitializeHeartbeats / WorldObject_Generators.StartGenerator")
            found.tip = ("RegenerationInterval 0: no regeneration is ever scheduled (WorldObject_Tick.cs:77-78, "
                         "Landblock.cs:756-757); StartGenerator makes rows at once only for a Container that "
                         "is not a Creature or for a GeneratorEvent generator, and with a GeneratorInitialDelay "
                         "only schedules a regeneration a generator with interval 0 never gets "
                         "(WorldObject_Generators.cs:483-495, Landblock.cs:787-794). What would tell it: a "
                         "Generate emote in any of its emote sets (EmoteManager.cs:369-373) or ActivationResponse "
                         "with the Generate bit (WorldObject_Use.cs:111-113, 182-186) - it has neither.")
            out.append(found)
    return out


_row_delay = M.row_delay


def _and(words):
    """"a", "a and b", "a, b and c"."""
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _made(enc, stock, wcid):
    q = enc.part(wcid)
    return (q.name if q is not None and q.name else None) or stock.get(wcid) or f"WCID {wcid}"


def _counts_against_rows(enc, p, stock=None):
    """Rows with probability -1 that want more at once than the generator lets be alive:
    they are filled in the order written, and the later ones are cut or get nothing. A note
    in plain words (often meant: "only so many alive at a time"), the technical sentence on
    hover. Init or Max above what the rows can hold is harmless and not said (module
    docstring)."""
    stock = stock or {}
    out = []
    mx, init = p.max_generated or 0, p.init_generated or 0
    cap = init if init > 0 and (mx <= 0 or mx < init) else mx      # InitializeGenerator
    if cap <= 0:
        return out                                                  # genrules says so
    live = [s for s in p.spawns if not s.placeholder]
    always = [s for s in live if s.probability == -1]
    want = sum(need_at_once(s) for s in always)
    if want <= cap:
        return out
    got, left = [], cap
    for s in always:
        n = min(need_at_once(s), left)
        got.append((s, n))
        left -= n
    filled = [(s, n) for s, n in got if n > 0]
    empty = [s for s, n in got if n == 0]
    cut = [(s, n) for s, n in got if 0 < n < need_at_once(s)]
    first = next(s for s, n in got if n < need_at_once(s))

    def rows(ss):
        nums = [str(s.row + 1) for s in ss]
        return f"row {nums[0]}" if len(nums) == 1 else "rows " + _and(nums)

    many = {}
    for s, n in filled:
        name = _made(enc, stock, s.wcid)
        many[name] = many.get(name, 0) + n
    making = _and([f"{n} {name}" for name, n in many.items()])
    said = (f"{_who(enc, p.wcid)} keeps at most {cap} alive at once. Its "
            f"{'rows' if len(filled) > 1 else 'row'} making {making} fill that")
    if cut:
        s, n = cut[0]
        said += f" (row {s.row + 1} would make {need_at_once(s)})"
    waits = sorted({d for d in (_row_delay(p, s) for s, _n in filled) if d > 0})
    after = ("one of the first rows waits out its delay after what it made is gone "
             f"({' or '.join(f'{d:g}' for d in waits)} seconds)")
    again = ". When something the first rows made is gone, its row is picked first again, so it stays that way."
    if empty:
        names = _and(list(dict.fromkeys(_made(enc, stock, s.wcid) for s in empty)))
        said += f", so {rows(empty)} ({names}) {'is' if len(empty) == 1 else 'are'}"
        said += f" made only while {after}." if waits else " never made" + again
    else:
        s, n = cut[0]
        said += (f", so row {s.row + 1} makes more than {n} only while {after}." if waits
                 else f", so row {s.row + 1} never makes more than {n}" + again)
    found = _f(enc, NOTE, COUNTS, said, [p.wcid], "WorldObject_Generators.SelectAProfile / GetSpawnObjectsForProfile")
    found.tip = (f"Its rows with probability -1 are made every time they have room, in the order written, "
                 f"and want {want} at once, but MaxGeneratedObjects lets {cap} be alive, so from row "
                 f"{first.row + 1} on they get less or nothing while the earlier rows' spawn lives; a "
                 f"row freed by a death can be picked again once its delay is over "
                 f"(WorldObject_Generators.cs:122-176, 281-306; GeneratorProfile.cs:106-130, 563).")
    out.append(found)
    return out


# what the Problems page says of a creature that has rows and makes none of them by itself,
# and how to put it right on Complex Encounter (`creature_waits`, `templates.creature_regen`)
CREATURE_FIX = (" A creature is never started as other generators are: to have it make its rows as "
                "soon as it is in the world and top them up, right-click its box on the Scripted fight tab "
                "and pick \"Make what it spawns by itself\" (RegenerationInterval 60; Undo takes it back).")


def creature_waits(p):
    """A creature (any of `model.CREATURE_TYPES`) with rows it never makes by itself
    (`_on_demand`): his Auroch Bull, a Cow, given a row on Complex Encounter before the
    page knew a Cow for a creature. Said on the Problems page, on its box
    (`canvas.kind_words`) and offered a fix on its box's menu."""
    return p.type in M.CREATURE_TYPES and _on_demand(p)


def _delay_stops(p):
    """An event generator `_on_demand` excuses that never makes its rows: RegenerationInterval
    0 and a GeneratorInitialDelay (`_generators`' finding cites the lines). One that a
    Generate emote or an activation tells is excused, as in `_on_demand`."""
    if not p.event or (p.regen_interval or 0) > 0 or (p.initial_delay or 0) <= 0:
        return False
    told = bool(p.generate_sets) or bool((p.activation or 0) & M.ACTIVATION_GENERATE)
    return not told and any(not (s.placeholder or s.treasure) for s in p.spawns)


def _on_demand(p):
    """Rows it never makes, because nothing ever tells it to. Said only for the creature
    classes (`model.CREATURE_TYPES`), Switch and Generic weenies, whose classes were checked
    (ACE at `aadedb3`, under `Source/ACE.Server/`):

    * with RegenerationInterval 0 no regeneration is ever scheduled
      (`WorldObjects/WorldObject_Tick.cs:70-78`, `Entity/Landblock.cs:753-757`);
    * StartGenerator makes the rows at once only for a Container that is not a Creature or
      for a GeneratorEvent generator (`WorldObjects/WorldObject_Generators.cs:490-491`);
      with a GeneratorInitialDelay it only sets the next regeneration's time and re-sorts a
      list the generator was never put in (`:483-487`, `Landblock.cs:787-794`), so a delay
      with interval 0 starts nothing and does not excuse it.

    What does tell it, and so excuses it (a generator plainly made to wait):

    * an event: GeneratorEvent set (`WorldObject_Generators.cs:490-491`, started and
      stopped at `:398-469`);
    * a Generate emote in any of its own emote sets - on hearing a signal, on Use, on a
      quest branch, on Activation, on death, whatever runs it (`Managers/EmoteManager.cs:369-373`):
      an NPC that tells itself, or a generator that hears another's signal;
    * ActivationResponse (int 83) with the Generate bit: an activation, by a player's use or
      by whatever has it as its ActivationTarget (a lever, a pressure plate, an Activate emote),
      makes it pick (`WorldObjects/WorldObject_Use.cs:111-113, 129-139, 182-186`,
      `EmoteManager.cs:80-92`)."""
    if p.type not in M.CREATURE_TYPES and p.type not in (SWITCH, GENERIC):
        return False
    if (p.regen_interval or 0) > 0 or p.event:
        return False
    if p.generate_sets or (p.activation or 0) & M.ACTIVATION_GENERATE:
        return False
    return any(not s.placeholder and not s.treasure for s in p.spawns)


def _duplicates(enc):
    out = []
    for w in sorted(enc.duplicates):
        paths = enc.duplicates[w]
        out.append(Finding(WARNING, DUPLICATE,
                           f"WCID {w} is defined by {len(paths)} files; each begins by deleting "
                           f"the weenie, so the server keeps whichever ran last. The first read "
                           f"is shown here.", [w], list(paths), "WeenieSQLWriter (DELETE first)"))
    return out


def _foreign_rows(enc):
    """A file whose rows say another weenie's id: the import files them under that one."""
    out = []
    for wcid in sorted(enc.parts):
        p = enc.parts[wcid]
        for other in dict.fromkeys(w for w, _t, _n in p.foreign):
            said = ", ".join(f"{t}: {n:,} row{'' if n == 1 else 's'}"
                             for w, t, n in p.foreign if w == other)
            out.append(_f(enc, WARNING, FOREIGN_ROWS,
                          f"rows for {other} in {wcid}'s file: on import they are added to weenie "
                          f"{other}, not this one ({said})", [wcid], "the weenie's own SQL (object_Id)"))
    return out


def for_wcid(findings, wcid):
    return [f for f in findings if wcid in f.wcids]
