"""A scripted fight tried in game: the Scripted fight tab's third view, "Try it in game" (piece 9 of the scripted
fight rebuild; his drawing, board 5, Dec 18). No Qt here; the page is `panels/encounters/fighttry.py`.

**The toolkit sends nothing to a server.** This works out the lines he types in game for the open fight, from its
own files and records: its real WCIDs, events, signals and quest stamps, and its landblock and spot when the holder is
placed (`core/toplace.py`'s reading of the project's landblock files, the origin read from that file here). Nothing is
written; only "Make a test lever for each signal of this fight" changes anything, and that is a step of the draft,
written on Save, through the lever maker's own `levers.make_lever` (same bytes, `make_levers`).

**Which fights**: the ones "In order" shows (`fightsteps.qualifies`), from the same steps (`fightsteps.work_out`).
**Which rows**: only those that fit what the fight has (`work_out`): the health marks only with a "When its health is
between A and B" set on the boss; `/qst list` on the boss only when a set in a band stamps its own quest, on the
players only when a weenie of the fight stamps a player's quest (so it works once piece 7's credit is written); the
ways to try each reset row of piece 6 only for a fight made with it (`fightends.read`); the landblock's import and the
`/teleloc` only when the holder is placed, else the line says so and they are left out (never a `<placeholder>`).

Every command, read in the author's fork (ACEmulator/ACE @ 7aab12b, paths under `Source/ACE.Server/`; the screen says
"read in ACE, not tried in game" until he has tried them):

* **`/import-sql-folders <wcid>`** (Developer): the row's command: it looks in the Content folder's
  `sql/weenies` for `<wcid padded to 5> *.sql` with the subfolders searched too, so it finds a file in either place
  (`Command/Handlers/DeveloperContentCommands.cs:220-225, 284-300`; `/import-sql <wcid>` does not look under it, and
  answered "Couldn't find" in game); each file says "Imported <file>" and the weenie leaves the cache
  (`:915-940`). What stands in the world is not changed: `/reload-landblock` makes it again.
* **`/import-sql event <name>`**: `sql/events/<name>*.sql` (`:398-424`); the event's name is the file's name less
  ".sql", so the file must be named for the event; it says "Imported <file>" and "-- Event <name> has been added to
  EventManager." (`:1007-1044`). **`/import-sql quest <name>`** the same in `sql/quests` (`:426-452, 1046-1056`).
  The type may come first or second (`:45-71`).
* **`/import-sql landblock <XXXX>`**: `sql/landblocks/<XXXX>*.sql`, the landblock's cached instances cleared
  (`:342-367, 967-985`).
* **`/teleloc <cell> <x> <y> <z>`** (Developer): the cell in hex, the position as `/loc` gives it; with fewer than
  eight numbers the facing is north (`Command/Handlers/AdminCommands.cs:913-960`).
* **`/adminvision on`** (Sentinel): "Admin Vision is enabled.", and what is seen only in admin vision (Visibility,
  `Player_Tracking.cs:58-60`) is sent (`AdminCommands.cs:51-77`, `WorldObjects/Player.cs:1036-1076`); off again needs a
  log out and back in.
* **`/reload-landblock`** (Developer): the landblock you stand on: "Reloading 0x<landblock>FFFF", every non-player
  object destroyed and the landblock made again from the database (`Command/Handlers/DeveloperCommands.cs:3103-3125`).
* **`/generatordump`** (Developer): the generator last selected and appraised (or health- or mana-queried): "Generator
  Dump for <name>", its CurrentCreate, and each active row's "Spawned Objects" (`DeveloperCommands.cs:2716-2831`).
* **`/smite all`** (Envoy): every creature you can see that can be attacked (`Attackable`), players aside
  (`AdminCommands.cs:701-721`); with the server's `smite_uses_takedamage` off, as it ships
  (`Managers/PropertyManager.cs:598`), it dies without a hit (`WorldObjects/Creature_Death.cs:146-159`), so no "When
  its health is between" set runs: those run on a player's hit (`WorldObjects/Managers/EmoteManager.cs:1984-1987`,
  `fightwhens.py`).
* **`/qst list <quest>`** (Developer): the quests of the creature or player selected, filtered by name: "Quest Name:
  <quest>" and its "Completions" (`AdminCommands.cs:3572-3637`). A fellowship's stamp (StampFellowQuest) is the
  fellowship's, not a player's (`EmoteManager.cs:1253-1263`): `/qst list` does not show it.
* **`/event status|stop <name>`** (Developer): "Event <name> - GameEventState.On" (or Off); "Event <name> stopped
  successfully." even when it was off already (`AdminCommands.cs:2733-2785`, `Managers/EventManager.cs:71-98,
  149-165`). The state is kept in memory: at a restart every event is its file's state again (`EventManager.cs:27-40`).

What misleads a try (`MISLEADS`), each read there too: a hearer running another set does not hear a signal and nothing is
kept for later (`EmoteManager.cs:1585, 2055-2059`); a generator follows its event 5 to 10 s late
(`WorldObject_Generators.cs:345-361, 400-416`); a landblock sleeps a minute after its last player and unloads after 5
(`Entity/Landblock.cs:114, 119, 533-551`); with /attackable off no fight sees you, it counts you as gone
(`WorldObjects/Player_Monster.cs:17-19`, `Monster_Awareness.cs:353`, `Player_Tick.cs:496`, `Player_Location.cs:762`,
`WorldObject_Networking.cs:1478`).

A step that goes on to one of two (`fighteither.py`) has a row of its own before the end: `/event status` for one by an
event, `/qst list <count>` on the count's controller for one by the count, ten fights for one by chance.

the words; the first spot when the holder stands in more than one; `/teleloc`
onto the holder's own spot (so a fight that starts on arrival may start as he lands: the line says so); a wave looked
at through its first generator, named; the lines for the fight as the tab holds it, said when the draft holds changes
not saved; quest files offered for the quests the fight stamps when the project's quests folder has one of that name.
"""
import os
from dataclasses import dataclass, field

from ..propmeta import ENUMS
from . import fightclick as FCL
from . import fightcredit as FCR
from . import fighteither as FEI
from . import fightends as FE
from . import fightgate as FGATE
from . import fightstarts as FSTART
from . import fightwhens as FW
from . import fightsteps as FST
from . import levers as lv
from . import model as M
from . import waves as W

_ET, _EC = ENUMS["EmoteType"], ENUMS["EmoteCategory"]
WOUNDED = _EC["WoundedTaunt"]                                   # 15: "When its health is between A and B"
OWN_STAMPS = {_ET[n] for n in ("StampMyQuest", "UpdateMyQuest", "IncrementMyQuest", "SetMyQuestCompletions")}
PLAYER_STAMPS = {_ET[n] for n in ("StampQuest", "UpdateQuest", "IncrementQuest", "SetQuestCompletions")}
FELLOW_STAMPS = {_ET[n] for n in ("StampFellowQuest", "UpdateFellowQuest")}
ARRIVAL_SIGHT = 10.0                                            # templates.ARRIVAL_SIGHT, when the record has none

TITLE = "Try it in game"
INTRO = "Lines to copy into the game, for this fight as saved. The toolkit sends nothing to your server."
READ_ONLY = "Every command here was read in ACE, not tried in game."
UNSAVED = ("The draft holds changes not saved yet: these lines are for the fight as Save will write it. Save first, or "
           "they load files that are not on disk.")
COLUMNS = ("To do", "Type in game", "What you should see")
COPY_ALL = "Copy every line"
FILES_NOTE = "The files must be in the server's Content/sql folders first; an event's file must be named for the event."
NOT_PLACED = ("{name} is not placed on a landblock of the project yet: place it (As boxes, \"Place in the Landblock "
              "editor…\") and save the landblock, and its /teleloc and its landblock's import are added here.")
MISLEADS_HEAD = "What misleads a try"
MISLEADS = (
    "A weenie running another set does not hear a signal sent meanwhile, and nothing is kept for later.",
    "A generator that follows an event starts or stops 5 to 10 s after the event does.",
    "A landblock with no player sleeps after 1 minute and unloads after 5: what it made is gone then.",
    "/event start and /event stop last until the server restarts: then every event is its file's state again.",
    "/smite all kills only what can be attacked, and kills without a hit: no health mark runs.",
    "While /attackable is off no fight sees you: it counts you as gone. Turn it on and take a step.",
    "/import-sql changes the database, not what stands: /reload-landblock makes it again from the new rows.",
    "Admin vision turned off again needs a log out and back in before hidden things vanish.",
)
LEVER_HEAD = "A test lever"
LEVER_TICK = "Make a test lever for each signal of this fight ({n})"
LEVER_NOTE = ("Named \"Lever - <signal>\" as yours are, test-only: seen only in /adminvision, written with the fight on "
              "Save and kept in its fight file marked test-only; a fight made from that file leaves them out unless "
              "\"with its test levers\" is ticked. Place each within hearing of what hears its signal.")
NO_SIGNALS = "This fight has no signal of its own: no test lever to make."


@dataclass
class Row:
    todo: str                       # "Load the files"
    lines: list                     # [str] each a line to type, in order
    see: str                        # what he should see
    note: str = ""                  # under the row: what to know first
    number: int = 0


@dataclass
class Spot:
    """Where the holder stands: its landblock, cell and origin, read from the project's landblock file."""
    landblock: int
    cell: int
    x: float
    y: float
    z: float
    path: str = ""
    more: int = 0                   # how many other places it stands


@dataclass
class Lever:
    signal: str
    wcid: int = None                # the lever that sends it, None when it has none
    name: str = ""
    new: bool = False               # made here and not written yet


@dataclass
class Try:
    rows: list
    levers: list                    # [Lever], one a signal of the fight
    spot: Spot = None
    unsaved: bool = False
    misleads: tuple = MISLEADS

    def every_line(self):
        """Every line to type, in order, one a line: "Copy every line"."""
        return "\n".join(x for r in self.rows for x in r.lines)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def spot_of(placed, root):
    """The holder's Spot from `placed` ({WCID: [toplace.Spot]}, the place link's reading), its origin read from its
    landblock file, or None when it is not placed (or the file no longer holds it)."""
    spots = list((placed or {}).get(root) or ())
    for s in spots:
        if not s.path:
            continue
        from ..landblock import landblockfiles as lf
        got = lf.read_version("", s.landblock, s.path)
        if got is None:
            continue
        for r in lf.rows_on(got.reading, s.landblock)[0]:
            if r.value("weenie_Class_Id") == root and (r.value("obj_Cell_Id", 0) or 0) == s.cell:
                return Spot(s.landblock, s.cell, _num(r.value("origin_X")), _num(r.value("origin_Y")),
                            _num(r.value("origin_Z")), s.path, len(spots) - 1)
    return None


def _rec(made, wcid):
    r = (made or {}).get(wcid)
    return r if isinstance(r, dict) else {}


def _actions(w, types, category=None):
    """[(set fields, action)] of the weenie's actions of `types` (in sets of `category`, when given)."""
    out = []
    for es in (w.emotes if w is not None else ()):
        if category is not None and es.fields.get("category") != category:
            continue
        for a in sorted(es.actions, key=lambda a: a.get("order") or 0):
            if a.get("type") in types and a.get("message"):
                out.append((es.fields, a))
    return out


def _once(names):
    seen, out = set(), []
    for n in names:
        if M.signal_key(n) not in seen:
            seen.add(M.signal_key(n))
            out.append(n)
    return out


def fight_levers(enc, root, made=None):
    """[Lever] one a signal of the fight (`levers.fight_names`), with the folder's lever that sends it, if any
    (`levers.lever_parts`, the first by WCID); `new` for one this view made and Save has not written."""
    signals = lv.fight_names(enc, root)[0] if enc is not None else []
    have = {}
    for p in lv.lever_parts(enc):
        for u in p.sends:
            if u.category == lv.USE:
                have.setdefault(M.signal_key(u.name), p)
    out = []
    for s in signals:
        p = have.get(M.signal_key(s))
        out.append(Lever(s, p.wcid if p else None, p.name if p else "",
                         bool(p is not None and _rec(made, p.wcid).get("template") == LEVER_KEY
                              and not os.path.exists(p.path or ""))))
    return out


def _event_lines(enc, names):
    """([/import-sql event lines], [notes]) for the fight's events: a file named for the event is imported; one named
    otherwise, or none in the project, is said."""
    lines, notes = [], []
    for n in names:
        ev = enc.events.get(M.event_key(n))
        defs = [d for d in (ev.defined if ev is not None else ()) if d.path]
        named = [d for d in defs if os.path.splitext(os.path.basename(d.path))[0].casefold() == M.event_key(n)]
        if named:
            lines.append(f"/import-sql event {os.path.splitext(os.path.basename(named[0].path))[0]}")
        elif defs:
            notes.append(f"{n}'s file is {os.path.basename(defs[0].path)}: ACE takes the event's name from the file's, "
                         f"so it must be {M.event_name(n)}.sql to import.")
        else:
            notes.append(f"{n} has no file in the project: the server must have it already.")
    return lines, notes


def work_out(enc, root, made, weenie_of, name_of=None, spot=None, quest_files=None, unsaved=False, placeholders=()):
    """The Try (rows to copy, the fight's levers), or None when the fight has no steps. `weenie_of(wcid)`: the weenie
    as the tab holds it (draft, else file) or None; `spot`: the holder's Spot or None; `quest_files`: {quest name
    folded: file name stem} of the project's quests folder."""
    fight = FST.work_out(enc, root, made, name_of, placeholders)
    if fight is None:
        return None
    name_of = name_of or (lambda w: enc.part(w).name if enc.part(w) is not None else "")
    order = FST._order(enc, root)
    holder = name_of(root) or str(root)
    hvals = _rec(made, root).get("values") or {}
    start_sig = hvals.get("start_signal", "")
    resets = FE.read(made, root)
    parts = FE.parts(made, root)
    run_event = FE.names(hvals.get("name") or holder)["event"] if resets is not None else ""
    levers = fight_levers(enc, root, made)
    lever_of = {M.signal_key(x.signal): x for x in levers if x.wcid is not None}
    door = FCR.parts(made, root).get(FCR.WAY_DOOR)        # the way on's door clicked through: placed, beside the tree
    beside = [door] if door is not None and door not in order else []
    rows = []

    # 1 · Load the files
    lines, notes = [], []
    for w in order + [x.wcid for x in levers if x.wcid is not None and x.wcid not in order] + beside:
        p = enc.part(w)
        if p is None or not p.path:
            continue
        lines.append(f"/import-sql-folders {w}")
        base = os.path.basename(p.path)
        if not base.startswith(f"{w:05d} "):
            notes.append(f"{base} does not start \"{w:05d} \": /import-sql-folders {w} will not find it.")
    ev_lines, ev_notes = _event_lines(enc, fight.events)
    lines += ev_lines
    notes += ev_notes
    weenies = {w: weenie_of(w) for w in order + beside}
    stamps = _once(a.get("message") for w in order + beside for _f, a in _actions(weenies[w], PLAYER_STAMPS))
    fellows = _once(a.get("message") for w in order for _f, a in _actions(weenies[w], FELLOW_STAMPS))
    for q in stamps + fellows:
        stem = (quest_files or {}).get(q.casefold())
        if stem:
            lines.append(f"/import-sql quest {stem}")
    if spot is not None:
        lines.append(f"/import-sql landblock {spot.landblock:04X}")
    rows.append(Row("Load the files", lines, "\"Imported <file>\" for each; for an event also \"-- Event <name> has "
                    "been added to EventManager.\"", " ".join([FILES_NOTE] + notes)))

    # 2 · Go there
    lb = f"0x{spot.landblock:04X}" if spot is not None else ""
    if spot is not None:
        go = [f"/teleloc 0x{spot.cell:08X} {spot.x:.6f} {spot.y:.6f} {spot.z:.6f}", "/adminvision on"]
        see = (f"You stand where {holder} stands, on landblock {lb}; \"Admin Vision is enabled.\" and its generators "
               f"show.")
        more = (f" {holder} stands in {spot.more} more place{'s' if spot.more != 1 else ''}: this is the first."
                if spot.more else "")
    else:
        go, see, more = ["/adminvision on"], "\"Admin Vision is enabled.\" and the fight's generators show.", ""
    rows.append(Row("Go there", go, see, (NOT_PLACED.format(name=holder) if spot is None else "") + more))

    # 3 · Start clean
    rows.append(Row("Start clean", ["/reload-landblock"],
                    f"\"Reloading {lb + 'FFFF' if lb else '0x<landblock>FFFF'}\"; everything on it but players is made "
                    f"again from the files imported.", "Stand on the fight's landblock: it reloads the one you are on."))

    # the way in (`fightgate.py`): through it without and with what it asks, before the fight
    way_gate, grec = FGATE.read(made, root), FGATE.kept(made, root)
    if way_gate is not None and way_gate.on and grec.get("wcid") is not None:
        gn = name_of(int(grec["wcid"])) or str(grec["wcid"])
        if way_gate.kind == FGATE.STAMP:
            q = FGATE.quest_of(way_gate, hvals.get("name") or holder)
            rows.append(Row(f"The way in: use \"{gn}\" with a character not stamped {q}, then with one stamped",
                            [f"/qst list {q}"], f"Unstamped: refused with the game's message that a quest is needed, and "
                            f"left where he stands. Stamped (/qst list shows \"Quest Name: {q}\"): sent to its Destination.",
                            "Not as an admin with /portal_bypass on, which skips the check."))
        else:
            kn = name_of(int(grec["key_wcid"])) or str(grec["key_wcid"]) if grec.get("key_wcid") is not None else "the key"
            rows.append(Row(f"The way in: use \"{gn}\" without \"{kn}\", then use the key on it", [],
                            f"Without: \"The door is locked!\". With the key: \"The {gn} has been unlocked.\", then it "
                            f"opens to anyone until it has shut again.", "From behind it always opens."))

    # 4 · Start the fight
    waves = [s for s in fight.steps if s.kind == FST.WAVE]
    first = waves[0] if waves else None
    starts = fight.steps[0]
    lever = lever_of.get(M.signal_key(start_sig)) if start_sig else None
    arrival = next((w for w in order if _rec(made, w).get("template") == "arrival"
                    and (_rec(made, w).get("values") or {}).get("signal", "") == start_sig), None)
    gate = FSTART.read(made, root)
    start_lines = []
    if gate is not None:                     # another start than a player arriving (`fightstarts.py`)
        st, gv = gate
        if st.kind == FSTART.EVENT:
            todo = f"Start the fight: start the event {st.event}"
            start_lines = [f"/event start {st.event}"]
        elif st.kind == FSTART.LEVER:
            lw = FSTART.parts(made, root).get(FSTART.LEVER_ROLE)
            todo = f"Start the fight: use \"{name_of(lw) or lw}\" where you placed it"
        else:
            todo = f"Start the fight: send {gv.get('hears') or st.signal} (from what sends it, on this landblock)"
    elif starts.head == FST.ARRIVES:
        sight = _num((_rec(made, arrival).get("values") or {}).get("sight")) or ARRIVAL_SIGHT
        todo = f"Start the fight: walk within {sight:g} m of {holder}"
    else:
        todo = f"Start the fight: send {start_sig or 'its start signal'}"
    if lever is not None:
        todo += f", or use \"{lever.name}\""
    delay = _num(hvals.get("delay")) or W.DELAY
    st_lines, see = list(start_lines), (f"Wave 1: {first.head}, {first.when}." if first is not None else "")
    if resets is not None:
        st_lines.append(f"/event status {run_event}")
        see = f"\"Event {run_event} - GameEventState.On\" at once" + (
            f"; wave 1: {first.head}, about {FE.START_AFTER + delay:g} s after you arrive ({FE.START_AFTER:g} s for "
            f"its generator to follow the event, then the waves' {delay:g} s)." if first is not None else ".")
    rows.append(Row(todo, st_lines, see, "After /teleloc you stand on its spot: it may start as you land."
                    if spot is not None and starts.head == FST.ARRIVES else ""))

    # 5 · Look at a wave
    if first is not None:
        gen = first.runs[0]
        rows.append(Row(f"Look at a wave: select {name_of(gen) or gen}, appraise it, then type", ["/generatordump"],
                        f"\"Generator Dump for {name_of(gen) or gen}\", its CurrentCreate, and under \"Spawned "
                        f"Objects\" its creatures: {first.head}."))

    # 6 · End a wave fast
    boss = next((s for s in fight.steps if s.kind == FST.BOSS), None)
    nxt = (f"wave 2 comes {delay:g} s later" if len(waves) > 1 else
           (f"the boss ({boss.head}) comes once the last wave is dead" if boss is not None else
            "the fight ends once the last wave is dead"))
    if waves:
        rows.append(Row("End a wave fast", ["/smite all"],
                        f"Every creature you can see that can be attacked dies; {nxt}."))

    # 7 · The boss's health marks
    boss_w = None
    if boss is not None and boss.subjects:
        bw = boss.subjects[0][0]
        boss_w = weenie_of(bw)
        onces = FW._onces(boss_w) if boss_w is not None else {}
        bands = [es.fields for i, es in enumerate(boss_w.emotes if boss_w is not None else ())
                 if es.fields.get("category") == WOUNDED and es.fields.get("min_Health") is not None
                 and es.fields.get("max_Health") is not None and i not in onces]
        once_marks = [wh for _i, wh in sorted(onces.items())]
        if bands or once_marks:
            marks = ", ".join(f"{_num(f['min_Health']) * 100:g} to {_num(f['max_Health']) * 100:g}%" for f in bands)
            own = _once(a.get("message") for _f, a in _actions(boss_w, OWN_STAMPS, WOUNDED))
            lines = [f"/qst list {q}" for q in own]
            hits, runs = [], []
            if bands:
                hits.append(f"hit {name_of(bw) or bw} into {marks}")
                runs.append(f"Its rows for {marks} run on each hit in the band")
            if once_marks:
                below = ", ".join(f"{wh.high:g}%" for wh in once_marks)
                hits.append(f"hit it below {below}")
                runs.append("Its rows run once, on the first hit that leaves it below the mark" if len(once_marks) == 1
                            else "Each mark's rows run once, on the first hit that leaves it below that mark")
            rows.append(Row("The boss's health marks: " + "; ".join(hits) + (", select it, then type" if lines else ""),
                            lines, "; ".join(runs)
                            + (f"; \"Quest Name: {own[0]}\" on it once a mark has run." if own else "."),
                            "Not with /smite: it kills without a hit, so no mark runs."))

    # a step that goes on to one of two (`fighteither.py`): which way it went
    for st in (s_ for s_ in fight.steps if s_.kind == FST.EITHER):
        ev = _rec(made, st.controller).get("values") or {}
        sig_a, sig_b = FEI.way_signal(ev, "A"), FEI.way_signal(ev, "B")
        if ev.get("by") == FEI.EVENT:
            lines = [f"/event status {ev.get('event', '')}"]
            how = f"\"Event {ev.get('event', '')} - GameEventState.On\" means way A ({sig_a}), Off way B ({sig_b})"
        elif ev.get("by") == FEI.COUNT:
            q = (_rec(made, ev.get("count")).get("values") or {}).get("quest", "")
            lines = [f"/qst list {q}"] if q else []
            how = (f"select {name_of(ev.get('count')) or ev.get('count')} first: \"Completions\" at least "
                   f"{ev.get('at_least')} means way A ({sig_a}), fewer way B ({sig_b})")
        else:
            lines = []
            how = (f"over ten fights, way A ({sig_a}) about {int(ev.get('chance') or 0) // 10} times and way B "
                   f"({sig_b}) the rest")
        rows.append(Row(f"{FEI.STEP_WORD}: \"{ev.get('name', '')}\", {st.head}", lines,
                        f"When it hears {ev.get('hears', '')}, once a fight: {'; '.join(st.ways)}; {how}.",
                        "Its controller is made 5 to 10 s after the fight starts: a signal sent before then is not "
                        "heard."))

    # 8 · The end and the credit
    end = next(s for s in fight.steps if s.kind == FST.END)
    end_events = [e for e in (end.when[len("starts "):].split(", ") if end.when.startswith("starts ") else []) if e]
    lines = [f"/event status {e}" for e in end_events]
    sees = [f"{fight.ends.capitalize()}: {end.head}."]
    if end_events:
        sees.append(f"\"Event {end_events[0]} - GameEventState.On\"" + (" and the same for the rest" if
                                                                       len(end_events) > 1 else "") + ".")
    if resets is not None:
        lines.append(f"/event status {run_event}")
        sees.append(f"\"Event {run_event} - GameEventState.Off\" within 10 s, and everything the fight made gone.")
    lines += [f"/qst list {q}" for q in stamps]
    if stamps:
        sees.append(f"On each player: \"Quest Name: {stamps[0]}\", \"Completions: 1\".")
    note = ""
    if fellows:
        note = (f"{', '.join(fellows)}: a fellowship's stamp, kept on the fellowship: /qst list on a player does not "
                f"show it.")
    rows.append(Row("The end and the credit" + (": select each player who should have it for /qst list" if stamps
                                                 else ""), lines, " ".join(sees), note))

    # the way on's door clicked through (`fightclick.py`): before the end, and after
    if door is not None:
        dn = name_of(door) or str(door)
        then = FCR.read(made, root)
        shut = (str(then.shut or "").strip() if then is not None else "") or FCL.SHUT_LINE
        rows.append(Row(f"The way on's door: click {dn} before the end, then again after it", [],
                        f"Before: \"{shut}\", and you stay. After: you are sent to "
                        f"{FCL.dest_words(then.dest if then is not None else '')}; a second player clicking at the same "
                        f"time goes through too. After the reset it says \"{shut}\" again.",
                        "Place the door on the fight's landblock first: nothing makes it."))

    # piece 6's resets: each row its own way to try
    if resets is not None:
        if resets.gone:
            lo, hi = FE.gone_range(resets.gone_seconds)
            rows.append(Row(f"Nobody left: walk more than {FE.SIGHT:g} m from {holder} and wait",
                            [f"/event status {run_event}"],
                            f"\"Event {run_event} - GameEventState.Off\" {lo:g} to {hi:g} s after you left; everything "
                            f"it made gone within 10 s more; back in about {FE.RESET_AFTER:g} s later, it starts again."))
        if resets.time:
            rows.append(Row(f"Try the time limit without waiting its {resets.time_minutes:g} minutes",
                            [f"/event stop {run_event}"],
                            f"\"Event {run_event} stopped successfully.\"; everything it made gone within 10 s.",
                            "This tries the removal only: the reset and its room message are the time limit's own, so "
                            "the fight is ready again only after /reload-landblock."))
        if resets.after and parts.get(FE.LOCKOUT) is not None:
            lk = name_of(parts[FE.LOCKOUT]) or str(parts[FE.LOCKOUT])
            rows.append(Row(f"The lockout: after {FE.what_of(made, root)} walk out and back in; select {lk}, appraise it, then "
                            f"type", ["/generatordump"],
                            f"Nothing starts for {resets.after_minutes:g} minute{'s' if resets.after_minutes != 1 else ''}"
                            f"; under \"Spawned Objects\" its keep-alive.",
                            "/reload-landblock ends the wait at once: it makes the fight again."))

    # 9 · Again
    again = [f"/event stop {run_event}"] if resets is not None else []
    again += [f"/event stop {e}" for e in end_events if M.event_key(e) != M.event_key(run_event)]
    again.append("/reload-landblock")
    rows.append(Row("Again", again, ("\"Event <name> stopped successfully.\" for each, even one already off; then "
                                     "the fight is made again, ready to start.")
                    if len(again) > 1 else "The fight is made again, ready to start."))

    for i, r in enumerate(rows, 1):
        r.number = i
    return Try(rows, levers, spot, unsaved)


# ---- the test levers: a step of the draft, through the lever maker -------------------------------

LEVER_KEY = "test lever"           # their record's template (`Draft.made_by`): test-only


def make_levers(d, root, signals):
    """One lever a signal (`levers.make_lever`, kind "Send a signal", the name "Lever - <signal>", seen only in admin
    vision), each under the draft's next free WCID of the Levers kind, its Weenie the lever maker's own: the same bytes
    the Test levers page writes for that WCID. Recorded test-only for the fight (`LEVER_KEY`). Run by `Draft.apply`."""
    from ..projects import LEVERS
    out = []
    for s in signals:
        wcid = d.take_wcid(LEVERS)
        made = lv.make_lever(lv.SIGNAL, [s], wcid, when=_when(d), lookups=d.lookups)
        d.weenies[wcid] = made.weenie
        d.new.add(wcid)
        d.made_by[wcid] = {"template": LEVER_KEY, "role": LEVER_KEY, "group": root, "test_only": True,
                           "values": {"signal": s}}
        out.append(f"{wcid} {made.name}: sends {s} when used (a test lever, written on Save).")
    d._applied = None
    return out


def take_levers(d, root):
    """Take out the test levers made for this fight and not written yet. Run by `Draft.apply`."""
    out = []
    for w, r in sorted(d.made_by.items()):
        if isinstance(r, dict) and r.get("template") == LEVER_KEY and r.get("group") == root and w in d.new:
            out.append(f"{d.label(w)}: taken out.")
            d.weenies.pop(w, None)
            d.new.discard(w)
            del d.made_by[w]
    d._applied = None
    return out


def _when(d):
    import datetime
    return d.when or datetime.datetime.now()
