"""Write a RecipeFile as ACE's RecipeSQLWriter and CookBookSQLWriter write it.

Ported from `Source/ACE.Database/SQLFormatters/World/RecipeSQLWriter.cs` (the whole
file, lines 15-300) and `CookBookSQLWriter.cs:30-50`, at commit 212e05e of
ACEmulator/ACE @ aadedb3, the way `core/weenie/sqlwrite.py` ports the weenie writer, and with
its pieces (`csfmt`: C#'s enum ToString, FixNullFields, GetSQLString, padding). What
decides the bytes:

  * the `recipe` row: values in column order; a skill and each of the two weenie
    ids followed by a name comment (`:81-110`); `NULL` for a message that is null.
  * a requirement or mod row: `stat` padded to three characters (`:127`), and a
    trailing comment saying in words what the row does (`:121-189`). Requirement:
    `<RequirementType>.<property> <CompareType> <value>`. Mod: `On
    <RecipeSourceType>.<ModificationType> <ModificationOperation> <property> [value] to
    <object>`; an AddSpell row (operation 7) names the spell and leaves out the value
    (`:171`); a property whose value is an enum says so (`ImbuedEffect - Spellbook`).
  * a `recipe_mod` row: booleans as `True` / `False`, `data_Id` as `0x%08X` when it is
    above 0 (`:225`).
  * a cook_book row: the target padded to five characters (`CookBookSQLWriter.cs:44`).
  * sections are separated by one blank line; a file ends with a newline. ACE's
    own file writer is not in the repository, so this is what 2,766 retail files
    show (tests/test_recipes.py counts them).

Comments come from enums this program has generated from ACE's source, and from
weenie and spell names `lookups` holds. Where `lookups` lacks a name ACE had, the
comment the file was read with is kept (as the weenie writer does) rather than
dropped, so saving a file never costs it a name. A row that was changed gets no stale
comment: the kept one is used only while the row still is what it was.

Doubles (chances, float values) are written as C# writes a `double`: shortest text
that reads back, no `.0`, `E-05` for exponents. Nothing is rounded.
"""
from ..weenie.comments import MISSING, property_comment
from ..weenie.csfmt import enum_get_name, enum_to_string, fix_null_fields, pad_left, sql_string
from .model import KINDS, OWNERS, RECIPE_COLUMNS, WCID_ATTRS


class NoNames:
    """Lookups with nothing in them: every comment comes from the enums, or from
    what the file was read with."""
    weenie_names = {}
    spell_names = {}
    death_tier = {}
    wielded = {}


def dbl(value):
    """C#'s default text for a double: 1 not 1.0, 0.05, 1E-05."""
    if isinstance(value, bool):
        return "True" if value else "False"
    if value is None:
        return ""
    f = float(value)
    if f == f and f not in (float("inf"), float("-inf")) and f == int(f) and abs(f) < 1e15:
        return str(int(f))
    r = repr(f)
    if "e" in r:
        mant, exp = r.split("e")
        sign = "-" if exp.startswith("-") else "+"
        return f"{mant}E{sign}{int(exp.lstrip('+-')):02d}"
    return r


def _val(kind, v):
    """One value as the `value` column and the comment both show it."""
    if kind == "float":
        return dbl(v)
    if kind == "bool":
        return ("True" if v else "False") if isinstance(v, bool) else str(v)
    if kind == "string":
        return "" if v is None else str(v)
    return str(v)


def _s(v):
    """GetSQLString, with null as the nothing FixNullFields turns into NULL."""
    return sql_string(v) or ""


def _rows(lines_for, count):
    """SQLWriter.ValuesWriter: 'VALUES (' then '     , (' and ';' on the last."""
    out = []
    for i in range(count):
        line = ("VALUES (" if i == 0 else "     , (") + lines_for(i)
        if i == count - 1:
            line += ";"
        out.append(fix_null_fields(line))
    return out


def _property(kind, stat, value, lk):
    """(comment text, missing): `Name` or `Name - value name`, as ACE writes it
    after the user and operation. `missing` is True when ACE would have named
    the value from a table `lk` lacks."""
    owner = OWNERS[kind]
    if kind == "int":
        c = property_comment(owner, stat, value, lk)
        if c is MISSING:
            return enum_get_name(owner, stat), True
        return c, False
    return enum_get_name(owner, stat), False


def _requirement_comment(row, lk):
    name, missing = _property(row.kind, row.stat, row.value, lk)
    if missing and row.kept and row.kept[0] == (row.index, row.stat, row.value, row.enum) \
            and row.kept[1]:
        return row.kept[1]
    return (f"{enum_to_string('RequirementType', row.index)}.{name or ''} "
            f"{enum_to_string('CompareType', row.enum)} {_val(row.kind, row.value)}")


def _mod_comment(row, lk):
    name, missing = _property(row.kind, row.stat, row.value, lk)
    if missing and row.kept and row.kept[0] == (row.index, row.stat, row.value, row.enum,
                                                row.source) and row.kept[1]:
        return row.kept[1]
    where = enum_to_string("ModificationType", row.index)
    head = (f"On {enum_to_string('RecipeSourceType', row.source)}.{where} "
            f"{enum_to_string('ModificationOperation', row.enum)}")
    tail = f" to {where[7:]}"
    if row.kind != "int":
        return f"{head} {name or ''}{tail}"
    text = head + (f" {name}" if name is not None else "")
    if not ((name is not None and " - " in name) or row.enum == 7):
        text += f" {row.value}"
    if row.enum == 7:
        text += f" {enum_to_string('SpellId', row.stat)}"
    return text + tail


def _label(lk, value, kept):
    """The name after a weenie id: the lookup's, else the file's while unchanged."""
    name = lk.weenie_names.get(value)
    if name:
        return name
    if kept is not None and kept[0] == value and kept[1]:
        return kept[1]
    return ""


def _recipe_lines(recipe, lk):
    r = recipe
    skill = enum_get_name("Skill", r.skill) if r.skill != 0 else None
    labels = {a: _label(lk, getattr(r, a), r.read_labels.get(a)) for a in WCID_ATTRS}
    cols = ", ".join(f"`{c}`" for c, _a in RECIPE_COLUMNS)
    parts = [
        str(r.id), str(r.unknown_1), f"{r.skill} /* {skill or ''} */", str(r.difficulty),
        str(r.salvage_type), f"{r.success_wcid} /* {labels['success_wcid']} */",
        str(r.success_amount), _s(r.success_message),
        f"{r.fail_wcid} /* {labels['fail_wcid']} */", str(r.fail_amount),
        _s(r.fail_message),
        dbl(r.success_destroy_source_chance), str(r.success_destroy_source_amount),
        _s(r.success_destroy_source_message),
        dbl(r.success_destroy_target_chance), str(r.success_destroy_target_amount),
        _s(r.success_destroy_target_message),
        dbl(r.fail_destroy_source_chance), str(r.fail_destroy_source_amount),
        _s(r.fail_destroy_source_message),
        dbl(r.fail_destroy_target_chance), str(r.fail_destroy_target_amount),
        _s(r.fail_destroy_target_message),
        str(r.data_id), f"'{r.last_modified}'",
    ]
    return [f"INSERT INTO `recipe` ({cols})",
            fix_null_fields("VALUES (" + ", ".join(parts) + ");")]


def _req_block(recipe, kind, lk):
    rows = recipe.reqs_of_kind(kind)
    head = (f"INSERT INTO `recipe_requirements_{kind}` "
            "(`recipe_Id`, `index`, `stat`, `value`, `enum`, `message`)")

    def line(i):
        q = rows[i]
        value = _s(q.value) if kind == "string" else _val(kind, q.value)
        return (f"{recipe.id}, {q.index}, {pad_left(q.stat, 3)}, {value}, {q.enum}, "
                f"{_s(q.message)}) /* {_requirement_comment(q, lk)} */")
    return [head] + _rows(line, len(rows))


def _mod_block(rows, kind, lk):
    head = (f"INSERT INTO `recipe_mods_{kind}` "
            "(`recipe_Mod_Id`, `index`, `stat`, `value`, `enum`, `source`)")

    def line(i):
        m = rows[i]
        value = _s(m.value) if kind == "string" else _val(kind, m.value)
        return (f"@parent_id, {m.index}, {pad_left(m.stat, 3)}, {value}, {m.enum}, "
                f"{m.source}) /* {_mod_comment(m, lk)} */")
    return [head] + _rows(line, len(rows))


def _group_lines(recipe, group, lk):
    g = group
    data = f"0x{g.data_id:08X}" if g.data_id > 0 else str(g.data_id)
    values = (f"VALUES ({recipe.id}, {_val('bool', g.executes_on_success)}, {g.health}, "
              f"{g.stamina}, {g.mana}, {_val('bool', g.unknown_7)}, {data}, "
              f"{g.unknown_9}, {g.instance_id});")
    sections = [[("INSERT INTO `recipe_mod` (`recipe_Id`, `executes_On_Success`, `health`, "
                  "`stamina`, `mana`, `unknown_7`, `data_Id`, `unknown_9`, `instance_Id`)"),
                 fix_null_fields(values)]]
    if g.rows:
        sections.append(["SET @parent_id = LAST_INSERT_ID();"])
        for kind in KINDS:
            rows = g.of_kind(kind)
            if rows:
                sections.append(_mod_block(rows, kind, lk))
    return sections


def _cook_lines(rfile, lk):
    rid = rfile.recipe_id
    cook = rfile.cook

    def line(i):
        c = cook[i]
        src = _label(lk, c.source, None if c.read is None else (c.read[0], c.read[2]))
        tgt = _label(lk, c.target, None if c.read is None else (c.read[1], c.read[3]))
        return (f"{rid}, {c.source} /* {src} */, {pad_left(c.target, 5)} /* {tgt} */, "
                f"'{c.last_modified}')")
    return [f"DELETE FROM `cook_book` WHERE `recipe_Id` = {rid};"], \
           ["INSERT INTO `cook_book` (`recipe_Id`, `source_W_C_I_D`, `target_W_C_I_D`, "
            "`last_Modified`)"] + _rows(line, len(cook))


def write(rfile, lookups=None):
    """The text of `rfile`, with the line ending it was read with."""
    lk = lookups if lookups is not None else NoNames()
    sections = [[f"DELETE FROM `recipe` WHERE `id` = {rfile.recipe_id};"]]
    recipe = rfile.recipe
    if recipe is not None:
        sections.append(_recipe_lines(recipe, lk))
        for kind in KINDS:
            if recipe.reqs_of_kind(kind):
                sections.append(_req_block(recipe, kind, lk))
        for group in recipe.groups:
            sections.extend(_group_lines(recipe, group, lk))
    if rfile.cook:
        delete, insert = _cook_lines(rfile, lk)
        sections.extend([delete, insert])
    text = "\n\n".join("\n".join(s) for s in sections) + "\n"
    return text if rfile.newline == "\n" else text.replace("\n", rfile.newline)

