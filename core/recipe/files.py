"""Recipe files on disk: what to call one, and reading a folder of them.

THE NAME. ACE-World names a recipe file `<id, five digits> <description>.sql`
(`RecipeSQLWriter.cs:15-60` GetDefaultFileName): the description is the name of the
weenie the recipe makes on success; failing that, the name of the cook book's
source, when every source that has a name has the same one; and when the made item
is the "Cooking Pot" and the source has a name, the source's. ACE swaps any character
the file system forbids for an underscore. This program never writes an underscore
into a file name, so a forbidden character, and an underscore a
weenie's name happens to have, become a space, and runs of spaces become one.
Every one of 2,766 retail names is reproduced from the file's own recipe and the names
in its comments, bar those that differ only by that rule (tests/test_recipes.py).

THE FOLDER. Whether a pair or an id is used twice can only be seen across files, so the
panel reads the folder the open file is in, on a thread, and hands the result to
`rules.check` as `others`. Reading is the same parser as opening one file; a file that
is not a recipe is skipped and counted, never fatal.
"""
import os
import re

from .sqlread import RecipeError, SqlParseError, parse_file

_FORBIDDEN = re.compile(r'[<>:"/\\|?*_\x00-\x1f]')


def clean(text):
    """A name safe in a file name, with no underscore and no doubled space."""
    return re.sub(r" {2,}", " ", _FORBIDDEN.sub(" ", text)).strip()


def description(rfile, names):
    """ACE's description for a recipe file's name, or None (GetDefaultFileName)."""
    recipe = rfile.recipe
    if recipe is None:
        return None
    desc = names.get(recipe.success_wcid)
    alt = None
    if rfile.cook:
        alt = names.get(rfile.cook[0].source)
        for c in rfile.cook[1:]:
            n = names.get(c.source)
            if n is not None and n != alt:
                alt = None
                break
    if not desc and alt:
        desc = alt
    if desc == "Cooking Pot" and alt:
        desc = alt
    return desc


def default_file_name(rfile, names):
    """`00323 Arrow.sql`: the name ACE-World would give this recipe's file."""
    name = f"{rfile.recipe_id:05d}"
    desc = description(rfile, names)
    if desc:
        name += " " + clean(desc)
    return name + ".sql"


def looks_like_recipe(path):
    """Whether the file begins the way ACE begins a recipe file. A folder of 50,000
    weenies is not parsed to find the few that are recipes: the first bytes say."""
    with open(path, "rb") as fh:
        head = fh.read(64).decode("utf-8", "replace").lstrip("\ufeff \t\r\n").upper()
    return head.startswith(("DELETE FROM `RECIPE`", "INSERT INTO `RECIPE`"))


def read_folder(folder, stop=None, on_file=None):
    """([RecipeFile], [(path, why)]) for every .sql directly in `folder`.

    `stop()` returning True ends the read early (the panel moved on);
    `on_file(done, total)` reports progress. Files that are not recipes are
    returned as (path, why), not raised; one that does not begin like a recipe file
    (`looks_like_recipe`) is passed over without a word.
    """
    paths = sorted(os.path.join(folder, n) for n in os.listdir(folder)
                   if n.lower().endswith(".sql"))
    found, skipped = [], []
    for i, p in enumerate(paths):
        if stop is not None and stop():
            break
        try:
            if not looks_like_recipe(p):
                continue
            found.append(parse_file(p))
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError) as e:
            skipped.append((p, str(e)))
        if on_file is not None:
            on_file(i + 1, len(paths))
    return found, skipped


def parse_wcids(text):
    """The weenie ids in pasted text: ([ids], [words that were not ids]).

    Anything between numbers is a separator - commas, spaces, new lines, tabs - and a
    word with a name in it is reported, not guessed at. Order kept, repeats kept (the
    caller says which are already there).
    """
    good, bad = [], []
    for word in re.split(r"[\s,;]+", text.strip()):
        if not word:
            continue
        if word.isdecimal():
            good.append(int(word))
        else:
            bad.append(word)
    return good, bad
