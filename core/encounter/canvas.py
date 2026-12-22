"""The Build page's picture: one encounter as boxes joined by lines, worked out
here with no widget so it can be tested and timed without a window.

Three things, all plain data:

* **What kind of thing a weenie is** (`kind_of`), which picks its symbol and the
  words under its name. The facts are the model's (`model.py`, read in ACE's
  source, ACEmulator/ACE @ 212e05e): a generator follows an event
  only with GeneratorEvent *and* GeneratorTimeType Event
  (`WorldObject_Generators.cs:343-359`); a generator that makes nothing when it
  starts (InitGeneratedObjects 0) and has a ReceiveLocalSignal set with a
  Generate action is a signal generator (`EmoteManager.cs:369-373`); a Creature
  that stamps its own quests (StampMyQuest) is a controller - the deaths
  counter, the player check's generator, the generator that starts a room when
  a player arrives and the one that starts an event by player count
  (`templates.py`; `kind_words` tells them apart by where they stamp and what
  they send or start); a Creature whose
  NewEnemy set sends a signal is the player check's checker; WeenieType Switch
  is a lever (`levers.py`); a HotSpot that casts Nullify All Rares is the rare spell
  clearer, a building block (`templates.rare_clearer`). hand label (Template, string 5) is read first: a
  Creature labelled Controller or Stopgap is drawn as a controller, and a stopgap
  says how many events its HeartBeat set stops and after how long (`stopgap`,
  `templates.stopgap`); the last StopEvent of such a set is its own event's, which
  ends it, and is not counted. A Creature with generator rows is still drawn as a
  creature, and says it spawns: any weenie with rows is a generator
  (`WorldObject_Generators.cs:27, 41-51`).
* **The tree under one weenie** (`build`), as the user drew it: a box, and in a
  row under it every node that comes from it. A weenie's generator rows are its
  children ("spawns"); a creature's create-list rows that land on its corpse are
  its children too ("drops on death", `model.py`; a "nothing" row that ends a
  rolled set is a small box that says so, `END`) - but only when loot is asked
  for (`loot`, the page's "Show loot"). Without it no drop's box is made at
  all, and the creature's own box says how many are left out ("3 drops
  hidden", `hidden_words`), so nothing is silently missing. What a creature
  spawns while it lives is not loot and is always drawn. Nothing else joins two
  boxes: who hears whose signal is not part of the tree, and is shown by the
  page only for the box picked (`links.sent_to`).
* **Where each box goes** (`layout`): a tidy tree, parent centred over its
  children, in one pass. The program places everything; nothing is arranged by
  hand. A box's cell has room for its buttons: Edit and Signal at its left,
  Remove at its right, "+ Add" under it.

**How big it may get.** Only the tree under the weenie the encounter starts
from is built, never the folder's whole forest. More than `FOLD` children under
one box are folded into one "+ N more" box that shows them all when clicked
(no box has a fold button); and past `MOST` boxes the rest is marked "not
drawn". Building and laying out is fast at any size the page draws (README,
Encounters): the limits are for the eye and for the scene's items.
"""
import re
from dataclasses import dataclass, field

from ..propmeta import ENUMS
from . import model as M
from . import wiring

EVENT_GEN, GENERATOR, SIGNAL_GEN = "event generator", "generator", "signal generator"
CONTROLLER, LEVER, CREATURE, ITEM = "controller", "lever", "creature", "item"
UNKNOWN, MORE = "not in this folder", "more"
BLOCK_WORDS = "building block"          # what a controller's box starts its line with
END = "end of a roll"              # a "nothing" create-list row: no weenie, no buttons
KINDS = (EVENT_GEN, GENERATOR, SIGNAL_GEN, CONTROLLER, LEVER, CREATURE, ITEM, UNKNOWN)

_WT = ENUMS["WeenieType"]
_WT_NAMES = {v: k for k, v in _WT.items()}
SWITCH_TYPE = _WT["Switch"]               # a creature is any of `model.CREATURE_TYPES`
HOTSPOT_TYPE = _WT["HotSpot"]             # 13
NEW_ENEMY = ENUMS["EmoteCategory"]["NewEnemy"]
QUEST_FAILURE = ENUMS["EmoteCategory"]["QuestFailure"]

ROOT, SPAWN, DROP = "root", "spawn", "drop"

FOLD = 12          # children shown under one box before the rest fold into "+ N more"
MOST = 1500        # boxes drawn for one tree
# a box's cell: buttons left, the body, a button right; "+ Add" under the body
LEFT_W, BODY_W, RIGHT_W = 50, 196, 58
BODY_H, ADD_H = 76, 26
BOX_W, BOX_H = LEFT_W + BODY_W + RIGHT_W, BODY_H + ADD_H
GAP_X, GAP_Y = 10, 30


def kind_of(part, made_generator=False):
    """Which of KINDS a weenie is (module docstring). `made_generator`: the
    draft made it as a generator and it has no row yet."""
    if part is None:
        return UNKNOWN
    if part.type == SWITCH_TYPE:
        return LEVER
    if part.type == HOTSPOT_TYPE and police_words(part):
        return CONTROLLER
    if part.type in M.CREATURE_TYPES and (part.stamps or any(u.category == NEW_ENEMY for u in part.sends)
                                       or part.template in ("Controller", "Stopgap")):
        return CONTROLLER
    if part.bound:
        return EVENT_GEN
    if part.generates_on and not (part.init_generated or 0):
        return SIGNAL_GEN
    if part.type in M.CREATURE_TYPES:
        return CREATURE
    if part.is_generator or made_generator or part.event:
        return GENERATOR
    return ITEM


def span_words(seconds):
    """5400 as "1h 30m", 90 as "1m 30s", 45 as "45s"."""
    s = int(round(float(seconds or 0)))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    out = ([f"{h}h"] if h else []) + ([f"{m}m"] if m else []) + ([f"{sec}s"] if sec or not s else [])
    return " ".join(out)


COUNTER_TOLD = "tells the counter when it dies"     # a creature with rows and no RegenerationInterval (`wiring.creature_waits`): the box says so
IDLE_WORDS = "only when told (no RegenerationInterval)"


def counter_heard(enc, signal):
    """Whether a deaths counter of `enc` hears this death signal (`model.counter_counts`): the
    signal the counter made for the creature, which the user never typed."""
    if enc is None:
        return False
    s = enc.signals.get(M.signal_key(signal))
    return any(M.counter_counts(enc, u.wcid) is not None for u in (s.hearers if s else ()))


PORTAL_TO_TETH, NULLIFY_RARES = 2046, 5582        # the booter's and the clearer's spells (`templates`)


def police_words(part):
    """What a building block that keeps a place clear does, from its emotes
    (`templates.summon_remover`, `booter`, `rare_clearer`; a clearer made before Nov 25 is the
    creature, one made since a hot spot that acts on whoever touches it); "" for one that does none
    of it. A Lifespan changed outside the summon test is said as such (`wiring._lifespan`)."""
    words = []
    if part.lifespan_cuts:
        words.append("removes summons" if all(g for _si, g in part.lifespan_cuts)
                     else "changes lifespans, and could reach a player")
    for spell, cat, quest in part.casts:
        if spell == PORTAL_TO_TETH and cat == M.QUEST_FAIL and quest:
            words.append(f"sends away players without \"{quest.split('@')[0]}\"")
        elif spell == NULLIFY_RARES:
            words.append("clears players' own rare spells"
                         + (" as they touch it" if part.type == HOTSPOT_TYPE else ""))
    return ", ".join(dict.fromkeys(words))


def kind_words(part, kind, stock_name=None, enc=None):
    """The kind in plain words, as written under a box's name. With `enc`, a creature's
    death signal that a deaths counter hears is said as "tells the counter when it dies"."""
    if kind == UNKNOWN:
        return "not in this folder" + (": a Base ACE weenie" if stock_name else "")
    if kind == EVENT_GEN:
        return f"event generator: runs while \"{part.bound}\" is on"
    if kind == SIGNAL_GEN:
        return "signal generator: makes nothing until it hears " + ", ".join(
            f"\"{s}\"" for s in part.generates_on)
    if kind == GENERATOR:
        if part.event and not part.bound:
            return f"regular generator: names the event \"{part.event}\" but does not follow it"
        if part.regen_interval:
            return f"regular generator: tops up every {part.regen_interval:g} seconds"
        return "regular generator"
    if kind == CONTROLLER:
        if part.template == "Stopgap":
            n = len(part.timer_stops) - 1 if len(part.timer_stops) > 1 else len(part.timer_stops)
            return (f"stopgap: stops {n} event{'s' if n != 1 else ''} after {span_words(part.timer)}"
                    if n else "stopgap: stops nothing yet")
        police = police_words(part)
        if police:
            return f"{BLOCK_WORDS}: {police}"
        if M.RECEIVE in part.stamps and part.starts:
            return f"{BLOCK_WORDS}: counts players, starts " + ", ".join(
                dict.fromkeys(f"\"{u.name}\"" for u in part.starts))
        first = [u.name for u in part.sends if u.category == M.RECEIVE]
        if M.RECEIVE in part.stamps and first:          # waves.py: the start signal's set sends wave 1
            return f"{BLOCK_WORDS}: coordinates waves, starting with \"{first[0]}\""
        if M.RECEIVE in part.stamps:
            return f"{BLOCK_WORDS}: counts deaths"
        once = [u.name for u in part.sends if u.category == QUEST_FAILURE]
        if part.stamps and once:
            return f"{BLOCK_WORDS}: when a player arrives sends \"{once[0]}\", once"
        if part.stamps:
            return f"{BLOCK_WORDS}: player check"
        relay = [u for u in part.sends if u.category == M.RECEIVE]
        if relay and not part.spawns:       # "Starts or stops an AoE", or any block passing a signal on
            return f"{BLOCK_WORDS}: on \"{relay[0].quest}\" sends \"{relay[0].name}\""
        return f"{BLOCK_WORDS}: a checker, signals when a player is near"
    if kind == LEVER:
        return "lever: " + (", ".join(f"sends \"{u.name}\"" for u in part.sends[:2])
                            or ", ".join(f"starts \"{u.name}\"" for u in part.starts[:1])
                            or ", ".join(f"stops \"{u.name}\"" for u in part.stops[:2]) or "does nothing yet")
    if kind == CREATURE:
        words = "creature"
        if part.is_generator:
            words += ", spawns what is under it"
            if wiring.creature_waits(part):
                words += " " + IDLE_WORDS
        dead = part.death_signals
        told = [s for s in dead if counter_heard(enc, s)]
        others = [s for s in dead if s not in told]
        said = ([COUNTER_TOLD] if told else []) + (
            ["on death sends " + ", ".join(f"\"{s}\"" for s in others)] if others else [])
        if said:
            words += ": " + ", ".join(said)
        return words
    return f"item ({_WT_NAMES.get(part.type, part.type)})"


@dataclass
class Box:
    key: tuple                      # the path from the root: ((wcid, how it hangs), ...)
    wcid: int = None                # None for a "+ N more" box
    parent: object = None           # the Box above, None for the root
    link: str = ROOT                # ROOT, SPAWN (a generator row) or DROP (a create-list row)
    row: int = None                 # which of the parent's generator (or create-list) rows makes it
    name: str = ""
    kind: str = UNKNOWN
    words: str = ""
    how: str = ""                   # under the name: "spawns x3 (max 3)", "drops on death, always"
    marks: tuple = ()               # "new", "changed", "placeholder", ...
    icon: int = None                # the weenie's Icon (DID 8), when it has one
    children: list = field(default_factory=list)
    hidden: int = 0                 # a MORE box: how many it stands for
    drops_hidden: int = 0           # drops on death it has that are not drawn (loot is off)
    place: str = ""                 # placed on a landblock, not yet, or made by what is above it (`placelink`)
    flag: str = ""                  # what its block still needs ("Needs: …", `needs.py`): drawn beside it
    depth: int = 0
    x: float = 0.0
    y: float = 0.0

    @property
    def placeholder(self):
        return "placeholder" in self.marks


@dataclass
class Tree:
    root: Box = None
    boxes: list = field(default_factory=list)       # every box, parents before children
    by_key: dict = field(default_factory=dict)
    first: dict = field(default_factory=dict)       # wcid -> the first Box that shows it
    cut: bool = False                               # MOST was reached: not everything is drawn
    width: float = 0.0
    height: float = 0.0


IDLE = ("counts nothing yet: Signal, \"Choose the creatures it counts…\", then click the creatures "
        "whose deaths it counts")


def counter_words(enc, wcid):
    """What a deaths counter's box says: "controller: sends
    ScratchAllDead after 2 deaths of Scratch Mite Chief", or for several
    creatures "controller: sends X after all of: 2 deaths of A, 3 deaths of B";
    "" for a weenie that is no deaths counter. Read from its emotes
    (`model.counter_counts`), so a counter in the draft and the same counter
    read from its written file say the same. A counter written "Once, then remove
    the generator" (`model.counter_once`) says so after: ", once, then removes
    Scratch Mite Gen" - the generators that delete themselves on its signal. A
    mark asked with no `min`, or one
    of 0 or less, passes at its first stamp (`QuestManager.cs:507-522`, fork
    aadedb3): 1 death."""
    c = M.counter_counts(enc, wcid)
    if not c or not c[1]:
        return ""
    done, rows = c
    said = []
    for heard, kids, n in rows:
        n = max(int(n), 1) if n is not None else 1
        who = " or ".join((enc.part(k).name or str(k)) for k in kids) if kids else f"what sends \"{heard}\""
        said.append(f"{n} {'death' if n == 1 else 'deaths'} of {who}")
    sends = f"sends {done}" if done else "sends nothing yet"
    out = f"{BLOCK_WORDS}: {sends} after " + (said[0] if len(said) == 1 else "all of: " + ", ".join(said))
    once = M.counter_once(enc, wcid)
    if once is not None:
        gone = [(enc.part(g).name or str(g)) for g in once[1]]
        out += ", once, then removes " + (M._and(gone) if gone else "only itself")
    return out


def hidden_words(n):
    """What a box says of its drops that are not drawn."""
    return f"{n} drop{'' if n == 1 else 's'} hidden"


_ICON_ROW = re.compile(rb"\(\s*\d+,\s*8,\s*(0x[0-9A-Fa-f]+|\d+)\)\s*/\*\s*Icon\s*\*/")
_base_icons = {}


def base_icon(wcid):
    """The Icon (DID 8) of one of Base ACE's own weenies, read from the built-in library
    (one entry, under a millisecond; kept), or None: no library, no such weenie or no
    Icon. A box of a weenie that is not in the project draws this, as a project weenie's
    own box draws its part's."""
    if wcid not in _base_icons:
        from core import baseace
        lib = baseace.library()
        data = lib.data("weenies", wcid) if lib is not None and wcid else None
        m = _ICON_ROW.search(data) if data else None
        _base_icons[wcid] = int(m.group(1), 0) if m else None
    return _base_icons[wcid]


def build(enc, start, *, opened=(), new=(), changed=(), placeholders=(), generators=(),
          stock=None, fold=FOLD, most=MOST, loot=True, copies=None, idle=(), flags=None):
    """The tree of boxes under the weenie `start` (module docstring). `opened`
    is the keys of boxes whose "+ N more" was clicked; `new`, `changed`,
    `placeholders` and `generators` are sets of WCIDs the draft says so of;
    `stock` is {WCID: name} of ACE-World's own weenies. With `loot` off what a
    creature drops on death is not drawn: its box says how many (`drops_hidden`).
    `copies` is {WCID: stock WCID} of the project's copies of ACE's own weenies:
    such a box says which it is a copy of ("copy of Base ACE's N"; of a number
    not ACE's, a project weenie copied for a fight, "copy of the project's N"). `idle` is the WCIDs of deaths
    counters that count nothing yet (`templates.counts_nothing`): such a box
    says so, and how to tick its creatures (`IDLE`). A deaths counter's box
    says what it sends after how many deaths of what (`counter_words`).
    `flags` is {WCID: (block, words)} of the blocks the draft made that still
    need something (`needs.by_wcid`): the first box of a block the tree shows
    carries its words (`Box.flag`), the block's other boxes none."""
    stock = stock or {}
    flags = flags or {}
    flagged = set()
    copies = copies or {}
    opened = set(opened)
    tree = Tree()

    def make(wcid, parent, link, row=None, how=""):
        key = (parent.key if parent is not None else ()) + ((wcid, None if link == ROOT else (link, row)),)
        part = enc.part(wcid)
        kind = kind_of(part, wcid in generators)
        marks = []
        if wcid in placeholders:
            marks.append("placeholder")
        if wcid in idle:
            marks.append(IDLE)
        elif kind == CONTROLLER:
            said = counter_words(enc, wcid)
            if said:
                marks.append(said)
        if wcid in new:
            marks.append("new")
        elif wcid in changed:
            marks.append("changed")
        words = kind_words(part, kind, stock.get(wcid), enc)
        if wcid in copies:
            words = f"copy of {'Base ACE' if copies[wcid] in stock else 'the project'}'s {copies[wcid]}, {words}"
        b = Box(key, wcid, parent, link, row, part.name if part is not None else stock.get(wcid, ""), kind,
                words, how, tuple(marks),
                part.icon if part is not None else (base_icon(wcid) if wcid in stock else None),
                depth=parent.depth + 1 if parent is not None else 0)
        if wcid in flags and flags[wcid][0] not in flagged:
            flagged.add(flags[wcid][0])
            b.flag = flags[wcid][1]
        tree.boxes.append(b)
        tree.by_key[key] = b
        tree.first.setdefault(wcid, b)
        if parent is not None:
            parent.children.append(b)
        return b

    tree.root = make(start, None, ROOT)
    stack = [(tree.root, frozenset([start]))]
    while stack:                                    # depth first, without recursion
        box, path = stack.pop()
        part = enc.part(box.wcid)
        if part is None:
            continue
        rows = [(SPAWN, s.row, s.wcid, "spawns " + s.count_text) for s in part.spawns
                if not s.treasure and not s.placeholder]
        if part.type in M.CREATURE_TYPES:
            if loot:
                rows += [(DROP, x.row, x.wcid, "drops on death, " + x.count_text) for x in part.drops]
            else:
                box.drops_hidden = sum(1 for x in part.drops if not x.nothing)
        if not rows:
            continue
        shown = rows if len(rows) <= fold or box.key in opened else rows[:fold]
        later = []
        for link, row, wcid, how in shown:
            if len(tree.boxes) >= most:
                tree.cut = True
                box.marks += ("not all drawn: the tree is too large",)
                break
            if link == DROP and not wcid:               # a "nothing" row: it only ends the roll above
                share = how.rpartition(", ")[2]
                end = Box(box.key + ((0, (DROP, row)),), None, box, DROP, row, "ends the roll above", END,
                          f"nothing drops {share}, so the next drop is rolled on its own", depth=box.depth + 1)
                tree.boxes.append(end)
                tree.by_key[end.key] = end
                box.children.append(end)
                continue
            child = make(wcid, box, link, row, how)
            if wcid in path:
                child.marks += ("spawns its own ancestor: not followed",)
            else:
                later.append((child, path | {wcid}))
        if len(shown) < len(rows) and not tree.cut:
            more = Box(box.key + ((None, "more"),), None, box, SPAWN, kind=MORE,
                       name=f"+ {len(rows) - len(shown)} more", words="click to show them all",
                       hidden=len(rows) - len(shown), depth=box.depth + 1)
            tree.boxes.append(more)
            tree.by_key[more.key] = more
            box.children.append(more)
        stack.extend(reversed(later))
    return tree


def layout(tree, box_w=BOX_W, box_h=BOX_H, gap_x=GAP_X, gap_y=GAP_Y):
    """Give every box its x and y: leaves left to right, each parent centred
    over its children, a row per generation. One pass, no recursion."""
    if tree.root is None:
        return tree
    cursor = 0.0
    deepest = 0
    stack = [(tree.root, False)]
    while stack:
        box, done = stack.pop()
        if not done and box.children:
            stack.append((box, True))
            stack.extend((c, False) for c in reversed(box.children))
            continue
        if box.children:
            box.x = (box.children[0].x + box.children[-1].x) / 2
        else:
            box.x = cursor
            cursor += box_w + gap_x
        box.y = box.depth * (box_h + gap_y)
        deepest = max(deepest, box.depth)
    tree.width = max(cursor - gap_x, box_w)
    tree.height = deepest * (box_h + gap_y) + box_h
    return tree


def whole(enc, **kw):
    """Every tree of the folder under one unseen root, nothing folded: what the
    timing figures are taken on, not what the page draws."""
    top = Tree()
    top.root = Box((), None, name="", kind=MORE)
    top.boxes.append(top.root)
    for node in enc.roots:
        t = build(enc, node.wcid, fold=10 ** 9, most=10 ** 9, **kw)
        for b in t.boxes:
            b.depth += 1
        t.root.parent = top.root
        top.root.children.append(t.root)
        top.boxes.extend(t.boxes)
    return top


def above(box):
    """The generator that spawns a box: the WCID of the nearest box above it
    reached by a spawn row, or None."""
    while box is not None:
        if box.link == SPAWN and box.parent is not None and box.parent.wcid is not None:
            return box.parent.wcid
        box = box.parent
    return None


def under(box):
    """Every WCID drawn under a box, each once: what "delete these" starts ticked."""
    out, stack = [], list(reversed(box.children))
    while stack:
        b = stack.pop()
        if b.wcid is not None and b.wcid not in out:
            out.append(b.wcid)
        stack.extend(reversed(b.children))
    return out
