"""A quest NPC's emotes read exactly, as lists: the wide half of the "simple" format.
No Qt.

The simple editor (`core/npcaction.py`, used by the NPC Builder's
Actions tab and Encounters' Quest builder) is widened so that Base ACE's own quest NPCs
open exactly - read, edited and written back with nothing else altered: each branch a
list of actions (lines of every kind, each with its own delay, in any order, several
rewards, and any other action kept as written), quest, counter, flag and test names
kept as written (derived names only for a new quest), and three stock patterns besides
the builder's four: talks by a flag stamped elsewhere, the Give-set hand-ins, and the
stock kill task (InqQuestSolves "started?", InqQuest "done?"), with or without a gate;
and several independent quest parts on one NPC. Not wanted here (his): quest bits, the
warden ladder, weighted alternatives and later patterns - those NPCs are for a later
"advanced" tree editor, and `read` says why in one plain line.

**What a part is.** A *trigger group* is all of an NPC's sets of one root category -
every Use set; the Refuse sets for one WCID; the Give sets for one WCID; ... - and a
*part* is a trigger group with a control action (a test, a player quest write, or
TakeItems), followed through each test to the branch sets it runs. A branch set is
found as the server finds it: by category and the whole asked message, case ignored
(`EmoteManager.GetEmoteSet`, `Source/ACE.Server/WorldObjects/Managers/EmoteManager.cs:
1511-1553`, the name at `:1524-1527`, the item at `:1530-1531`). Which categories a
test runs is read from each test's own code: InqQuest QuestSuccess when the player has
the quest and cannot solve it again, else QuestFailure (`:621-636`); InqQuestSolves
QuestSuccess when the solves are within min and max (`:667-678`); InqOwnsItems
TestSuccess when the player has the count (`:580-594`); InqIntStat TestNoQuality when
the stat is unset and such a set exists, else TestSuccess when min <= stat <= max
(`:553-568`). A trigger group with no control action is a *plain* group: kept as it is,
beside the parts.

**What is kept.** Every set of a part is kept whole: its own columns (`fields`) and
every action with every column, in order (`actions`). A control action is checked
against the pattern, never rewritten from a derived name; a name is written as the
NPC has it. So `write` gives back exactly the sets `read` was given, every column,
order and delay included; the order numbers too while the actions keep their order
(`renumber` gives 0, 1, 2... once a row is added or moved). A set the pattern names
whose role asks nothing (a "too soon" reply, say) may be missing, as the builder leaves
out a branch with nothing to do.

**The patterns** (`PATTERNS`): each a root category and, per role, where the set is
(the trigger, or the success or failure branch of an ask) and the control actions it
holds, exactly - the other actions of a set are its own list. Names are slots
(`quest`, `counter`, `flag`, `test`, `gate`): two slots never share a name, and every
action naming a slot names the same quest (the part before "@", case ignored: the
server's reading, `Managers/QuestManager.cs:494-504` strips the label and
`CharacterExtensions.cs:360-371` ignores case). The builder's four - TALK_TO (stock
48777), BRING (52800's Refuse + TakeItems), KILL with N above 1 and with N 1 (31655),
BOSS (72747) - and:

* FLAG, "talks by a flag stamped elsewhere" (stock 20918 Remmick): `Use: InqQuest Q`,
  its success and failure replies, nothing stamped.
* GIVE, a hand-in through a Give set (7404 Repair Golem): `Give(X): InqQuest Q`, the
  failure reply stamps Q; and GIVE_ALWAYS, `Give(X): StampQuest Q` with no test (15809
  Brontynn Marshad). A Give set takes the item on hand-over (the NPC needs
  AllowGive, read from the NPC, not the item: `WorldObjects/Player_Inventory.cs:3441-3446`,
  `WorldObject_Properties.cs:3299-3303`, ACEmulator/ACE @ aadedb3 `7aab12b`), so the "too soon" reply
  hands it back with a Give action of its own when the NPC does: that is a row of its
  list, kept as written.
* KILL_COUNT, the stock kill task (33805 Royal Guard): `Use: InqQuest Q`; Q's failure
  asks InqQuestSolves K (the "started?" ask: its success when the counter has an
  entry with solves in range); its failure starts the task (SetQuestCompletions K);
  its success asks InqQuest K (the "done?" ask, which succeeds once the counter's
  solves reach its row's max_Solves: `Managers/QuestManager.cs:266-278, 346-347`); the
  success of that stamps Q and erases K. With a gate first (36533 Guard Taziq): the
  trigger asks InqIntStat G and its TestSuccess asks InqQuest Q.
* Any of the builder's four behind a level gate (`GATEABLE`, `gated`; the quest builder's
  "Needs level", `core/npcaction.py`): the root asks InqIntStat of Level (PropertyInt 25)
  alone, its TestSuccess asks what the root asked without the gate, its TestFailure is
  the reply below the level, a TestNoQuality reply kept if there is one (InqIntStat at
  `EmoteManager.cs:554-569`, ACEmulator/ACE @ aadedb3 `7aab12b`). Tried only after every pattern
  above, so 36533 stays KILL_COUNT_GATED; such a part is the pattern's kind with
  `gated` True, and `spec_of(part)` gives its roles. ACCEPT, the quest builder's click for "Every
  time" with "Needs level" (`Use: StampQuest A` behind the gate), is opened only so (`GATED_ONLY`).

**Several parts** on one NPC are read the same way, one per trigger group, and kept in
order; two parts may not share a branch set, and a branch set no trigger reaches is not
opened (it would be left to run by a name no part asks).

**Not opened, in one line** (`read`'s reason): a trigger with several sets for one
item; click sets that do different things; a reply picked by chance (two sets for one
branch, or one set below probability 1: the server rolls for every branch, `:1546-
1551`); and every control flow not one of the patterns, named by the first thing it
uses that is not (quest bits, a yes/no question, a fellowship's quest, a world event,
Goto, UpdateQuest, another gate, or the steps otherwise).

The calls: `read(w)` -> Reading(parts, plain, reason); `write(part)` -> [EmoteSet];
`renumber(actions)`; `rename(part, slot, name)`; `ROW_KINDS`, `row_kind(action)`,
`new_row(kind, ...)`, `ROLE_WORDS`, `roles(part)` for a screen.
"""
import copy
from dataclasses import dataclass, field

from .enums._generated import ENUMS
from .weenie.model import EmoteSet

_ET = ENUMS["EmoteType"]
_EC = ENUMS["EmoteCategory"]
TYPE_NAME = {v: k for k, v in _ET.items()}
CATEGORY_NAME = {v: k for k, v in _EC.items()}

# patterns (the builder's four keep npcaction' own words)
TALK_TO, BRING, KILL, BOSS = "talkto", "bring", "kill", "boss"
KILL_ONE = "kill1"                  # KILL with one kill: no middle band (npcaction' N 1)
FLAG, GIVE, GIVE_ALWAYS, KILL_COUNT, KILL_COUNT_GATED = "flag", "give", "givealways", "killcount", "killcountgated"
ACCEPT = "accept"                   # a click that marks the player, read only behind a level gate ("Every time")

USE, REFUSE, GIVE_SET = _EC["Use"], _EC["Refuse"], _EC["Give"]
QS, QF, TS, TF, TNQ = (_EC["QuestSuccess"], _EC["QuestFailure"], _EC["TestSuccess"], _EC["TestFailure"],
                       _EC["TestNoQuality"])
INQ, SOLVES, OWNS, INTSTAT = _ET["InqQuest"], _ET["InqQuestSolves"], _ET["InqOwnsItems"], _ET["InqIntStat"]
STAMP, ERASE, SETSOLVES, TAKE = _ET["StampQuest"], _ET["EraseQuest"], _ET["SetQuestCompletions"], _ET["TakeItems"]

# every branching action and the categories it runs (each test's own code, module docstring; the
# ones no pattern uses are listed so a part using one is followed, and named, rather than missed:
# EmoteIsBranchingType, EmoteManager.cs:1700-1745)
_QUEST_TESTS = ("InqQuest", "InqQuestSolves", "InqQuestBitsOn", "InqQuestBitsOff", "UpdateQuest",
                "InqFellowQuest", "UpdateFellowQuest", "InqMyQuest", "InqMyQuestSolves", "InqMyQuestBitsOn",
                "InqMyQuestBitsOff", "UpdateMyQuest")
_ITEM_TESTS = ("InqOwnsItems", "InqBoolStat", "InqIntStat", "InqFloatStat", "InqStringStat", "InqAttributeStat",
               "InqRawAttributeStat", "InqSecondaryAttributeStat", "InqRawSecondaryAttributeStat",
               "InqSkillStat", "InqRawSkillStat", "InqSkillTrained", "InqSkillSpecialized", "InqYesNo",
               "InqPackSpace", "InqInt64Stat", "InqContractsFull")
BRANCH_OF = {}
for _n in _QUEST_TESTS:
    BRANCH_OF[_ET[_n]] = (QS, QF, _EC["QuestNoFellow"])
for _n in _ITEM_TESTS:
    BRANCH_OF[_ET[_n]] = (TS, TF, TNQ, _EC["TestNoFellow"])
BRANCH_OF[_ET["InqEvent"]] = (_EC["EventSuccess"], _EC["EventFailure"])
BRANCH_OF[_ET["InqFellowNum"]] = (_EC["NumFellowsSuccess"], _EC["NumFellowsFailure"])
BRANCH_OF[_ET["InqNumCharacterTitles"]] = (_EC["NumCharacterTitlesSuccess"], _EC["NumCharacterTitlesFailure"])
BRANCH_OF[_ET["Goto"]] = (_EC["GotoSet"],)
BRANCH_CATEGORIES = frozenset(c for v in BRANCH_OF.values() for c in v)
# player quest writes, and the NPC's own (My) ones: a control action wherever it is
WRITES = frozenset(_ET[n] for n in ("UpdateQuest", "StampQuest", "EraseQuest", "DecrementQuest", "IncrementQuest",
                                    "UpdateFellowQuest", "StampFellowQuest", "SetQuestCompletions",
                                    "UpdateMyQuest", "StampMyQuest", "EraseMyQuest", "DecrementMyQuest",
                                    "IncrementMyQuest", "SetMyQuestCompletions", "SetQuestBitsOn",
                                    "SetQuestBitsOff", "SetMyQuestBitsOn", "SetMyQuestBitsOff"))
CONTROL = frozenset(BRANCH_OF) | WRITES | {TAKE}
# a player's quest (not the NPC's own marks): what makes a branching part a quest part
_PLAYER_QUEST = frozenset(_ET[n] for n in _QUEST_TESTS + ("StampQuest", "EraseQuest", "DecrementQuest",
                                                           "IncrementQuest", "StampFellowQuest",
                                                           "SetQuestCompletions", "SetQuestBitsOn",
                                                           "SetQuestBitsOff") if "My" not in n) | {OWNS}

ROOT = "root"
NO_QUEST = "it gives no quest"       # `read`'s reason for an NPC with no quest part at all
# pattern: (root category, [(role, where, [(type, ask slot or None, name slot or None)])]); where is ROOT
# or (category, ask slot). A role with control actions must be there; one without may be missing.
_CLICK = ("click", ROOT, [(INQ, "q", "quest")])
_AGAIN = ("again", (QS, "q"), [])
PATTERNS = {
    TALK_TO: (USE, [_CLICK, _AGAIN, ("first", (QF, "q"), [(STAMP, None, "quest")])]),
    FLAG: (USE, [_CLICK, ("done", (QS, "q"), []), ("not_done", (QF, "q"), [])]),
    BRING: (REFUSE, [("handed", ROOT, [(INQ, "q", "quest")]), _AGAIN,
                     ("check", (QF, "q"), [(OWNS, "t", "test")]),
                     ("took", (TS, "t"), [(TAKE, None, None), (STAMP, None, "quest")]),
                     ("too_few", (TF, "t"), [])]),
    GIVE: (GIVE_SET, [("handed", ROOT, [(INQ, "q", "quest")]), _AGAIN,
                      ("first", (QF, "q"), [(STAMP, None, "quest")])]),
    GIVE_ALWAYS: (GIVE_SET, [("handed", ROOT, [(STAMP, None, "quest")])]),
    KILL: (USE, [_CLICK, _AGAIN, ("ask_top", (QF, "q"), [(SOLVES, "top", "counter")]),
                 ("done", (QS, "top"), [(STAMP, None, "quest"), (ERASE, None, "counter")]),
                 ("ask_mid", (QF, "top"), [(SOLVES, "mid", "counter")]),
                 ("not_yet", (QS, "mid"), []),
                 ("start", (QF, "mid"), [(SETSOLVES, None, "counter")])]),
    KILL_ONE: (USE, [_CLICK, _AGAIN, ("ask_top", (QF, "q"), [(SOLVES, "top", "counter")]),
                     ("done", (QS, "top"), [(STAMP, None, "quest"), (ERASE, None, "counter")]),
                     ("start", (QF, "top"), [(SETSOLVES, None, "counter")])]),
    BOSS: (USE, [_CLICK, _AGAIN, ("ask_flag", (QF, "q"), [(INQ, "f", "flag")]),
                 ("done", (QS, "f"), [(STAMP, None, "quest"), (ERASE, None, "flag")]),
                 ("start", (QF, "f"), [])]),
}
_KILL_COUNT_STEPS = [_AGAIN, ("ask_started", (QF, "q"), [(SOLVES, "started", "counter")]),
                     ("start", (QF, "started"), [(SETSOLVES, None, "counter")]),
                     ("ask_done", (QS, "started"), [(INQ, "done", "counter")]),
                     ("done", (QS, "done"), [(STAMP, None, "quest"), (ERASE, None, "counter")]),
                     ("not_yet", (QF, "done"), [])]
PATTERNS[KILL_COUNT] = (USE, [_CLICK] + _KILL_COUNT_STEPS)
# the quest builder's "Every time" with "Needs level" (`core/npcaction.py`): a click that stamps the mark the item's
# QuestRestriction asks; opened only behind a level gate (`GATED_ONLY`), so no stock click is read as it otherwise
PATTERNS[ACCEPT] = (USE, [("click", ROOT, [(STAMP, None, "quest")])])
GATED_ONLY = frozenset((ACCEPT,))
PATTERNS[KILL_COUNT_GATED] = (USE, [("click", ROOT, [(INTSTAT, "g", None)]),
                                    ("passed", (TS, "g"), [(INQ, "q", "quest")]),
                                    ("refused", (TF, "g"), []), ("unknown", (TNQ, "g"), [])] + _KILL_COUNT_STEPS)

# a level gate in front of any of the builder's four (`gated`): the root asks InqIntStat Level G alone, its
# TestSuccess G asks what the root asked, its TestFailure G is the "come back stronger" reply - the shape the
# quest builder writes (`core/npcaction.py`, "Needs level") and 36533's in front of a kill task
GATEABLE = (TALK_TO, BRING, KILL, KILL_ONE, BOSS, ACCEPT)
LEVEL = 25                          # PropertyInt.Level, the stat a gate read here asks


def gated(spec):
    """Pattern spec `spec` behind a level gate: its root role keeps its place but asks the gate alone; what it
    asked moves to the gate's success ("passed"); "refused" and "unknown" the gate's other replies."""
    out = []
    for role, where, ctls in spec:
        if where == ROOT:
            out += [(role, ROOT, [(INTSTAT, "g", None)]), ("passed", (TS, "g"), ctls), ("refused", (TF, "g"), []),
                    ("unknown", (TNQ, "g"), [])]
        else:
            out.append((role, where, ctls))
    return out


def spec_of(part):
    """The roles of a part read by `read`: its pattern's, behind the gate when it has one."""
    spec = PATTERNS[part["kind"]][1]
    return gated(spec) if part.get("gated") else spec


PATTERN_WORDS = {
    TALK_TO: "Talk to me: the first click marks the player",
    FLAG: "Talks by a quest stamped elsewhere: one reply before it is done, another after",
    BRING: "Bring me an item (handed over and refused until checked)",
    GIVE: "Hand in an item (taken when handed over), once or on a timer",
    GIVE_ALWAYS: "Hand in an item (taken when handed over), every time",
    KILL: "Kill creatures and come back",
    KILL_ONE: "Kill a creature and come back",
    BOSS: "Kill the boss and come back",
    KILL_COUNT: "Kill task: started?, then done?",
    KILL_COUNT_GATED: "Kill task behind a gate: started?, then done?",
    ACCEPT: "Marks a player of the level who clicks: the mark lets the item be picked up",
}
# a role's set, in words, for a screen's list of replies
ROLE_WORDS = {
    "click": "When clicked", "handed": "When the item is handed over",
    "again": "When it is done and too soon to do again",
    "first": "When it is not done yet: done now", "done": "When it is done",
    "not_done": "When it is not done yet", "check": "When it is not done yet: count the items",
    "took": "When there are enough: taken", "too_few": "When there are too few",
    "ask_top": "When it is not done yet: enough kills?", "ask_mid": "When there are not enough kills: started?",
    "not_yet": "When it is started but not finished", "start": "When it is not started: start it",
    "ask_flag": "When it is not done yet: the boss killed?", "ask_started": "When it is not done yet: started?",
    "ask_done": "When it is started: finished?", "passed": "When the gate lets the player through",
    "refused": "When the gate refuses the player", "unknown": "When the player has no value for the gate",
}
# which roles the pattern's "done" and reward are in (the simple view's single fields)
REWARD_ROLE = {TALK_TO: "first", BRING: "took", GIVE: "first", GIVE_ALWAYS: "handed", KILL: "done",
               KILL_ONE: "done", BOSS: "done", KILL_COUNT: "done", KILL_COUNT_GATED: "done", FLAG: None,
               ACCEPT: None}

# the kinds of row a screen offers, each one EmoteType (other types are kept as written, kind OTHER)
ROW_KINDS = {"tell": _ET["Tell"], "broadcast": _ET["DirectBroadcast"], "local": _ET["LocalBroadcast"],
             "say": _ET["Say"], "give": _ET["Give"], "xp": _ET["AwardXP"], "xp_alone": _ET["AwardNoShareXP"],
             "level_xp": _ET["AwardLevelProportionalXP"], "luminance": _ET["AwardLuminance"],
             "title": _ET["AddCharacterTitle"], "motion": _ET["Motion"], "force_motion": _ET["ForceMotion"],
             "cast": _ET["CastSpell"], "cast_instant": _ET["CastSpellInstant"], "turn": _ET["TurnToTarget"]}
KIND_OF_TYPE = {v: k for k, v in ROW_KINDS.items()}
LINE_KINDS = ("tell", "broadcast", "local", "say")
OTHER, CONTROL_ROW = "other", "control"
ACTION_COLUMNS = ("order", "type", "delay", "extent", "motion", "message", "test_String", "min", "max",
                  "min_64", "max_64", "min_Dbl", "max_Dbl", "stat", "display", "amount", "amount_64",
                  "hero_X_P_64", "percent", "spell_Id", "wealth_Rating", "treasure_Class", "treasure_Type",
                  "p_Script", "sound", "destination_Type", "weenie_Class_Id", "stack_Size", "palette", "shade",
                  "try_To_Bond", "obj_Cell_Id", "origin_X", "origin_Y", "origin_Z", "angles_W", "angles_X",
                  "angles_Y", "angles_Z")


class Refused(Exception):
    """Why a part is not opened here, in one plain line."""


def fold(name):
    """A quest name as the server compares it: before any "@", case ignored."""
    return str(name or "").split("@", 1)[0].casefold()


def base(name):
    return str(name or "").split("@", 1)[0]


@dataclass
class Reading:
    """What `read` found. `parts` [part dict] in the order of their first set; `plain` the
    indexes of the sets left as they are (plain trigger groups); `used` {set index:
    (part index, set index in that part)}; `reason` why the NPC is not opened here ("" when
    it is), one line."""
    parts: list = field(default_factory=list)
    plain: list = field(default_factory=list)
    used: dict = field(default_factory=dict)
    reason: str = ""


def _key(es):
    f = es.fields
    c = f.get("category")
    if c in (REFUSE, GIVE_SET):
        return (c, int(f.get("weenie_Class_Id") or 0))
    if c == _EC["Vendor"]:
        return (c, f.get("vendor_Type"))
    if c == _EC["HeartBeat"]:
        return (c, f.get("style"), f.get("substyle"))
    if c == _EC["WoundedTaunt"]:
        return (c, f.get("min_Health"), f.get("max_Health"))
    return (c,)


def _control(es):
    return [a for a in es.actions if a.get("type") in CONTROL]


def _ctl_sig(es):
    return sorted((a.get("type"), fold(a.get("message")), int(a.get("weenie_Class_Id") or 0)) for a in _control(es))


def _uses(types):
    """The first thing a control flow uses that no pattern does, in words."""
    for names, words in ((("InqQuestBitsOn", "InqQuestBitsOff", "SetQuestBitsOn", "SetQuestBitsOff",
                           "InqMyQuestBitsOn", "InqMyQuestBitsOff", "SetMyQuestBitsOn", "SetMyQuestBitsOff"),
                          "quest bits"),
                         (("InqYesNo",), "a yes/no question to the player"),
                         (("InqFellowQuest", "UpdateFellowQuest", "StampFellowQuest", "InqFellowNum"),
                          "a fellowship's quest"),
                         (("InqEvent",), "a world event"),
                         (("Goto",), "Goto (a jump to another set)"),
                         (("UpdateQuest",), "UpdateQuest (stamp and branch at once)"),
                         (("IncrementQuest", "DecrementQuest"), "a quest counted up or down"),
                         (("InqMyQuest", "InqMyQuestSolves", "UpdateMyQuest", "StampMyQuest", "EraseMyQuest",
                           "IncrementMyQuest", "DecrementMyQuest", "SetMyQuestCompletions"),
                          "the NPC's own quest marks")):
        if any(_ET[n] in types for n in names):
            return words
    gates = [t for t in types if t in BRANCH_OF and t not in (INQ, SOLVES, OWNS, INTSTAT)]
    if gates:
        return f"a test of {TYPE_NAME.get(gates[0], gates[0])}"
    return ""


def _walk(w, key, idx, by):
    """The sets one trigger group reaches: (used indexes in order, root idx). Refused."""
    root = [w.emotes[i] for i in idx]
    if key[0] in (REFUSE, GIVE_SET) and len(idx) > 1:
        raise Refused(f"it has {len(idx)} replies for one item handed over, picked by chance")
    sig = _ctl_sig(root[0])
    if any(_ctl_sig(es) != sig for es in root[1:]):
        raise Refused("its click replies do different things, picked by chance")
    used = list(idx)
    todo = [a for a in _control(root[0]) if a.get("type") in BRANCH_OF]
    seen = set()
    while todo:
        a = todo.pop(0)
        t, m = a.get("type"), a.get("message")
        if not m:
            raise Refused(f"a {TYPE_NAME.get(t, t)} asks no name")
        if (t, str(m).casefold()) in seen:
            continue
        seen.add((t, str(m).casefold()))
        for c in BRANCH_OF[t]:
            js = by.get((c, str(m).casefold()), [])
            if len(js) > 1:
                raise Refused(f"it picks one of {len(js)} {CATEGORY_NAME.get(c, c)} replies for \"{m}\" by chance")
            for j in js:
                p = w.emotes[j].fields.get("probability")
                if p is None or float(p) < 1:
                    raise Refused(f"its {CATEGORY_NAME.get(c, c)} reply for \"{m}\" runs only by chance "
                                  f"(probability {p})")
                if j not in used:
                    used.append(j)
                    todo += [x for x in _control(w.emotes[j]) if x.get("type") in BRANCH_OF]
    return used


def _match(w, pattern, key, idx, used, gate=False):
    """The part, if the sets `used` are pattern `pattern`'s (behind a level gate with `gate`), else None."""
    root_cat, spec = PATTERNS[pattern]
    if gate:
        spec = gated(spec)
    if key[0] != root_cat:
        return None
    item = key[1] if root_cat in (REFUSE, GIVE_SET) else 0
    names, asks, roles = {}, {}, {}
    by = {}
    for j in used:
        if j in idx:
            continue
        es = w.emotes[j]
        by[(es.fields.get("category"), str(es.fields.get("quest") or "").casefold())] = j
    for role, where, ctls in spec:
        if where == ROOT:
            sets = list(idx)
        else:
            cat, slot = where
            if slot not in asks:
                return None
            j = by.get((cat, str(asks[slot]).casefold()))
            sets = [] if j is None else [j]
            if not sets:
                if ctls:
                    return None
                continue
        for j in sets:
            if j in roles:
                return None
            have = _control(w.emotes[j])
            if sorted(a.get("type") for a in have) != sorted(t for t, _s, _n in ctls):
                return None
            for t, ask, slot in ctls:
                a = next(x for x in have if x.get("type") == t)
                msg = a.get("message")
                if t in (TAKE, OWNS) and int(a.get("weenie_Class_Id") or 0) != item:
                    return None
                if gate and t == INTSTAT and a.get("stat") != LEVEL:
                    return None
                if slot is not None:
                    if not msg:
                        return None
                    if slot in names and fold(names[slot]) != fold(msg):
                        return None
                    names.setdefault(slot, base(msg))
                if ask is not None:
                    if ask in asks and str(asks[ask]).casefold() != str(msg).casefold():
                        return None
                    asks.setdefault(ask, msg)
            roles[j] = role
    if set(roles) != set(used):
        return None
    if len({fold(n) for n in names.values()}) != len(names):
        return None
    sets = [{"role": roles[j], "fields": copy.deepcopy(w.emotes[j].fields),
             "actions": copy.deepcopy(w.emotes[j].actions)} for j in sorted(used)]
    for s in sets:
        s["fields"].pop("object_Id", None)
    part = {"kind": pattern, "trigger": root_cat, "item": item, "names": names, "asks": asks, "sets": sets}
    if gate:
        part["gated"] = True
    return part


def _sketch(w, idx, used):
    """A part's control flow in a few words, for a reason line."""
    out = []
    for j in sorted(used):
        es = w.emotes[j]
        c = CATEGORY_NAME.get(es.fields.get("category"), "?")
        acts = ", ".join(TYPE_NAME.get(a.get("type"), "?") for a in _control(es))
        out.append(f"{c}: {acts}" if acts else c)
    return "; ".join(out[:6]) + ("; ..." if len(out) > 6 else "")


def read(w):
    """Weenie `w`'s emote sets as parts (module docstring): a Reading. Never raises on a
    weenie the parser read."""
    out = Reading()
    try:
        return _read(w, out)
    except Refused as why:
        out.parts, out.reason = [], str(why)
        return out
    except (TypeError, ValueError, AttributeError, KeyError) as err:      # a column of an odd type
        out.parts, out.reason = [], f"its emotes could not be read ({err})"
        return out


def _read(w, out):
    by, groups = {}, {}
    for i, es in enumerate(w.emotes):
        c = es.fields.get("category")
        if c in BRANCH_CATEGORIES:
            by.setdefault((c, str(es.fields.get("quest") or "").casefold()), []).append(i)
        else:
            groups.setdefault(_key(es), []).append(i)
    taken = {}
    found = []
    for key, idx in sorted(groups.items(), key=lambda kv: kv[1][0]):
        if not any(_control(w.emotes[i]) for i in idx):
            out.plain += idx
            continue
        used = _walk(w, key, idx, by)
        types = {a.get("type") for j in used for a in _control(w.emotes[j])}
        if not types & _PLAYER_QUEST:
            raise Refused(f"its {CATEGORY_NAME.get(key[0], key[0])} sets branch without a player's quest "
                          f"({_sketch(w, idx, used)}), which the advanced editor is for")
        part = None
        for pattern in PATTERNS:
            if pattern in GATED_ONLY:
                continue
            part = _match(w, pattern, key, idx, used)
            if part is not None:
                break
        for pattern in GATEABLE if part is None else ():
            part = _match(w, pattern, key, idx, used, gate=True)
            if part is not None:
                break
        if part is None:
            odd = _uses(types)
            raise Refused(f"its {CATEGORY_NAME.get(key[0], key[0])} part uses {odd}, which the advanced editor is for"
                          if odd else f"its {CATEGORY_NAME.get(key[0], key[0])} part is not one of the quest "
                          f"patterns opened here ({_sketch(w, idx, used)})")
        for j in used:
            if j in taken:
                raise Refused("two of its triggers run the same reply, which the advanced editor is for")
            taken[j] = len(found)
        found.append((min(used), part, used))
    for i, es in enumerate(w.emotes):
        if i not in taken and es.fields.get("category") in BRANCH_CATEGORIES:
            raise Refused(f"its {CATEGORY_NAME.get(es.fields.get('category'), '?')} reply for "
                          f"\"{es.fields.get('quest')}\" is run by no trigger opened here")
    found.sort(key=lambda x: x[0])
    for n, (_first, part, used) in enumerate(found):
        out.parts.append(part)
        for k, j in enumerate(sorted(used)):
            out.used[j] = (n, k)
    out.plain.sort()
    if not out.parts:
        out.reason = NO_QUEST
    return out


def renumber(actions):
    """Order numbers 0, 1, 2... when the list's own are not rising (a row added or moved);
    as they are otherwise (stock keeps gaps in a few sets)."""
    orders = [a.get("order") for a in actions]
    if any(o is None for o in orders) or any(b <= a for a, b in zip(orders, orders[1:])):
        for i, a in enumerate(actions):
            a["order"] = i
    return actions


def write(part, object_id=0):
    """The part's sets, as `read` was given them: [EmoteSet]."""
    out = []
    for s in part["sets"]:
        f = {"object_Id": object_id}
        f.update(copy.deepcopy(s["fields"]))
        out.append(EmoteSet(fields=f, actions=renumber(copy.deepcopy(s["actions"]))))
    return out


def rename(part, slot, name):
    """Every action and branch of the part naming slot `slot`'s quest now names `name`
    (the part before any "@" replaced, the label kept). The old name's other uses in
    the part are those of the slot: two slots never share a name."""
    old = part["names"].get(slot)
    if old is None or not name:
        return part
    k = fold(old)
    for s in part["sets"]:
        f = s["fields"]
        if f.get("quest") and fold(f["quest"]) == k:
            f["quest"] = name + str(f["quest"])[len(base(f["quest"])):]
        for a in s["actions"]:
            if a.get("message") and a.get("type") in CONTROL and fold(a["message"]) == k:
                a["message"] = name + str(a["message"])[len(base(a["message"])):]
    for ask, msg in list(part["asks"].items()):
        if fold(msg) == k:
            part["asks"][ask] = name + str(msg)[len(base(msg)):]
    part["names"][slot] = name
    return part


def row_kind(a):
    """What a row is, for a screen: one of ROW_KINDS, CONTROL_ROW (a test, quest write or
    TakeItems: part of the pattern, not to be removed) or OTHER (kept as written)."""
    t = a.get("type")
    if t in CONTROL:
        return CONTROL_ROW
    return KIND_OF_TYPE.get(t, OTHER)


def new_row(kind, text="", delay=0.0, amount=0, wcid=0, count=1, motion=0, spell=0, extent=1.0):
    """A new row of kind `kind` (ROW_KINDS), with the columns stock writes for it."""
    a = {c: None for c in ACTION_COLUMNS}
    a.update(order=None, type=ROW_KINDS[kind], delay=delay, extent=extent)
    if kind in LINE_KINDS:
        a["message"] = text
    if kind == "title":                 # the title's number is Amount (EmoteManager.cs:96-101)
        a["amount"] = int(amount)
    if kind in ("xp", "xp_alone", "luminance"):
        a["amount_64"] = int(amount)
    if kind == "level_xp":              # Percent, between Min64 and Max64 (EmoteManager.cs:126-133)
        a.update(percent=float(amount) if amount else None)
    if kind == "give":
        a.update(destination_Type=0, weenie_Class_Id=int(wcid), stack_Size=int(count), palette=0, shade=0,
                 try_To_Bond=False)
    if kind in ("motion", "force_motion"):
        a["motion"] = int(motion)
    if kind in ("cast", "cast_instant"):
        a["spell_Id"] = int(spell)
    return a


def roles(part):
    """[(role, words, set dict)] of the part, in its order: what a screen lists."""
    return [(s["role"], ROLE_WORDS.get(s["role"], s["role"]), s) for s in part["sets"]]
