"""What each field of a recipe means, read from the code that runs recipes.

Everything below is from ACE's own source, the fork the server runs
(ACEmulator/ACE @ 212e05e), and every statement names its file and lines. No
name, enum member or wiki was trusted for a meaning: the old browser tool labelled
most of its enum values "unconfirmed", and several of its labels were wrong. Where
ACE's source does not use a column, the text says so.

`R` is `Source/ACE.Server/Managers/RecipeManager.cs`.

HOW A RECIPE STARTS. The player uses an item (the SOURCE) on another (the TARGET).
The server looks the pair of weenie class ids up in the cook book
(`R:32-41` GetRecipe -> `GetCachedCookbook`); nothing else starts a recipe except the
dyes, ivory and similar special cases of `RecipeManager_New.cs:38-`. The cook book
cache is a dictionary source -> target -> row, filled by `if (!ContainsKey) Add`
(`ACE.Database/WorldDatabaseWithEntityCache.cs:335-341`): when two recipes list
the same pair, ONE is kept and the other is never reached. The table's own unique key
is (recipe, source, target) (`WorldBase.sql:42`), so the same pair twice in ONE recipe
is a failed INSERT.

THEN, in order (`R:43-149` UseObjectOnTarget, `R:354-387` HandleRecipe):
  1. the requirements are checked (`R:769-781`); the first that blocks stops it,
     and its message is sent to the player;
  2. the chance of success is worked out (`R:159-198`) and a random number below
     it is a success (`R:363`);
  3. `CreateDestroyItems` (`R:1023-1077`): rolls the destroy chances, makes the item,
     destroys, runs the mod groups of that outcome, sends the message.

SKILL AND DIFFICULTY (`R:151-198`). With a skill and a difficulty both above 0 the
chance is `1 - 1 / (1 + e^(0.03 * (skill - difficulty)))` clamped to 0..1
(`ACE.Server/WorldObjects/SkillCheck.cs:7-12`, factor 0.03 at :7), where `skill` is the
player's CURRENT value of that skill (plus the Aura of the Craftsman augmentation,
`R:193`). The skill must be at least Trained or the use is refused (`R:185-189`). Pre-
Masters-of-Arms skills are converted to the new ones first (`R:176-181`). With either
of the two 0 there is no roll: the chance is 1 (`R:151-157` HasDifficulty,
`R:164-165`). A success also trains the skill (`R:382-386`).

SALVAGE_TYPE (`R:1566-1574`): above 0, the recipe is a tinkering recipe; exactly 2, an
imbuing one. Nothing else in the server reads the value. A tinkering recipe's chance
is NOT the skill/difficulty formula: it is worked out from the bag's material and
workmanship, the target's workmanship and how many times it has been tinkered
(`R:200-250`), so `difficulty` is not read; imbuing divides that chance by 3
(`R:236-239`). A tinkering recipe sends its own broadcast instead of
`success_Message` / `fail_Message` (`R:1065-1074`, `R:1079-1101`).

WHAT IS MADE (`R:1031-1032`, `R:1059-1060`, `R:1103-1118`): on success the item
`success_W_C_I_D` x `success_Amount`; on failure `fail_W_C_I_D` x `fail_Amount`. A
WCID of 0 makes nothing. An amount of 0 or 1 makes one item; only an amount above 1
sets a stack size (`R:1113-1114`). If the WCID names a weenie that is not in the
database, the whole craft stops right there with an error: nothing is destroyed, no
mod runs (`R:1034-1039`). The item goes into the player's inventory.

WHAT IS DESTROYED (`R:1023-1055`, `R:1120-1141`): each of four chances is rolled
independently, as `random(0..1) < chance`: 1 or more always happens, 0 or less never
does. The outcome picks which two apply (success: `success_Destroy_*`; failure:
`fail_Destroy_*`). `Source` is the item that was used; `Target` is the item it was
used on. Amount is how much of the item's stack is taken, when it is in the player's
bags; an item being worn is taken off and consumed whole; any other item is
destroyed (`R:1122-1135`). The message is sent to the player when it is not empty
(`R:1136-1140`).

REQUIREMENTS (`R:769-981`). `index` is a RequirementType: 0 Target, 1 Source, 2
Player (`ACE.Entity/Enum/RequirementType.cs:5-7`); `VerifyRequirements` runs the
rows with index 0 against the target item, 1 against the source item, 2 against the
player (`R:774-778`, `R:827-832`). `stat` is a property of that object, from the
table's own property enum (int rows PropertyInt, and so on, `R:839-907`). `enum` is a
CompareType.

    *** A REQUIREMENT ROW BLOCKS THE CRAFT WHEN ITS COMPARISON IS TRUE. ***
    `VerifyRequirement` starts with `success = true` and sets it false when the
    comparison HOLDS: `case GreaterThan: if (prop > val) success = false`
    (`R:921-924`), and so for each of the eleven (`R:926-974`). The property is
    taken as 0 when the object lacks it (`prop ?? 0`). So a row reading "Target
    ItemWorkmanship LessThan 1" blocks a target whose workmanship is below 1, and the
    row's `message` is what the player is told (`R:977-978`, `R:1014-1015`). The old
    page's "blocks the craft when the comparison is met" is CONFIRMED.

    The comparisons (`R:915-981`, CompareType.cs:6-18); each BLOCKS when:
      0 GreaterThan        the property is greater than the value
      1 LessThanEqual      the property is at most the value
      2 LessThan           the property is less than the value
      3 GreaterThanEqual   the property is at least the value
      4 NotEqual           the property differs from the value
      5 NotEqualNotExist   the property is missing, or differs from the value
      6 Equal              the property equals the value
      7 NotExist           the property is missing
      8 Exist              the property is there
      9 NotHasBits         NONE of the value's bits are set in the property
     10 HasBits            ALL of the value's bits are set in the property
    (CompareType.cs:3 is marked "todo: verify" by ACE's authors; the code above is
    what runs.) Text rows (`R:983-1018`) understand only 4, 5, 6, 7 and 8; the other
    comparisons never block. Rows of the other five kinds compare numbers (a bool is 1
    or 0).

MOD GROUPS (`R:1180-1224` ModifyItem). Every `recipe_mod` group whose
`executes_On_Success` equals the outcome runs (`R:1186-1187`), in order, and does in
this order: health, stamina, mana of the PLAYER (`R:1189-1197`, `R:1226-1249`: the
amount is added; a negative amount costs, and health at 0 kills the player); then its
rows, one table at a time: bool, int, float, string, instance id, data id
(`R:1199-1216`); then, if the group's `data_Id` is not 0, the mutation script with that
id is run on the target (`R:1218-1220`, `R:1482-1505`).

A row's `index` is a ModificationType (`ModificationType.cs:5-12`) and picks the OBJECT
changed (`R:1156-1175` GetTargetMod): 0 and 4 the target item; 1 and 5 the source item;
2 and 6 the player; 3 and 7 the item the recipe just made (the target itself when
nothing was made: `result ?? target`, `R:1173`); any other number the target. The word
"Success" or "Failure" in the name is NOT read: only the group's
`executes_On_Success` decides when a row runs.

`source` is a RecipeSourceType (`RecipeSourceType.cs:5-7`): the object a copy reads
from: 0 Player, 1 the Source item (`R:1143-1154` GetSourceMod). 60 (Dye) and any other
number is not handled: ACE logs "unknown source type" and has no object.

`enum` is a ModificationOperation (ModificationOperation.cs:5-16), `stat` the
property, `value` its value. What runs, by value type (`R:1251-1475`):
      1 SetValue                the object's property is set to the value (all six types)
      2 Add                     the value is added to the property, a missing one
                                counting as 0 (int and float only: `R:1288-1292`, `1346-1350`)
      3 CopyFromSourceToTarget  the TARGET ITEM's property is set to the same property
                                of the `source` object (Player or Source item), 0 when
                                it has none; text: the object's own name when it has
                                none; instance ids: the source object's own id for
                                AllowedWielder and AllowedActivator. The row's `index`
                                is NOT used: the written object is always the target
                                item (`R:1293-1297`, `1351-1355`, `1383-1387`,
                                `1415-1419`, `1461-1465`)
      4 CopyFromSourceToResult  the made item's property is set to the PLAYER's (the
                                `source` column is not read here), text: the player's
                                name when it has none (`R:1298-1302`, `1388-1392`)
      7 AddSpell                int rows only: `stat` is a spell id, added to the object's
                                spellbook; `value` is not read (`R:1303-1309`)
      8 SetBitsOn               int only: the value's bits are turned on (`R:1310-1316`)
      9 SetBitsOff              int only: the value's bits are turned off (`R:1317-1323`)
      0 None, 5 Unknown1, 6 Unknown2   not handled: ACE logs a warning and does nothing
    Bool rows do SetValue only (`R:1259-1264`); float rows 1, 2, 3, 4 (`R:1339-1364`);
    text, instance id and data id rows 1, 3, 4 (`R:1376-1396`, `1408-1428`, `1454-1474`).

COLUMNS ACE'S SERVER NEVER READS. Searched for under `Source/ACE.Server`:
`recipe.unknown_1`, `recipe.data_Id`, `recipe_mod.unknown_7`, `recipe_mod.unknown_9`
and `recipe_mod.instance_Id` have no use there (they appear only in the database
model and writers, `ACE.Database`, and the GDLE converter, `ACE.Adapter`). A value in
them changes nothing the server does; they are kept as they are.
(`recipe_mod.data_Id` IS read: the mutation script above.)
"""
import math

from ..enums._generated import ENUMS

# ---- the form's sections: (heading, [(attribute, label, kind, help)]) --------------

# Each section says in plain words what it is for (`about`), shown on the form under
# its heading: a tooltip alone was not enough to learn the panel from.
SECTIONS = [
    ("Skill and Difficulty",
     "Leave the skill at None, or the difficulty at 0, and the recipe always works. Give "
     "both and the player rolls: the higher their skill is above the difficulty, the "
     "likelier a success, and they must have the skill at least Trained to try at all.",
     [
        ("skill", "Skill  (skill)", "skill",
         "The skill the player rolls to succeed. With both a skill and a difficulty "
         "above 0 there is a roll; with either at 0 the recipe always succeeds. The "
         "player must be at least Trained in it (RecipeManager.cs:151-198)."),
        ("difficulty", "Difficulty  (difficulty)", "int",
         "The roll's difficulty: chance = 1 - 1 / (1 + e^(0.03 x (skill - difficulty))). "
         "A player whose skill equals the difficulty succeeds half the time. "
         "Not read for a tinkering recipe (RecipeManager.cs:159-198, SkillCheck.cs:7-12)."),
    ]),
    ("Tinkering",
     "For salvage bags used on equipment only. Leave it at \"No\" for ordinary crafting "
     "(cooking, alchemy, fletching, quest items): then nothing here applies. Set, the "
     "server ignores the difficulty above and works the chance out from the salvage's "
     "material and workmanship and how often the item has been tinkered, and sends its "
     "own messages instead of the ones below.",
     [
        ("salvage_type", "Salvage Type  (salvage_Type)", "tinker",
         "0 is an ordinary recipe. Above 0 it is a tinkering recipe: the chance comes "
         "from the material and workmanship, not from the difficulty, and ACE sends its "
         "own message instead of the two below. Exactly 2 is imbuing, whose chance is "
         "divided by 3 (RecipeManager.cs:200-250, 1065-1074, 1566-1574)."),
    ]),
    ("SUCCESS",
     "When the craft works. The item made goes into the player's bags; leave it at 0 "
     "when the recipe only changes the item it is used on (that is done on the "
     "Modifications page).",
     [
        ("success_wcid", "Success WCID  (success_W_C_I_D - item rewarded)", "wcid",
         "The weenie made in the player's bags on success; 0 makes nothing. If it is "
         "not in the database the whole craft stops with an error (RecipeManager.cs:1034-1039)."),
        ("success_amount", "Amount  (success_Amount)", "int",
         "A stack size. 0 and 1 both make one item (RecipeManager.cs:1113-1114)."),
        ("success_message", "Success Message  (success_Message)", "text",
         "Sent as a crafting chat line after a success; not sent for a tinkering "
         "recipe (RecipeManager.cs:1065-1072)."),
    ]),
    ("FAIL",
     "When the skill roll fails. Only matters for a recipe with a roll: one that always "
     "works never gets here. Usually nothing is made and only the message is set.",
     [
        ("fail_wcid", "Fail WCID  (fail_W_C_I_D - item rewarded)", "wcid",
         "The weenie made in the player's bags on failure; 0 makes nothing "
         "(RecipeManager.cs:1031-1032, 1059-1060)."),
        ("fail_amount", "Amount  (fail_Amount)", "int",
         "A stack size. 0 and 1 both make one item (RecipeManager.cs:1113-1114)."),
        ("fail_message", "Fail Message  (fail_Message)", "text",
         "Sent as a crafting chat line after a failure; not sent for a tinkering "
         "recipe (RecipeManager.cs:1065-1072)."),
    ]),
]

# Columns every recipe file carries that the server's recipe code never looks at. They
# do nothing in game; they are kept, and shown only when asked for, so a file saved
# here is the file ACE-World wrote.
IGNORED_TITLE = "Columns the server ignores"
IGNORED_ABOUT = ("Every recipe file has these columns, but the server never looks at them, "
                 "so changing them changes nothing in game. They are here only so the file "
                 "is saved exactly as it was. You never need to fill them in.")
IGNORED = [
    ("unknown_1", "unknown_1", "int",
     "ACE's server never reads this column (nothing in Source/ACE.Server uses "
     "Recipe.Unknown1). Kept as it is."),
    ("data_id", "data_Id", "int",
     "ACE's server never reads the recipe's own data_Id (nothing in "
     "Source/ACE.Server uses Recipe.DataId; a mod group's data_Id is a different "
     "column and is read). Kept as it is."),
]

# salvage_Type as a choice (RecipeManager.cs:1566-1574: above 0 tinkering, exactly 2 imbuing)
TINKER_CHOICES = [(0, "No: an ordinary recipe"), (1, "Yes: tinkering"), (2, "Yes: imbuing")]

DESTROY_TITLE = "Destroy Source / Target"
DESTROY_ABOUT = ("Whether the crafting item and the item it is used on are consumed, set apart "
                 "for a success and for a failure. The chance is a number from 0 to 1: 0 means "
                 "never, 1 means always, 0.5 means half the time; each is rolled on its own. "
                 "\"How many\" is how many are taken from a stack (1 for a single item). A "
                 "typical recipe uses up the crafting item on success (chance 1, how many 1) "
                 "and leaves the rest at 0.")
DESTROY_LABELS = (("chance", "Chance (0 never, 1 always)", "float"),
                  ("amount", "Amount", "int"),
                  ("message", "Message", "text"))

# How a recipe runs, in the order the server does it; shown at the top of the panel.
HOW_IT_WORKS = (
    "How a recipe works: the player uses the crafting item on another item. If that pair "
    "is listed on the \"Cook Book\" page, this recipe starts. The server then checks the "
    "Requirements (any that blocks stops it), rolls the skill if there is one, makes the "
    "item for a success or a failure, destroys what \"Destroy Source / Target\" says, and "
    "last makes the changes on the Modifications page. The Source is the crafting item the "
    "player uses; the Target is the item it is used on.")
COOK_ABOUT = (
    "This page is the recipe's \"cook book\" (ACE's name for the table): the list of which "
    "item used on which item starts this recipe. The crafting item is the one the player "
    "uses (the source); the items it works on are the ones it is used on (the targets). A "
    "recipe with nothing here can never start. One crafting item can work on any number "
    "of items, and a recipe can have more than one crafting item.")

# the four destroy blocks: (heading, attribute stem, who it hits, when)
DESTROYS = [
    ("Destroy Source on Success", "success_destroy_source",
     "the source item (the one used)", "a success"),
    ("Destroy Target on Success", "success_destroy_target",
     "the target item (the one it was used on)", "a success"),
    ("Destroy Source on Fail", "fail_destroy_source",
     "the source item (the one used)", "a failure"),
    ("Destroy Target on Fail", "fail_destroy_target",
     "the target item (the one it was used on)", "a failure"),
]
DESTROY_HELP = {
    "chance": "Chance, 0 to 1, that {who} is destroyed after {when}. Rolled as "
              "random(0..1) < chance, so 1 always and 0 never "
              "(RecipeManager.cs:1025-1029).",
    "amount": "How much of {who} is taken. From a stack in the player's bags that "
              "many are used up; an item being worn is taken off and consumed whole; "
              "anything else is destroyed (RecipeManager.cs:1043-1054, 1120-1135).",
    "message": "Sent to the player when {who} is destroyed, if not empty "
               "(RecipeManager.cs:1136-1140).",
}

REQUIREMENT_RULE = ("A requirement BLOCKS the craft when its comparison is true of the "
                    "property (a missing property counts as 0). Its message is then "
                    "shown to the player. (RecipeManager.cs:915-981)")

OBJECTS_REQUIREMENT = {0: "the target item", 1: "the source item", 2: "the player"}
OBJECTS_MOD = {0: "the target item", 1: "the source item", 2: "the player",
               3: "the item that was made", 4: "the target item", 5: "the source item",
               6: "the player", 7: "the item that was made"}

COMPARE_BLOCKS = {
    0: "is greater than", 1: "is at most", 2: "is less than", 3: "is at least",
    4: "differs from", 5: "is missing, or differs from", 6: "equals", 7: "is missing",
    8: "is there", 9: "has none of the bits of", 10: "has all of the bits of",
}
COMPARE_TEXT = (4, 5, 6, 7, 8)             # the only ones a text requirement acts on
COMPARE_NO_VALUE = (7, 8)

OPERATION_HELP = {
    0: "Not handled by ACE: nothing happens.",
    1: "Sets the property to the value.",
    2: "Adds the value to the property (a missing one counts as 0).",
    3: "Sets the property on the TARGET item to the same property of the object in "
       "'Copy from' (the row's 'applies to' is not used).",
    4: "Sets the property on the item that was made to the PLAYER's property "
       "('Copy from' is not read).",
    5: "Not handled by ACE: nothing happens.",
    6: "Not handled by ACE: nothing happens.",
    7: "Adds the spell whose id is in the property column to the object's spellbook "
       "(the value is not read).",
    8: "Turns the value's bits on in the property.",
    9: "Turns the value's bits off in the property.",
}
# which operations ACE acts on, by value type (see the docstring for lines)
HANDLED_OPERATIONS = {
    "int": (1, 2, 3, 4, 7, 8, 9), "float": (1, 2, 3, 4), "string": (1, 3, 4),
    "i_i_d": (1, 3, 4), "d_i_d": (1, 3, 4), "bool": (1,),
}
SOURCES_HANDLED = (0, 1)

HEALTH_HELP = ("Added to the player's health when this group runs; negative costs "
               "health, and 0 or below kills (RecipeManager.cs:1189-1249).")
STAMINA_HELP = "Added to the player's stamina when this group runs (RecipeManager.cs:1193-1194)."
MANA_HELP = "Added to the player's mana when this group runs (RecipeManager.cs:1196-1197)."
EXECUTES_HELP = ("The group runs on a success when this is on, on a failure when it is "
                 "off. Nothing else decides it (RecipeManager.cs:1186-1187).")
MOD_DATA_HELP = ("If not 0, the mutation script with this id is run on the target after "
                 "the group's rows (RecipeManager.cs:1218-1220, 1482-1505).")
UNREAD = ("ACE's server never reads this column (nothing in Source/ACE.Server uses it). "
          "Kept as it is.")


def _choices(enum_name, only=None):
    out, seen = [], set()
    for name, value in (ENUMS.get(enum_name) or {}).items():
        if value in seen or (only is not None and value not in only):
            continue
        seen.add(value)
        out.append((value, name))
    return sorted(out)


# The skills a player can have now: ACE's own list, `SkillHelper.ValidSkills`
# (ACE.Entity/Enum/Skill.cs:221-261). The rest of the Skill enum is marked Retired or
# Unimplemented there (Skill.cs:14-66); a retired weapon skill on a recipe is rolled as
# the player's best current one (WorldObject.cs:1025-1036, RecipeManager.cs:176-181).
CURRENT_SKILLS = (
    "MeleeDefense", "MissileDefense", "ArcaneLore", "MagicDefense", "ManaConversion",
    "ItemTinkering", "AssessPerson", "Deception", "Healing", "Jump", "Lockpick", "Run",
    "AssessCreature", "WeaponTinkering", "ArmorTinkering", "MagicItemTinkering",
    "CreatureEnchantment", "ItemEnchantment", "LifeMagic", "WarMagic", "Leadership",
    "Loyalty", "Fletching", "Alchemy", "Cooking", "Salvaging", "TwoHandedCombat",
    "VoidMagic", "HeavyWeapons", "LightWeapons", "FinesseWeapons", "MissileWeapons",
    "Shield", "DualWield", "Recklessness", "SneakAttack", "DirtyFighting", "Summoning")


def skill_choices(retired=True):
    """[(id, name)] of ACE's skills, with 0 as 'None'; without `retired`, only the
    ones a player can have now (`CURRENT_SKILLS`)."""
    every = _choices("Skill")
    if retired:
        return every
    now = set(CURRENT_SKILLS)
    return [(v, n) for v, n in every if v == 0 or n in now]


def compare_choices(kind=None):
    only = COMPARE_TEXT if kind == "string" else None
    return _choices("CompareType", only)


def operation_choices(kind):
    return _choices("ModificationOperation", HANDLED_OPERATIONS[kind])


def source_choices():
    return _choices("RecipeSourceType", SOURCES_HANDLED)


def mod_objects():
    return _choices("ModificationType")


def name_of(enum_name, value):
    for name, v in (ENUMS.get(enum_name) or {}).items():
        if v == value:
            return name
    return None


def success_chance(skill, difficulty, boost=0):
    """The chance of success of an ordinary recipe for a player whose current value
    of the skill is `skill`: ACE's SkillCheck.GetSkillChance (SkillCheck.cs:7-12).
    `boost` is the Aura of the Craftsman bonus (RecipeManager.cs:193)."""
    x = 0.03 * (skill + boost - difficulty)
    chance = 1.0 - (1.0 / (1.0 + math.exp(max(min(x, 700.0), -700.0))))
    return min(1.0, max(0.0, chance))


def has_roll(recipe):
    """Whether the recipe rolls at all (RecipeManager.cs:151-157)."""
    if recipe.salvage_type > 0:
        return True
    return recipe.skill > 0 and recipe.difficulty > 0


def describe_requirement(row, prop_name):
    """One sentence for a requirement row: when it blocks."""
    obj = OBJECTS_REQUIREMENT.get(row.index, f"object {row.index}")
    how = COMPARE_BLOCKS.get(row.enum, f"compares (type {row.enum}) with")
    if row.enum in COMPARE_NO_VALUE:
        return f"Blocks the craft when {obj}'s {prop_name} {how}."
    return f"Blocks the craft when {obj}'s {prop_name} {how} {row.value}."


def describe_mod(row, prop_name):
    """One sentence for a mod row: what it does. `prop_name` is the property's name, or the
    spell's for an AddSpell row (whose stat is a SpellId)."""
    obj = OBJECTS_MOD.get(row.index, "the target item")
    op = row.enum
    src = {0: "the player", 1: "the source item"}.get(row.source, f"object {row.source}")
    if op == 1:
        return f"Sets {obj}'s {prop_name} to {row.value}."
    if op == 2:
        return f"Adds {row.value} to {obj}'s {prop_name}."
    if op == 3:
        return f"Sets the target item's {prop_name} to {src}'s."
    if op == 4:
        return f"Sets the made item's {prop_name} to the player's."
    if op == 7:
        return f"Adds the spell {prop_name} to {obj}."
    if op == 8:
        return f"Turns on the bits {row.value} of {obj}'s {prop_name}."
    if op == 9:
        return f"Turns off the bits {row.value} of {obj}'s {prop_name}."
    return "ACE does nothing for this operation."


def blocks(compare, prop, value, text=False):
    """Whether a requirement row stops the craft: `VerifyRequirement`, R:915-1018.

    `prop` is the object's property, None when it has none (a number then counts as
    0, except where the code asks whether it is there); `text` selects the text
    overload, which acts on comparisons 4 to 8 only (R:983-1013). True means the
    craft is blocked and the player is shown the row's message.
    """
    if text:
        if compare == 4:
            return (prop or "") != value
        if compare == 5:
            return prop is None or prop != value
        if compare == 6:
            return (prop or "") == value
        if compare == 7:
            return prop is None
        if compare == 8:
            return prop is not None
        return False
    p = 0 if prop is None else prop
    if compare == 0:
        return p > value
    if compare == 1:
        return p <= value
    if compare == 2:
        return p < value
    if compare == 3:
        return p >= value
    if compare == 4:
        return p != value
    if compare == 5:
        return prop is None or prop != value
    if compare == 6:
        return p == value
    if compare == 7:
        return prop is None
    if compare == 8:
        return prop is not None
    if compare == 9:
        return (int(p) & int(value)) == 0
    if compare == 10:
        return (int(p) & int(value)) == int(value)
    return False
