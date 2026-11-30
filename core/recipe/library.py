"""The library of stock recipes: every recipe ACE-World and its patches have, as rows
to sort and search, and any one of them as a copy to start a new recipe from. No Qt.

**Where the recipes come from.** One of three places, decided by `core.baseace`
(`sources`) and said on the page:

* the base ACE library shipped with the program (`core/baselib.py`), when no base
  ACE folder with recipe files is set: every recipe entry parsed once on the panel's
  worker and the rows kept in the cache folder under the library's identity
  (`read_library`); a recipe's text is read from the library when it is opened.
  Measured (container, 2 cores shared, Nov 15, the real library): 7,272 recipes
  parsed in 0.85s the first time, read back from the cache in 0.05s (the shipped
  table 0.11s), the same rows and the same texts as the shipped table, all 7,272;
* the table shipped with the program, `core/data/stock recipes.json.gz`, made by
  `tools/build recipes.py` from ACEmulator's ACE-World-16PY and its patches. It holds
  each recipe's row here (`Entry`) and the very text of its file, so a copy opens as
  the file would. It is read now only when the base ACE library is missing;
* the recipe folders of the base ACE folder (`core.baseace`), when one is set and
  has any: read on the panel's worker, each file's `Entry` kept in the cache folder
  by the file's size and mtime, so a second reading parses only what changed. A
  recipe's text is then read from its file when it is opened.

**Which file is a recipe's.** Folders are taken in the order given, the most
authoritative first, and the first that has a recipe id wins - the patches before
ACE-World. A file that only deletes a recipe (`DELETE FROM recipe` and nothing more:
how ACE-World's patches mark a recipe removed, 67 of them) wins the same way, and
that recipe is then not in the library: the server no longer has it.

**What a row holds.** The recipe's id, skill and difficulty (`recipe.skill`, a
`Skill`; `recipe.difficulty`; `recipe.salvage_Type`, which makes it a tinkering
recipe whose chance is not the difficulty's: `core/recipe/meaning.py`), what a
success and a failure make, how many mod groups it has, and its cook book as
(crafting item, [items it is used on]) in file order: a `cook_book` row is "this
source used on this target runs this recipe" (WorldBase.sql:35-46).

**Searching.** By the recipe's id (digits anywhere in it), by a weenie id (a crafting
item, an item it is used on, what it makes) and by any of their names: the names
matching the text are found once a search (44,731 names, a few milliseconds) and a
row is kept when it holds one of those weenies. Rows are also narrowed to one skill.

**A copy.** `copy_as` is the recipe read from its text with another id and no path:
nothing of the stock recipe is written, and Save in the editor is "Save as" where the
user says, never the base folder.
"""
import gzip
import hashlib
import json
import os
import re

from core import safewrite
from . import meaning
from .sqlread import RecipeError, SqlParseError, parse, parse_file
from .files import looks_like_recipe

SHIPPED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "data", "stock recipes.json.gz")
VERSION = 1
CACHE_VERSION = 1
COLUMNS = ("Recipe id", "Success makes", "Crafting item", "Used on", "Pairs", "Skill",
           "Difficulty")
C_ID, C_MAKES, C_SOURCE, C_TARGET, C_PAIRS, C_SKILL, C_DIFF = range(7)
NO_SKILL = "No skill (always works)"
TINKER = "tinkering"


class Entry:
    """One stock recipe, as a row. `pairs` is [(source, [targets])] in file order;
    `text` the file's own text when it is shipped, else None and `path` is its file."""
    __slots__ = ("id", "skill", "difficulty", "salvage", "made", "amount", "fail",
                 "groups", "pairs", "text", "path", "weenies", "count")

    def __init__(self, rid, skill, difficulty, salvage, made, amount, fail, groups, pairs,
                 text=None, path=None):
        self.id, self.skill, self.difficulty, self.salvage = rid, skill, difficulty, salvage
        self.made, self.amount, self.fail, self.groups = made, amount, fail, groups
        self.pairs = [(s, list(ts)) for s, ts in pairs]
        self.text, self.path = text, path
        held = {made, fail}
        self.count = 0
        for s, ts in self.pairs:
            held.add(s)
            held.update(ts)
            self.count += len(ts)
        held.discard(0)
        self.weenies = frozenset(held)

    def packed(self):
        """Plain lists, for JSON: everything but the text and the path."""
        return [self.id, self.skill, self.difficulty, self.salvage, self.made, self.amount,
                self.fail, self.groups, self.pairs]

    def first(self):
        """(the first crafting item, the first item it is used on), or (0, 0)."""
        if not self.pairs:
            return 0, 0
        s, ts = self.pairs[0]
        return s, (ts[0] if ts else 0)


def entry_of(rfile, text=None):
    """The Entry of a RecipeFile that has a recipe."""
    r = rfile.recipe
    pairs, at = [], {}
    for c in rfile.cook:
        if c.source not in at:
            at[c.source] = len(pairs)
            pairs.append((c.source, []))
        pairs[at[c.source]][1].append(c.target)
    return Entry(r.id, r.skill, r.difficulty, r.salvage_type, r.success_wcid,
                 r.success_amount, r.fail_wcid, len(r.groups), pairs, text, rfile.path)


class Library:
    """`entries` by recipe id, in id order; `said`, where they came from in words;
    `removed`, the ids a delete-only file took out; `unread` [(path, why)]."""

    def __init__(self, entries=(), said="", removed=(), unread=(), shipped=False):
        self.entries = sorted(entries, key=lambda e: e.id)
        self.said, self.removed, self.unread = said, sorted(removed), list(unread)
        self.shipped = shipped
        self.by_id = {e.id: e for e in self.entries}
        self._pairs = None

    def pair_owners(self, pair):
        """The ids of the stock recipes whose cook book has this (source, target) pair,
        found from a lookup built the first time it is asked."""
        if self._pairs is None:
            got = {}
            for e in self.entries:
                for s, ts in e.pairs:
                    for t in ts:
                        got.setdefault((s, t), []).append(e.id)
            self._pairs = got
        return self._pairs.get(pair, ())

    def highest(self):
        return self.entries[-1].id if self.entries else 0

    def skills(self):
        """[(skill, how many recipes)] for the skills the library uses, by number."""
        got = {}
        for e in self.entries:
            got[e.skill] = got.get(e.skill, 0) + 1
        return sorted(got.items())


# ---- the shipped table ------------------------------------------------------------
def pack(entries, made_from):
    """The bytes of the shipped table: every entry's row and text, gzipped JSON."""
    blob = {"version": VERSION, "from": made_from,
            "recipes": [e.packed() + [e.text] for e in sorted(entries, key=lambda e: e.id)]}
    raw = json.dumps(blob, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return gzip.compress(raw, 9, mtime=0)


def read_shipped(path=None):
    """The Library shipped with the program; an empty one, saying why, when the
    table is not there or is not one this version reads."""
    path = path or SHIPPED
    try:
        with gzip.open(path, "rb") as fh:
            blob = json.loads(fh.read().decode("utf-8"))
        if blob.get("version") != VERSION:
            raise ValueError("it is of another version")
        entries = [Entry(*row[:9], text=row[9]) for row in blob["recipes"]]
    except (OSError, ValueError, TypeError, KeyError, IndexError, EOFError) as err:
        return Library(said=f"The shipped recipe table could not be read ({err}).",
                       shipped=True)
    return Library(entries, f"{len(entries):,} stock recipes, from the table shipped with "
                            f"the toolkit ({blob.get('from') or 'ACE-World'})", shipped=True)


# ---- the built-in base ACE library ------------------------------------------------
LIB_CACHE_VERSION = 1


def read_library(lib, cache_root=None, should_stop=None):
    """The Library of the base ACE library's recipe entries (`core/baselib.py`): every
    recipe ACE-World and its patches have, the patches' deletes already applied by
    the library's builder. Each entry is parsed once; the rows are kept in the cache
    folder under the library's own identity (`Library.identity`), so a new library
    is parsed again and the same one is not. A recipe's text is read from the library
    when it is opened (its `path` is a `baseace.LibPath`)."""
    from .. import baseace
    ident = lib.identity()
    cache_file = os.path.join(cache_root, "base ace library recipes.json") if cache_root else None
    rows, paths = None, None
    if cache_file:
        try:
            with open(cache_file, encoding="utf-8") as fh:
                blob = json.load(fh)
            if blob.get("version") == LIB_CACHE_VERSION and blob.get("identity") == ident:
                rows, paths = blob["recipes"], {int(k): v for k, v in blob["paths"].items()}
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            rows = None
    unread = []
    if rows is None:
        paths = lib.paths(baseace.RECIPES)
        rows = []
        for key, data in lib.each(baseace.RECIPES):
            if should_stop is not None and should_stop():
                return Library(said="Reading the Base ACE library's recipes was stopped.")
            try:
                rf = parse(data.decode("utf-8-sig").replace("\r\n", "\n"), None)
            except (RecipeError, SqlParseError, UnicodeDecodeError, KeyError) as err:
                unread.append((paths.get(key, str(key)), str(err)))
                continue
            if rf.recipe is not None:
                rows.append(entry_of(rf).packed())
        if cache_file and not unread:
            _save_blob(cache_file, {"version": LIB_CACHE_VERSION, "identity": ident,
                                    "recipes": rows, "paths": paths})
    entries = [Entry(*r, path=baseace.LibPath(baseace.RECIPES, r[0], paths[r[0]])) for r in rows]
    bad = f"; {len(unread):,} did not read" if unread else ""
    return Library(entries, f"{len(entries):,} stock recipes, from {baseace.library_said()}{bad}",
                   unread=unread, shipped=True)


def _save_blob(path, blob):
    """Never raises: what cannot be cached is read again next time."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safewrite.write_text(path, json.dumps(blob, separators=(",", ":")))
    except (OSError, ValueError, TypeError):
        pass


# ---- the base ACE folder's recipe folders -----------------------------------------
def sql_files(folder):
    """Every .sql under a folder, in a stable order, skipping dot-folders."""
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
        for name in sorted(names):
            if name.lower().endswith(".sql"):
                yield os.path.join(dirpath, name)


def read_one(path):
    """What one file is: ("recipe", packed Entry), ("deleted", id), ("other", None)
    for a file that is not a recipe's, or ("unread", why)."""
    try:
        if not looks_like_recipe(path):
            return "other", None
        rf = parse_file(path)
    except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError) as err:
        return "unread", str(err)
    if rf.recipe is None:
        return "deleted", rf.deleted_id
    return "recipe", entry_of(rf).packed()


def _cache_path(folder, root):
    full = os.path.abspath(folder)
    safe = re.sub(r"[^0-9A-Za-z]+", "-", full).strip("-")
    return os.path.join(root, f"{safe[-60:]}-{hashlib.sha1(full.encode('utf-8')).hexdigest()[:10]}.json")


def _load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            blob = json.load(fh)
    except (OSError, ValueError):
        return {}
    if isinstance(blob, dict) and blob.get("version") == CACHE_VERSION \
            and isinstance(blob.get("files"), dict):
        return blob["files"]
    return {}


def _save(path, files):
    """Never raises: a folder that cannot be cached is read again, not lost."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safewrite.write_text(path, json.dumps({"version": CACHE_VERSION, "files": files},
                                              separators=(",", ":")))
    except (OSError, ValueError, TypeError):
        pass


def read_folders(folders, cache_root=None, should_stop=None, on_progress=None, read=read_one):
    """The Library of the recipe files under the folders, the first folder that has
    a recipe id winning. `read` is how one file is read (a test counts its calls)."""
    by_id, removed, unread, files = {}, set(), [], 0
    for folder in folders:
        if should_stop is not None and should_stop():
            break
        cache_file = _cache_path(folder, cache_root) if cache_root else None
        old = _load(cache_file) if cache_file else {}
        new, changed = {}, False
        paths = list(sql_files(folder))
        for i, path in enumerate(paths, 1):
            if should_stop is not None and should_stop():
                break
            try:
                st = os.stat(path)
            except OSError as err:
                unread.append((path, f"could not be opened - {err.strerror or err}"))
                continue
            kept = old.get(path)
            if kept is not None and len(kept) == 4 and kept[0] == st.st_size \
                    and kept[1] == st.st_mtime_ns:
                what, got = kept[2], kept[3]
            else:
                what, got = read(path)
                changed = True
            new[path] = [st.st_size, st.st_mtime_ns, what, got]
            files += 1
            if what == "unread":
                unread.append((path, got))
            elif what == "deleted":
                if got not in by_id:
                    removed.add(got)
            elif what == "recipe" and got[0] not in by_id and got[0] not in removed:
                by_id[got[0]] = Entry(*got, path=path)
            if on_progress is not None and i % 200 == 0:
                on_progress(i, len(paths))
        else:
            if cache_file and (changed or len(new) != len(old)):
                _save(cache_file, new)
    gone = f"; {len(removed):,} removed by a delete-only file" if removed else ""
    bad = f"; {len(unread):,} file(s) did not read" if unread else ""
    said = (f"{len(by_id):,} stock recipes, from your Base ACE folder ({files:,} files in "
            f"{len(folders)} recipe folder{'s' if len(folders) != 1 else ''}{gone}{bad})")
    return Library(by_id.values(), said, removed, unread)


# ---- what a row says ---------------------------------------------------------------
def skill_name(skill):
    """ACE's name for a recipe's skill; 0 is no skill at all (`meaning.has_roll`)."""
    if not skill:
        return NO_SKILL
    return meaning.name_of("Skill", skill) or str(skill)


def _named(names, wcid):
    return names.get(wcid) or f"weenie {wcid}"


def made_text(e, names):
    if e.made:
        return _named(names, e.made) + (f" x{e.amount}" if e.amount != 1 else "")
    return "(changes the item)" if e.groups else "(nothing)"


def difficulty_text(e):
    return TINKER if e.salvage else str(e.difficulty)


def row_of(e, names):
    """(the seven shown texts, the seven sort keys, the Entry)."""
    s, t = e.first()
    more_s = f"  (+{len(e.pairs) - 1} more)" if len(e.pairs) > 1 else ""
    more_t = f"  (+{e.count - 1} more)" if e.count > 1 else ""
    shown = (str(e.id), made_text(e, names),
             (_named(names, s) + more_s) if s else "(none)",
             (_named(names, t) + more_t) if t else "(none)",
             str(e.count), skill_name(e.skill), difficulty_text(e))
    keys = (e.id, shown[1].casefold(), shown[2].casefold(), shown[3].casefold(), e.count,
            shown[5].casefold(), (1, 0) if e.salvage else (0, e.difficulty))
    return shown, keys, e


class Names:
    """The weenie names, casefolded once, to find which weenies a text names."""

    def __init__(self, names):
        self.names = names
        self._folded = None

    def matching(self, text):
        """{wcid} of the weenies whose name holds the text (already casefolded)."""
        if self._folded is None:
            self._folded = [(w, n.casefold()) for w, n in self.names.items()]
        return {w for w, n in self._folded if text in n}


def search(rows, text="", skill=None, names=None):
    """The rows (as `row_of` makes them) that hold the text and are of the skill.
    `names` is a `Names`; without it only numbers are searched for."""
    t = text.strip().casefold()
    if skill is not None:
        rows = [r for r in rows if r[2].skill == skill]
    if not t:
        return list(rows)
    wanted = names.matching(t) if names is not None else set()
    number = t if t.isdecimal() else None
    if number is not None:
        wanted.add(int(number))
    out = []
    for r in rows:
        e = r[2]
        if (number is not None and number in str(e.id)) or not wanted.isdisjoint(e.weenies):
            out.append(r)
    return out


def detail(e, names, limit=400):
    """A recipe in plain lines: what it is, and every crafting item with what it is
    used on (no more than `limit` lines of them, the rest counted)."""
    lines = [f"Recipe {e.id}: {made_text(e, names)}",
             f"Skill: {skill_name(e.skill)}; difficulty: {difficulty_text(e)}"
             + (f"; {e.groups} mod group{'s' if e.groups != 1 else ''}" if e.groups else "")]
    if e.fail:
        lines.append(f"A failure makes: {_named(names, e.fail)} ({e.fail})")
    lines.append(f"{e.count:,} pair{'s' if e.count != 1 else ''} in its cook book"
                 + (":" if e.count else "."))
    left = limit
    for s, ts in e.pairs:
        if left <= 0:
            break
        lines.append(f"  {_named(names, s)} ({s}) used on:")
        for t in ts[:left]:
            lines.append(f"      {_named(names, t)} ({t})")
        left -= len(ts[:left])
    if e.count > limit:
        lines.append(f"  … and {e.count - limit:,} more pairs: open a copy to see them all.")
    return "\n".join(lines)


# ---- one recipe, whole --------------------------------------------------------------
def text_of(e):
    """(the recipe file's text, its line ending). Raises OSError when a folder's
    file has gone."""
    if e.text is not None:
        return e.text, "\n"
    if hasattr(e.path, "read_text"):          # the base ACE library's (baseace.LibPath)
        return e.path.read_text()
    from ..weenie.sqlread import read_text
    return read_text(e.path)


def open_whole(e):
    """The stock recipe as a RecipeFile with no path: it can be read and edited, and
    saved only somewhere the user names."""
    text, newline = text_of(e)
    rf = parse(text, None)
    rf.newline = newline
    return rf


def copy_as(e, new_id):
    """A copy of the stock recipe under another id, with no path."""
    rf = open_whole(e)
    rf.recipe.id = new_id
    return rf
