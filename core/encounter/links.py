"""What a box's "+ Add" and "Signal" offer, and the signals a weenie has, each
one switched off and back on without being rebuilt.

No widget here: the Build page shows what this hands it.

**The menus** (`add_menu`, `signal_menu`) are lists of `Item`s, some with a
sub-menu. What an item does is a `Step`: the template it runs
(`templates.BY_KEY`), which of the template's questions are asked in the small
form at the box, whether a creature or an item is searched for first, and
whether boxes are then ticked by clicking them on the canvas. The author's own
content decided the list and its order (the emote actions the server's
folders use on hearing a signal, on death and on use, counted for him): on
hearing a signal, delete itself far ahead of the rest, then Generate, passing
the signal on, saying something, playing an effect; on death, sending a signal
first. "+ Add" is grouped: Generator (Basic, Triggered, Sets, and a
generator already in the project's folders), Controller (counting and checking,
Timers, starting an AoE, the three that keep a place clear, and a controller already there), Creature, Item, Event, and a saved
encounter made again; each row a short name, the longer words it had in its
tooltip. "Counts the players in an area" and "Stopgap" are listed under
Controller though they are built as generators with their pairs: a listing
only. The empty box offers the same rows as a generator's box, those that may not
start a tree (`Step.root`) greyed with why in their words. The step keys never change with the menu: they are what
`encounter nodes.json` and saved encounters keep. The Signal menu's start and
stop of an event, each saying when, are in its own "Events" group. The Add
window shows the same groups as plain buttons (`add_rows`): a top row of the
menu is a button, its sub-menus are headings over their rows, and each group
has a line of words saying what it is (`GROUP_WORDS`).

**The signals a weenie has** (`entries`) are read from its own emote sets every
time, never from a record kept beside them: each action of a kind listed here
in a ReceiveLocalSignal or a Death set is one entry, in plain words. So what
the Signal menu lists is what the files say, whoever wrote them.

**Off and back on.** Switching an entry off (`switch`) takes that one action out
of the weenie in the draft (and the set with it, if that was its last action) -
the emote, nothing else: HearLocalSignals, a radius or a
GeneratorDestructionType the template also set are left. The action is
remembered whole on the draft (`Draft.off`, part of each undo step), so
switching it on again adds the same action back to the set for the same
occasion. When the draft is written the remembered ones are saved for the
project in the toolkit's data folder (`encounter signals.json`, beside the
placeholders' record) and read again by the next draft: an entry that is off is
in no file, so it cannot be read back from them; one that is on always can.
"""
import copy
import json
import os
from dataclasses import dataclass, field, replace

from .. import settings
from .. import safewrite
from ..propmeta import ENUMS
from . import canvas as cv
from . import draft as D
from . import model as M
from . import templates as tm
from . import wiring

FILE = "encounter signals.json"
VERSION = 1
MOST_FOUND = 200            # weenies listed by a search

_PLAY = {v: k for k, v in ENUMS["PlayScript"].items()}
# the kinds of action an entry is made for, and what each does in plain words
_WORDS = {
    tm.DELETE_SELF: lambda a: "deletes itself",
    tm.GENERATE: lambda a: "makes what its rows say",
    tm.LOCAL_SIGNAL: lambda a: f"sends \"{a.get('message')}\"",
    tm.LOCAL_BROADCAST: lambda a: f"says \"{a.get('message')}\"",
    tm.PHYS_SCRIPT: lambda a: f"plays the effect {_PLAY.get(a.get('p_Script'), a.get('p_Script'))}",
    tm.START_EVENT: lambda a: f"starts the event \"{a.get('message')}\"",
    tm.STOP_EVENT: lambda a: f"stops the event \"{a.get('message')}\"",
    tm.OPEN_ME: lambda a: "opens",
    tm.ACTIVATE: lambda a: "activates what it is linked to",
}


# ---- the menus -----------------------------------------------------------------

@dataclass
class Item:
    label: str
    key: object = None          # what picking it returns; None for a sub-menu or a separator
    sub: list = None
    checked: object = None      # True or False: an entry that is on or off
    tip: str = ""
    enabled: bool = True        # False: shown greyed, with why in its words
    note: str = ""              # a line under it saying what picking it does, in a secondary grey
    heading: bool = False       # a row that asks or names, not a choice: normal colour, never picked


@dataclass
class Step:
    template: str               # templates.BY_KEY
    title: str
    ask: tuple = ()             # the template's questions put in the form at the box
    search: str = ""            # "creature" or "item": find one first (or name a placeholder);
    #                             "generator" or "controller": one already made, found among the folder's own
    pick: str = ""              # the value the ticked boxes become: "nodes" or "children"
    preset: str = ""            # the boxes ticked to begin with: "under", "creatures" or ""
    only: str = ""              # which boxes may be ticked: "" any in the folder, "generators", "creatures"
    fixed: dict = field(default_factory=dict)
    root: bool = False          # may start a tree
    host: bool = False          # the template wants the generator above the box
    alone: bool = False         # only starts a tree: placed in the Landblock editor, never made by a box


STEPS = {
    # + Add
    "event": Step("event", "An event generator: an event the server has, or a new one",
                  ("name", "event", "regen", "end", "event_file"), root=True),
    "basic": Step("basic", "A regular generator", ("name", "regen"), root=True),
    "signal": Step("signal", "A signal generator", ("name", "signal", "stop_signal"), root=True),
    "generator existing": Step("child", "A generator from the project folder", search="generator",
                               fixed={"how": tm.SPAWN}, root=True),
    "controller existing": Step("child", "A building block from the project folder", search="controller",
                                fixed={"how": tm.SPAWN}),
    "creature": Step("child", "A creature", search="creature", fixed={"how": tm.SPAWN}, root=True),
    "item": Step("child", "An item", search="item", fixed={"how": tm.SPAWN}, root=True),
    "item drop": Step("child", "An item it drops on death", search="item", fixed={"how": tm.DROP}),
    "creature death": Step("death_spawn", "A creature that comes when it dies", ("signal",),
                           search="creature", host=True),
    "counter": Step("count_deaths", "A building block that counts deaths", ("name", "done_signal", "reset_signal"),
                    pick="children", preset="creatures", only="creatures"),
    "counter choose": Step("count_these", "Choose the creatures it counts", pick="children",
                           only="creatures"),
    "counter change": Step("count_these", "Change the creatures it counts", pick="children",
                           preset="counted", only="creatures"),
    "arrival": Step("arrival", "A generator that starts when a player arrives",
                    ("stem", "signal", "off_signal", "text", "sight"), root=True),
    "count players": Step("count_players", "A generator that counts the players in an area",
                          ("stem", "mark", "plus_signal", "counters", "radius", "sight"), root=True),
    "count starts": Step("count_starts", "A building block that starts an event by player count",
                         ("name", "plus_signal", "bands", "shared_event", "stops", "reset_signal", "event_files")),
    "new event": Step("new_event", "A new event", ("event", "state")),
    "stopgap": Step("stopgap", "Stopgap (event timer)",
                    ("name", "event", "event_file", "seconds", "stops", "keep_alive", "margin"), root=True),
    "waves": Step("waves", "Waves with a coordinator",
                  ("name", "waves", "start_signal", "finished_signal", "destruct_signal", "delay", "radius"),
                  root=True),
    "camp": Step("camp", "A camp: the creature it keeps alive", ("gen_name", "delay"), search="creature", root=True),
    "one shot": Step("one_shot", "Once only: the creature it makes", ("gen_name",), search="creature", root=True),
    "pick one": Step("pick_one", "One of several, by chance", ("name", "choices", "regen"), root=True),
    "boss adds": Step("boss_adds", "A boss with adds: the boss", ("adds_wcid", "adds", "every"), search="creature",
                      root=True),
    "reward": Step("reward", "A reward that appears on a signal: the item", ("gen_name", "signal", "seconds"),
                   search="item", root=True),
    "aoe": Step("aoe", "A building block that starts or stops an AoE pattern", ("pattern", "action", "signal"),
                host=True),
    "summon remover": Step("summon_remover", "A building block that removes summons", ("name", "sight"), host=True),
    "booter": Step("booter", "A building block that sends away players without a stamp", ("name", "stamp", "sight"),
                   host=True),
    "rare clearer": Step("rare_clearer", "A building block that clears players' own rare spells", ("name",),
                         root=True, alone=True),
    "player": Step("player", "A building block: a player check",
                   ("stem", "seen_signal", "gone_signal", "sight", "beats", "beat_seconds", "events",
                    "three_times")),
    # Signal: when it hears a signal
    "hear delete": Step("stop", "On hearing a signal, delete itself", ("signal",)),
    "hear delete these": Step("delete_these", "On hearing a signal, delete these", ("signal",),
                              pick="nodes", preset="under"),
    "hear start": Step("start", "On hearing a signal, start spawning", ("signal",)),
    "hear pass": Step("hear_pass", "On hearing a signal, pass it on as another", ("signal", "send")),
    "hear say": Step("hear_say", "On hearing a signal, say something", ("signal", "text")),
    "hear effect": Step("hear_effect", "On hearing a signal, play an effect", ("signal", "script")),
    "hear open": Step("hear_open", "On hearing a signal, open", ("signal",)),
    "hear start event": Step("hear_start_event", "On hearing a signal, start an event", ("signal", "event")),
    "hear stop event": Step("hear_stop_event", "On hearing a signal, stop an event", ("signal", "event")),
    # Signal: when it dies
    "death send": Step("death_send", "When it dies, send a signal", ("signal",)),
    "death delete": Step("death_delete", "When it dies, delete these", ("signal",), pick="nodes"),
    "death start": Step("death_start", "When it dies, start these generators", ("signal",), pick="nodes",
                        only="generators"),
    "death say": Step("death_say", "When it dies, say something", ("text",)),
    "death stop event": Step("death_stop_event", "When it dies, stop an event", ("event",)),
    "death generate": Step("death_generate", "When it dies, spawn its own rows"),
    "death activate": Step("death_activate", "When it dies, activate what it is linked to"),
}


FROM_FOLDER = "From the project folder…"
SAVED = "saved encounter"           # "New from a saved encounter…": not a template (saved.py)
SAVED_ITEM = "New from a saved encounter…"
BLOCK = "Building block"            # the Add menu's group of controllers; what the weenie's Template holds is still Controller
# listed under Controller, built as generators with their pairs (a listing only: what
# they write is the template's), so a generator node of a saved encounter is offered them
BUILT_AS_GENERATOR = ("count players", "stopgap")


def _full_menu(kind):
    """Every row "+ Add" offers under a box of this kind, grouped as the user
    approved: short names, the longer words each row had in its tooltip."""
    gens = Item("Generator", sub=[
        Item("Basic", sub=[
            Item("Regular", "basic", tip="Regular generator: makes what it spawns and tops it up"),
            Item("Event (runs while an event is on)", "event",
                 tip="Event generator: runs while a server event is on"),
            Item("Camp", "camp", tip="Camp: keeps creatures alive, each made again after a delay"),
            Item("Once only", "one shot", tip="Once only: makes its creatures once and never again")]),
        Item("Triggered", sub=[
            Item("Wave (waits for a signal)", "signal",
                 tip="Signal generator: a wave - nothing until it hears a signal, then its set, and again "
                     "each time it is told"),
            Item("Reward (appears on a signal)", "reward", tip="Reward: appears on a signal, gone after a time"),
            Item("Starts when a player arrives", "arrival",
                 tip="Starts when a player arrives: sends a signal once")]),
        Item("Sets", sub=[
            Item("One of several", "pick one", tip="One of several: one made by chance from a list"),
            Item("Boss with adds", "boss adds", tip="Boss with adds: a creature that spawns others while it lives"),
            Item("Waves with a coordinator", "waves",
                 tip="Waves with a coordinator: each wave comes when the one before is dead")]),
        Item(FROM_FOLDER, "generator existing",
             tip="Pick one of the generators already in the project's folders, by WCID or name")])
    controls = Item(BLOCK, sub=[
        Item("Counts deaths", "counter", tip="Counts deaths: a new unseen creature this box makes; it counts the "
                                             "deaths of the creatures you tick, then sends a signal"),
        Item("Player check", "player", tip="Player check: gives up when no player is near"),
        Item("Counts the players in an area", "count players",
             tip="Counts the players in an area: a signal for each"),
        Item("Starts an event by player count", "count starts",
             tip="A building block that starts an event by player count"),
        Item("Timers", sub=[
            Item("Stopgap (event timer)", "stopgap",
                 tip="Stopgap (event timer): stops events after a time, ends with its event")]),
        Item("Starts or stops an AoE", "aoe",
             tip="Starts or stops a pattern of the AoE Hot Spots Generators page when it hears a signal: a deaths "
                 "counter's, a creature's death, or any other"),
        Item("Keeps a place clear", sub=[
            Item("Removes summons", "summon remover",
                 tip="Removes players' summoned combat pets near it; players are never touched"),
            Item("Sends away players without a stamp", "booter",
                 tip="Sends a player near it who has never been given a stamp you name to Fort Tethana "
                     "(Portal to Teth)"),
            Item("Clears players' own rare spells", "rare clearer",
                 tip="A hot spot nobody sees: a player who touches it has his Prodigal rare gems' spells removed, "
                     "at most once in 2.5 minutes; placed in the Landblock editor")]),
        Item(FROM_FOLDER, "controller existing",
             tip="Pick a Creature already in the project's folders to be the building block, by WCID or name")])
    if kind in (cv.CREATURE, cv.CONTROLLER):
        creature = Item("Creature", sub=[
            Item("Spawns while it lives", "creature", tip="It spawns it while it lives"),
            Item("Comes when this one dies", "creature death",
                 tip="It comes when this one dies (a signal, and a generator that hears it)")])
        item = Item("Item", sub=[Item("Spawns while it lives", "item", tip="It spawns it while it lives"),
                                 Item("Drops on death", "item drop", tip="It drops it on death")])
    else:
        creature = Item("Creature", "creature", tip="A creature it spawns, searched for by WCID or name")
        item = Item("Item", "item", tip="An item it spawns, searched for by WCID or name")
    event =Item("Event", sub=[Item("New event…", "new event", tip="A new event: write its file")])
    again = Item(SAVED_ITEM, SAVED, tip="Make another of an encounter saved with \"Save this encounter…\": "
                                        "every weenie of it under new WCIDs, its names changed as you say")
    return [gens, controls, creature, item, event, again]


# why a row cannot start a tree, in the Add window's words for the empty box: the
# general line, and a closer one where a row needs something more particular than a box
HANGS = "Add a generator first: this hangs from a box."
WHY_NOT_ROOT = {
    "counter": "Add a generator first: this counts the creatures that generator makes.",
    "controller existing": "Add a generator first: a building block hangs from a box.",
    "player": "Add a generator first: a player check hangs from a box.",
    "count starts": "Add a generator first: this hangs from a box.",
    "aoe": "Add a generator first: this building block works from the generator above it.",
    "summon remover": "Add a generator first: this building block is made by the generator it hangs from.",
    "booter": "Add a generator first: this building block is made by the generator it hangs from.",
    "new event": "Add a generator first: a new event is made from a box's event generator.",
}


# why a row that only starts a tree (`Step.alone`) is greyed under a box
WHY_ALONE = "Not under a box: start a new tree with it (it is placed in the Landblock editor)."


def _grey_alone(items):
    """Under a box, the rows that only start a tree greyed, each with why in its tooltip."""
    out = []
    for it in items:
        if it.sub is not None:
            out.append(Item(it.label, sub=_grey_alone(it.sub), tip=it.tip))
        elif it.key in STEPS and STEPS[it.key].alone:
            out.append(replace(it, enabled=False, tip=WHY_ALONE))
        else:
            out.append(it)
    return out


def _grey(items):
    """The rows that cannot start a tree (not `Step.root`) greyed, each with why in its
    tooltip; a sub-menu keeps its rows, every one."""
    out = []
    for it in items:
        if it.sub is not None:
            out.append(Item(it.label, sub=_grey(it.sub), tip=it.tip))
        elif it.key == SAVED or STEPS[it.key].root:
            out.append(it)
        else:
            out.append(replace(it, enabled=False, tip=WHY_NOT_ROOT.get(it.key, HANGS)))
    return out


def add_menu(kind=None):
    """What "+ Add" offers under a box of this kind; with no kind, what the empty
    box offers: the same rows a generator's box does, those that may not start a
    tree (not `Step.root`) greyed and not choosable, each with why in its words. Under a box, a row that only starts a tree (`Step.alone`, the rare
    spell clearer) is greyed with why. "Counts the players in an area" and "Stopgap"
    are listed under Controller though they are built as generators: a listing only."""
    if kind is None:
        return _grey(_full_menu(cv.GENERATOR))
    return _grey_alone(_full_menu(kind))


# what each group of "+ Add" is, in one line, shown over its rows in the Add window
GROUP_WORDS = {
    "Generator": "Makes creatures or items appear, and keeps them coming.",
    BLOCK: "Runs the encounter: counts deaths, watches for players, keeps time.",
    "Creature": "A creature that comes from this box.",
    "Item": "An item that comes from this box.",
    "Event": "Something switched on and off for the whole server.",
    SAVED_ITEM.rstrip("…"): "Make another of an encounter you saved, with new numbers and names.",
}


@dataclass
class Group:
    """One plain button of the Add window and what it shows: its rows, under
    their headings ("" for rows with no heading)."""
    label: str
    words: str
    sections: list             # [(heading, [Item])]

    @property
    def rows(self):
        return [it for _h, items in self.sections for it in items]


def add_rows(kind=None):
    """"+ Add"'s rows for the Add window, in the menu's groups (`add_menu`): one
    Group a top row of the menu, its sub-menus its headings. The step keys are the
    menu's."""
    out = []
    for top in add_menu(kind):
        label = top.label.rstrip("…")
        if top.sub is None:
            sections = [("", [top])]
        else:
            sections = []
            for it in top.sub:              # in the menu's order: plain rows that follow one another share a ""
                if it.sub is not None:
                    sections.append((it.label, [x for x in it.sub if x.key is not None]))
                elif it.key is not None:
                    if not sections or sections[-1][0]:
                        sections.append(("", []))
                    sections[-1][1].append(it)
        out.append(Group(label, GROUP_WORDS.get(label, ""), sections))
    return out


def _groups(items, path):
    """[(group words, [(label, key)])] of a menu in order: a sub-menu a group."""
    out, here = [], []
    for it in items:
        if it.sub is not None:
            if here:
                out.append((" ▸ ".join(path), here))
                here = []
            out += _groups(it.sub, path + (it.label,))
        elif it.key is not None:
            here.append((it.label, it.key))
    if here:
        out.append((" ▸ ".join(path), here))
    return out


def node_groups(kind):
    """[(group words, [(label, step key)])]: the templates a node of a saved
    encounter may be given in "New from a saved encounter…"'s list, for a node
    of this kind (`core.projects.KINDS`), in "+ Add"'s groups and order: for a
    generator, the Generator menu and the Controller rows built as generators
    (`BUILT_AS_GENERATOR`); for a controller, the other Controller rows - the
    same steps, so the same templates asked with the same small forms. One
    already made in the folders is left out: the list has "Another weenie…".
    "Counts deaths" is offered: it asks its creatures by ticking
    boxes, which a list cannot, so it is made counting nothing and they are
    ticked afterwards (`templates.count_deaths`, `count_these`). No step of
    these two menus wants the generator above a box (`Step.host`)."""
    from ..projects import CONTROLS, GENERATORS
    if kind not in (GENERATORS, CONTROLS):
        return []

    def fits(top, key):
        if STEPS[key].search in MADE or STEPS[key].host or STEPS[key].alone:     # a list has no box above to make it
            return False
        return top == "Generator" or (key in BUILT_AS_GENERATOR) == (kind == GENERATORS)
    out = []
    for top in add_menu(cv.GENERATOR):
        if top.label not in ("Generator", BLOCK) or (top.label == "Generator" and kind != GENERATORS):
            continue
        for words, rows in _groups(top.sub, (top.label,)):
            rows = [(label, key) for label, key in rows if fits(top.label, key)]
            if rows:
                out.append((words, rows))
    return out


def node_steps(kind):
    """[(label, step key)]: `node_groups` without its groups."""
    return [row for _words, rows in node_groups(kind) for row in rows]


@dataclass
class Entry:
    """One thing a weenie does with a signal: one emote action."""
    wcid: int
    category: int
    quest: str                  # the signal heard; None for a Death set
    action: dict                # the action's columns, as written (its order aside)
    on: bool = True

    @property
    def key(self):
        a = self.action
        return (self.wcid, self.category, M.signal_key(self.quest or ""), a.get("type"),
                str(a.get("message") or ""), a.get("p_Script") or 0)

    @property
    def words(self):
        does = _WORDS[self.action.get("type")](self.action)
        if self.category == tm.DEATH:
            return f"When it dies: {does}"
        return f"On hearing \"{self.quest}\": {does}"


def _plain(action):
    a = dict(action)
    a.pop("order", None)
    return a


def entries(d, wcid):
    """Every entry of a weenie as the draft has it: those on, read from its
    emote sets in the order written, then those switched off and remembered."""
    out, seen = [], set()
    try:
        w = d.peek(wcid)
    except (ValueError, OSError):
        return []
    for es in w.emotes:
        cat = es.fields.get("category")
        if cat not in (tm.RECEIVE, tm.DEATH):
            continue
        for a in sorted(es.actions, key=lambda a: a.get("order") or 0):
            if a.get("type") not in _WORDS:
                continue
            e = Entry(wcid, cat, es.fields.get("quest") if cat == tm.RECEIVE else None, _plain(a))
            if e.key not in seen:
                seen.add(e.key)
                out.append(e)
    for e in d.off.get(wcid, ()):
        if e.key not in seen:
            seen.add(e.key)
            out.append(Entry(e.wcid, e.category, e.quest, dict(e.action), on=False))
    return out


def switch(d, key, on):
    """Switch one entry of a weenie off or back on (module docstring). Run it
    through `Draft.apply`. Returns what it did in a sentence."""
    wcid = key[0]
    found = next((e for e in entries(d, wcid) if e.key == key), None)
    if found is None:
        raise ValueError("That signal is no longer on this weenie.")
    if found.on == bool(on):
        return [f"{d.label(wcid)}: \"{found.words}\" is already {'on' if on else 'off'}."]
    w = d.weenie(wcid)
    if on:
        where = D.add_actions(w, found.category, found.quest, [dict(found.action)])
        d.off[wcid] = [e for e in d.off.get(wcid, ()) if e.key != key]
        if not d.off[wcid]:
            del d.off[wcid]
        return [f"{d.label(wcid)}: \"{found.words}\" is on again - {where}."]
    for es in list(D.sets_for(w, found.category, found.quest)):
        hit = next((a for a in sorted(es.actions, key=lambda a: a.get("order") or 0)
                    if Entry(wcid, found.category, found.quest, _plain(a)).key == key), None)
        if hit is None:
            continue
        es.actions.remove(hit)
        for i, a in enumerate(sorted(es.actions, key=lambda a: a.get("order") or 0)):
            a["order"] = i
        if not es.actions:
            w.emotes.remove(es)
    d.off.setdefault(wcid, []).append(Entry(wcid, found.category, found.quest, dict(found.action), on=False))
    return [f"{d.label(wcid)}: \"{found.words}\" is off: that emote action is taken out, and "
            f"remembered so it can be switched on again. Nothing else of the weenie is changed."]


def deleters(d, enc, signal):
    """The weenies that delete themselves on hearing this signal, now."""
    sig = enc.signals.get(M.signal_key(signal))
    out = []
    for wcid in dict.fromkeys(u.wcid for u in (sig.hearers if sig else ())):
        if any(e.on and e.category == tm.RECEIVE and e.action.get("type") == tm.DELETE_SELF
               and M.signal_key(e.quest or "") == M.signal_key(signal) for e in entries(d, wcid)):
            out.append(wcid)
    return out


def set_deleters(d, signal, nodes, had):
    """Make the weenies that delete themselves on `signal` exactly `nodes`:
    those newly ticked are given the set, those unticked have it switched off."""
    nodes, had = [int(n) for n in nodes], [int(n) for n in had]
    said = []
    fresh = [n for n in nodes if n not in had]
    if fresh:
        said += tm.delete_these(d, None, signal, fresh)
    for n in had:
        if n in nodes:
            continue
        for e in entries(d, n):
            if (e.on and e.category == tm.RECEIVE and e.action.get("type") == tm.DELETE_SELF
                    and M.signal_key(e.quest or "") == M.signal_key(signal)):
                said += switch(d, e.key, False)
    return said or [f"Nothing changed: the same boxes delete themselves on \"{signal}\"."]


def signal_menu(d, enc, wcid, kind):
    """What "Signal" offers on a box: the signals to add, grouped by occasion,
    then every signal the weenie has, ticked or not."""
    part = enc.part(wcid)
    hears = [Item("Delete itself", "hear delete"),
             Item("Delete these… (click the boxes)", "hear delete these")]
    if part is not None and part.is_generator:
        hears.append(Item("Start spawning (it makes nothing until then)", "hear start"))
    hears += [Item("Pass it on as another signal", "hear pass"),
              Item("Say something to players nearby", "hear say"),
              Item("Play an effect", "hear effect")]
    if part is not None and part.type == tm.DOOR:
        hears.append(Item("Open (it is a door)", "hear open"))
    menu = [Item("When it hears a signal…", sub=hears)]
    if part is not None and part.type in M.CREATURE_TYPES:
        dies = [Item("Send a signal", "death send"),
                Item("Delete these… (click the boxes)", "death delete"),
                Item("Start these generators… (click the boxes)", "death start"),
                Item("Say something to players nearby", "death say")]
        if part.is_generator:
            dies.append(Item("Spawn its own rows once more", "death generate"))
        dies.append(Item("Activate what it is linked to (a door, or the generator that made it)",
                         "death activate"))
        menu.append(Item("When it dies…", sub=dies))
    menu.append(Item("When these die, send… (click the boxes)", "counter"))
    menu += counter_rows(d, wcid)
    events = [Item("On hearing a signal, start an event", "hear start event"),
              Item("On hearing a signal, stop an event", "hear stop event")]
    if part is not None and part.type in M.CREATURE_TYPES:
        events.append(Item("When it dies, stop an event", "death stop event"))
    events.append(Item("A new event: write its file…", "new event"))
    menu.append(Item("Events", sub=events))
    have = entries(d, wcid)
    if have:
        menu.append(Item("-"))
        for e in have:
            menu.append(Item(e.words, ("switch", e.key), checked=e.on,
                             tip="Ticked: on. Untick to take it out; tick again to put it back"))
        sent = []
        for e in have:
            if e.on and e.action.get("type") == tm.LOCAL_SIGNAL and e.action.get("message") not in sent:
                sent.append(e.action.get("message"))
        for name in sent:
            menu.append(Item(f"Boxes that delete themselves on \"{name}\"… (click the boxes)", ("who", name)))
    return menu


def counter_rows(d, wcid):
    """The Signal menu's row for a deaths counter (`templates.count_these`):
    "Choose the creatures it counts…" while it counts none, "Change the
    creatures it counts…" while it counts some, and for one whose creatures
    cannot be read back (`templates.counter_reading`) that row greyed, saying
    why. Nothing for a weenie that is not a deaths counter."""
    if tm.counts_nothing(d, wcid):
        return [Item(f"{tm.COUNT_THESE} (click the boxes)", "counter choose",
                     tip="This deaths counter counts nothing yet: tick the creatures whose deaths it counts")]
    c, why = tm.counter_reading(d, wcid)
    if c is not None:
        return [Item(f"{tm.CHANGE_THESE} (click the boxes)", "counter change",
                     tip=f"It counts {len(c.children)} now, ticked to begin with: tick more to add them, "
                         f"untick one to stop counting it")]
    if why:
        return [Item(f"{tm.CHANGE_THESE} - not offered: {why}", None, enabled=False, tip=why)]
    return []


def idle_counters(d):
    """The WCIDs of the draft's deaths counters that count nothing yet."""
    return {w for w in d.made_by if tm.counts_nothing(d, w)}


def idle_findings(d):
    """A note on the Problems page for each deaths counter that counts nothing:
    it sends its signal never, as no death reaches it."""
    out = []
    for w in sorted(idle_counters(d)):
        out.append(wiring.Finding(
            wiring.NOTE, wiring.COUNTS_NOTHING,
            f"{d.label(w)} is a deaths counter that counts nothing yet, so it never sends its signal. On the "
            f"Build page, its box's Signal menu, \"{tm.COUNT_THESE}\", ticks the creatures whose deaths it "
            f"counts.", [w], [p for p in [d.path_of(w)] if p], "the encounter builder's own record"))
    return out


def sent_to(enc, wcid):
    """{WCID: [signal]} of the weenies that hear a signal this one sends: the
    thin lines drawn from a box while it is picked."""
    part = enc.part(wcid)
    out = {}
    for u in (part.sends if part is not None else ()):
        sig = enc.signals.get(M.signal_key(u.name))
        for h in (sig.hearers if sig else ()):
            if h.wcid != wcid and u.name not in out.setdefault(h.wcid, []):
                out[h.wcid].append(u.name)
    return out


# ---- finding a weenie -------------------------------------------------------------

MADE = ("generator", "controller")          # searches over what the folders read hold, and nothing else
_GEN_KINDS = (cv.EVENT_GEN, cv.GENERATOR, cv.SIGNAL_GEN)


def within(path, folders):
    """Whether a file is in one of these folders, at any depth."""
    if not path:
        return False
    here = os.path.normcase(os.path.abspath(path))
    return any(here.startswith(os.path.join(os.path.normcase(os.path.abspath(f)), "")) for f in folders)


def made_before(enc, kind, text="", most=MOST_FOUND, folders=None):
    """The generators (or the Creatures a controller can be) already made, in
    the folders read: [(wcid, name, what it is)], every one when nothing is
    typed. With `folders` (the project's), only those whose file is in one of
    them. A generator is a weenie with generator rows or one the canvas draws
    as a generator (`canvas.kind_of`); its line says which kind and how many
    rows it has. A controller is a Creature weenie: the ones that already count
    or check come first."""
    text = str(text).strip()
    fold, digits = text.casefold(), text.isdigit()
    rows = []
    for wcid in sorted(enc.parts if enc is not None else ()):
        part = enc.parts[wcid]
        if text and not (str(wcid).startswith(text) if digits else fold in str(part.name).casefold()):
            continue
        if folders is not None and not within(part.path, folders):
            continue
        what = cv.kind_of(part)
        if kind == "generator":
            if not (part.is_generator or what in _GEN_KINDS) or what == cv.CONTROLLER:
                continue
            n = len(part.spawns)
            name = what if what in _GEN_KINDS else f"{what} that spawns"
            rows.append((wcid, part.name, f"{'regular generator' if name == cv.GENERATOR else name}, "
                                          f"{n} row{'' if n == 1 else 's'}"))
        elif part.type in M.CREATURE_TYPES:
            rows.append((wcid, part.name, cv.kind_words(part, what)))
    if kind == "controller":
        rows.sort(key=lambda r: not r[2].startswith(cv.BLOCK_WORDS))
    return rows[:most]


# ---- the entries switched off, kept for the project ---------------------------------

def _file():
    return os.path.join(settings.data_dir(), FILE)


def _read():
    try:
        with open(_file(), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("version") != VERSION:
        return {}
    return data.get("projects") or {}


def load_off(project):
    """{WCID: [Entry]} switched off in drafts of this project that were written."""
    out = {}
    for r in _read().get(project) or ():
        try:
            e = Entry(int(r["wcid"]), int(r["category"]), r.get("quest"), dict(r["action"]), on=False)
        except (KeyError, TypeError, ValueError):
            continue
        if e.action.get("type") in _WORDS:
            out.setdefault(e.wcid, []).append(e)
    return out


def save_off(project, off):
    """Keep what is switched off for the project (called as a draft is written)."""
    projects = _read()
    rows = [{"wcid": e.wcid, "category": e.category, "quest": e.quest, "action": copy.deepcopy(e.action)}
            for wcid in sorted(off) for e in off[wcid]]
    if rows:
        projects[project] = rows
    else:
        projects.pop(project, None)
    os.makedirs(os.path.dirname(_file()), exist_ok=True)
    with open(_file(), "w", encoding="utf-8") as fh:
        json.dump({"version": VERSION, "projects": projects}, fh, indent=1)


# ---- which template made each weenie, kept for the project ---------------------------

NODES_FILE = "encounter nodes.json"


def _nodes():
    try:
        with open(os.path.join(settings.data_dir(), NODES_FILE), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("version") != VERSION:
        return {}
    return data.get("projects") or {}


def load_made(project):
    """{WCID: record} of the weenies a template made in this project's drafts
    that were written (`Draft.made_by`: the template, its answers, the part the
    weenie plays). A weenie with no record - one made before these were kept,
    or by hand - is "not from a template"."""
    out = {}
    for k, rec in (_nodes().get(project) or {}).items():
        try:
            if isinstance(rec, dict) and rec.get("template"):
                out[int(k)] = dict(rec)
        except (TypeError, ValueError):
            continue
    return out


def save_made(project, made):
    """Keep the records for the project (called as a draft is written)."""
    projects = _nodes()
    if made:
        projects[project] = {str(k): copy.deepcopy(v) for k, v in sorted(made.items())}
    else:
        projects.pop(project, None)
    path = os.path.join(settings.data_dir(), NODES_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    safewrite.write_text(path, json.dumps({"version": VERSION, "projects": projects}, indent=1))
