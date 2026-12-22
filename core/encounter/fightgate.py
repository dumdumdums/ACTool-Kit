"""The way in: a door or portal into a scripted fight's room that lets through only some players. No Qt here; the widget is `panels/encounters/fightgate.py`,
in section 1 of "From its parts" (`fightform.py`) and on the step "Starts" of "In order" (`fightorder.py`).

**The fight is not changed.** The gate is a weenie he places in the Landblock editor on the way into the room ("To
place" lists it, `placed`); nothing of the fight's tree, its start or its signals is touched, so every start writes
the same bytes with a gate and without (`tests/test_fight_gate.py`). Unticked, as on a new form, nothing is written.
One step of the draft (`put`), after every other step of Next (`fightparts.plan`, `Step` "way in").

**What ACE backs, and so what is built** (read in ACEmulator/ACE @ 7aab12b, paths under
`Source/ACE.Server/`):

* **"has the quest stamp"**: a **Portal** with PropertyString QuestRestriction (37) = the quest. `Portal.
  CheckUseRequirements` (`WorldObjects/Portal.cs:123-268`) refuses the use, before any teleport, unless the player
  `HasQuest` and not `CanSolve` (`:247-259`); the refusal is `HandlePortalQuestError` (`Managers/QuestManager.cs:
  538-553`): with no stamp the game's error "you must complete a quest to use this portal" (WeenieError
  YouMustCompleteQuestToUsePortal), with a stamp that can be solved again "You completed the quest this portal requires
  too long ago!". `HasQuest` is any entry of the player's (`QuestManager.cs:94-103`); `CanSolve` is
  `GetNextSolveTime == MinValue` (`:267-277`), and `GetNextSolveTime` (`:335-363`) is MaxValue - so never solvable,
  so the stamp always passes - when the quest has **no quest row** (`:339-341`); with a row it is MinValue once the
  row's MinDelta has passed since the last stamp (`:350-359`), and MaxValue once MaxSolves is reached (`:347-348`). So
  no row is needed, and a row with MinDelta 0 and no MaxSolves lets no one through: said on the screen. The check is
  skipped for a player with IgnorePortalRestrictions (an admin's `/portal_bypass`, `Command/Handlers/SentinelCommands.
  cs:135-160`). A stamp is made with no row too (`QuestManager.cs:173-195, 485-489`), as credit's is
  (`fightcredit.py`). Where the portal sends the player is its own Destination (`Portal.cs:40-66`): the toolkit does
  not set it, and says so.
* **"holds the item"**: a **Door** locked (PropertyBool Locked 3 and DefaultLocked 35) with a LockCode (string 12),
  opened by a **Key** (WeenieType 22) whose KeyCode (string 13) is the same, case ignored. A locked door used from in
  front says "The door is locked!"; used from behind it opens all the same (`WorldObjects/Door.cs:86-117`), so the way
  out is never shut. A key used on it: a door with LockCode "" takes no key (`WorldObjects/Lock.cs:142-152`); one that
  matches, or a key with OpensAnyLock, or the Sonic Screwdriver's code, unlocks it (`Lock.cs:250-282`) and the key is
  worn: a key with Structure loses one use and is taken at 0, one with none (or UnlimitedUse) never wears out
  (`Lock.cs:36-97`; `Key.cs:57-81` takes a key whose Structure is 0 or over its MaxStructure). Unlocking only unlocks:
  **anyone** can then open it, and it locks again only when, after being opened, its ResetInterval (30 s when it has
  none, `Door.cs:54`) passes and it shuts (`Door.cs:99-106, 210-228`): said on the screen. A lockpick opens a door
  only with a ResistLockpick under 9999 (`Lock.cs:204-217`), so the gate's row of it is taken out. The door's
  LockCode is the key's KeyCode when the key has one (the key is then not changed); a key with none is given
  `<Stem>WayIn` (a Base ACE one copied first). The key is handed out by him: nothing here makes or gives it.
* **"is in a fellowship"**: **left out, greyed with why.** Neither a portal's use checks (`Portal.cs:123-268`) nor a
  door's (`Door.cs:86-117`) know of a fellowship. Only an emote can ask - InqFellowNum (`WorldObjects/Managers/
  EmoteManager.cs:484-498`) or InqFellowQuest (`:501-519`) - and then move the player with TeleportTarget
  (`:1345-1370`), which is a talking weenie's teleport, not a portal or a door.

**The weenies.** The portal or the door is the project's own, changed in place, or a Base ACE one copied (as the way on's
portal is, `fightcredit.how_had`); a placeholder cannot be either. What a weenie had before is kept (`was`, `key_was`) and
given back when the gate changes or is unticked; a copy made here goes again with it (`draft.forget_unused`). The weenie
used as the gate is recorded for the fight (template "way in", role "gate", the holder its group) so the fight file
carries it beside the tree, as the start's lever is (`fightfile.collect`); a key copied or given a KeyCode is recorded
too (role "key"). The answers are kept on the holder's record (`made_by[holder]["way_in"]`), as Where is.

**Which fights**: one made with piece 6 or later (it has an ender, `fightends.parts`); one made before is not offered it
(`read` gives None), and never mended.

the words; the gate in section 1 of the form, under the start, and on the step
"Starts" of "In order"; the code `<Stem>WayIn`; a key's own KeyCode kept when it has one; a project's own portal or door
changed in place, a Base ACE one copied; the gate's ResistLockpick taken out; the destination left to him; the gate the
way on's own weenie refused; "Try it in game" a row for it.
"""
from dataclasses import asdict, dataclass

from ..weenie.identity import camel
from . import copies as cp
from . import draft as D
from . import fightcredit as FCR
from . import fightends as FE
from . import model as M
from . import templates as tm

KEY = "way in"
HOLDER_KEY = "way_in"           # on the holder's record
GATE, KEY_ROLE = "gate", "key"  # the roles of the records
STAMP, ITEM, FELLOW = "stamp", "item", "fellowship"
KINDS = (STAMP, ITEM, FELLOW)
BUILT = (STAMP, ITEM)           # ACE backs these on a portal or a door; a fellowship is not built (module docstring)
OWN, COPY = "wcid", cp.COPY
PORTAL_TYPE = M.ENUMS["WeenieType"]["Portal"]     # 7
KEY_TYPE = M.ENUMS["WeenieType"]["Key"]           # 22
QUEST_RESTRICTION = tm._PS["QuestRestriction"]    # 37
KEY_CODE = tm._PS["KeyCode"]                      # 13
LOCKED, DEFAULT_LOCKED = FCR.LOCKED, FCR.DEFAULT_LOCKED
LOCK_CODE, RESIST_LOCKPICK, RESET_INTERVAL = FCR.LOCK_CODE, FCR.RESIST_LOCKPICK, FCR.RESET_INTERVAL
DOOR_RESET = FCR.DOOR_RESET

# what the screen says
ROW = "The way in: only lets through a player who"
KIND_WORDS = {STAMP: "has the quest stamp", ITEM: "holds the item", FELLOW: "is in a fellowship"}
FELLOW_WHY = ("Not offered: ACE has no fellowship check on a portal or a door. Only an NPC's emote can ask "
              "(InqFellowNum) and then teleport the player, which is not a portal or a door.")
THROUGH, OPENED_BY = "through the portal", "the door, opened by the key"
STAMP_PLACEHOLDER = "pick or type a stamp"
QUEST_TIP = "The quest the player must be stamped with: its name, or one of the project's quests."
STAMP_LINES = (
    "Only a player stamped {quest} can use {gate}: ACE checks its QuestRestriction before the teleport, and anyone "
    "else is refused with the game's own message that a quest is needed, and stays where he is. A stamp needs no "
    "quest row. With a row, the stamp lets a player through only until the row's MinDelta has passed since he was "
    "last stamped (then \"You completed the quest this portal requires too long ago!\"), and a row with MinDelta 0 "
    "and no MaxSolves lets no one through. An admin with /portal_bypass on is let through. The portal sends players "
    "to its own Destination: set it to the room on the portal's weenie tab (a copied Base ACE portal still goes where "
    "the original went).")
ROW_THERE = "{quest} has a quest row in the project: check its MinDelta and MaxSolves (above)."
ITEM_LINES = (
    "{gate} is locked (Locked and DefaultLocked) and only a key with the KeyCode {code} opens it: {key}. A key with "
    "Structure loses one use each time and is gone at 0; one with none never wears out. The skeleton keys open it too "
    "(OpensAnyLock, the Sonic Screwdriver). It cannot be picked (no ResistLockpick). Once a key unlocks it, anyone can "
    "open it: it locks again only after it has been opened and its ResetInterval ({n:g} s) has passed and it shuts. "
    "From behind it always opens, so the way out is never shut. You hand the key out yourself (a quest's reward, a "
    "drop, a vendor).")
PLACE_LINE = "To place: put {gate} on the way into the room in the Landblock editor (To place lists it)."
NEED_GATE = {STAMP: "Choose the portal players go through, or untick the way in.",
             ITEM: "Choose the door players go through, or untick the way in."}
NEED_PORTAL = "The way in that asks for a quest stamp must be a Portal weenie: choose one."
NEED_DOOR = "The way in that asks for an item must be a Door weenie: choose one."
NEED_KEY = "Choose the key that opens the door."
NEED_KEY_TYPE = "The item that opens the door must be a Key weenie: choose one."
NOT_A = FCR.NOT_A
NEED_QUEST = "Give the quest a name, with no spaces."
NEED_STAMP = "Pick the stamp a player must have to go in: a quest's name, with no spaces."
NEED_STAMP_SAME = ("The way in's stamp {quest} is the same as the stamp this fight gives as credit: nobody could "
                   "enter a first time, because the stamp is only given by the fight. Pick another stamp.")
NEED_FELLOW = FELLOW_WHY
NEED_NOT_WAY_ON = "The way in cannot be the way on's own weenie: choose another."
NEED_PIECE_6 = ("{fight} was made before fights ended and reset: make it again to give it a way in.")
NEED_TAKEN = "{gate} is already a part of another fight or template here: choose another, or a Base ACE one."
TOP = {STAMP: "{gate}, for players stamped {quest}", ITEM: "{gate}, opened by {key}"}
HEAD = {STAMP: "The way in: {gate} lets through only players stamped {quest}",
        ITEM: "The way in: {gate} opens only to {key}"}


@dataclass
class Gate:
    """The row's answers."""
    on: bool = False
    kind: str = STAMP
    pick: tuple = None          # the portal or door: (OWN, wcid); None: not chosen
    quest: str = ""             # empty: none picked
    key: tuple = None           # the key: (OWN, wcid); None: not chosen


def names(name):
    s = camel(str(name or "").strip())
    return {"quest": f"{s}Done", "code": f"{s}WayIn"}


def quest_of(gate, name=""):
    """The way in's stamp: what was picked or typed, "" until then (never the credit's <Stem>Done, `NEED_STAMP_SAME`)."""
    return str(gate.quest or "").strip()


def _wcid(pick):
    return int(pick[1]) if pick else None


def problems(gate, name="", type_of=None, credit=""):
    """{"gate": words} for what cannot stand, else {}. `type_of(wcid)`: its WeenieType, None when not known.
    `credit`: the stamp the fight itself gives as credit, "" with none."""
    if not gate.on:
        return {}
    kind = gate.kind

    def wtype(pick):
        return type_of(_wcid(pick)) if type_of is not None and pick else None
    if kind not in BUILT:
        return {"gate": NEED_FELLOW}
    if gate.pick is None:
        return {"gate": NEED_GATE[kind]}
    if kind == STAMP:
        if wtype(gate.pick) not in (None, PORTAL_TYPE):
            return {"gate": NEED_PORTAL}
        q = quest_of(gate, name or "Fight")
        if not q:
            return {"gate": NEED_STAMP}
        if " " in q:
            return {"gate": NEED_QUEST}
        if credit and q.casefold() == str(credit).strip().casefold():
            return {"gate": NEED_STAMP_SAME.format(quest=q)}
        return {}
    if wtype(gate.pick) not in (None, tm.DOOR):
        return {"gate": NEED_DOOR}
    if gate.key is None:
        return {"gate": NEED_KEY}
    if wtype(gate.key) not in (None, KEY_TYPE):
        return {"gate": NEED_KEY_TYPE}
    return {}


def wrong_picks(gate, type_of, name_of):
    """The red line for a portal, door or key of another type than it is asked to be:
    "Stone Portal Frame is not a portal." One sentence for each wrong pick, "" when none."""
    if not gate.on or gate.kind not in BUILT:
        return ""
    asks = [(gate.pick, "portal", PORTAL_TYPE)] if gate.kind == STAMP else [(gate.pick, "door", tm.DOOR),
                                                                            (gate.key, "key", KEY_TYPE)]
    out = []
    for pick, what, want in asks:
        got = type_of(_wcid(pick)) if pick else None
        if got is not None and got != want:
            out.append(NOT_A.format(name=name_of(_wcid(pick)) or f"Weenie {_wcid(pick)}", what=what))
    return " ".join(out)


def lines(gate, name="", gate_name="", key_name="", code="", reset=DOOR_RESET, quests=()):
    """The truthful words under the row, for what it is set to."""
    if not gate.on:
        return []
    if gate.kind == STAMP:
        q = quest_of(gate, name or "Fight")
        out = [STAMP_LINES.format(quest=q or "the stamp picked", gate=gate_name or "the portal")]
        if q and q.lower() in {str(x).lower() for x in quests}:
            out.append(ROW_THERE.format(quest=q))
    elif gate.kind == ITEM:
        out = [ITEM_LINES.format(gate=gate_name or "The door", key=key_name or "the key chosen",
                                 code=code or f"{names(name or 'Fight')['code']} (or the key's own)", n=float(reset))]
    else:
        return [FELLOW_WHY]
    out.append(PLACE_LINE.format(gate=gate_name or "the way in"))
    return out


# ---- reading ------------------------------------------------------------------------------------

def kept(made, root):
    """The record kept on the holder: the answers, "wcid", "key_wcid", "code", "was", "key_was", "made"; {} for none."""
    rec = (made or {}).get(root)
    return dict((rec or {}).get(HOLDER_KEY) or {}) if isinstance(rec, dict) else {}


def offered(made, root):
    """Whether the fight can have a way in: made with piece 6 or later (it has an ender)."""
    return FE.ENDER in FE.parts(made, root)


def read(made, root):
    """The `Gate` of a fight made with piece 6 or later (unticked when none was set); None for one made before."""
    if not offered(made, root):
        return None
    v = kept(made, root)
    g = Gate(**{k: x for k, x in v.items() if k in Gate.__dataclass_fields__})
    g.pick = tuple(g.pick) if g.pick is not None else None
    g.key = tuple(g.key) if g.key is not None else None
    return g


def parts(made, root):
    """{role: wcid} of the weenies recorded for this fight's way in."""
    out = {}
    for w, r in (made or {}).items():
        if isinstance(r, dict) and r.get("template") == KEY and r.get("group") == root and r.get("role"):
            out.setdefault(r["role"], w)
    return out


def placed(made, root):
    """{wcid: why} of what must stand in the world for the way in: the gate, which nothing makes (`core/toplace.py`)."""
    rec = kept(made, root)
    if not rec.get("on") or rec.get("wcid") is None:
        return {}
    kind = rec.get("kind")
    return {int(rec["wcid"]): "is the fight's way in" + (" (a portal asking for a quest stamp)" if kind == STAMP
                                                        else " (a locked door a key opens)")}


def top_words(gate, rec, name, name_of):
    """The top line's "Way in", or "" with none."""
    if gate is None or not gate.on or rec.get("wcid") is None:
        return ""
    gn = name_of(int(rec["wcid"])) or str(rec["wcid"])
    kn = (name_of(int(rec["key_wcid"])) or str(rec["key_wcid"])) if rec.get("key_wcid") is not None else "its key"
    return TOP[gate.kind].format(gate=gn, quest=quest_of(gate, name), key=kn)


def head_words(gate, rec, name, name_of):
    """The line on the step "Starts", or ""."""
    if gate is None or not gate.on or rec.get("wcid") is None:
        return ""
    gn = name_of(int(rec["wcid"])) or str(rec["wcid"])
    kn = (name_of(int(rec["key_wcid"])) or str(rec["key_wcid"])) if rec.get("key_wcid") is not None else "its key"
    return HEAD[gate.kind].format(gate=gn, quest=quest_of(gate, name), key=kn)


# ---- writing ------------------------------------------------------------------------------------

def how_had(pick, stock, source, missing=lambda w: ""):
    """(got, why) from a pick: (COPY, wcid, file) for a Base ACE weenie (`stock(wcid)`, `source(wcid)` its file or
    None), else (OWN, wcid); got None with no pick; `why` the words when no file of a Base ACE one is read."""
    if pick is None:
        return None, ""
    wcid = int(pick[1])
    if stock(wcid):
        path = source(wcid)
        if path is None:
            return None, missing(wcid) or f"{wcid}: no file of it is read, so no copy can be made."
        return (COPY, wcid, path), ""
    return (OWN, wcid), ""


def _put_prop(w, table, type_id, value):
    if value is None:
        w.tables[table] = [r for r in w.rows(table) if r.get("type") != type_id]
    else:
        D.set_prop(w, table, type_id, value)


def _set(d, wcid, props):
    """Set each (table, type, value) on `wcid`; [[table, type, value it had]] for `_unset`."""
    w = tm._own(d, wcid)
    was = [[t, k, D.get_prop(w, t, k)] for t, k, _v in props]
    for t, k, v in props:
        _put_prop(w, t, k, v)
    d._applied = None
    return was


def _unset(d, wcid, was):
    if wcid is None or not was or not d.editable(int(wcid)):
        return
    w = d.weenie(int(wcid))
    for t, k, v in was:
        _put_prop(w, t, k, v)
    d._applied = None


def _type(d, wcid):
    return d.peek(int(wcid)).type if d.editable(int(wcid)) else None


def _record(d, wcid, role, root):
    r = d.made_by.get(wcid)
    if isinstance(r, dict) and not (r.get("template") == KEY and r.get("group") == root):
        raise ValueError(NEED_TAKEN.format(gate=d.label(wcid)))
    d.made_by[wcid] = {"template": KEY, "role": role, "group": root, "values": {}}


def _out(d, root, rec, keep=()):
    """Take the way in out: what was set given back, its records gone, a copy made here gone unless kept."""
    said = []
    for wk, was_k in (("wcid", "was"), ("key_wcid", "key_was")):
        w = rec.get(wk)
        if w is None:
            continue
        _unset(d, int(w), rec.get(was_k))
        if rec.get(was_k):
            said.append(f"{d.label(int(w))}: what the way in set on it is given back.")
    for w, r in list(d.made_by.items()):
        if isinstance(r, dict) and r.get("template") == KEY and r.get("group") == root and w not in keep:
            d.made_by.pop(w, None)
    for w in rec.get("made") or []:
        if int(w) not in keep and int(w) in d.new:
            said += [f"{g} is taken out of the draft." for g in D.forget_unused(d, int(w))]
    return said


def _had(d, got, root, role, made):
    """(WCID, sentences) of the weenie as had: picked, or a copy of a Base ACE one made now."""
    if got[0] == COPY:
        wcid, said = cp.make_copy(d, got[2], int(got[1]))
        made.append(wcid)
        return wcid, said
    return int(got[1]), []


def facts_of(w):
    """(KeyCode, ResetInterval, ItemUseable) a weenie's own rows hold, as the form says them before Next: "" / None / 0
    for none. The same properties `put` reads when it builds."""
    return (str(D.get_prop(w, D.STRING, KEY_CODE) or ""), D.get_prop(w, D.FLOAT, RESET_INTERVAL),
            D.get_prop(w, D.INT, FCR.ITEM_USEABLE) or 0)


def _key_code_of(d, got):
    """The KeyCode a key has, read from the draft or from its Base ACE file; "" for none."""
    if got[0] == OWN:
        w = d.peek(int(got[1])) if d.editable(int(got[1])) else None
        return str(D.get_prop(w, D.STRING, KEY_CODE) or "") if w is not None else "", (w.type if w is not None else None)
    src, _kind = cp.read_source(got[2])
    return str(D.get_prop(src, D.STRING, KEY_CODE) or ""), src.type


def put(d, root, gate, got=None, got_key=None):
    """The row changed (on "In order", or first at Next): the old way in taken out and the new made. `got`/`got_key`:
    how the gate and the key are had ((OWN, wcid) or (COPY, wcid, file)); None: as before when the same kind, else the
    pick as the project's own. One step of the draft."""
    if not offered(d.made_by, root):
        raise ValueError(NEED_PIECE_6.format(fight=d.label(root)))
    holder = d.made_by[root]
    name = ((d.made_by.get(FE.parts(d.made_by, root)[FE.ENDER]) or {}).get("values") or {}).get("name") \
        or d.name_of(root) or str(root)
    have = read(d.made_by, root)
    rec = kept(d.made_by, root)
    bad = problems(gate, name, lambda w: _type(d, w))
    if bad:
        raise ValueError(bad["gate"])
    same = have.on and gate.on and have.kind == gate.kind
    if gate.on and got is None:
        got = (OWN, int(rec["wcid"])) if same and rec.get("wcid") is not None and \
            (gate.pick is None or int(gate.pick[1]) == int(rec["wcid"])) else (OWN, int(gate.pick[1]))
    if gate.on and gate.kind == ITEM and got_key is None:
        got_key = (OWN, int(rec["key_wcid"])) if same and rec.get("key_wcid") is not None and \
            (gate.key is None or int(gate.key[1]) == int(rec["key_wcid"])) else (OWN, int(gate.key[1]))
    keep = {g[1] for g in (got, got_key) if g is not None and g[0] == OWN}
    said = _out(d, root, rec, keep) if have.on else []
    new = {}
    if gate.on:
        way_on = FCR.kept(d.made_by, root).get("wcid") if FCR.read(d.made_by, root) is not None else None
        made = [w for w in (rec.get("made") or []) if int(w) in keep]
        wcid, s = _had(d, got, root, GATE, made)
        said += s
        if way_on is not None and int(way_on) == wcid:
            raise ValueError(NEED_NOT_WAY_ON)
        _record(d, wcid, GATE, root)
        new.update(wcid=wcid)
        if gate.kind == STAMP:
            if _type(d, wcid) != PORTAL_TYPE:
                raise ValueError(NEED_PORTAL)
            q = quest_of(gate, name)
            tm.check_name("event", q)             # a quest's name may hold an underscore, never a space
            new["was"] = _set(d, wcid, [(D.STRING, QUEST_RESTRICTION, q)])
            said.append(f"{d.label(wcid)}: only a player stamped \"{q}\" can use it (QuestRestriction); set its "
                        f"Destination to the room yourself. Place it on the way into the room.")
        else:
            if _type(d, wcid) != tm.DOOR:
                raise ValueError(NEED_DOOR)
            code, ktype = _key_code_of(d, got_key)
            if ktype not in (None, KEY_TYPE):
                raise ValueError(NEED_KEY_TYPE)
            if code:
                kw = int(got_key[1])
                new.update(key_wcid=kw, key_was=[])
                said.append(f"{d.label(kw) if d.editable(kw) else kw}: its own KeyCode \"{code}\" is kept; the door "
                            f"takes it.")
            else:
                code = names(name)["code"]
                kw, s = _had(d, got_key, root, KEY_ROLE, made)
                said += s
                if _type(d, kw) != KEY_TYPE:
                    raise ValueError(NEED_KEY_TYPE)
                _record(d, kw, KEY_ROLE, root)
                new.update(key_wcid=kw, key_was=_set(d, kw, [(D.STRING, KEY_CODE, code)]))
                said.append(f"{d.label(kw)}: given the KeyCode \"{code}\".")
            new["was"] = _set(d, wcid, [(D.BOOL, LOCKED, True), (D.BOOL, DEFAULT_LOCKED, True),
                                         (D.STRING, LOCK_CODE, code), (D.INT, RESIST_LOCKPICK, None)])
            new["code"] = code
            reset = D.get_prop(d.peek(wcid), D.FLOAT, RESET_INTERVAL) or DOOR_RESET
            said.append(f"{d.label(wcid)}: locked (Locked, DefaultLocked), its LockCode \"{code}\", no ResistLockpick "
                        f"(it cannot be picked). Once a key unlocks it anyone can open it, until it has been opened and "
                        f"{float(reset):g} s have passed. Place it on the way into the room.")
        new["made"] = made
    keep_rec = dict(asdict(gate), **new)
    if gate.on:
        keep_rec["pick"] = (OWN, int(new["wcid"]))
        if new.get("key_wcid") is not None:
            keep_rec["key"] = (OWN, int(new["key_wcid"]))
    if gate.on or have.on or HOLDER_KEY in holder:
        holder[HOLDER_KEY] = keep_rec
    d._applied = None
    return said or ["The way in: nothing to change."]


def build(d, root, gate, got=None, got_key=None):
    """At Next: the way in over a fight piece 6 made (`put`)."""
    return put(d, root, gate, got, got_key)
