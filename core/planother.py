"""A project's other things in the Plan ("Home and Plan", piece 6): the rules of the "Other things" tab, pure, with no Qt and nothing read from disk.

An other-things row (`core.projectplan.OtherRow`) is a Kind (a quest row, event, recipe, landblock or
treasure table) and a name or number as typed. Its Status is a word, never saved but for Completed:

* **Planned**: a row only;
* **Made**: its file is in the project - worked out from the project's files as the index (`core.references`)
  read them, by the name or number (`made_file`): a quest or an event by its name (what comes before any "@",
  ignoring case, as ACE looks a quest up: `references.quest_name`), a recipe by its id, a treasure table by its
  treasure type, a landblock by its four hex digits (`0xA9B4`, `A9B4` and `0xA9B4FFFF` are the same one);
* **Completed**: ticked Completed in the Inspector; the tick wins over made.

**A name that cannot be one** (`problem`): in a quest's or an event's name an underscore is allowed and a space
never (`CLAUDE.md`: ACE takes the name as plain text, the toolkit keeps it to one word). The other kinds'
names are taken as typed, a number or not: a row whose number is not one the project has simply stays Planned.
"""
from . import references as RF
from .projectplan import OTHER_KINDS

QUEST_ROW, EVENT, RECIPE, LANDBLOCK, TREASURE = OTHER_KINDS
PLANNED, MADE, COMPLETED = "planned", "made", "completed"
STATUS_WORDS = {PLANNED: "Planned", MADE: "Made", COMPLETED: "Completed"}
LEGEND = {PLANNED: "a row only", MADE: "its file is in the project", COMPLETED: "you ticked Completed"}
# a kind's own words for what the index keeps
FILE_KIND = {QUEST_ROW: RF.QUEST_FILE, EVENT: RF.EVENT_FILE, RECIPE: RF.RECIPES, LANDBLOCK: RF.LANDBLOCKS,
             TREASURE: RF.TREASURE}
NAME_WORDS = {QUEST_ROW: "A quest's name", EVENT: "An event's name"}


def problem(kind, name):
    """A sentence saying why `name` cannot be a name of that kind, or "" when it can."""
    name = str(name or "").strip()
    if kind in (QUEST_ROW, EVENT) and any(c.isspace() for c in name):
        return (f"{NAME_WORDS[kind]} cannot hold a space: \"{name}\". An underscore is allowed "
                f"(\"{'_'.join(name.split())}\").")
    return ""


def _whole(text):
    text = str(text or "").strip().replace(",", "")
    return str(int(text)) if text.isdigit() else None


def _hex4(text):
    text = str(text or "").strip().replace(" ", "")
    if text[:2].lower() == "0x":
        text = text[2:]
    if len(text) == 8 and text[4:].lower() == "ffff":
        text = text[:4]
    if len(text) != 4:
        return None
    try:
        int(text, 16)
    except ValueError:
        return None
    return text.lower()


def key_of(kind, name):
    """What the index is asked for: a quest's or an event's name (as ACE looks it up, ignoring case), a
    recipe's id or a treasure table's type as a whole number, a landblock's four hex digits in lower case.
    None when the name is none of those (nothing to look for: the row stays Planned)."""
    if kind in (QUEST_ROW, EVENT):
        got = RF.quest_name(name).casefold()
        return got or None
    if kind in (RECIPE, TREASURE):
        return _whole(name)
    if kind == LANDBLOCK:
        return _hex4(name)
    return None


def same_thing(kind, a, b):
    """Whether two typed names are one thing of that kind (a CSV's match): the index's key when there is one,
    else the text ignoring case and the spaces round it."""
    ka, kb = key_of(kind, a), key_of(kind, b)
    if ka is not None and kb is not None:
        return ka == kb
    return " ".join(str(a).split()).casefold() == " ".join(str(b).split()).casefold()


def made_file(kept, kind, name, folders):
    """The project's file of that thing as the index last read it, or None (not there, or nothing to look for)."""
    key = key_of(kind, name)
    if key is None or kept is None or not folders:
        return None
    if kind in (QUEST_ROW, EVENT):
        return kept.named_file(FILE_KIND[kind], key, folders)
    return kept.numbered_file(FILE_KIND[kind], key, folders)


def status_of(row, made):
    """COMPLETED when ticked, else MADE when its file is in the project, else PLANNED."""
    if row.completed:
        return COMPLETED
    return MADE if made else PLANNED


def count_words(rows, made):
    """'6 rows · 3 made · 1 completed' (`made(row)`: whether the row's file is in the project)."""
    n = len(rows)
    return " · ".join((f"{n} row{'' if n == 1 else 's'}", f"{sum(1 for r in rows if made(r))} made",
                       f"{sum(1 for r in rows if r.completed)} completed"))
