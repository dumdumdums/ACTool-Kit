"""The sixth way on: "a door that stands there, clicked through after the end". No Qt here; `fightcredit.py` offers it as one of its ways (`fightcredit.CLICK`) and calls these; the rows are
`panels/encounters/fightwayon.py`'s.

**The shape written** ("Pit Arena", stem `PitArena`; the end `PitArenaBossDead`, or whatever ends the fight - the waves'
end with No boss, the count's or the bosses' counter's; the reset `PitArenaReset`): one new weenie, "Pit Arena Way On
Door" (its Name the door picked's, so players see "Door" or whatever the door is called), a Creature that nothing makes:
**he places it** in the Landblock editor, on the fight's landblock (To place lists it, `core/toplace.py`: it hears the
fight's end, so it is joined to the fight by that signal). Its look is the door picked's - a Door weenie of the project
or of Base ACE, read and never copied or changed: its Setup, SoundTable, PhysicsEffectTable and Icon, the ones it has.
It stands still, cannot be attacked, is appraised as an object, and is used from 3 m. Its sets, none with a delay:

* ReceiveLocalSignal `PitArenaBossDead`: StampMyQuest `PitArenaWayOpen` (the door's own mark: the way is open);
* ReceiveLocalSignal `PitArenaReset`: EraseMyQuest `PitArenaWayOpen` (shut again; "removed at a reset" becomes "shut at
  a reset");
* Use: InqMyQuest `PitArenaWayOpen`;
* QuestSuccess `PitArenaWayOpen`: (StampQuest `<quest>`, credit "to each player who goes through the way on", put in by
  `fightcredit`) then TeleportTarget to the destination he gave (a `/loc` line, `core/weenie/locparse.py`);
* QuestFailure `PitArenaWayOpen`: DirectBroadcast of his line (default "The way is shut.") to the player who clicked.

The record: `Draft.made_by[door]` template "credit", role `fightcredit.WAY_DOOR`, the holder as its group, so the fight
file carries the door beside the tree, as the start's lever is carried (`fightfile.collect`), and a copy "From a fight
file..." makes it again; the ender's "then" holds the answers (`dest`, `shut`), the door (`wcid`) and the door its look
came from (`look`).

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`,
`EmoteManager.cs` under `WorldObjects/Managers/`, `QuestManager.cs` under `Managers/`):

* **A click**: the player walks to it if outside its UseRadius (`WorldObjects/Player_Use.cs:178-210`,
  `Player_Move.cs:62-69`), then `OnActivate` (`Player_Use.cs:226-231`), whose default ActivationResponse is Use
  (`WorldObject_Properties.cs:2892-2896`), runs the Use set with the player as target (`WorldObject_Use.cs:117-125`,
  `EmoteManager.cs:1917-1920`). A Creature's `ActOnUse` does nothing more (`WorldObjects/Creature.cs:335-337`).
* **InqMyQuest** asks the door's own quests (`GetQuestTarget`, `EmoteManager.cs:1864-1886`), succeeds when the mark is
  there and "cannot be solved" now (`:621-636`); with no quest row of that name it cannot (`QuestManager.cs:335-342`), so
  success is simply "stamped": **the mark must have no quest row** (said on screen). It runs QuestSuccess or
  QuestFailure of that name nested, passing the same target (`:631`), so the stamp, the teleport and the line all reach
  the player who clicked (StampQuest `:1266-1280`, TeleportTarget `:1345-1370`, DirectBroadcast `:327-334`).
* **TeleportTarget** moves the target player only (`:1347`) to the position in its own columns when the cell is above 0
  (`:1349-1356`, `WorldManager.ThreadSafeTeleport` `Managers/WorldManager.cs:298-307`); a cell of 0 is relative to the
  door, so the builder takes only a full position.
* **The door's mark** is kept in memory (a creature's quests, `QuestManager.cs:34, 173-195, 408-433`): a landblock loaded
  again makes the door afresh, shut.
* **The end and the reset** are heard on the door's landblock within its HearLocalSignalsRadius of the sender
  (`Entity/Landblock.cs:986-1000`, `EmoteManager.cs:2056-2059`); 200 m here, as the ender's.
* **Busy**: a set is refused only while the door is busy (`EmoteManager.cs:1578-1585`), and it is busy only until its
  last action has run (`:1594-1691`); with no delay anywhere the whole of a click (the ask, the stamp, the teleport,
  which is queued for the world, `WorldManager.cs:298-307`) or of a signal runs inside one call. Two players clicking at
  once are two calls one after the other: each is asked and each goes through; a signal is not lost to a click.
* **Its look and manner**: AiImmobile keeps a creature from moving (`WorldObjects/Monster_Navigation.cs:89, 146`,
  `Monster_Melee.cs:72, 375`); Attackable false with no TargetingTactic makes it an NPC that monsters pass by
  (`WorldObjects/Creature.cs:147`, `Monster_Awareness.cs:245`); NpcLooksLikeObject is only sent in its appraisal
  (`Network/Structure/AppraiseInfo.cs:77`; the Olthoi line `WorldObject_Use.cs:356`): what the client makes of it is
  the client's. ItemUseable is not checked by ACE (`Player_Use.cs:153`); Remote is what the client asks.

**Way A, the boss's death stamping the players, not built**: a Death set runs with the last damager, or a
pet's owner, as target (`EmoteManager.cs:1999-2009`), so a StampQuest there stamps one player; StampFellowQuest stamps
that player's fellowship's own quest manager (`:1253-1263`), which a door could ask only with InqFellowQuest (`:501-518`,
QuestNoFellow without a fellowship), and a fellowship's quests go with it. So only the killer, or the killer's
fellowship while it lasts, would get through; anyone else who fought would be shut out. A kill task reaches every
damager but only those already holding the quest (`Creature_Death.cs:208-300`, `fightcredit.py`'s docstring).

**A door that asks for a stamp**: its Use set is InqQuest `Ticket@2` then TeleportTarget in the
same set. The Inq runs a QuestSuccess or QuestFailure set of that name if the door has one (it has none, so nothing:
`EmoteManager.cs:1560-1566`), and the set goes on to its next action whatever the answer (`:1664-1667`): everyone who
clicks is teleported; the ticket is not asked.

the names ("<Fight> Way On Door", `<Fight>WayOpen`); the door's Name the picked
door's; the properties (Stuck, Attackable false, AiImmobile, NpcLooksLikeObject, ItemUseable Remote, UseRadius 3, the
toolkit's controller stats, no MotionTable or CombatTable); the destination typed as a /loc line; the line by
DirectBroadcast (plain text, not "the Door tells you"); a door already written left in its file with its sets taken out
when the way on changes.
"""
from ..weenie.identity import camel
from . import draft as D
from . import model as M
from . import templates as tm

USE = tm._CAT["Use"]                          # 7
TELEPORT = tm._ET["TeleportTarget"]           # 99
DIRECT = tm._ET["DirectBroadcast"]            # 10
HEARS = 200                                   # as the ender's (`fightends.HEARS`)
SHUT_LINE = "The way is shut."
LOOK_DIDS = tuple(tm._PD[n] for n in ("Setup", "SoundTable", "PhysicsEffectTable", "Icon"))     # 1, 3, 22, 8
DROP_DIDS = (tm._PD["MotionTable"], tm._PD["CombatTable"])                                      # 2, 4
INTS = [("ItemType", 16), ("ItemsCapacity", -1), ("ContainersCapacity", -1), ("ItemUseable", 32)]
BOOLS = [("Stuck", True), ("Attackable", False), ("AiImmobile", True), ("NpcLooksLikeObject", True)]

# what the screen says
WORDS = "a door that stands there, clicked through after the end"
DEST_LABEL, DEST_TIP = "goes to", "Where the door sends a player: a /loc line, e.g. 0x01D90108 [55.0 -30.0 0.005] 1 0 0 0"
SHUT_LABEL = "when shut it says"
LINE = ("A door you place yourself, with the look of {look}, stands there from the start: clicked before {what} it says "
        "\"{shut}\" to that player only; after, it sends each player who clicks it to {dest}. A reset shuts it again; "
        "with none, it stays open until its landblock unloads. Give {mark} no quest row: with one, ACE would read it as "
        "never open.")
PLACE = ("To place: {door} in the Landblock editor, on the fight's landblock (To place lists it): nothing makes it, and "
         "it hears the end from up to 200 m.")
NEED_DOOR = "The door's look is taken from a Door weenie: choose one (a placeholder has no look)."
NEED_DEST = "Give where the door goes: a /loc line (a cell and seven numbers, the cell not 0)."
CREDIT_LINE = "Each player who goes through the door is stamped {quest}, just before the teleport."
HEAD = "{name} lets players through"


def names(name):
    s = camel(str(name or "").strip())
    return {"door": f"{str(name or '').strip()} Way On Door", "mark": f"{s}WayOpen"}


def dest_of(text):
    """The destination's columns from a /loc line, or None (a cell of 0, relative to the door, is not taken)."""
    from ..weenie.locparse import parse_one
    got = parse_one(str(text or ""))
    return got if got and got["obj_Cell_Id"] > 0 else None


def dest_words(text):
    from ..weenie.locparse import describe
    got = dest_of(text)
    return describe(got) if got else "where it is told"


def look_of(w):
    """(name, {did: value}) of the door a look is taken from; ValueError when it is no Door weenie."""
    if w is None or w.type != tm.DOOR:
        raise ValueError(NEED_DOOR)
    dids = {k: D.get_prop(w, D.DID, k) for k in LOOK_DIDS}
    return w.name or "Door", {k: v for k, v in dids.items() if v is not None}


def _put_look(w, name, dids):
    w.tables[D.DID] = [r for r in w.rows(D.DID) if r.get("type") not in LOOK_DIDS + DROP_DIDS]
    for k, v in sorted(dids.items()):
        D.set_prop(w, D.DID, k, v)
    D.set_prop(w, D.STRING, tm._PS["Name"], name)


def _sets(w, mark, done, reset, dest, shut):
    """The door's sets (module docstring), written afresh: its own sets of these kinds taken out first."""
    mine = {(tm.RECEIVE, M.signal_key(done)), (tm.RECEIVE, M.signal_key(reset)), (USE, None),
            (tm.QUEST_SUCCESS, M.signal_key(mark)), (tm.QUEST_FAILURE, M.signal_key(mark))}

    def ours(es):
        c, q = es.fields.get("category"), es.fields.get("quest")
        return (c, None) in mine if c == USE else (c, M.signal_key(q or "")) in mine
    w.emotes = [es for es in w.emotes if not ours(es)]
    tm._set(w, tm.RECEIVE, done, [D.action(0, tm.STAMP_MY, message=mark)])
    tm._set(w, tm.RECEIVE, reset, [D.action(0, tm.ERASE_MY, message=mark)])
    tm._set(w, USE, None, [D.action(0, tm.INQ_MY, message=mark)])
    tm._set(w, tm.QUEST_SUCCESS, mark, [D.action(0, TELEPORT, **dest)])
    tm._set(w, tm.QUEST_FAILURE, mark, [D.action(0, DIRECT, message=str(shut or "").strip() or SHUT_LINE)])


def make(d, name, look, dest, shut, done, reset):
    """The door (module docstring): a new Creature nothing makes. `look` from `look_of`; `dest` from `dest_of`."""
    n = names(name)
    w = tm._creature(d, n["door"], INTS, BOOLS, tm._BOTH_FLOATS, tm.CHECKER_SKILLS, tm.CHECKER_BODY, False)
    D.set_prop(w, D.INT, M.HEAR, 1)
    D.set_prop(w, D.INT, M.HEAR_RADIUS, HEARS)
    _put_look(w, *look)
    _sets(w, n["mark"], done, reset, dest, shut)
    d._applied = None
    return w


def change(d, wcid, name, look, dest, shut, done, reset):
    """The door already made, its look (when `look` is given), destination and line put as asked, in place."""
    w = d.weenie(int(wcid))
    if look is not None:
        _put_look(w, *look)
    _sets(w, names(name)["mark"], done, reset, dest, shut)
    d._applied = None


def silence(d, wcid, name, done, reset):
    """A door already written, no longer the way on: its sets taken out, so it lets no one through; its file stays."""
    w = d.weenie(int(wcid))
    mark = names(name)["mark"]
    keys = {M.signal_key(done), M.signal_key(reset), M.signal_key(mark)}
    w.emotes = [es for es in w.emotes
                if not (es.fields.get("category") == USE
                        or (es.fields.get("category") in (tm.RECEIVE, tm.QUEST_SUCCESS, tm.QUEST_FAILURE)
                            and M.signal_key(es.fields.get("quest") or "") in keys))]
    d._applied = None


def stamp_in(w, mark, act):
    """Credit at the way on: the stamp put first in the QuestSuccess set, before the teleport."""
    for es in D.sets_for(w, tm.QUEST_SUCCESS, mark):
        es.actions = [dict(a, order=i) for i, a in enumerate([act] + list(es.actions))]
