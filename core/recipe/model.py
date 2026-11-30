"""A recipe as ACE's world database holds it, and nothing more.

ACE keeps crafting in six kinds of table (schema: `Database/Base/WorldBase.sql`,
ACEmulator/ACE @ 212e05e):

    recipe                  :200-227  one row: the roll, what is made, what is destroyed
    recipe_requirements_*   six tables: what must hold of the target, source, player
    recipe_mod              :237-251  a group of changes, run on success or on failure
    recipe_mods_*           six tables: the changes in a group, one per value type
    cook_book               :35-46    which source item used on which target item

and a `.sql` file in ACE-World's `4 CraftTable` folder is one recipe with all of its
rows, plus the cook book rows that point at it. So a `RecipeFile` is that: the recipe
(or none - 67 retail files are only a DELETE, marking a recipe removed), and the
cook book rows. What each field means is in `meaning.py`; how it is read and
written is `sqlread.py` and `sqlwrite.py`.

Every column of every table is kept. The old browser tool wrote 0 over `salvage_Type`,
`fail_Amount`, `unknown_1` and `data_Id` on every save, dropped a mod group's
health, stamina and mana when the group had no rows, and kept one mod group and
one cook book source; nothing here can lose a column because there is a
field for each, and a test counts them against the schema.

What a row's comment said when the file was read is kept (`kept`, `read_labels`,
`CookRow.read`): ACE builds those from its own weenie-name table, which may hold
names this program does not, and the writer falls back on what the file had rather
than lose it.
"""
from dataclasses import dataclass, field

# the value tables, in the order ACE writes them, with the property enum naming each
KINDS = ("int", "d_i_d", "i_i_d", "float", "string", "bool")
OWNERS = {"int": "PropertyInt", "d_i_d": "PropertyDataId", "i_i_d": "PropertyInstanceId",
          "float": "PropertyFloat", "string": "PropertyString", "bool": "PropertyBool"}

# (column, attribute) of the `recipe` table, in the column order ACE writes
RECIPE_COLUMNS = [
    ("id", "id"), ("unknown_1", "unknown_1"), ("skill", "skill"),
    ("difficulty", "difficulty"), ("salvage_Type", "salvage_type"),
    ("success_W_C_I_D", "success_wcid"), ("success_Amount", "success_amount"),
    ("success_Message", "success_message"),
    ("fail_W_C_I_D", "fail_wcid"), ("fail_Amount", "fail_amount"),
    ("fail_Message", "fail_message"),
    ("success_Destroy_Source_Chance", "success_destroy_source_chance"),
    ("success_Destroy_Source_Amount", "success_destroy_source_amount"),
    ("success_Destroy_Source_Message", "success_destroy_source_message"),
    ("success_Destroy_Target_Chance", "success_destroy_target_chance"),
    ("success_Destroy_Target_Amount", "success_destroy_target_amount"),
    ("success_Destroy_Target_Message", "success_destroy_target_message"),
    ("fail_Destroy_Source_Chance", "fail_destroy_source_chance"),
    ("fail_Destroy_Source_Amount", "fail_destroy_source_amount"),
    ("fail_Destroy_Source_Message", "fail_destroy_source_message"),
    ("fail_Destroy_Target_Chance", "fail_destroy_target_chance"),
    ("fail_Destroy_Target_Amount", "fail_destroy_target_amount"),
    ("fail_Destroy_Target_Message", "fail_destroy_target_message"),
    ("data_Id", "data_id"), ("last_Modified", "last_modified"),
]
# the attributes whose number is followed by a weenie's name in a comment
WCID_ATTRS = ("success_wcid", "fail_wcid")

MOD_COLUMNS = ["recipe_Id", "executes_On_Success", "health", "stamina", "mana",
               "unknown_7", "data_Id", "unknown_9", "instance_Id"]
COOK_COLUMNS = ["recipe_Id", "source_W_C_I_D", "target_W_C_I_D", "last_Modified"]

DEFAULT_STAMP = "2021-11-01 00:00:00"      # what ACE-World's own rows carry


def table_columns(kind, mods=False):
    """The columns of recipe_requirements_<kind> or recipe_mods_<kind>."""
    return (["recipe_Mod_Id" if mods else "recipe_Id", "index", "stat", "value", "enum",
             "source" if mods else "message"])


@dataclass
class Requirement:
    """One row of a recipe_requirements_* table.

    `index` says which object is tested (RequirementType: 0 target, 1 source,
    2 player); `enum` is the CompareType; the row BLOCKS the craft when the
    comparison is true of the object's property (meaning.py, REQUIREMENT_RULE).
    """
    kind: str
    index: int = 0
    stat: int = 0
    value: object = 0
    enum: int = 0
    message: object = None
    kept: object = None            # (what the row was, its comment) as read


@dataclass
class ModRow:
    """One row of a recipe_mods_* table: one change, made to one object.

    `index` is the ModificationType: which object, and (in its name only) whether
    on success or failure - what decides that is the group's `executes_on_success`.
    `enum` is the ModificationOperation; `source` the RecipeSourceType.
    """
    kind: str
    index: int = 0
    stat: int = 0
    value: object = 0
    enum: int = 1
    source: int = 0
    kept: object = None


@dataclass
class ModGroup:
    """One recipe_mod row and the recipe_mods_* rows that follow it."""
    executes_on_success: bool = True
    health: int = 0
    stamina: int = 0
    mana: int = 0
    unknown_7: bool = False
    data_id: int = 0
    unknown_9: int = 0
    instance_id: int = 0
    rows: list = field(default_factory=list)

    def of_kind(self, kind):
        return [r for r in self.rows if r.kind == kind]


@dataclass
class CookRow:
    """One cook_book row: using `source` on `target` runs the recipe."""
    source: int = 0
    target: int = 0
    last_modified: str = DEFAULT_STAMP
    read: object = None            # (source, target, source label, target label) as read


@dataclass
class Recipe:
    id: int = 0
    unknown_1: int = 0
    skill: int = 0
    difficulty: int = 0
    salvage_type: int = 0
    success_wcid: int = 0
    success_amount: int = 0
    success_message: object = None
    fail_wcid: int = 0
    fail_amount: int = 0
    fail_message: object = None
    success_destroy_source_chance: float = 0
    success_destroy_source_amount: int = 0
    success_destroy_source_message: object = None
    success_destroy_target_chance: float = 0
    success_destroy_target_amount: int = 0
    success_destroy_target_message: object = None
    fail_destroy_source_chance: float = 0
    fail_destroy_source_amount: int = 0
    fail_destroy_source_message: object = None
    fail_destroy_target_chance: float = 0
    fail_destroy_target_amount: int = 0
    fail_destroy_target_message: object = None
    data_id: int = 0
    last_modified: str = DEFAULT_STAMP
    requirements: list = field(default_factory=list)     # Requirement, in file order
    groups: list = field(default_factory=list)           # ModGroup
    read_labels: dict = field(default_factory=dict)      # attribute -> (value, label)

    def reqs_of_kind(self, kind):
        return [r for r in self.requirements if r.kind == kind]


@dataclass
class RecipeFile:
    """What one recipe .sql holds."""
    recipe: object = None          # a Recipe, or None for a file that only deletes
    deleted_id: object = None      # the id of a delete-only file
    cook: list = field(default_factory=list)
    newline: str = "\n"
    path: object = None

    @property
    def recipe_id(self):
        return self.recipe.id if self.recipe is not None else self.deleted_id


def new_recipe(recipe_id, stamp=DEFAULT_STAMP):
    """An empty recipe with an id: no roll, nothing made, nothing destroyed."""
    return RecipeFile(recipe=Recipe(id=recipe_id, last_modified=stamp))
