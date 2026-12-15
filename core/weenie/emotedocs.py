"""What you can write in a script, described from the generated tables.

The grid gave one thing the text does not: a dropdown told you what existed. This
puts that back as a reference you can read and search, built from the same tables
the parser uses - so it cannot drift from what actually compiles, which a
hand-written cheat sheet would do within a month. `missing_words` names any word the
script reader accepts (`emotescript.ACTION_COLUMN`, `NAMED`, `RANGE_FIELDS`,
`STAT_FIELDS`, `SET_COLUMN`) that no entry shows; the suite holds it empty.

**What each thing does**. An action's line
(`ACTION_DOES`) is the Outline view's own words (`core.emotewords._words`, read from
ACE's source) with the values taken out; who it needs, and whether it does nothing at
all, come straight from `emotewords.NEEDS`, `NOOP` and `SELF_CREATURE`, and a block's
line is `emotewords.CATEGORY_WORDS`. Nothing new about ACE is claimed for those.

**The named words** (`WORDS`: Delay, Extent and the rest, his (11B a) "each of the 22
words gets a line too, after an ACE check of each"). Read in ACEmulator/ACE @ aadedb3 at
`7aab12b` (the lines `core.emotewords` cites at `aadedb3` are the same lines there),
`Source/ACE.Server/WorldObjects/Managers/EmoteManager.cs` unless named:

- Delay: `Enqueue`, :1622-1636, waits `delay + emote.Delay` seconds before the action
  (`delay` is the time the one before it took).
- Extent: the speed of Motion and ForceMotion (:875, :904, :961; `Motion.cs:105-111`,
  `float speed`), of Move, MoveHome and MoveToPos's walk (:1008, :1039, :1066;
  `Creature_Navigation.cs:344, 403-404`), PhysScript's effect (:1090;
  `WorldObject.cs:696-699`), and Say's range when above 0 (:1127-1130,
  `GameMessageHearRangedSpeech`); no other case reads it.
- DestinationType and TryToBond: held in the row (`ACE.Entity/Models/
  PropertiesEmoteAction.cs:38, 43`); no case of `ExecuteEmote` reads either.
- Display: read only in commented-out lines (:1144-1203); AwardLevelProportionalXP's
  case (:126-134) does not read it.
- TreasureType and TreasureClass: CreateTreasure casts them to `TreasureItemCategory`
  and `TreasureItemType` (:255-257) and hands them to `LootGenerationFactory.
  CreateRandomLootObjects` (:280; `Factories/LootGenerationFactory.cs:107-130`, the
  enums `Factories/Enum/TreasureItemCategory.cs`, `TreasureItemType.cs:6-20`). With
  TreasureClass 0 the type is rolled from the profile's selection chances
  (`LootGenerationFactory.cs:249-263`), which CreateTreasure's profile leaves unset
  (:260-277): what that makes is not clear from the source, and the words say so.
- HeroXP64: AwardLuminance and SpendLuminance, `Amount64 ?? HeroXP64` (:139, :1250).
- Min, Max: `emote.Min ?? int.MinValue`, `emote.Max ?? int.MaxValue` in the tests
  (InqIntStat :565, InqFellowNum :493, the attribute, vital and skill tests
  :447-787), quest solves (:674); Min64, Max64 the Int64
  test (:548) and the two by-level rewards' `Min64 ?? Min`, `Max64 ?? Max` (:120-121,
  :129-130), where 0 is no limit (`Player_Xp.cs:441-455`); MinFloat, MaxFloat are the
  columns min_Dbl and max_Dbl of InqFloatStat (:531).
- Stat: the property, skill, attribute or contract id each stat case reads (:103-108,
  :434-826, :1098-1102, :1135-1187, :1424-1428).
- ObjCellId, OriginX-Z, AnglesW-Z: Move adds the origin to its home and turns by the
  angles (:987-999); MoveToPos keeps where it stands for any left out (:1043-1067);
  TeleportTarget needs all eight, a cell of 0 meaning from where it stands
  (:1344-1369); SetSanctuaryPosition reads all eight (:1235-1239); Turn the four
  angles (:1403-1415).
- A set header's Probability, Style, Substyle, MinHealth, MaxHealth: `GetEmoteSet`
  (:1513-1554): a set is one of those whose Probability is above a roll from 0 to 1,
  the lowest first; Style and Substyle filter a HeartBeat (:1533-1539) and start a
  Motion in that stance (:901-904); MinHealth and MaxHealth a WoundedTaunt
  (:1541-1545).
"""
from ._emotefields import (DEFAULT_FIELDS, FIELD_TYPES, IS_RANGE_TYPE, RANGE_TYPES,
                           SET_FIELDS, VALID_BRANCHES)
from ._emotebranch import BRANCHES
from .emotescript import ACTION_COLUMN, NAMED, RANGE_FIELDS, SET_COLUMN, STAT_FIELDS
from .. import emotewords
from ..enums._generated import ENUMS

# What each action does, in one line: the Outline's words (`emotewords._words`) in a
# general form. A type of `emotewords.NOOP` says so instead and needs no line here.
ACTION_DOES = {
    "Act": "Shows everyone near a line of text (Message)",
    "Activate": "Activates what it is linked to (its ActivationTarget, else its generator)",
    "AddCharacterTitle": "Gives the player a title",
    "AddContract": "Gives the player a contract",
    "AdminSpam": "Says a line (Message) on the admin channel",
    "AwardLevelProportionalSkillXP": ("Skill XP in a skill: a share (Percent, 1 is all) of what the "
                                      "player's next rank takes, between a least and a most"),
    "AwardLevelProportionalXP": ("XP: a share (Percent, 1 is all) of what the player's next level "
                                 "takes, between a least and a most, shared with the allegiance"),
    "AwardLuminance": "Gives the player luminance",
    "AwardNoShareXP": "Gives XP to that player alone",
    "AwardSkillPoints": "Gives ranks in a skill",
    "AwardSkillXP": "Gives skill XP in a skill",
    "AwardTrainingCredits": "Gives the player skill credits",
    "AwardXP": "Gives XP, shared with the fellowship (a negative amount takes unspent XP from the player)",
    "BLog": "Writes a line (Message) to the server's log",
    "CastSpell": "Casts a spell, with its casting motions",
    "CastSpellInstant": "Casts a spell at once",
    "CloseMe": "Closes itself (a chest or a door)",
    "CreateTreasure": "Gives the player a random item of a treasure tier (WealthRating)",
    "DecrementIntStat": "Lowers an int property by an amount (1 when none is given)",
    "DecrementMyQuest": "Counts down the NPC's own quest (Message) by an amount (1 when none is given)",
    "DecrementQuest": "Counts down a quest (Message) by an amount (1 when none is given)",
    "DeleteSelf": "Removes itself from the world",
    "DirectBroadcast": "A system message (Message) to the player",
    "Enlightenment": "Enlightens the player (if they qualify)",
    "EraseMyQuest": "Clears the NPC's own quest (Message)",
    "EraseQuest": "Clears a quest (Message)",
    "FellowBroadcast": "A system message (Message) to the player's fellowship",
    "ForceMotion": "The player plays an animation",
    "Generate": "Tells its own generator to make what it makes",
    "Give": "Gives the player an item (WeenieClassId), StackSize of them",
    "Goto": "Goes on to the set named by Message (a GotoSet block)",
    "IncrementIntStat": "Raises an int property by an amount (1 when none is given)",
    "IncrementMyQuest": "Counts up the NPC's own quest (Message) by an amount (1 when none is given)",
    "IncrementQuest": "Counts up a quest (Message) by an amount (1 when none is given)",
    "InflictVitaePenalty": "Gives the player vitae, in percent (5 when none is given)",
    "InqAttributeStat": "Checks an attribute is within a range",
    "InqBoolStat": "Checks a bool property is true",
    "InqContractsFull": "Checks the player's contract list is full",
    "InqEvent": "Checks an event (Message) is running",
    "InqFellowNum": "Checks the player's fellowship has a number of members within a range",
    "InqFellowQuest": "Checks the fellowship's quest (Message)",
    "InqFloatStat": "Checks a float property is within a range",
    "InqInt64Stat": "Checks an int64 property is within a range",
    "InqIntStat": "Checks an int property is within a range",
    "InqMyQuest": "Checks the NPC's own quest (Message): done, and not ready to be done again",
    "InqMyQuestBitsOff": "Checks bits (Amount) of the NPC's own quest (Message) are all off",
    "InqMyQuestBitsOn": "Checks bits (Amount) of the NPC's own quest (Message) are all on",
    "InqMyQuestSolves": "Checks how many times the NPC's own quest (Message) is done, within a range",
    "InqNumCharacterTitles": "Checks the player has a number of titles within a range",
    "InqOwnsItems": "Checks the player has StackSize of an item (WeenieClassId)",
    "InqPackSpace": ("Checks the player has free slots in the main pack (Amount; over 10,000: Amount "
                     "less 10,000 free container slots)"),
    "InqQuest": "Checks a quest (Message): done, and not ready to be done again",
    "InqQuestBitsOff": "Checks bits (Amount) of a quest (Message) are all off",
    "InqQuestBitsOn": "Checks bits (Amount) of a quest (Message) are all on",
    "InqQuestSolves": "Checks how many times a quest (Message) is done, within a range",
    "InqRawAttributeStat": "Checks an attribute's base is within a range",
    "InqRawSecondaryAttributeStat": "Checks a vital's base is within a range",
    "InqRawSkillStat": "Checks a skill's base is within a range",
    "InqSecondaryAttributeStat": "Checks a vital is within a range",
    "InqSkillSpecialized": "Checks a skill is specialized",
    "InqSkillStat": "Checks a skill is within a range",
    "InqSkillTrained": "Checks a skill is trained or specialized",
    "InqStringStat": "Checks a string property reads a text (TestString)",
    "InqYesNo": "Asks the player yes or no (TestString)",
    "KillSelf": "Kills itself",
    "LocalBroadcast": "A system message (Message) to everyone near",
    "LocalSignal": "Sends a signal (Message) to everything near",
    "LockFellow": "Locks the player's fellowship",
    "Motion": "Plays an animation",
    "Move": "Walks to a place given from its home",
    "MoveHome": "Walks back home",
    "MoveToPos": "Walks to a place",
    "OpenMe": "Opens itself (a chest or a door)",
    "PetCastSpellOnOwner": "A pet casts a spell on its owner",
    "PhysScript": "Plays an effect",
    "PopUp": "A pop-up window (Message) to the player",
    "RemoveContract": "Takes away a contract",
    "RemoveVitaePenalty": "Takes the player's vitae away",
    "ResetHomePosition": "Makes where it stands its home",
    "Say": "Says a line (Message) aloud",
    "SetBoolStat": "Sets one of the player's bool properties to true or false",
    "SetFloatStat": "Sets one of the player's float properties to a value (Percent)",
    "SetInt64Stat": "Sets one of the player's int64 properties to a value",
    "SetIntStat": "Sets one of the player's int properties to a value",
    "SetMyQuestBitsOff": "Turns bits (Amount) of the NPC's own quest (Message) off",
    "SetMyQuestBitsOn": "Turns bits (Amount) of the NPC's own quest (Message) on",
    "SetMyQuestCompletions": "Sets the count of the NPC's own quest (Message) to an amount",
    "SetQuestBitsOff": "Turns bits (Amount) of a quest (Message) off",
    "SetQuestBitsOn": "Turns bits (Amount) of a quest (Message) on",
    "SetQuestCompletions": "Sets the count of a quest (Message) to an amount",
    "SetSanctuaryPosition": "Binds the player's lifestone to a place",
    "Sound": "Plays a sound",
    "SpendLuminance": "Takes luminance from the player",
    "StampFellowQuest": "Marks the fellowship's quest (Message) done",
    "StampMyQuest": "Marks the NPC's own quest (Message) done",
    "StampQuest": "Marks a quest (Message) done",
    "StartBarber": "Opens the barber window for the player",
    "StartEvent": "Starts an event (Message)",
    "StopEvent": "Stops an event (Message)",
    "TakeItems": "Takes StackSize of an item (WeenieClassId) from the player (-1: all they have)",
    "TeachSpell": "Teaches the player a spell",
    "TeleportTarget": "Sends the player to a place (a cell of 0: from where the NPC stands)",
    "Tell": "Says a line (Message) to the player",
    "TellFellow": "Says a line (Message) to the player's fellowship",
    "TextDirect": "A system message (Message) to the player",
    "Turn": "Turns to a heading",
    "TurnToTarget": "Turns to the player",
    "UntrainSkill": "Untrains one of the player's skills",
    "UpdateFellowQuest": "Marks the fellowship's quest (Message) done if it can be done now, and tests that",
    "UpdateMyQuest": "Marks the NPC's own quest (Message) done if it can be done now, and tests that",
    "UpdateQuest": "Marks a quest (Message) done if it can be done now, and tests that",
    "WorldBroadcast": "A message (Message) to every player in the world",
}

# How each argument reads in a script, for the example line
ARG_SHAPE = {
    "Message": "text", "TestString": "text",
    "Motion": "MotionName", "Style": "StanceName", "Substyle": "MotionName",
    "SpellId": "SpellName", "PScript": "ScriptName", "Sound": "SoundName",
    "DestinationType": "DestinationName", "VendorType": "VendorName",
    "SkillStat": "SkillName", "CharacterTitle": "TitleName",
    "PropertyAttributeStat": "AttributeName",
    "PropertyAttribute2ndStat": "VitalName",
    "PropertyBoolStat": "BoolPropertyName",
    "PropertyFloatStat": "FloatPropertyName",
    "PropertyIntStat": "IntPropertyName",
    "PropertyInt64Stat": "Int64PropertyName",
    "PropertyStringStat": "StringPropertyName",
    "ContractId": "ContractName",
    "WeenieClassId": "WCID", "Percent": "50%",
    "Position": "0xCELL [x y z] w x y z",
    "OriginAngles": "[x y z] w x y z", "Angles": "w x y z",
    "Range": "min - max", "Range64": "min - max", "RangeFloat": "min - max",
    "Display": "true", "TryToBond": "true",
}


def action_names():
    """Every emote action, by name."""
    members = ENUMS.get("EmoteType") or {}
    return sorted(n for n, v in members.items() if v != 0)


def category_names():
    members = ENUMS.get("EmoteCategory") or {}
    return sorted(n for n, v in members.items() if v != 0)


def _shape(field):
    return ARG_SHAPE.get(field, field)


def example(name):
    """How a line reads: `Give: WCID, StackSize, Palette, Shade`."""
    args = DEFAULT_FIELDS.get(name, [])
    if not args:
        return f"- {name}"
    return f"- {name}: " + ", ".join(_shape(a) for a in args)


def set_example(name):
    """How a set header reads: `QuestSuccess: Quest`."""
    fields = SET_FIELDS.get(name)
    if not fields:
        return f"{name}:"
    return f"{name}: " + ", ".join(_shape(f) for f in fields)


# The named words: {word: (its short form, how it
# is written in a script, what it does)}; `EXAMPLES` a whole line using each. Each
# read in ACE's source (the module's docstring has the lines); a word whose meaning ACE
# does not make clear says what the row holds.
WORDS = {
    'Delay': (
        'Delay: 2',
        'Before the action, in its line.',
        'Waits this many seconds before the action, after the one before it has run'
        ' (none or 0: at once). Any action may carry it.',
    ),
    'Extent': (
        'Extent: 1.5',
        'Before the action, in its line.',
        "Motion and ForceMotion: the animation's speed; Move, MoveHome and "
        "MoveToPos: the walk's speed (1 is normal for both); PhysScript: the "
        "effect's strength; Say: heard within this many metres (0 or less: ordinary"
        ' speech). No other action reads it.',
    ),
    'DestinationType': (
        'DestinationType: Wield',
        "By name, a DestinationType's name or number.",
        'Held in the row only: no emote in ACE reads it, so it changes nothing.',
    ),
    'TryToBond': (
        'TryToBond: true',
        'By name, true or false.',
        'Held in the row only: no emote in ACE reads it, so it changes nothing.',
    ),
    'Display': (
        'Display: true',
        "AwardLevelProportionalXP's third argument, true or false.",
        'Held in the row only: no emote in ACE reads it, so it changes nothing.',
    ),
    'TreasureType': (
        'TreasureType: 2',
        'By name, after the tier.',
        "The kind of item CreateTreasure makes, as ACE's TreasureItemCategory: 1 an"
        ' item, 2 a magic item (made magical), 3 a mundane item; 0 or none: none '
        "chosen (ACE's Undef).",
    ),
    'TreasureClass': (
        'TreasureClass: 5',
        'By name, after the tier.',
        "The type of item CreateTreasure makes, as ACE's TreasureItemType: 1 "
        'Pyreal, 2 Gem, 3 Jewelry, 4 ArtObject, 5 Weapon, 6 Armor, 7 Clothing, 8 '
        'Scroll, 9 Caster, 10 ManaStone, 11 Consumable, 12 HealKit, 13 Lockpick, 14'
        ' SpellComponent, and later types past those. 0 or none leaves the type to '
        'a roll on chances CreateTreasure does not fill in: what that makes is not '
        "clear from ACE's source, so the row holds the number and no more is said.",
    ),
    'HeroXP64': (
        'HeroXP64: 5000',
        'By name.',
        'AwardLuminance and SpendLuminance: the luminance, read when Amount64 is '
        'not set.',
    ),
    'Min': (
        'Min: 5',
        'By name, or the first number of a range, `5 - 10`.',
        'The least of a range: a test passes at this or more (none: no least). The '
        'by-level XP rewards: the least XP given, when Min64 is not set (0: no '
        'least).',
    ),
    'Max': (
        'Max: 10',
        'By name, or the second number of a range, `5 - 10`.',
        'The most of a range: a test passes at this or less (none: no most). The '
        'by-level XP rewards: the most XP given, when Max64 is not set (0: no '
        'most).',
    ),
    'Min64': (
        'Min64: 5',
        'By name, or the first number of a large range, `5 - 10`.',
        "The least of InqInt64Stat's range (none: no least), and the by-level XP "
        "rewards' least XP given (0: no least).",
    ),
    'Max64': (
        'Max64: 10',
        'By name, or the second number of a large range, `5 - 10`.',
        "The most of InqInt64Stat's range (none: no most), and the by-level XP "
        "rewards' most XP given (0: no most).",
    ),
    'MinFloat': (
        'MinFloat: 0.5',
        'By name, or the first number of a decimal range, `0.5 - 1` or `0% - 50%`.',
        "The least of InqFloatStat's range: it passes at this or more (none: no "
        'least).',
    ),
    'MaxFloat': (
        'MaxFloat: 1',
        'By name, or the second number of a decimal range, `0.5 - 1` or `0% - 50%`.',
        "The most of InqFloatStat's range: it passes at this or less (none: no "
        'most).',
    ),
    'Stat': (
        'Stat: 25',
        'By name, the number itself; usually written with its own word and a name '
        'instead, `PropertyIntStat: Level`, `SkillStat: Alchemy`.',
        'The id of the property, skill, attribute or contract the action works on.',
    ),
    'ObjCellId': (
        'ObjCellId: 0x01020304',
        'By name, or the start of a position, `0xCELL [x y z] w x y z`.',
        'The cell of a place, in hex: MoveToPos walks there (none: the cell it '
        'stands in), TeleportTarget sends the player there (0: from where the NPC '
        'stands), SetSanctuaryPosition binds the lifestone there.',
    ),
    'OriginX': (
        'OriginX: 157.5',
        "By name, or the first number in a position's `[x y z]`.",
        'The x of a place in its cell; Move: how far from its home. MoveToPos keeps'
        ' where it stands for any left out; TeleportTarget and SetSanctuaryPosition'
        ' need all three.',
    ),
    'OriginY': (
        'OriginY: 84',
        "By name, or the second number in a position's `[x y z]`.",
        'The y of a place, as OriginX.',
    ),
    'OriginZ': (
        'OriginZ: 30',
        "By name, or the third number in a position's `[x y z]`.",
        'The z (height) of a place, as OriginX.',
    ),
    'AnglesW': (
        'AnglesW: 1',
        "By name, or the first of a position's last four numbers, `w x y z`.",
        "One part of a rotation (w x y z): the way it faces at the place, or Turn's"
        ' heading. MoveToPos turns only when all four are set, Move only when they '
        'are not all 0; TeleportTarget and SetSanctuaryPosition need all four.',
    ),
    'AnglesX': (
        'AnglesX: 0',
        "By name, or the second of a position's last four numbers, `w x y z`.",
        'One part of a rotation, as AnglesW.',
    ),
    'AnglesY': (
        'AnglesY: 0',
        "By name, or the third of a position's last four numbers, `w x y z`.",
        'One part of a rotation, as AnglesW.',
    ),
    'AnglesZ': (
        'AnglesZ: 0',
        "By name, or the last of a position's four rotation numbers, `w x y z`.",
        'One part of a rotation, as AnglesW.',
    ),
}
# what a set header may carry besides its own argument, in the same form
HEADER_WORDS = {
    'Probability': (
        'Probability: 0.5',
        'On the header, a fraction (1 is always) or a percent.',
        'How often the set is picked: a roll from 0 to 1 is made, and of the sets '
        'of its kind whose Probability is above it, the one with the lowest runs.',
    ),
    'Style': (
        'Style: NonCombat',
        'On the header, a stance.',
        'A HeartBeat set runs only while it stands in that stance, and a Motion in '
        'a set (other than a Vendor one) plays in it.',
    ),
    'Substyle': (
        'Substyle: Ready',
        'On the header, a motion, after Style.',
        'A HeartBeat set runs only while that motion plays, and a Motion in a set '
        'with a Style starts from it.',
    ),
    'MinHealth': (
        'MinHealth: 0.25',
        'On a WoundedTaunt header, a fraction of its health (1 is full) or a '
        'percent.',
        'The set runs when its health is at least this.',
    ),
    'MaxHealth': (
        'MaxHealth: 0.5',
        'On a WoundedTaunt header, a fraction of its health (1 is full) or a '
        'percent.',
        'The set runs when its health is at most this.',
    ),
}
# a whole line using each word, for its entry and for Insert (a word alone on a line
# is not a line the reader takes): the suite reads each back
EXAMPLES = {
    "Delay": "- Delay: 2, Tell: Hello",
    "Extent": "- Extent: 1.5, Motion: Wave",
    "DestinationType": "- Give: 273, DestinationType: Wield",
    "TryToBond": "- Give: 273, TryToBond: true",
    "Display": "- AwardLevelProportionalXP: 10%, 1000 - 50000, Display: true",
    "TreasureType": "- CreateTreasure: 3, TreasureType: 2",
    "TreasureClass": "- CreateTreasure: 3, TreasureClass: 5",
    "HeroXP64": "- AwardLuminance: HeroXP64: 5,000",
    "Min": "- InqIntStat: Level, Min: 5, Max: 10, Message: LevelCheck",
    "Max": "- InqIntStat: Level, Min: 5, Max: 10, Message: LevelCheck",
    "Min64": "- InqInt64Stat: TotalExperience, Min64: 5, Max64: 10, Message: XpCheck",
    "Max64": "- InqInt64Stat: TotalExperience, Min64: 5, Max64: 10, Message: XpCheck",
    "MinFloat": "- InqFloatStat: HealthRate, MinFloat: 0.5, MaxFloat: 1, Message: RateCheck",
    "MaxFloat": "- InqFloatStat: HealthRate, MinFloat: 0.5, MaxFloat: 1, Message: RateCheck",
    "Stat": "- SetIntStat: Stat: 25, Amount: 3",
    "ObjCellId": "- MoveToPos: ObjCellId: 0x01020304, OriginX: 157.5, OriginY: 84, OriginZ: 30",
    "OriginX": "- MoveToPos: ObjCellId: 0x01020304, OriginX: 157.5, OriginY: 84, OriginZ: 30",
    "OriginY": "- MoveToPos: ObjCellId: 0x01020304, OriginX: 157.5, OriginY: 84, OriginZ: 30",
    "OriginZ": "- MoveToPos: ObjCellId: 0x01020304, OriginX: 157.5, OriginY: 84, OriginZ: 30",
    "AnglesW": "- MoveToPos: AnglesW: 1, AnglesX: 0, AnglesY: 0, AnglesZ: 0",
    "AnglesX": "- MoveToPos: AnglesW: 1, AnglesX: 0, AnglesY: 0, AnglesZ: 0",
    "AnglesY": "- MoveToPos: AnglesW: 1, AnglesX: 0, AnglesY: 0, AnglesZ: 0",
    "AnglesZ": "- MoveToPos: AnglesW: 1, AnglesX: 0, AnglesY: 0, AnglesZ: 0",
    "Probability": "Use: Probability: 50%",
    "Style": "HeartBeat: Style: NonCombat",
    "Substyle": "HeartBeat: Style: NonCombat, Substyle: Ready",
    "MinHealth": "WoundedTaunt: MinHealth: 25%, MaxHealth: 50%",
    "MaxHealth": "WoundedTaunt: MinHealth: 25%, MaxHealth: 50%",
}
_COLUMN_WORD = {col: word for word, col in ACTION_COLUMN.items()}


def does(name):
    """What action `name` does, in one line, or "" for no such action."""
    if name in ACTION_DOES:
        return ACTION_DOES[name] + "."
    if name in emotewords.NOOP:
        return "Does nothing: ACE's code for it is empty."
    return ""


def _who(name):
    """Who an action needs, from `emotewords.NEEDS` and `SELF_CREATURE`."""
    out = []
    need = emotewords.NEEDS.get(name)
    if need:
        out.append(f"It needs {emotewords.NEED_WORDS[need]}: without one, it does "
                   "nothing.")
    if name in emotewords.SELF_CREATURE:
        out.append("It acts only when this weenie is itself a creature.")
    return out


def _columns(arg):
    """The row's columns an argument of the script fills."""
    if arg in STAT_FIELDS:
        return ("stat",)
    if arg == "CharacterTitle":
        return ("amount",)
    if arg in RANGE_FIELDS:
        return RANGE_FIELDS[arg]
    if arg == "Position":
        return emotewords._POS
    if arg == "OriginAngles":
        return emotewords._ORIGIN
    if arg == "Angles":
        return emotewords._ANGLES
    return (ACTION_COLUMN[arg],) if arg in ACTION_COLUMN else ()


def named_words(name):
    """([words ACE reads for action `name` written by name, Delay first], [its
    arguments ACE does not read]), from `emotewords.READS`."""
    args = DEFAULT_FIELDS.get(name, [])
    reads = emotewords.READS.get(name, ())
    covered = {c for a in args for c in _columns(a)}
    named = ["Delay"] + [_COLUMN_WORD[c] for c in reads
                         if c not in covered and c in _COLUMN_WORD]
    unread = [] if name in emotewords.NOOP else [
        a for a in args if _columns(a) and not set(_columns(a)) & set(reads)]
    return named, unread


def action(name):
    """Everything known about one action, for a detail pane."""
    members = ENUMS.get("EmoteType") or {}
    if name not in members:
        return None
    args = DEFAULT_FIELDS.get(name, [])
    named, unread = named_words(name)
    return {
        "name": name,
        "value": members[name],
        "does": does(name),
        "who": _who(name),
        "args": list(args),
        "arg_types": {a: FIELD_TYPES.get(a, "") for a in args},
        "named": named,
        "unread": unread,
        "example": example(name),
        "branches": list(VALID_BRANCHES.get(name, [])),
        "dispatches": BRANCHES.get(name),
        "range": RANGE_TYPES.get(name),
        "keys_range": name in IS_RANGE_TYPE,
    }


def category(name):
    members = ENUMS.get("EmoteCategory") or {}
    if name not in members:
        return None
    # which actions can open a block of this category
    openers = sorted(t for t, cats in VALID_BRANCHES.items() if name in cats)
    return {
        "name": name,
        "value": members[name],
        "does": emotewords.CATEGORY_WORDS.get(name, ""),
        "fields": list(SET_FIELDS.get(name, [])),
        "example": set_example(name),
        "opened_by": openers,
    }


def _word_line(word, table):
    written, _how, line = table[word]
    return f"    {written}   - {line}"


def describe_action(name):
    """The detail pane's text for one action."""
    a = action(name)
    if a is None:
        return ""
    out = [f"{a['name']}   (EmoteType {a['value']})", ""]
    out.append(a["does"] or "What it does is not known: ACE has no case for it.")
    out.extend(a["who"])
    out += ["", a["example"]]
    if a["args"]:
        out.append("")
        out.append("Arguments, in order:")
        for arg in a["args"]:
            kind = a["arg_types"].get(arg)
            out.append(f"    {arg}" + (f"   ({kind})" if kind else ""))
    else:
        out.append("")
        out.append("Takes no arguments.")
    out.append("")
    out.append("Also written by name in its line:")
    for w in a["named"]:
        out.append(_word_line(w, WORDS) if w in WORDS else f"    {w}")
    if a["unread"]:
        out.append("")
        out.append("Read by the script but not by ACE for this action: "
                   + ", ".join(a["unread"]) + ".")
    if a["branches"]:
        out.append("")
        out.append("Blocks that can be nested under it:")
        for b in a["branches"]:
            out.append(f"    {b}:")
    if a["keys_range"]:
        out.append("")
        out.append("Its range is folded into the branch key, so "
                   f"`- {a['name']}: thing, 300` keys its blocks on 'thing@300' "
                   "and the block underneath must match that whole string.")
    elif a["range"]:
        out.append("")
        out.append(f"A bare number in its range position is a {a['range']}.")
    if a["dispatches"] and not a["branches"]:
        ok, bad = a["dispatches"]
        out.append("")
        out.append(f"ACE dispatches it to {ok}"
                   + (f" or {bad}" if bad else "") + ".")
    return "\n".join(out)


def describe_category(name):
    c = category(name)
    if c is None:
        return ""
    out = [f"{c['name']}   (EmoteCategory {c['value']})", ""]
    if c["does"]:
        out.append(c["does"] + ".")
    if name in emotewords.TARGETLESS:
        out.append("It runs with no one as its target, so an action that needs a "
                   "player does nothing here.")
    out += ["", c["example"]]
    if c["fields"]:
        out.append("")
        out.append("Its argument is: " + ", ".join(c["fields"]))
    out.append("")
    out.append("Every set header may also carry:")
    for w in HEADER_WORDS:
        out.append(_word_line(w, HEADER_WORDS))
    if c["opened_by"]:
        out.append("")
        out.append("Opened as a block under:")
        for t in c["opened_by"]:
            out.append(f"    - {t}")
    return "\n".join(out)


def describe_word(name):
    """The detail pane's text for one named word: how it is written, what it does,
    and which actions ACE reads it for."""
    table = WORDS if name in WORDS else HEADER_WORDS if name in HEADER_WORDS else None
    if table is None:
        return ""
    written, how, line = table[name]
    out = [f"{name}   (a named word)", "", line, "", how, "    " + EXAMPLES[name]]
    if table is WORDS:
        col = ACTION_COLUMN[name]
        users = sorted(t for t in action_names()
                       if name == "Delay" or col in emotewords.READS.get(t, ()))
        out.append("")
        if name == "Delay":
            out.append("Read for every action.")
        elif users:
            out.append("ACE reads it for:")
            out.extend(f"    - {t}" for t in users)
        else:
            out.append("ACE reads it for no action.")
    return "\n".join(out)


def entries():
    """[(kind, name, one-line summary)] for the whole reference, for a list. A word's
    summary is a whole line using it (`EXAMPLES`)."""
    out = []
    for name in category_names():
        out.append(("category", name, set_example(name)))
    for name in action_names():
        out.append(("action", name, example(name)))
    for name in list(WORDS) + list(HEADER_WORDS):
        out.append(("word", name, EXAMPLES[name]))
    return out


def accepted_words():
    """Every word the script reader takes as an argument's or a header's name."""
    return (set(ACTION_COLUMN) | set(NAMED) | set(RANGE_FIELDS) | set(STAT_FIELDS)
            | set(SET_COLUMN))


def shown_words():
    """Every word some entry shows by name: an action's arguments, a header's own,
    and the named words with entries of their own."""
    return ({w for args in DEFAULT_FIELDS.values() for w in args}
            | {w for fields in SET_FIELDS.values() for w in fields}
            | set(WORDS) | set(HEADER_WORDS))


def missing_words():
    """The words the reader accepts that no entry of the reference shows, sorted: the
    suite holds this empty, so a word added to the reader shows up here first."""
    return sorted(accepted_words() - shown_words())
