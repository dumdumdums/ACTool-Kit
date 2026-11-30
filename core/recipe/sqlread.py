"""Read a recipe .sql file into a RecipeFile.

The reading of SQL itself - tokens, strings, comments, rows - is the weenie reader's
(`core.weenie.sqlread.iter_statements`, which the corpus indexer also uses for tables
that are not weenies), so there is one tokenizer in the program. This module is
what turns its statements into a recipe, and it is strict in the same way: a table
or column ACE's recipe schema lacks is an error, not a warning, because this model has
a field for each column ACE has and a column it does not know would be lost on
the next save, quietly.

A file is, as ACE writes it (RecipeSQLWriter.cs:62-157 and CookBookSQLWriter.cs):

    DELETE FROM `recipe` WHERE `id` = N;
    INSERT INTO `recipe` ...                       the one row
    INSERT INTO `recipe_requirements_<kind>` ...   per kind that has rows
    INSERT INTO `recipe_mod` ...                   once per mod group
    SET @parent_id = LAST_INSERT_ID();             when that group has rows
    INSERT INTO `recipe_mods_<kind>` ...           the group's rows, @parent_id as owner
    DELETE FROM `cook_book` WHERE `recipe_Id` = N;
    INSERT INTO `cook_book` ...                    one row per source and target

`@parent_id` is what ties a mod row to its group: it means the recipe_mod row
inserted last. So a mods table is attached to the group above it, and one that
comes before any `SET @parent_id` of its own group would be attached to the wrong
group by MySQL, which is why it is refused.
"""
from ..weenie.sqlread import SqlParseError, iter_statements, read_text
from .model import (COOK_COLUMNS, KINDS, MOD_COLUMNS, RECIPE_COLUMNS, CookRow, ModGroup,
                    ModRow, Recipe, RecipeFile, Requirement, table_columns)

REQ_TABLES = {f"recipe_requirements_{k}": k for k in KINDS}
MOD_TABLES = {f"recipe_mods_{k}": k for k in KINDS}


class RecipeError(Exception):
    """A file that is not a recipe, or one this program will not guess at."""


def _columns(table, cols, want):
    if list(cols) != list(want):
        missing = [c for c in want if c not in cols]
        extra = [c for c in cols if c not in want]
        why = []
        if missing:
            why.append("lacks " + ", ".join(f"`{c}`" for c in missing))
        if extra:
            why.append("has " + ", ".join(f"`{c}`" for c in extra) + " ACE does not")
        if not why:
            why.append("lists its columns in another order than ACE writes them")
        raise RecipeError(f"`{table}` {'; '.join(why)}")


def _comment(row):
    c = row.get("_comment")
    return c if isinstance(c, str) else None


def parse(text, path=None):
    """The RecipeFile in a recipe .sql's text."""
    rf = RecipeFile(path=path)
    recipe = None
    group = None             # the mod group the last recipe_mod INSERT made
    parent_set = False       # its SET @parent_id has been seen
    deleted = None
    cook_deleted = None

    for kind, table, cols, rows in iter_statements(text, path):
        if kind == "delete":
            if table == "recipe" and cols == "id":
                deleted = rows
            elif table == "cook_book" and cols == "recipe_Id":
                cook_deleted = rows
            else:
                raise RecipeError(f"DELETE FROM `{table}` WHERE `{cols}` is not one "
                                  "a recipe file makes")
            continue
        if kind == "setvar":
            if table != "parent_id":
                raise RecipeError(f"SET @{table} is not one a recipe file makes")
            if group is None:
                raise RecipeError("SET @parent_id comes before any recipe_mod row")
            parent_set = True
            continue

        if table == "recipe":
            if recipe is not None:
                raise RecipeError("a second INSERT INTO `recipe` in one file")
            _columns(table, cols, [c for c, _a in RECIPE_COLUMNS])
            if len(rows) != 1:
                raise RecipeError(f"`recipe` has {len(rows)} rows; a recipe is one row")
            recipe = _recipe(rows[0])
            rf.recipe = recipe
        elif table in REQ_TABLES:
            if recipe is None:
                raise RecipeError(f"`{table}` rows come before the `recipe` row")
            k = REQ_TABLES[table]
            _columns(table, cols, table_columns(k))
            for r in rows:
                _owner(table, r["recipe_Id"], recipe.id)
                key = (r["index"], r["stat"], r["value"], r["enum"])
                recipe.requirements.append(Requirement(
                    k, r["index"], r["stat"], r["value"], r["enum"], r["message"],
                    kept=(key, _comment(r))))
        elif table == "recipe_mod":
            if recipe is None:
                raise RecipeError("`recipe_mod` rows come before the `recipe` row")
            _columns(table, cols, MOD_COLUMNS)
            if len(rows) != 1:
                raise RecipeError(f"`recipe_mod` has {len(rows)} rows in one INSERT; "
                                  "ACE writes one group to each")
            r = rows[0]
            _owner(table, r["recipe_Id"], recipe.id)
            group = ModGroup(r["executes_On_Success"], r["health"], r["stamina"],
                             r["mana"], r["unknown_7"], r["data_Id"], r["unknown_9"],
                             r["instance_Id"])
            recipe.groups.append(group)
            parent_set = False
        elif table in MOD_TABLES:
            k = MOD_TABLES[table]
            _columns(table, cols, table_columns(k, mods=True))
            if group is None or not parent_set:
                raise RecipeError(f"`{table}` rows with no `SET @parent_id = "
                                  "LAST_INSERT_ID();` after their recipe_mod row")
            for r in rows:
                if r["recipe_Mod_Id"] != "@parent_id":
                    raise RecipeError(f"`{table}` recipe_Mod_Id is "
                                      f"{r['recipe_Mod_Id']!r}, expected @parent_id")
                key = (r["index"], r["stat"], r["value"], r["enum"], r["source"])
                group.rows.append(ModRow(k, r["index"], r["stat"], r["value"], r["enum"],
                                         r["source"], kept=(key, _comment(r))))
        elif table == "cook_book":
            if recipe is None and deleted is None:
                raise RecipeError("`cook_book` rows with no recipe in the file")
            _columns(table, cols, COOK_COLUMNS)
            for r in rows:
                if recipe is not None:
                    _owner(table, r["recipe_Id"], recipe.id)
                lab = r.get("_labels") or {}
                rf.cook.append(CookRow(
                    r["source_W_C_I_D"], r["target_W_C_I_D"], r["last_Modified"],
                    read=(r["source_W_C_I_D"], r["target_W_C_I_D"],
                          lab.get("source_W_C_I_D"), lab.get("target_W_C_I_D"))))
        else:
            raise RecipeError(f"`{table}` is not a recipe table")

    if recipe is None:
        if deleted is None:
            raise RecipeError("no INSERT INTO `recipe` and no DELETE FROM `recipe`: "
                              "this is not a recipe file")
        if rf.cook:
            raise RecipeError("a file that deletes a recipe and adds cook book rows "
                              "without a recipe row")
        rf.deleted_id = deleted
    else:
        if deleted is not None and deleted != recipe.id:
            raise RecipeError(f"DELETE FROM `recipe` names {deleted} but the recipe "
                              f"inserted is {recipe.id}")
        if rf.cook and cook_deleted is not None and cook_deleted != recipe.id:
            raise RecipeError(f"DELETE FROM `cook_book` names {cook_deleted} but "
                              f"the recipe is {recipe.id}")
    return rf


def _owner(table, found, expected):
    if found != expected:
        raise RecipeError(f"`{table}` row belongs to recipe {found}, the file's "
                          f"recipe is {expected}")


def _recipe(row):
    r = Recipe()
    for column, attr in RECIPE_COLUMNS:
        setattr(r, attr, row[column])
    labels = row.get("_labels") or {}
    r.read_labels = {"success_wcid": (r.success_wcid, labels.get("success_W_C_I_D")),
                     "fail_wcid": (r.fail_wcid, labels.get("fail_W_C_I_D"))}
    return r


def parse_file(path):
    """The RecipeFile at `path`, with the line ending it was written with."""
    text, newline = read_text(path)
    rf = parse(text, path)
    rf.newline = newline
    return rf


__all__ = ["RecipeError", "SqlParseError", "parse", "parse_file"]
