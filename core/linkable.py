"""Linkable generators: what one is, and ACE's own, to choose from.

Read in ACE (ACEmulator/ACE @ 212e05e):

* A generator's row that names WCID **3666** is a placeholder, never spawned
  (`GeneratorProfile.cs:50-54`; skipped in `WorldObject_Generators.cs:98-103, 126-127`).
* A landblock instance that has link rows and is a generator is given, when the
  landblock loads, **one profile per linked instance** - that instance's weenie, at
  that instance's own cell, spot and facing - with the delay, chance, counts,
  when_Create and where_Create **copied from the generator's first row**, and its
  InitCreate and MaxCreate raised by each (`WorldObject_Links.cs:20-28`,
  `WorldObject_Generators.cs:589-625`).
* The Landblock editor therefore never draws, checks or counts that row (its
  `lay_out` lists it among the rows not on the map, `PLACEHOLDER_WHY`), and a linkable
  generator's text says it makes its linked instances - they are its rows - and that
  the row naming 3666 is only a placeholder. A server confirmed it in game on base
  ACE's 0x01F8, Nov 21: the first generator had init 25, max 25, current 25, its
  row 1 "placeholder (3666)" with nothing spawned and nothing waiting, and its 25
  linked instances every one spawned. The lines above are the same at 7233b0e (a server's build) and the fork's head aadedb3.
* A linked instance is marked `is_Link_Child` and is not made by itself: only its
  generator makes it (`WorldObjectFactory.cs:280`).

So base ACE's linkable generators are small weenies with one row - always made
(-1), the placeholder, a delay, made again on Destruction (monsters) or PickUp
(items), MaxGeneratedObjects and InitGeneratedObjects 0 - and 77,973 of base ACE's
304,361 landblock links hang from 4,508 instances of them (the base ACE library; the
rest are houses and their hooks, doors and the like). The ones
it has ship in `core/data/linkable generators.json` (`tools/build linkable.py`), so
the Landblock editor can offer them by how soon a thing comes back without a new
weenie being made.

Other parents.
Read in ACE (ACEmulator/ACE @ 7aab12b): a landblock instance that is not a link child is
made, then given its links (`Factories/WorldObjectFactory.cs:283-325`, `Entity/Landblock.cs:
237-238`). A generator takes them as profiles (above); any other parent makes each child
itself at the link child's own spot and calls its own `SetLinkProperties` on it
(`WorldObjects/WorldObject_Links.cs:20-68`), so a child under any parent is made by the
parent, never by the landblock (`WorldObjectFactory.cs:283`, `IsLinkChild == false`). Only
three parents give the child something to act on: a Door, a Switch and a Pressure plate set
the child's ActivationTarget to themselves (`Door.cs:247-250`, `Switch.cs:91-94`,
`PressurePlate.cs:44-47`), so the child's Activate emote, or its own use, activates them
(`Managers/EmoteManager.cs:82-95`, `WorldObject_Use.cs:134-143`). A Portal takes a link spot
child as its destination (`Portal.cs:88-92`), a House and a HousePortal their houses'
own (`House.cs:218`, `HousePortal.cs:38`); anything else only prints "called for unknown parent
type" (`WorldObject_Links.cs:70-74`). So the editor offers as a link's parent a linkable
generator, a Door, a Switch or a Pressure plate (`PARENTS`, by the weenie's `type`), and says
why for anything else (`parent_why`).

No Qt.
"""
import json
import os

from .enums._generated import ENUMS

PLACEHOLDER = 3666
# WeenieType of the parents that set their link children's ActivationTarget (see above)
PARENTS = {ENUMS["WeenieType"]["Door"]: "door", ENUMS["WeenieType"]["Switch"]: "switch",
           ENUMS["WeenieType"]["PressurePlate"]: "pressure plate"}
NOT_READ_WHY = "its weenie is not read here, so whether it is a Door, a Switch or a Pressure plate is not known"
OTHER_WHY = ("ACE still makes a thing linked under it but gives it nothing to activate: only a linkable "
             "generator, a Door, a Switch or a Pressure plate can be a link's parent here")
PLACEHOLDER_WHY = "a placeholder for its link children, never made"
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "linkable generators.json")
DESTRUCTION = ENUMS["RegenerationType"]["Destruction"]
PICKUP = ENUMS["RegenerationType"]["PickUp"]
# The short list "A new one..." offers first. The stock ones are Base ACE's monster generators of 1-20 minutes, one of each
# timer (1154 is Base ACE's standard, 13 min 20 s -), and its two item generators in
# 5-60 s; the 5 s and 60 s item ones do not exist in Base ACE (its 5 s ones are event, signal, scene and
# wave generators) and are the toolkit's own, made in a project when chosen (OWN, `own_sql`). Left out
# though in range: 5485 (90 s). 24129 is named "( 2 Min.)" and its delay is 180 s (Base ACE's, reported,
# not changed). A test checks each against the shipped json.
SHORT_CREATURES = (15274, 7923, 7932, 7924, 4219, 7925, 1154, 3955, 7926)  # made again after it dies
SHORT_ITEMS = (15759, 5085)                                       # made again after it is picked up
# The toolkit's own: no WCID of their own, each an exact copy of Base ACE's 15759 "Linkable Item Generator"
# with its delay (the row's and the RegenerationInterval, as 5085's own are alike) and its name changed.
OWN = (
    {"key": "item5", "delay": 5.0, "name": "Linkable Item Generator (5 sec.)"},
    {"key": "item60", "delay": 60.0, "name": "Linkable Item Generator (60 sec.)"},
)
OWN_SQL = (
    "DELETE FROM `weenie` WHERE `class_Id` = {wcid};\n\n"
    "INSERT INTO `weenie` (`class_Id`, `class_Name`, `type`, `last_Modified`)\n"
    "VALUES ({wcid}, '{class_name}', 1, '{when}') /* Generic */;\n\n"
    "INSERT INTO `weenie_properties_int` (`object_Id`, `type`, `value`)\n"
    "VALUES {ints};\n\n"
    "INSERT INTO `weenie_properties_bool` (`object_Id`, `type`, `value`)\n"
    "VALUES ({wcid},   1, True ) /* Stuck */\n"
    "     , ({wcid},  11, True ) /* IgnoreCollisions */\n"
    "     , ({wcid},  18, True ) /* Visibility */;\n\n"
    "INSERT INTO `weenie_properties_float` (`object_Id`, `type`, `value`)\n"
    "VALUES {floats};\n\n"
    "INSERT INTO `weenie_properties_string` (`object_Id`, `type`, `value`)\n"
    "VALUES ({wcid},   1, '{name}') /* Name */;\n\n"
    "INSERT INTO `weenie_properties_d_i_d` (`object_Id`, `type`, `value`)\n"
    "VALUES ({wcid},   1, 0x0200026B) /* Setup */\n"
    "     , ({wcid},   8, 0x06001066) /* Icon */;\n\n"
    "INSERT INTO `weenie_properties_generator` (`object_Id`, `probability`, `weenie_Class_Id`, `delay`, "
    "`init_Create`, `max_Create`, `when_Create`, `where_Create`, `stack_Size`, `palette_Id`, `shade`, "
    "`obj_Cell_Id`, `origin_X`, `origin_Y`, `origin_Z`, `angles_W`, `angles_X`, `angles_Y`, `angles_Z`)\n"
    "VALUES ({wcid}, -1, 3666, {delay}, 1, 1, 2, 4, -1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0) "
    "/* Generate Place Holder Object (3666) (x1 up to max of 1) - Regenerate upon PickUp - "
    "Location to (re)Generate: Specific */;\n"
)
_OWN_INTS = (("CheckpointStatus", 1), ("MaxGeneratedObjects", 0), ("InitGeneratedObjects", 0))
_COMMENTS = {"PhysicsState": "PhysicsState - Ethereal, IgnoreCollisions, Gravity"}
_stock = None


def _rows(wcid, table, pairs, width, fmt):
    """The value rows of one property table, by type id: ("Name", value) pairs, the type ids from ENUMS."""
    rows = sorted((ENUMS[table][n], n, v) for n, v in pairs)
    return "\n     , ".join(f"({wcid}, {t:>3},{fmt(v):>{width}}) /* {_COMMENTS.get(n, n)} */" for t, n, v in rows)


def generator_rows(wcid, delay):
    """(the int rows, the float rows) of an own generator: its own, and the author's defaults for every
    generator the toolkit makes (`core.encounter.templates` GEN_INTS, GEN_FLOATS: ActivationResponse,
    HearLocalSignals and its radius, HeartbeatInterval, GeneratorRadius), taken from there and not copied.
    RegenerationInterval is the timer (#486)."""
    from .encounter import templates as T
    ints = list(_OWN_INTS) + list(T.GEN_INTS)
    floats = [("RegenerationInterval", float(delay))] + list(T.GEN_FLOATS)
    return (_rows(wcid, "PropertyInt", ints, 11, lambda v: str(int(v))),
            _rows(wcid, "PropertyFloat", floats, 8, lambda v: f"{v:g}"))


def parent_kind(weenie_type, generator=False):
    """What a placed thing is as a link's parent: "generator", "door", "switch",
    "pressure plate", or None when ACE gives its link children nothing to act on."""
    if generator:
        return "generator"
    return PARENTS.get(weenie_type)


def parent_why(weenie_type, generator=False, read=True):
    """Why a placed thing cannot be a link's parent, or "" when it can."""
    if parent_kind(weenie_type, generator):
        return ""
    return NOT_READ_WHY if not read else OTHER_WHY


def stock():
    """ACE's own linkable generators: [{"wcid", "name", "delay", "when"}], by WCID."""
    global _stock
    if _stock is None:
        try:
            with open(FILE, encoding="utf-8") as fh:
                _stock = json.load(fh)["generators"]
        except (OSError, ValueError, KeyError):
            _stock = []
    return _stock


def own(key):
    """One of OWN by its key, or None."""
    return next((o for o in OWN if o["key"] == key), None)


def own_sql(wcid, key, when):
    """(the SQL of the toolkit's own generator `key` under `wcid`, its file name, its class name).
    `when` is the last_Modified stamp, 'YYYY-MM-DD HH:MM:SS'. The class name is the toolkit's
    ("30001-LinkableItemGenerator5Sec"), the file `<WCID> <Name>.sql`."""
    from .weenie.identity import class_name_for, filename_for
    o = own(key)
    cls = class_name_for(wcid, o["name"])
    ints, floats = generator_rows(wcid, o["delay"])
    sql = OWN_SQL.format(wcid=wcid, class_name=cls, when=when, name=o["name"], delay=f"{o['delay']:g}",
                         ints=ints, floats=floats)
    return sql, filename_for(wcid, o["name"]), cls


def short_list():
    """[(group, entry)] for the short list, in order: "For creatures" then "For items", each by its
    timer. An entry is stock()'s, or one of OWN (marked "own": True, "wcid": None, "when": PickUp).
    A stock WCID no longer in the shipped file is left out."""
    have = {e["wcid"]: e for e in stock()}
    items = [have[w] for w in SHORT_ITEMS if w in have] + [dict(o, wcid=None, own=True, when=PICKUP, interval=o["delay"]) for o in OWN]
    return ([("For creatures", have[w]) for w in SHORT_CREATURES if w in have]
            + [("For items", e) for e in sorted(items, key=lambda e: e["delay"])])


def short_line(entry, wcid=None):
    """A row of the short list: its timer first, then its name and WCID. The toolkit's own says it is
    made in the project when chosen, or (with `wcid`) already is."""
    if entry.get("own"):
        where = (f"already in your project as {wcid}" if wcid else "made in your project")
        return f"Back after {after(entry['delay'], entry.get('interval'))} - {entry['name']}, {where} (the toolkit's own)"
    return f"Back after {after(entry['delay'], entry.get('interval'))} - {entry['name']} ({entry['wcid']})"


def after(delay, interval=None):
    """How long until a freed row's thing is back, in words. The row is free after its delay
    (GeneratorProfile.cs:125, :563) but is only made at the generator's next regeneration, every
    RegenerationInterval seconds (WorldObject_Tick.cs:125-135): so the delay to the delay plus the
    interval. Without an interval (unknown, or 0) the delay alone."""
    if interval and interval > 0:
        return f"{span(delay)} to {span(delay + interval)}"
    return span(delay)


def span(seconds):
    """A delay in the words a person uses: 300 -> "5 min", 90 -> "1 min 30 s"."""
    s = int(round(seconds))
    if s <= 0:
        return "at once"
    h, rest = divmod(s, 3600)
    m, sec = divmod(rest, 60)
    parts = ([f"{h} h"] if h else []) + ([f"{m} min"] if m else []) + ([f"{sec} s"] if sec else [])
    return " ".join(parts)


def words(delay, when, interval=None):
    """What a linkable generator does with each thing linked to it, in a sentence."""
    if when not in (DESTRUCTION, PICKUP):
        return "makes each linked thing once"       # nothing else is ever reported (WorldObject.cs:880)
    back = {DESTRUCTION: "after it is killed or destroyed", PICKUP: "after it is picked up"}[when]
    return (f"makes each linked thing again {after(delay, interval)} {back}" if delay > 0
            else f"makes each linked thing again at once {back}")
