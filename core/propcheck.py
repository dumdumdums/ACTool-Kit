"""What a property table's cell may hold, and why not when it may not (a tester's note
20: "you probably want to put type validation on all the columns though").

One check for every table that edits a weenie's properties, so the Weenies panel's
tabs, and any other table or pane that edits them, refuse the same things for the same
reasons. Each check returns what to keep, a refusal (the value is not kept and the
cell goes back to what is stored), and a warning (the value is kept, and he is told).

What the database takes, read in ACE's source (ACEmulator/ACE @ aadedb3 at
7aab12b, `Database/Base/WorldBase.sql`):

- every property table's `type` is `smallint unsigned` (0 to 65,535), and each has a
  unique key on (object, type) - `wcid_int_type_uidx` and its siblings - so a weenie
  holds one row of each type per table;
- `value` is `int` for Int (`:1130`), `bigint` for Int64 (`:1148`), `bit(1)` for Bool
  (`:905`), `double` for Float (`:1060`), `text` for String (`:1251`), and
  `int unsigned` for Data ID and Instance ID (`:945`, `:1112`).

ACE itself checks none of it: `/import-sql` hands the file's text to the database as
it is (`ImportSQL`, `Source/ACE.Server/Command/Handlers/DeveloperContentCommands.cs:
1215-1229`), and sets no SQL mode anywhere in `Source/`. So a value too big for its
column, or a second row of one type, is the database's to refuse or bend - which it
does by its own settings, not ACE's - and the file may go in only part way. The
toolkit refuses them where they are typed instead.

What is only unusual is kept and said: a type ACE's enums do not name, and a value not
among the ones ACE's enums name for that property (`core/propmeta.py`: the value
lists suggest and do not restrict, on purpose - content uses values ACE never
declared). Strings take any text.
"""
import math

from .propmeta import PROPERTY_OWNERS, describe, value_choices, is_flags

TYPE_MAX = 65535                                   # smallint unsigned
RANGES = {                                         # what each value column holds
    "weenie_properties_int": (-2**31, 2**31 - 1),
    "weenie_properties_int64": (-2**63, 2**63 - 1),
    "weenie_properties_d_i_d": (0, 2**32 - 1),
    "weenie_properties_i_i_d": (0, 2**32 - 1),
}
WORDS = {                                          # the table as its tab names it
    "weenie_properties_int": "Int",
    "weenie_properties_int64": "Int64",
    "weenie_properties_bool": "Bool",
    "weenie_properties_float": "Float",
    "weenie_properties_string": "String",
    "weenie_properties_d_i_d": "Data ID",
    "weenie_properties_i_i_d": "Instance ID",
}


def whole(text):
    """A whole number typed in decimal or 0x hex (with a sign), or None."""
    t = str(text).strip().replace(",", "")
    neg = t.startswith("-")
    body = t[1:] if t[:1] in "+-" else t
    try:
        n = int(body, 16) if body.lower().startswith("0x") else int(body, 10)
    except ValueError:
        return None
    return -n if neg else n


def prop_name(table, type_id):
    """"Bonded (33)", or "Int 9999" for a type ACE's enums do not name."""
    name = describe(PROPERTY_OWNERS.get(table, ""), type_id)
    return f"{name} ({type_id})" if name else f"{WORDS.get(table, table)} {type_id}"


def check_type(table, text, others=()):
    """(type, refusal, warning) for a type typed into the Type column. `others`: the
    types the table's other rows hold - a second row of one type is refused, as the
    database's unique key would."""
    ty = whole(text)
    if ty is None:
        return None, f'"{str(text).strip()}" is not a property number: type the number, such as 33.', ""
    if not 0 <= ty <= TYPE_MAX:
        return None, f"{ty:,} is not a property number: they run from 0 to {TYPE_MAX:,}.", ""
    if ty in others:
        return None, (f"{prop_name(table, ty)} is already a row on this tab: a weenie holds one of each "
                      "property, so change that row instead."), ""
    if not describe(PROPERTY_OWNERS.get(table, ""), ty):
        return ty, "", (f"ACE names no {WORDS.get(table, table)} property {ty}: kept as typed, "
                        "but the server will not know what it is for.")
    return ty, "", ""


def _known(table, type_id, value):
    """True when the value is one ACE's enums name for this property (or a mix of its
    flags), or when the property has no list of values at all."""
    owner = PROPERTY_OWNERS.get(table, "")
    choices = value_choices(owner, type_id)
    if not choices:
        return True
    named = {v for v, _l in choices}
    if is_flags(owner, type_id):
        union = 0
        for v in named:
            union |= v
        return value & ~union == 0
    return value in named


def check_value(table, type_id, text):
    """(value, refusal, warning) for a value typed into a property's Value column.

    Int, Int64, Data ID and Instance ID take a whole number in their column's range,
    in decimal or 0x hex; Bool takes True or False; Float any finite number, kept at
    full precision; String any text. A refusal says why; a value outside the ones
    ACE's enums name for the property is kept with a warning."""
    if table == "weenie_properties_string":
        return text, "", ""
    t = str(text if text is not None else "").strip()
    what = prop_name(table, type_id)
    if not t:
        return None, (f"{what} needs a value; to take the property off the weenie, pick its row "
                      "and Remove selected."), ""
    if table == "weenie_properties_bool":
        if t.lower() in ("true", "false"):
            return t.lower() == "true", "", ""
        return None, f'{what} is True or False, not "{t}".', ""
    if table == "weenie_properties_float":
        try:
            v = float(t.replace(",", ""))
        except ValueError:
            return None, f'{what} takes a number, such as 1.5; "{t}" is not one.', ""
        if not math.isfinite(v):
            return None, f"{what} takes a number the database can hold; {t} is not one.", ""
        return v, "", ""
    v = whole(t)
    if v is None:
        return None, f'{what} takes a whole number, such as 25 or 0x0600127D; "{t}" is not one.', ""
    low, high = RANGES.get(table, (-2**63, 2**63 - 1))
    if not low <= v <= high:
        hint = ""
        if table == "weenie_properties_int" and 2**31 <= v < 2**32:
            hint = f" Written as a signed number, that is {v - 2**32:,}."
        return None, (f"{what} holds {low:,} to {high:,} ({WORDS[table]}); {v:,} does not fit, "
                      f"and the database would not take it.{hint}"), ""
    if not _known(table, type_id, v):
        return v, "", f"{v} is not one of the values ACE names for {what}: kept as typed."
    return v, "", ""
