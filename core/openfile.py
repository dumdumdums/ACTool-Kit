"""File ▸ Open a file…: what kind of tab a file on disk opens as (step 14 of the window's rebuild;, item 4: "one File > Open a file... that looks at the file and opens the right kind of
tab (recipe, treasure table, quest row, event, as well as weenie, landblock, EmoteScript)", "your
pick"). No Qt here: the window asks for the file and opens the tab (`shell/frameitems.py`, `open_a_file`).

**How a kind is told**, by the tests that already tell it, none new:

- an EmoteScript file by its ".es" ending, as the EmoteScript tab's own Open a file… and the ES
  folder take one (`core/esfiles.py`, `SUFFIX`);
- every `.sql`, and a blank placeholder's file (`core.folderwalk.PLACEHOLDER`), by its statements, through `core.projectsql.classify_file`, the reader a project's
  folders are sorted by (never by the folder's name): the table of its first INSERT, or with none
  its first DELETE. `weenie` is a weenie, `landblock_instance` (and its links) a landblock,
  `recipe`/`cook_book` a recipe, `treasure_wielded`/`treasure_death` a treasure table, `quest` a
  quest row and `event` an event; `encounter` and `spell` are the Outdoor spawns and Spell files
  the window shows read-only (they open as those tabs).

Anything else is no kind: `kind_of` says what it is in words, for the line that says nothing was
opened. A file that cannot be read, is empty or too large says so in the same way.
"""
import os

from core import projectsql as S

WEENIE, LANDBLOCK, ES, RECIPE, TREASURE, QUEST, EVENT = (
    "weenie", "landblock", "es", "recipe", "treasure", "quest", "event")
SPAWNS, SPELL = "spawns", "spell"
ES_SUFFIX = ".es"

# the words a kind is called on the window's line ("Opened <file> as a recipe tab.")
WORDS = {WEENIE: "a weenie", LANDBLOCK: "a landblock", ES: "an EmoteScript file", RECIPE: "a recipe",
         TREASURE: "a treasure table", QUEST: "a quest row", EVENT: "an event",
         SPAWNS: "outdoor spawns", SPELL: "a spell"}

# the first table of a .sql (core.projectsql's `Other.table` or kind) -> the tab it opens as
_BY_TABLE = {"weenie": WEENIE, "landblock_instance": LANDBLOCK, "landblock_instance_link": LANDBLOCK,
             "encounter": SPAWNS, "spell": SPELL}
_BY_KIND = {S.RECIPE: RECIPE, S.TREASURE: TREASURE, S.QUEST: QUEST, S.EVENT: EVENT}

FILTER = ("Files the toolkit opens (*.sql *.es *.placeholder);;SQL (*.sql);;EmoteScript (*.es);;"
          "Blank placeholders (*.placeholder);;All files (*)")
NOT_A_KIND = "{file} was not opened: {what}. The toolkit opens weenies, landblocks, recipes, treasure " \
             "tables, quest rows, events and EmoteScript files."


def kind_of(path):
    """(kind, why): one of the kinds above and "", or None and what the file is in words."""
    if not path or not os.path.isfile(path):
        return None, "it is not there"
    if path.lower().endswith(ES_SUFFIX):
        return ES, ""
    other = S.classify_file(path)
    if other.kind in S.BROKEN:
        return None, f"it is {other.kind}" + (f" ({other.why})" if other.why else "")
    got = _BY_KIND.get(other.kind) or _BY_TABLE.get(other.table)
    if got is not None:
        return got, ""
    if other.table:
        return None, f"its first table is `{other.table}`"
    return None, "no table in it the toolkit reads"


def not_opened(path, why):
    """The line for a file no kind takes."""
    return NOT_A_KIND.format(file=os.path.basename(path) or path, what=why)
