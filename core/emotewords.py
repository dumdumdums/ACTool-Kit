"""Plain words for a weenie's emotes: every trigger, every action with the values it
reads, every branch of a test. No Qt. The words the advanced emote editor shows
(`core/emotetree.py`); "words on screen are written for someone who
has never seen ACE's SQL" (CLAUDE.md, the goal of the program).

**Read in ACE, not guessed.** Each of ACE's 124 emote types (122 numbers: Invalid and
InvalidVendor are both 0) is one `case` of `EmoteManager.ExecuteEmote`'s switch
(ACEmulator/ACE @ aadedb3, `Source/ACE.Server/WorldObjects/Managers/
EmoteManager.cs`, the lines for each in `LINES`), and `READS` is the columns that case
reads, from its code - not from EmoteScript's argument list (`_emotefields.DEFAULT_FIELDS`),
which differs where ACE does: AddContract and RemoveContract read Stat (:103-108,
:1098-1102), not an amount; AwardNoShareXP and AwardXP read Amount64 and fall back to
Amount (:142-147, :170-184); AwardLuminance and SpendLuminance fall back to HeroXP64
(:135-140, :1246-1250); Motion, ForceMotion, PhysScript, Say, Move, MoveHome and MoveToPos
read Extent (:871-1067, :1087-1090, :1117-1130); TeleportTarget, MoveToPos and
SetSanctuaryPosition read a cell, an origin and a rotation (:1043-1067, :1235-1239,
:1344-1369). Every action waits its own Delay first (`Enqueue`, :1622-1636), so Delay is
read by all. A screen shows one box a value (`shown`): where a case reads one column, else
another (`a ?? b`), the two are one box (`FOLDS`), written to the one ACE reads (`fold_write`).
Where a column's meaning is not clear from ACE (CreateTreasure's two kinds
are cast to `TreasureItemCategory` and `TreasureItemType`, enums the toolkit does not
have) the words say what the row holds, not a guess.

**Who an action needs** (`NEEDS`): most actions that reward or speak test
`player != null` (the target is a player) and do nothing otherwise; the stat tests need
a target object or creature (:434-826); ForceMotion plays on the target with no test at
all (:871-876). A trigger that runs with no target (a heartbeat, :1903-1914; the moment
it is made, :1933-1936) runs them for nobody (`core.emotetree` says so, and refuses to add
one there). `NOOP` is the types whose case does nothing anywhere (their code commented
out or empty: SetEyeTexture and its sisters :1144-1203, SetAltRacialSkills :1132-1133,
TeleportSelf :1338-1342, Invalid :839-840). `SELF_CREATURE` is the types that act only when
the weenie itself is a Creature (`creature != null`): Move, MoveHome, MoveToPos, Turn,
TurnToTarget, KillSelf (:842-846, :977-1067, :1403-1422), and CastSpell, which calls
the creature's casting motions with no test and fails on anything else (:193-221).

**Triggers** (`trigger_words`): each category's words come from the code that runs it
(`EmoteManager.cs:1903-2073` and its callers): Use when clicked (`WorldObject_Use.cs:
116-122`), Give and Refuse when an item is handed over (`Player_Inventory.cs:3435-3467`,
`WorldObject.cs:265-284`; Refuse is looked for first and the item is handed back), HearChat
for chat said near it (`Player.cs:855-865`), ReceiveTalkDirect for a tell sent to it
(`GameActionTalkDirect.cs:50`), WoundedTaunt by health as a fraction (`Health.Percent`,
`CreatureVital.cs:178`), Vendor by the shop line (`Vendor.cs:284-318, 357`; the
Heartbeat kind runs beside each of the others, `EmoteManager.cs:1763-1770`), and the
weenie's own quest (PropertyString 33) when picked up, opened or passed through
(`Player_Inventory.cs:1094-1095, 1629-1630`, `Chest.cs:147-160`, `Portal.cs:260-264`).

**Branches** (`branch_words`): what makes each test take each branch, from its own case:
InqQuest's success is "done, and not ready to be done again" (`HasQuest && !CanSolve`,
:620-636; `QuestManager.cs:93-102, 266-277`), UpdateQuest's success "stamped now"
(:1461-1489), InqQuestSolves counts solves between min and max (`QuestManager.cs:507-523`),
the bits tests AND the bits (`QuestManager.cs:636-664`), a stat test's TestNoQuality runs
only when the stat is missing and such a set exists (:440-443), InqYesNo's answer comes back
through `Confirmation.cs:222`, InqFellowNum and the fellow quests' "no fellowship" sets
(:483-517, :1430-1459).
"""
from .counting import counted
from .enums._generated import ENUMS
from .weenie.csfmt import enum_get_name

TYPES = ENUMS["EmoteType"]
CATEGORIES = ENUMS["EmoteCategory"]
TYPE_NAME = {}
for _n, _v in TYPES.items():
    TYPE_NAME.setdefault(_v, _n)            # 0 is Invalid (declared first), as ACE's GetName
CATEGORY_NAME = {v: k for k, v in CATEGORIES.items()}
_PS = ENUMS["PropertyString"]
QUEST_STRING = _PS["Quest"]                 # 33: the weenie's own quest, OnQuest's (EmoteManager.cs:2019-2042)

PLAYER, TARGET, CREATURE = "player", "target", "creature"

# each type's case in EmoteManager.ExecuteEmote (aadedb3)
LINES = {
    'Act': '75-79', 'Activate': '81-94', 'AddCharacterTitle': '96-101', 'AddContract': '103-108',
    'AdminSpam': '110-115', 'AwardLevelProportionalSkillXP': '117-124', 'AwardLevelProportionalXP': '126-133',
    'AwardLuminance': '135-140', 'AwardNoShareXP': '142-147', 'AwardSkillPoints': '149-153',
    'AwardSkillXP': '155-162', 'AwardTrainingCredits': '164-168', 'AwardXP': '170-184', 'BLog': '186-191',
    'CastSpell': '193-221', 'CastSpellInstant': '223-236', 'CloseMe': '238-246', 'CreateTreasure': '248-287',
    'DecrementIntStat': '288-301', 'DecrementMyQuest': '303-311', 'DecrementQuest': '303-311',
    'DeleteSelf': '313-324', 'DirectBroadcast': '326-333', 'Enlightenment': '335-342', 'EraseMyQuest': '344-352',
    'EraseQuest': '344-352', 'FellowBroadcast': '354-367', 'Generate': '369-373', 'Give': '375-396',
    'Goto': '397-404', 'IncrementIntStat': '405-417', 'IncrementMyQuest': '419-427', 'IncrementQuest': '419-427',
    'InflictVitaePenalty': '429-432', 'InqAttributeStat': '434-451', 'InqBoolStat': '453-470',
    'InqContractsFull': '472-475', 'InqEvent': '477-481', 'InqFellowNum': '483-498', 'InqFellowQuest': '500-517',
    'InqFloatStat': '519-534', 'InqInt64Stat': '536-551', 'InqIntStat': '553-568',
    'InqNumCharacterTitles': '570-578', 'InqOwnsItems': '580-594', 'InqPackSpace': '596-618',
    'InqMyQuest': '620-636', 'InqQuest': '620-636', 'InqMyQuestBitsOff': '638-650', 'InqQuestBitsOff': '638-650',
    'InqMyQuestBitsOn': '652-664', 'InqQuestBitsOn': '652-664', 'InqMyQuestSolves': '666-677',
    'InqQuestSolves': '666-677', 'InqRawAttributeStat': '679-696', 'InqRawSecondaryAttributeStat': '698-715',
    'InqRawSkillStat': '717-734', 'InqSecondaryAttributeStat': '736-753', 'InqSkillSpecialized': '755-772',
    'InqSkillStat': '774-791', 'InqSkillTrained': '793-810', 'InqStringStat': '812-826', 'InqYesNo': '828-837',
    'Invalid': '839-840', 'InvalidVendor': '839-840', 'KillSelf': '842-846', 'LocalBroadcast': '848-852',
    'LocalSignal': '854-861', 'LockFellow': '863-870', 'ForceMotion': '871-878', 'Motion': '879-976',
    'Move': '977-1009', 'MoveHome': '1011-1041', 'MoveToPos': '1043-1067', 'OpenMe': '1069-1076',
    'PetCastSpellOnOwner': '1078-1085', 'PhysScript': '1087-1090', 'PopUp': '1092-1096',
    'RemoveContract': '1098-1102', 'RemoveVitaePenalty': '1104-1109', 'ResetHomePosition': '1111-1115',
    'Say': '1117-1130', 'SetAltRacialSkills': '1132-1133', 'SetBoolStat': '1135-1142', 'SetEyePalette': '1144-1147',
    'SetEyeTexture': '1149-1152', 'SetFloatStat': '1154-1161', 'SetHeadObject': '1163-1166',
    'SetHeadPalette': '1168-1169', 'SetInt64Stat': '1171-1178', 'SetIntStat': '1180-1187',
    'SetMouthPalette': '1189-1190', 'SetMouthTexture': '1192-1195', 'SetNosePalette': '1197-1198',
    'SetNoseTexture': '1200-1203', 'SetMyQuestBitsOff': '1205-1213', 'SetQuestBitsOff': '1205-1213',
    'SetMyQuestBitsOn': '1215-1223', 'SetQuestBitsOn': '1215-1223', 'SetMyQuestCompletions': '1225-1233',
    'SetQuestCompletions': '1225-1233', 'SetSanctuaryPosition': '1235-1239', 'Sound': '1241-1244',
    'SpendLuminance': '1246-1250', 'StampFellowQuest': '1252-1263', 'StampMyQuest': '1265-1279',
    'StampQuest': '1265-1279', 'StartBarber': '1281-1285', 'StartEvent': '1287-1290', 'StopEvent': '1292-1295',
    'TakeItems': '1297-1330', 'TeachSpell': '1332-1336', 'TeleportSelf': '1338-1342',
    'TeleportTarget': '1344-1369', 'Tell': '1371-1378', 'TellFellow': '1380-1392', 'TextDirect': '1394-1401',
    'Turn': '1403-1415', 'TurnToTarget': '1417-1422', 'UntrainSkill': '1424-1428',
    'UpdateFellowQuest': '1430-1459', 'UpdateMyQuest': '1461-1489', 'UpdateQuest': '1461-1489',
    'WorldBroadcast': '1491-1499',
}

_POS = ("obj_Cell_Id", "origin_X", "origin_Y", "origin_Z", "angles_W", "angles_X", "angles_Y", "angles_Z")
_ORIGIN = ("origin_X", "origin_Y", "origin_Z", "angles_W", "angles_X", "angles_Y", "angles_Z")
_ANGLES = ("angles_W", "angles_X", "angles_Y", "angles_Z")
_MSG = ("message",)
_ITEM = ("weenie_Class_Id", "stack_Size")

# the columns each case reads, besides Delay (read for every action, :1622-1636)
READS = {
    'Act': _MSG, 'Activate': (), 'AddCharacterTitle': ("amount",), 'AddContract': ("stat",), 'AdminSpam': _MSG,
    'AwardLevelProportionalSkillXP': ("stat", "percent", "min_64", "min", "max_64", "max"),
    'AwardLevelProportionalXP': ("percent", "min_64", "min", "max_64", "max"),
    'AwardLuminance': ("amount_64", "hero_X_P_64"), 'AwardNoShareXP': ("amount_64", "amount"),
    'AwardSkillPoints': ("stat", "amount"), 'AwardSkillXP': ("stat", "amount"), 'AwardTrainingCredits': ("amount",),
    'AwardXP': ("amount_64", "amount"), 'BLog': _MSG, 'CastSpell': ("spell_Id",), 'CastSpellInstant': ("spell_Id",),
    'CloseMe': (), 'CreateTreasure': ("wealth_Rating", "treasure_Type", "treasure_Class"),
    'DecrementIntStat': ("stat", "amount"), 'DecrementMyQuest': ("message", "amount"),
    'DecrementQuest': ("message", "amount"), 'DeleteSelf': (), 'DirectBroadcast': _MSG, 'Enlightenment': (),
    'EraseMyQuest': _MSG, 'EraseQuest': _MSG, 'FellowBroadcast': _MSG, 'Generate': (),
    'Give': ("weenie_Class_Id", "stack_Size", "palette", "shade"), 'Goto': _MSG,
    'IncrementIntStat': ("stat", "amount"), 'IncrementMyQuest': ("message", "amount"),
    'IncrementQuest': ("message", "amount"), 'InflictVitaePenalty': ("amount",),
    'InqAttributeStat': ("stat", "min", "max", "message"), 'InqBoolStat': ("stat", "message"),
    'InqContractsFull': _MSG, 'InqEvent': _MSG, 'InqFellowNum': ("min", "max", "message"), 'InqFellowQuest': _MSG,
    'InqFloatStat': ("stat", "min_Dbl", "max_Dbl", "message"), 'InqInt64Stat': ("stat", "min_64", "max_64", "message"),
    'InqIntStat': ("stat", "min", "max", "message"), 'InqNumCharacterTitles': ("min", "max", "message"),
    'InqOwnsItems': ("weenie_Class_Id", "stack_Size", "message"), 'InqPackSpace': ("amount", "message"),
    'InqMyQuest': _MSG, 'InqQuest': _MSG, 'InqMyQuestBitsOff': ("message", "amount"),
    'InqQuestBitsOff': ("message", "amount"), 'InqMyQuestBitsOn': ("message", "amount"),
    'InqQuestBitsOn': ("message", "amount"), 'InqMyQuestSolves': ("message", "min", "max"),
    'InqQuestSolves': ("message", "min", "max"), 'InqRawAttributeStat': ("stat", "min", "max", "message"),
    'InqRawSecondaryAttributeStat': ("stat", "min", "max", "message"),
    'InqRawSkillStat': ("stat", "min", "max", "message"),
    'InqSecondaryAttributeStat': ("stat", "min", "max", "message"), 'InqSkillSpecialized': ("stat", "message"),
    'InqSkillStat': ("stat", "min", "max", "message"), 'InqSkillTrained': ("stat", "message"),
    'InqStringStat': ("stat", "test_String", "message"), 'InqYesNo': ("message", "test_String"),
    'Invalid': (), 'InvalidVendor': (), 'KillSelf': (), 'LocalBroadcast': _MSG, 'LocalSignal': _MSG,
    'LockFellow': (), 'ForceMotion': ("motion", "extent"), 'Motion': ("motion", "extent"),
    'Move': _ORIGIN + ("extent",), 'MoveHome': ("extent",), 'MoveToPos': _POS + ("extent",), 'OpenMe': (),
    'PetCastSpellOnOwner': ("spell_Id",), 'PhysScript': ("p_Script", "extent"), 'PopUp': _MSG,
    'RemoveContract': ("stat",), 'RemoveVitaePenalty': (), 'ResetHomePosition': (), 'Say': ("message", "extent"),
    'SetAltRacialSkills': (), 'SetBoolStat': ("stat", "amount"), 'SetEyePalette': (), 'SetEyeTexture': (),
    'SetFloatStat': ("stat", "percent"), 'SetHeadObject': (), 'SetHeadPalette': (),
    'SetInt64Stat': ("stat", "amount_64"), 'SetIntStat': ("stat", "amount"), 'SetMouthPalette': (),
    'SetMouthTexture': (), 'SetNosePalette': (), 'SetNoseTexture': (), 'SetMyQuestBitsOff': ("message", "amount"),
    'SetQuestBitsOff': ("message", "amount"), 'SetMyQuestBitsOn': ("message", "amount"),
    'SetQuestBitsOn': ("message", "amount"), 'SetMyQuestCompletions': ("message", "amount"),
    'SetQuestCompletions': ("message", "amount"), 'SetSanctuaryPosition': _POS, 'Sound': ("sound",),
    'SpendLuminance': ("amount_64", "hero_X_P_64"), 'StampFellowQuest': _MSG, 'StampMyQuest': _MSG,
    'StampQuest': _MSG, 'StartBarber': (), 'StartEvent': _MSG, 'StopEvent': _MSG, 'TakeItems': _ITEM,
    'TeachSpell': ("spell_Id",), 'TeleportSelf': (), 'TeleportTarget': _POS, 'Tell': _MSG, 'TellFellow': _MSG,
    'TextDirect': _MSG, 'Turn': _ANGLES, 'TurnToTarget': (), 'UntrainSkill': ("stat",), 'UpdateFellowQuest': _MSG,
    'UpdateMyQuest': _MSG, 'UpdateQuest': _MSG, 'WorldBroadcast': _MSG,
}

NEEDS = {}
for _n in ("AddCharacterTitle", "AddContract", "AwardLevelProportionalSkillXP", "AwardLevelProportionalXP",
           "AwardLuminance", "AwardNoShareXP", "AwardSkillPoints", "AwardSkillXP", "AwardTrainingCredits", "AwardXP",
           "CreateTreasure", "DirectBroadcast", "Enlightenment", "FellowBroadcast", "Give", "InflictVitaePenalty",
           "InqFellowQuest", "InqNumCharacterTitles", "InqOwnsItems", "InqPackSpace", "InqYesNo", "LockFellow",
           "PopUp", "RemoveContract", "RemoveVitaePenalty", "SetBoolStat", "SetFloatStat", "SetInt64Stat",
           "SetIntStat", "SetSanctuaryPosition", "SpendLuminance", "StampFellowQuest", "StartBarber", "TakeItems",
           "TeachSpell", "TeleportTarget", "Tell", "TellFellow", "TextDirect", "UntrainSkill", "UpdateFellowQuest"):
    NEEDS[_n] = PLAYER
for _n in ("DecrementIntStat", "IncrementIntStat", "InqBoolStat", "InqFloatStat", "InqInt64Stat", "InqIntStat",
           "InqStringStat", "ForceMotion"):
    NEEDS[_n] = TARGET
for _n in ("InqAttributeStat", "InqRawAttributeStat", "InqRawSecondaryAttributeStat", "InqRawSkillStat",
           "InqSecondaryAttributeStat", "InqSkillSpecialized", "InqSkillStat", "InqSkillTrained", "TurnToTarget"):
    NEEDS[_n] = CREATURE
NOOP = frozenset(("Invalid", "InvalidVendor", "SetAltRacialSkills", "SetEyePalette", "SetEyeTexture",
                  "SetHeadObject", "SetHeadPalette", "SetMouthPalette", "SetMouthTexture", "SetNosePalette",
                  "SetNoseTexture", "TeleportSelf"))
SELF_CREATURE = frozenset(("Move", "MoveHome", "MoveToPos", "Turn", "TurnToTarget", "KillSelf", "CastSpell"))
NEED_WORDS = {PLAYER: "a player", TARGET: "someone to act on", CREATURE: "a creature to act on"}

# each category: where ACE runs it, and whether that call passes a target (who it runs for)
ROOT_LINES = {
    "Refuse": "WorldObject.cs:265-273, Player_Inventory.cs:3461-3467", "Vendor": "EmoteManager.cs:1763-1770",
    "Death": "EmoteManager.cs:1998-2008", "Portal": "EmoteManager.cs:1921-1926, Portal.cs:287",
    "HeartBeat": "EmoteManager.cs:1903-1914", "Give": "WorldObject.cs:275-281, Player_Inventory.cs:3439-3459",
    "Use": "EmoteManager.cs:1916-1919, WorldObject_Use.cs:116-122",
    "Activation": "EmoteManager.cs:1928-1931, WorldObject_Use.cs:167-171",
    "Generation": "EmoteManager.cs:1933-1936, WorldObject.cs:715", "PickUp": "EmoteManager.cs:1948-1951",
    "Drop": "EmoteManager.cs:1953-1956", "Taunt": "EmoteManager.cs:1977-1981, Monster_Combat.cs:266",
    "WoundedTaunt": "EmoteManager.cs:1983-1986, 1540-1544", "KillTaunt": "EmoteManager.cs:2010-2016, Player_Death.cs:45",
    "NewEnemy": "EmoteManager.cs:1966-1973", "Scream": "EmoteManager.cs:1958-1965, Monster_Awareness.cs:34",
    "Homesick": "EmoteManager.cs:2060-2066, Monster_Navigation.cs:498",
    "ReceiveCritical": "EmoteManager.cs:1988-1991, Player_Combat.cs:184-185",
    "ResistSpell": "EmoteManager.cs:1993-1996, WorldObject_Magic.cs:209-210",
    "HearChat": "EmoteManager.cs:2068-2074, Player.cs:855-865", "Wield": "EmoteManager.cs:1938-1941",
    "UnWield": "EmoteManager.cs:1943-1946", "ReceiveLocalSignal": "EmoteManager.cs:2052-2058, Landblock.cs:996",
    "ReceiveTalkDirect": "EmoteManager.cs:2044-2050, GameActionTalkDirect.cs:50",
}
TARGETLESS = frozenset(("HeartBeat", "Generation"))     # ExecuteEmoteSet with no target (:1913, :1935)

_TRIGGER = {
    "Refuse": "When offered {item}, which it looks at and hands back",
    "Death": "When it dies (for the one who dealt the last blow)",
    "Portal": "When a player comes through it",
    "Give": "When given {item}, which it keeps",
    "Use": "When clicked",
    "Activation": "When activated (by a lever, a switch or another object)",
    "Generation": "When it is made",
    "PickUp": "When picked up",
    "Drop": "When dropped",
    "Taunt": "After it attacks",
    "KillTaunt": "When it kills a player",
    "NewEnemy": "When it turns on a new enemy",
    "Scream": "When it wakes to an enemy",
    "Homesick": "When it has strayed too far and turns for home",
    "ReceiveCritical": "When a player lands a critical hit on it",
    "ResistSpell": "When it resists a spell",
    "Wield": "When wielded",
    "UnWield": "When taken off (unwielded)",
}
_VENDOR = {1: "When its shop is opened", 2: "When its shop is closed", 3: "When a player sells it something",
           4: "When a player buys something from it",
           5: "With every shop line (opened, closed, bought or sold), beside that line's own"}
# what each category is, in one line, for a menu of triggers or of branches
CATEGORY_WORDS = {
    "Invalid": "Never runs (category 0)", "Refuse": "When offered an item it hands back",
    "Vendor": "A shop's line", "Death": "When it dies", "Portal": "When a player comes through it",
    "HeartBeat": "Every heartbeat, while no enemy has its attention", "Give": "When given an item it keeps",
    "Use": "When clicked", "Activation": "When activated", "Generation": "When it is made",
    "PickUp": "When picked up", "Drop": "When dropped",
    "QuestSuccess": "A quest test's success", "QuestFailure": "A quest test's failure",
    "Taunt": "After it attacks", "WoundedTaunt": "When hurt, within a band of health",
    "KillTaunt": "When it kills a player", "NewEnemy": "When it turns on a new enemy",
    "Scream": "When it wakes to an enemy", "Homesick": "When it turns for home",
    "ReceiveCritical": "When a critical hit lands on it", "ResistSpell": "When it resists a spell",
    "TestSuccess": "A test's success", "TestFailure": "A test's failure",
    "HearChat": "When a player near it says something", "Wield": "When wielded", "UnWield": "When unwielded",
    "EventSuccess": "An event test's success (the event is running)",
    "EventFailure": "An event test's failure (the event is not running)",
    "TestNoQuality": "A stat test, when the player has no such stat",
    "QuestNoFellow": "A fellowship quest test, when the player has no fellowship",
    "TestNoFellow": "A fellowship-size test, when the player has no fellowship",
    "GotoSet": "Where a Goto leads", "NumFellowsSuccess": "A fellowship-size test's success",
    "NumFellowsFailure": "A fellowship-size test's failure",
    "NumCharacterTitlesSuccess": "A title-count test's success",
    "NumCharacterTitlesFailure": "A title-count test's failure",
    "ReceiveLocalSignal": "When it hears a signal", "ReceiveTalkDirect": "When a player sends it a tell",
}


class Names:
    """What a number is called: `weenies` {WCID: name} and `spells` {id: name} (the
    shipped index, `core.weenie.comments.Lookups`), and a quest's row from Base ACE's
    library or a project (`quests` {folded name: questevent.Quest}, or `lib` to read one
    when first asked). Every lookup answers None for what it does not know."""

    def __init__(self, weenies=None, spells=None, quests=None, lib=None):
        self.weenies = weenies or {}
        self.spells = spells or {}
        self.quests = dict(quests or {})
        self.lib = lib
        self._asked = set()

    @classmethod
    def of(cls, lookups=None, lib=None, quests=None):
        """From a `Lookups` (or None for no names)."""
        if lookups is None:
            return cls(quests=quests, lib=lib)
        return cls(getattr(lookups, "weenie_names", {}), getattr(lookups, "spell_names", {}), quests, lib)

    def weenie(self, wcid):
        try:
            return self.weenies.get(int(wcid))
        except (TypeError, ValueError):
            return None

    def spell(self, sid):
        try:
            return self.spells.get(int(sid))
        except (TypeError, ValueError):
            return None

    def quest(self, name):
        """The quest row for a name (before any "@", case ignored), or None."""
        if not name:
            return None
        key = str(name).split("@", 1)[0].casefold()
        if key in self.quests:
            return self.quests[key]
        if self.lib is not None and key not in self._asked:
            self._asked.add(key)
            from . import questevent as qe
            try:
                data = self.lib.data("quests", str(name).split("@", 1)[0])
                if data is not None:
                    q = qe.read_quest(data.decode("utf-8-sig"))
                    self.quests[key] = q
                    return q
            except Exception:                    # noqa: BLE001 - a quest it cannot read is one it does not know
                return None
        return self.quests.get(key)


NO_NAMES = Names()


# ---- small words ------------------------------------------------------------------

def _num(v):
    if v is None:
        return "none"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:g}"
    try:
        return f"{int(v):,}"
    except (TypeError, ValueError):
        return str(v)


def _enum(enum, v):
    if v is None:
        return "none"
    n = enum_get_name(enum, v)
    return n if n is not None else _num(v)


def item(names, wcid):
    """"Pyreal (273)"; "WCID 0 (none chosen)"; "WCID 99999999 (not a known weenie)" (only
    when names were given: with none, "WCID 273")."""
    if wcid is None:
        return "no item"
    try:
        w = int(wcid)
    except (TypeError, ValueError):
        return str(wcid)
    if w == 0:
        return "WCID 0 (none chosen)"
    names = names or NO_NAMES
    n = names.weenie(w)
    if n:
        return f"{n} ({w})"
    return f"WCID {w} (not a known weenie)" if names.weenies else f"WCID {w}"


def spell(names, sid):
    if sid is None:
        return "no spell"
    n = (names or NO_NAMES).spell(sid)
    return f"{n} ({sid})" if n else f"spell {sid}"


def quoted(text):
    return "“" + ("" if text is None else str(text)) + "”"


def quest(name):
    return "the quest " + quoted(name) if name is not None else "a quest with no name"


def _range(lo, hi, unit=""):
    if lo is None and hi is None:
        return "any value"
    if lo is None:
        return f"at most {_num(hi)}{unit}"
    if hi is None:
        return f"at least {_num(lo)}{unit}"
    if lo == hi:
        return f"exactly {_num(lo)}{unit}"
    return f"{_num(lo)} to {_num(hi)}{unit}"


def _stat(enum, v):
    return _enum(enum, v)


def _pos(a, rel_cell=False):
    cell = a.get("obj_Cell_Id")
    xyz = " ".join(_num(a.get(c)) for c in ("origin_X", "origin_Y", "origin_Z"))
    if rel_cell and not cell:
        return f"[{xyz}] from where the NPC stands"
    return f"0x{int(cell or 0):08X} [{xyz}]"


def _secs(d):
    return f"{float(d):g} s"


def _limit(a, lo64, lo, hi64, hi):
    low = a.get(lo64) if a.get(lo64) is not None else a.get(lo)
    high = a.get(hi64) if a.get(hi64) is not None else a.get(hi)
    bits = []
    if low:
        bits.append(f"at least {_num(low)}")
    if high:
        bits.append(f"at most {_num(high)}")
    return f" ({', '.join(bits)})" if bits else ""


def _amount64(a, first="amount_64", then="amount"):
    v = a.get(first)
    return v if v is not None else (a.get(then) or 0)


def _motion(v):
    return _enum("MotionCommand", v)


# ---- an action in words -------------------------------------------------------------

def _words(t, a, n, fields):
    """The words of action `a` of type name `t` (without its delay)."""
    m = a.get("message")
    g = a.get
    if t in ("Invalid", "InvalidVendor"):
        return "Does nothing (type 0)"
    if t == "Act":
        return f"Shows everyone near a line: {quoted(m)}"
    if t == "Activate":
        return "Activates what it is linked to (its ActivationTarget, else its generator)"
    if t == "AddCharacterTitle":
        return f"Gives the player the title {_enum('CharacterTitle', g('amount'))} ({_num(g('amount'))})"
    if t == "AddContract":
        return f"Gives the player the contract {_enum('ContractId', g('stat'))} ({_num(g('stat'))})"
    if t == "AdminSpam":
        return f"Says on the admin channel: {quoted(m)}"
    if t == "AwardLevelProportionalSkillXP":
        return (f"Skill XP in {_enum('Skill', g('stat'))}: {float(g('percent') or 0) * 100:g}% of the player's next "
                f"rank" + _limit(a, "min_64", "min", "max_64", "max"))
    if t == "AwardLevelProportionalXP":
        return (f"XP: {float(g('percent') or 0) * 100:g}% of what the player's next level takes, shared with the "
                f"allegiance" + _limit(a, "min_64", "min", "max_64", "max"))
    if t == "AwardLuminance":
        return f"Luminance to the player: {_num(_amount64(a, 'amount_64', 'hero_X_P_64'))}"
    if t == "AwardNoShareXP":
        return f"XP to that player alone: {_num(_amount64(a))}"
    if t == "AwardSkillPoints":
        return f"{counted(_num(g('amount')), 'skill rank')} in {_enum('Skill', g('stat'))}"
    if t == "AwardSkillXP":
        return f"Skill XP in {_enum('Skill', g('stat'))}: {_num(g('amount'))}"
    if t == "AwardTrainingCredits":
        return f"{counted(_num(g('amount') or 0), 'skill credit')} to the player"
    if t == "AwardXP":
        v = _amount64(a)
        if isinstance(v, (int, float)) and v < 0:
            return f"Takes {_num(-v)} unspent XP from the player"
        return f"XP, shared with the fellowship: {_num(v)}"
    if t == "BLog":
        return f"Writes to the server's log: {quoted(m)}"
    if t == "CastSpell":
        return f"Casts {spell(n, g('spell_Id'))}, with its casting motions"
    if t == "CastSpellInstant":
        return f"Casts {spell(n, g('spell_Id'))} at once"
    if t == "CloseMe":
        return "Closes itself (a chest or a door)"
    if t == "CreateTreasure":
        return (f"Gives the player a random item: tier {_num(g('wealth_Rating') or 1)}, kinds "
                f"{_num(g('treasure_Type'))} and {_num(g('treasure_Class'))} (as the row holds them)")
    if t in ("DecrementIntStat", "IncrementIntStat"):
        word = "Lowers" if t.startswith("Decrement") else "Raises"
        return f"{word} {_enum('PropertyInt', g('stat'))} by {_num(g('amount') if g('amount') is not None else 1)}"
    if t in ("DecrementQuest", "DecrementMyQuest", "IncrementQuest", "IncrementMyQuest"):
        word = "Counts down" if "Decrement" in t else "Counts up"
        whose = " (the NPC's own)" if "My" in t else ""
        return f"{word} {quest(m)}{whose} by {_num(g('amount') if g('amount') is not None else 1)}"
    if t == "DeleteSelf":
        return "Removes itself from the world"
    if t == "DirectBroadcast":
        return f"A system message to the player: {quoted(m)}"
    if t == "Enlightenment":
        return "Enlightens the player (if they qualify)"
    if t in ("EraseQuest", "EraseMyQuest"):
        return f"Clears {quest(m)}" + (" (the NPC's own)" if "My" in t else "")
    if t == "FellowBroadcast":
        return f"A system message to the player's fellowship: {quoted(m)}"
    if t == "Generate":
        return "Tells its own generator to make what it makes"
    if t == "Give":
        k = g("stack_Size")
        many = f" x {_num(k)}" if k not in (None, 0, 1) else ""
        return f"Gives {item(n, g('weenie_Class_Id'))}{many}"
    if t == "Goto":
        return f"Goes on to the set {quoted(m)}"
    if t == "InflictVitaePenalty":
        return f"Gives the player vitae: {_num(g('amount') if g('amount') is not None else 5)}%"
    if t in ("InqQuest", "InqMyQuest"):
        return f"Checks {quest(m)}" + (" (the NPC's own)" if "My" in t else "")
    if t in ("InqQuestSolves", "InqMyQuestSolves"):
        return (f"Checks how many times {quest(str(m).split('@', 1)[0] if m else m)} is done: "
                f"{_range(g('min'), g('max'))}" + (" (the NPC's own)" if "My" in t else ""))
    if t in ("InqQuestBitsOn", "InqMyQuestBitsOn", "InqQuestBitsOff", "InqMyQuestBitsOff"):
        on = "on" if t.endswith("On") else "off"
        return f"Checks bits 0x{int(g('amount') or 0):X} of {quest(m)} are all {on}"
    if t == "InqOwnsItems":
        return f"Checks the player has {_num(g('stack_Size') or 1)} x {item(n, g('weenie_Class_Id'))}"
    if t == "InqPackSpace":
        k = int(g("amount") if g("amount") is not None else 1)
        if k > 10000:
            return f"Checks the player has {counted(_num(k - 10000), 'free container slot')}"
        return f"Checks the player has {counted(_num(k), 'free slot')} in the main pack"
    if t == "InqEvent":
        return f"Checks the event {quoted(m)} is running"
    if t == "InqContractsFull":
        return "Checks the player's contract list is full"
    if t == "InqFellowNum":
        return f"Checks the player's fellowship has {_range(g('min'), g('max'))} members"
    if t == "InqFellowQuest":
        return f"Checks the fellowship's {quest(m)}"
    if t == "InqNumCharacterTitles":
        return f"Checks the player has {_range(g('min'), g('max'))} titles"
    if t == "InqBoolStat":
        return f"Checks {_stat('PropertyBool', g('stat'))} is true"
    if t == "InqIntStat":
        return f"Checks {_stat('PropertyInt', g('stat'))} is {_range(g('min'), g('max'))}"
    if t == "InqInt64Stat":
        return f"Checks {_stat('PropertyInt64', g('stat'))} is {_range(g('min_64'), g('max_64'))}"
    if t == "InqFloatStat":
        return f"Checks {_stat('PropertyFloat', g('stat'))} is {_range(g('min_Dbl'), g('max_Dbl'))}"
    if t == "InqStringStat":
        return f"Checks {_stat('PropertyString', g('stat'))} reads {quoted(g('test_String'))}"
    if t in ("InqAttributeStat", "InqRawAttributeStat"):
        base = " (base)" if "Raw" in t else ""
        return f"Checks {_stat('PropertyAttribute', g('stat'))}{base} is {_range(g('min'), g('max'))}"
    if t in ("InqSecondaryAttributeStat", "InqRawSecondaryAttributeStat"):
        base = " (base)" if "Raw" in t else ""
        return f"Checks {_stat('PropertyAttribute2nd', g('stat'))}{base} is {_range(g('min'), g('max'))}"
    if t in ("InqSkillStat", "InqRawSkillStat"):
        base = " (base)" if "Raw" in t else ""
        return f"Checks {_stat('Skill', g('stat'))}{base} is {_range(g('min'), g('max'))}"
    if t == "InqSkillTrained":
        return f"Checks {_stat('Skill', g('stat'))} is trained or specialized"
    if t == "InqSkillSpecialized":
        return f"Checks {_stat('Skill', g('stat'))} is specialized"
    if t == "InqYesNo":
        return f"Asks the player yes or no: {quoted(g('test_String'))}"
    if t == "KillSelf":
        return "Kills itself"
    if t == "LocalBroadcast":
        return f"A system message to everyone near: {quoted(m)}"
    if t == "LocalSignal":
        return f"Sends the signal {quoted(m)} to everything near"
    if t == "LockFellow":
        return "Locks the player's fellowship"
    if t == "ForceMotion":
        return f"The player plays the animation {_motion(g('motion'))}"
    if t == "Motion":
        return f"Plays the animation {_motion(g('motion'))}"
    if t == "Move":
        return f"Walks to [{' '.join(_num(g(c)) for c in ('origin_X', 'origin_Y', 'origin_Z'))}] from its home"
    if t == "MoveHome":
        return "Walks back home"
    if t == "MoveToPos":
        return f"Walks to {_pos(a)}"
    if t == "OpenMe":
        return "Opens itself (a chest or a door)"
    if t == "PetCastSpellOnOwner":
        return f"A pet casts {spell(n, g('spell_Id'))} on its owner"
    if t == "PhysScript":
        # the strength is Extent, sent as the float (EmoteManager.cs:1087-1090). Which version it
        # plays needs the weenie's PhysicsEffectTable, which these words are not given: the
        # strength alone is said
        ext = g("extent")
        at = f" at strength {_num(ext)}" if ext not in (None, "") and float(ext) != 1 else ""
        return f"Plays the effect {_enum('PlayScript', g('p_Script'))}{at}"
    if t == "PopUp":
        return f"A pop-up window to the player: {quoted(m)}"
    if t == "RemoveContract":
        return f"Takes away the contract {_enum('ContractId', g('stat'))} ({_num(g('stat'))})"
    if t == "RemoveVitaePenalty":
        return "Takes the player's vitae away"
    if t == "ResetHomePosition":
        return "Makes where it stands its home"
    if t == "Say":
        ext = g("extent")
        far = f" (heard within {_num(ext)} m)" if ext and float(ext) > 0 else ""
        return f"Says aloud: {quoted(m)}{far}"
    if t == "SetBoolStat":
        return f"Sets the player's {_stat('PropertyBool', g('stat'))} to {'false' if not g('amount') else 'true'}"
    if t == "SetFloatStat":
        return f"Sets the player's {_stat('PropertyFloat', g('stat'))} to {_num(g('percent'))}"
    if t == "SetInt64Stat":
        return f"Sets the player's {_stat('PropertyInt64', g('stat'))} to {_num(g('amount_64'))}"
    if t == "SetIntStat":
        return f"Sets the player's {_stat('PropertyInt', g('stat'))} to {_num(g('amount'))}"
    if t in ("SetQuestBitsOn", "SetMyQuestBitsOn", "SetQuestBitsOff", "SetMyQuestBitsOff"):
        on = "on" if t.endswith("On") else "off"
        return f"Turns bits 0x{int(g('amount') or 0):X} of {quest(m)} {on}"
    if t in ("SetQuestCompletions", "SetMyQuestCompletions"):
        return f"Sets the count of {quest(m)} to {_num(g('amount'))}" + (" (the NPC's own)" if "My" in t else "")
    if t == "SetSanctuaryPosition":
        return f"Binds the player's lifestone to {_pos(a)}"
    if t == "Sound":
        return f"Plays the sound {_enum('Sound', g('sound'))}"
    if t == "SpendLuminance":
        return f"Takes {_num(_amount64(a, 'amount_64', 'hero_X_P_64'))} luminance from the player"
    if t == "StampFellowQuest":
        return f"Marks the fellowship's {quest(m)} done"
    if t in ("StampQuest", "StampMyQuest"):
        return f"Marks {quest(m)} done" + (" (the NPC's own)" if "My" in t else "")
    if t == "StartBarber":
        return "Opens the barber window for the player"
    if t == "StartEvent":
        return f"Starts the event {quoted(m)}"
    if t == "StopEvent":
        return f"Stops the event {quoted(m)}"
    if t == "TakeItems":
        k = g("stack_Size")
        if k == -1:
            return f"Takes all the player has of {item(n, g('weenie_Class_Id'))}"
        return f"Takes {_num(k if k is not None else 1)} x {item(n, g('weenie_Class_Id'))}"
    if t == "TeachSpell":
        return f"Teaches the player {spell(n, g('spell_Id'))}"
    if t == "TeleportTarget":
        return f"Sends the player to {_pos(a, rel_cell=True)}"
    if t == "Tell":
        return f"To the player: {quoted(m)}"
    if t == "TellFellow":
        return f"To the player's fellowship: {quoted(m)}"
    if t == "TextDirect":
        return f"A system message to the player: {quoted(m)}"
    if t == "Turn":
        return f"Turns to the heading [{' '.join(_num(g(c)) for c in _ANGLES)}]"
    if t == "TurnToTarget":
        return "Turns to the player"
    if t == "UntrainSkill":
        return f"Untrains the player's {_enum('Skill', g('stat'))}"
    if t in ("UpdateQuest", "UpdateMyQuest", "UpdateFellowQuest"):
        whose = {"UpdateMyQuest": " (the NPC's own)", "UpdateFellowQuest": " of the fellowship"}.get(t, "")
        return f"Marks {quest(m)}{whose} done if it can be done now, and tests that"
    if t == "WorldBroadcast":
        return f"A message to every player in the world: {quoted(m)}"
    if t in NOOP:
        return f"Does nothing ({t}: ACE's code for it is empty)"
    return f"{t} (as the row holds it)"


def type_name(t):
    try:
        return TYPE_NAME.get(int(t), str(t))
    except (TypeError, ValueError):
        return str(t)


def category_name(c):
    try:
        return CATEGORY_NAME.get(int(c), str(c))
    except (TypeError, ValueError):
        return str(c)


def action_words(a, names=None, fields=None):
    """One action in one line, its wait first: "After 2 s: To the player: “Hello”"."""
    t = type_name(a.get("type"))
    w = _words(t, a, names or NO_NAMES, fields or {})
    d = a.get("delay")
    try:
        d = float(d or 0)
    except (TypeError, ValueError):
        d = 0.0
    return f"After {_secs(d)}: {w}" if d else w


def type_words(t):
    """A type in one line, for a menu: its words with blank values."""
    name = type_name(t) if not isinstance(t, str) else t
    a = {"type": TYPES.get(name, 0)}
    return _words(name, a, NO_NAMES, {})


_COLUMN_WORDS = {
    "delay": "Wait before it (seconds)", "extent": "Extent", "motion": "Animation", "message": "Text or name",
    "test_String": "Second text", "min": "Least", "max": "Most", "min_64": "Least", "max_64": "Most",
    "min_Dbl": "Least (decimal)", "max_Dbl": "Most (decimal)", "stat": "Property, skill or attribute",
    "display": "Display", "amount": "Amount", "amount_64": "Amount", "hero_X_P_64": "Luminance",
    "percent": "Share (1 is all)", "spell_Id": "Spell", "wealth_Rating": "Tier", "treasure_Class": "Treasure kind",
    "treasure_Type": "Treasure type", "p_Script": "Effect", "sound": "Sound", "destination_Type": "Destination",
    "weenie_Class_Id": "WCID", "stack_Size": "How many", "palette": "Colour (PaletteTemplate)", "shade": "Shade",
    "try_To_Bond": "Bond it", "obj_Cell_Id": "Cell", "origin_X": "X", "origin_Y": "Y", "origin_Z": "Z",
    "angles_W": "Rotation W", "angles_X": "Rotation X", "angles_Y": "Rotation Y", "angles_Z": "Rotation Z",
}
_STAT_ENUM = {
    "AwardLevelProportionalSkillXP": "Skill", "AwardSkillPoints": "Skill", "AwardSkillXP": "Skill",
    "InqSkillStat": "Skill", "InqRawSkillStat": "Skill", "InqSkillTrained": "Skill", "InqSkillSpecialized": "Skill",
    "UntrainSkill": "Skill", "DecrementIntStat": "PropertyInt", "IncrementIntStat": "PropertyInt",
    "InqIntStat": "PropertyInt", "SetIntStat": "PropertyInt", "InqAttributeStat": "PropertyAttribute",
    "InqRawAttributeStat": "PropertyAttribute", "InqBoolStat": "PropertyBool", "SetBoolStat": "PropertyBool",
    "InqFloatStat": "PropertyFloat", "SetFloatStat": "PropertyFloat", "InqInt64Stat": "PropertyInt64",
    "SetInt64Stat": "PropertyInt64", "InqSecondaryAttributeStat": "PropertyAttribute2nd",
    "InqRawSecondaryAttributeStat": "PropertyAttribute2nd", "InqStringStat": "PropertyString",
    "AddContract": "ContractId", "RemoveContract": "ContractId",
}


# Two columns ACE reads as one value: each case takes the first when it
# is set, else the second (`a ?? b`), so one box shows the pair. AwardXP and AwardNoShareXP
# `Amount64 ?? Amount` (EmoteManager.cs:145, 173); AwardLuminance and SpendLuminance
# `Amount64 ?? HeroXP64` (:138, :1249); the two by-level XP rewards `Min64 ?? Min` and
# `Max64 ?? Max` (:119-120, :128-129). Amount, Min and Max are int (32 bits), the others
# long (`WeeniePropertiesEmoteAction.cs:47-67`): the only difference is how large a number
# each holds.
FOLDS = {}
for _n in ("AwardXP", "AwardNoShareXP"):
    FOLDS[_n] = {"amount_64": "amount"}
for _n in ("AwardLuminance", "SpendLuminance"):
    FOLDS[_n] = {"amount_64": "hero_X_P_64"}
for _n in ("AwardLevelProportionalXP", "AwardLevelProportionalSkillXP"):
    FOLDS[_n] = {"min_64": "min", "max_64": "max"}
NARROW = frozenset(("amount", "min", "max"))         # int: what does not fit goes in the long one
_INT_MAX = 2147483647
# Percent of the two by-level rewards is a fraction of the XP to the next level or rank
# (`Player_Xp.cs:441-455`, `Player_Skills.cs:368-390`: `next * percent`, 1 is all of it):
# shown as a percent, written as the fraction ACE reads
PERCENT_SHOWN = frozenset(("AwardLevelProportionalXP", "AwardLevelProportionalSkillXP"))
# each reward's own words for its columns, read from its case
_TYPE_COLUMN_WORDS = {
    "AwardXP": {"amount_64": "XP"}, "AwardNoShareXP": {"amount_64": "XP"},
    "AwardLuminance": {"amount_64": "Luminance"}, "SpendLuminance": {"amount_64": "Luminance taken"},
    "AwardLevelProportionalXP": {"percent": "Percent of a level", "min_64": "At least (XP)",
                                 "max_64": "At most (XP)"},
    "AwardLevelProportionalSkillXP": {"percent": "Percent of the next rank", "min_64": "At least (skill XP)",
                                      "max_64": "At most (skill XP)"},
    "AwardSkillXP": {"amount": "Skill XP"}, "AwardSkillPoints": {"amount": "Ranks"},
    "AwardTrainingCredits": {"amount": "Skill credits"}, "AddCharacterTitle": {"amount": "Title"},
}


def shown(t):
    """The columns a screen shows for type name `t`, one box a value ACE reads: `READS`,
    each pair of `FOLDS` as its first."""
    gone = set(FOLDS.get(t, {}).values())
    return tuple(c for c in READS.get(t, ()) if c not in gone)


def folded(a, column):
    """The value ACE reads for shown `column` of action `a`: the column, else its pair's
    other when the column is not set."""
    other = FOLDS.get(type_name(a.get("type")), {}).get(column)
    v = a.get(column)
    return a.get(other) if v is None and other else v


def fold_write(a, column, value):
    """{column: value} to write `value` to shown `column` of `a`: into the one of the pair ACE
    reads now (so a row read from a file changes in that column alone), the long one when
    neither is set or the value does not fit the int; empty clears both (ACE takes no
    value as 0, and 0 as no limit)."""
    other = FOLDS.get(type_name(a.get("type")), {}).get(column)
    if not other:
        return {column: value}
    if value is None:
        return {c: None for c in (column, other) if a.get(c) is not None} or {column: None}
    if a.get(column) is None and a.get(other) is not None and not (
            other in NARROW and not -_INT_MAX - 1 <= int(value) <= _INT_MAX):
        return {other: value}
    return {column: value}


def stat_enum(t):
    """The enum whose member a type's Stat column names ("PropertyInt", "Skill"...), or
    None where its Stat is a plain number: for a screen's drop-down."""
    return _STAT_ENUM.get(t)


def column_words(column, t=None):
    """A column's name in words, for its box ("Wait before it (seconds)"; a Say's Extent is
    "Heard within (m)")."""
    if column == "extent" and t == "Say":
        return "Heard within (m)"
    if column in _TYPE_COLUMN_WORDS.get(t, {}):
        return _TYPE_COLUMN_WORDS[t][column]
    if column == "stat" and t in _STAT_ENUM:
        return {"Skill": "Skill", "PropertyAttribute": "Attribute", "PropertyAttribute2nd": "Vital",
                "ContractId": "Contract"}.get(_STAT_ENUM[t], "Property")
    if column == "message" and t is not None and t in _QUESTISH:
        return "Quest name"
    return _COLUMN_WORDS.get(column, column)


_QUESTISH = frozenset(n for n in TYPES if "Quest" in n)


def value_words(column, value, a=None, names=None):
    """A value in words, for its column: names for WCIDs, spells and enums."""
    names = names or NO_NAMES
    t = type_name((a or {}).get("type")) if a else None
    if value is None:
        return "none"
    if column == "weenie_Class_Id":
        return item(names, value)
    if column == "spell_Id":
        return spell(names, value)
    if column == "motion":
        return _motion(value)
    if column == "stat" and t in _STAT_ENUM:
        return f"{_enum(_STAT_ENUM[t], value)} ({_num(value)})"
    if column == "p_Script":
        return _enum("PlayScript", value)
    if column == "sound":
        return _enum("Sound", value)
    if column == "destination_Type":
        return _enum("DestinationType", value)
    if column == "palette":
        return _enum("PaletteTemplate", value) if value else "its own colours (0)"
    if column == "amount" and t == "AddCharacterTitle":
        return f"{_enum('CharacterTitle', value)} ({_num(value)})"
    if column == "obj_Cell_Id":
        return f"0x{int(value):08X}"
    if column in ("message", "test_String"):
        return quoted(value)
    if column == "delay":
        return _secs(value)
    if column == "percent" and t in ("AwardLevelProportionalXP", "AwardLevelProportionalSkillXP"):
        return f"{float(value) * 100:g}%"
    return _num(value)


def values(a, names=None):
    """[(column, value, words)] - Delay, then one a value ACE reads for this type
    (`shown`: a pair of `FOLDS` once, its value the one ACE reads)."""
    t = type_name(a.get("type"))
    cols = ("delay",) + shown(t)
    return [(c, folded(a, c), value_words(c, folded(a, c), a, names)) for c in cols]


# ---- triggers -------------------------------------------------------------------------

def _health(v):
    try:
        return f"{float(v) * 100:g}%"
    except (TypeError, ValueError):
        return "?"


def trigger_words(fields, names=None):
    """What starts a trigger, in words, from a set's own columns."""
    names = names or NO_NAMES
    c = category_name(fields.get("category"))
    q = fields.get("quest")
    if c in ("Give", "Refuse"):
        return _TRIGGER[c].format(item=item(names, fields.get("weenie_Class_Id")))
    if c == "Vendor":
        v = fields.get("vendor_Type")
        return _VENDOR.get(v, f"Never: a shop line of no kind ACE runs (vendor_Type {_num(v)})")
    if c == "HeartBeat":
        s, ss = fields.get("style"), fields.get("substyle")
        if s is None and ss is None:
            return "Every heartbeat, while no enemy has its attention"
        bits = [b for b in (_enum("MotionStance", s) if s is not None else None,
                            _motion(ss) if ss is not None else None) if b]
        return f"Every heartbeat, while {', '.join(bits)} and no enemy has its attention"
    if c == "WoundedTaunt":
        return (f"When hurt, with {_health(fields.get('min_Health'))} to {_health(fields.get('max_Health'))} "
                f"of its health left")
    if c == "HearChat":
        return f"When a player near it says {quoted(q)}" if q is not None else "When a player near it says anything"
    if c == "ReceiveTalkDirect":
        return (f"When a player sends it a tell saying {quoted(q)}" if q is not None
                else "When a player sends it any tell")
    if c == "ReceiveLocalSignal":
        return f"When it hears the signal {quoted(q)}" if q is not None else "When it hears a signal with no name"
    if c in ("QuestSuccess", "QuestFailure"):
        return (f"When its own quest {quoted(q)} is met (picked up, opened or passed through): "
                + ("stamped now" if c == "QuestSuccess" else "not ready to be done again"))
    if c in _TRIGGER:
        return _TRIGGER[c]
    if c == "Invalid":
        return "Never: category 0 (Invalid)"
    return CATEGORY_WORDS.get(c, c)


# ---- branches ---------------------------------------------------------------------------

def branch_words(a, category, names=None):
    """What sends test `a` to the branch of `category`, in words: "If done (and not
    ready to be done again)"."""
    names = names or NO_NAMES
    t = type_name(a.get("type"))
    c = category_name(category)
    m = a.get("message")
    g = a.get
    ok = c.endswith("Success")
    if t == "Goto":
        return f"Goes to {quoted(m)}"
    if c == "TestNoQuality":
        return "If the player has no such stat at all"
    if c in ("QuestNoFellow", "TestNoFellow"):
        return "If the player is in no fellowship"
    if t in ("InqQuest", "InqMyQuest", "InqFellowQuest"):
        return ("If done, and not ready to be done again" if ok
                else "If never done, or ready to be done again")
    if t in ("UpdateQuest", "UpdateMyQuest", "UpdateFellowQuest"):
        return "If it could be done now (so it is marked done)" if ok else "If it is not ready to be done again"
    if t in ("InqQuestSolves", "InqMyQuestSolves"):
        r = _range(g("min"), g("max"))
        return f"If done {r} times" if ok else f"If not done {r} times"
    if t.startswith("InqQuestBits") or t.startswith("InqMyQuestBits"):
        on = "on" if t.endswith("On") else "off"
        return f"If those bits are all {on}" if ok else f"If not all {on}"
    if t == "InqEvent":
        return f"If the event {quoted(m)} is running" if ok else f"If the event {quoted(m)} is not running"
    if t == "InqYesNo":
        return "If the player answers yes" if ok else "If the player answers no (or cannot be asked)"
    if t == "InqOwnsItems":
        return "If the player has them" if ok else "If the player has too few"
    if t == "InqPackSpace":
        return "If there is room" if ok else "If there is not room"
    if t == "InqContractsFull":
        return "If the list is full" if ok else "If it is not full"
    if t == "InqFellowNum":
        return "If the fellowship is that size" if ok else "If it is not"
    if t == "InqNumCharacterTitles":
        return "If the player has that many titles" if ok else "If not"
    if t in ("InqBoolStat", "InqSkillTrained", "InqSkillSpecialized"):
        return "If so" if ok else "If not"
    if t.startswith("Inq") and t.endswith("Stat"):
        return "If it is in that range" if ok else "If it is not in that range"
    return (CATEGORY_WORDS.get(c, c))


def chance_words(chance, probability, dead=False, reason="", alone=False):
    """How often a set is picked: "Always", "50% of the time (probability 0.5)", "Never
    picked: ..."."""
    if dead:
        return f"Never picked: {reason}" if reason else "Never picked"
    if alone and chance >= 1:
        return "Always"
    pct = chance * 100
    shown = f"{pct:.0f}%" if abs(pct - round(pct)) < 0.05 or pct >= 10 else f"{pct:.1f}%"
    return f"{shown} of the time (probability {_num(probability)})"


def nothing_words(nothing):
    if nothing <= 0:
        return ""
    pct = nothing * 100
    return f"Nothing happens {pct:.0f}% of the time" if pct >= 1 else f"Nothing happens {pct:.2f}% of the time"
