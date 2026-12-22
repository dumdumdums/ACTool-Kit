"""Problems a recipe has, each said in a sentence and each traced to ACE's code.

Only rules the source supports (see `meaning.py` for the code read; `R` is
`Source/ACE.Server/Managers/RecipeManager.cs`, ACEmulator/ACE @ 212e05e).
Three severities:

  error    ACE or MySQL fails: the INSERT is refused, or the craft stops with an error.
  warning  the row does nothing, or does something other than what it says.
  note     a fact worth knowing that is not a fault.

`check(rfile, lookups, others)` is pure: it reads and reports, and changes nothing. A
problem is never fixed for the user - what to do is his call - and a recipe with
problems can still be saved. `others` is the other recipes of the same set of files
(for what only a set can show: a pair or an id used twice).

Each rule, with where the source says so:
  cook-empty        no cook book row: only the cook book starts a recipe (R:32-41).
  cook-dup          a pair twice in one recipe: unique key, WorldBase.sql:42.
  cook-taken        a pair another recipe lists: the cache keeps the first it adds and
                    drops the rest (WorldDatabaseWithEntityCache.cs:335-341).
  cook-stock        a pair a stock recipe of another id lists (the Base ACE library): the
                    same keeping of one recipe per pair (WorldDatabaseWithEntityCache.cs:335-341).
  use-refused       a source whose TargetType shares no bit with the target's ItemType:
                    the server refuses the use first (Player_Use.cs:139-145); see `usable.py`.
  use-no-target     a source whose ItemUseable has no target half: a note, seen in game.
  id-taken          the id is another file's: the DELETE and INSERT replace it.
  make-nothing      an amount with no item to make: nothing is made (R:1059-1060).
  make-missing      an item that is not a weenie: the craft stops (R:1034-1039).
  chance-range      a chance outside 0..1: compared as random(0..1) < chance (R:1028-1029).
  skill-unknown     a skill the player does not have (R:167-174).
  no-roll           skill or difficulty at 0: no roll, always succeeds (R:151-165).
  tinkering         salvage_Type above 0: difficulty and the two messages are unused
                    (R:200-250, 1065-1074).
  req-object        a requirement for an object other than 0, 1, 2: never checked (R:774-778).
  req-compare       a comparison no `case` matches, or a text row's other comparisons:
                    never blocks (R:926-974, 983-1013).
  prop-unknown      a property id the enum lacks: nothing in ACE names it.
  mod-object        a mod `index` above 7: acts on the target (R:1156-1175).
  mod-operation     an operation ACE does not handle for that value type (R:1260-1264,
                    1324-1326, 1361-1363, 1393-1395, 1425-1427, 1471-1473).
  mod-source        a copy from a source that is not Player or Source: ACE has no
                    object (R:1143-1154).
  mod-spell         an AddSpell whose property column is not a spell id.
  mod-outcome       a row named for success in a group that runs on failure, or the
                    other way round: the group decides (R:1186-1187).
  mod-result        a change to the made item when that outcome makes none: it goes
                    to the target, or fails for a copy (R:1173, 1298-1302).
  mod-empty         a group that changes nothing.
"""
import os
from dataclasses import dataclass

from ..counting import counted
from ..enums._generated import ENUMS
from .meaning import (COMPARE_TEXT, HANDLED_OPERATIONS, SOURCES_HANDLED, name_of)
from .model import OWNERS
from . import usable

ERROR, WARNING, NOTE = "error", "warning", "note"


@dataclass
class Problem:
    severity: str
    code: str
    text: str
    where: str = ""

    def __str__(self):
        return f"{self.where}: {self.text}" if self.where else self.text


def _prop_known(kind, stat):
    """Whether ACE's enum names this property; 0 is the enum's Undef, not a property."""
    return stat != 0 and any(v == stat for v in (ENUMS.get(OWNERS[kind]) or {}).values())


def _same(path):
    return os.path.normcase(os.path.abspath(path))


class SetIndex:
    """The pairs and ids of a set of recipe files, worked out once.

    Checking one recipe against 2,766 others by looking at each is a second
    and a half per recipe (measured on retail, container); this makes it a
    dictionary lookup, and the panel builds it once when its folder has been read.
    """

    def __init__(self, files, skip=None, skip_path=None):
        self.pairs = {}                 # (source, target) -> {recipe ids}
        self.ids = {}                   # recipe id -> how many files
        # a path is one file however it is spelt: a save dialog gives forward slashes, the
        # folder read joins with backslashes, and the file just written would count as another
        mine = _same(skip_path) if skip_path is not None else None
        for f in files:
            if f is skip or f.recipe_id is None or (
                    mine is not None and f.path and _same(f.path) == mine):
                continue
            self.ids[f.recipe_id] = self.ids.get(f.recipe_id, 0) + 1
            for c in f.cook:
                self.pairs.setdefault((c.source, c.target), set()).add(f.recipe_id)

    def pair_owners(self, pair, own_id):
        """The other recipes' ids that list this pair."""
        return self.pairs.get(pair, set()) - {own_id}

    def id_taken(self, recipe_id):
        return self.ids.get(recipe_id, 0) > 0


def _stock_pairs(add, rfile, rid, index, stock, names):
    """The pairs another stock recipe has: one line for each such recipe. A stock id that
    a file of the set also has (it replaces it, or a delete-only file removes it) is not
    counted, and neither is the recipe's own id."""
    found = {}
    for c in rfile.cook:
        for sid in stock.pair_owners((c.source, c.target)):
            if sid != rid and not index.id_taken(sid):
                found.setdefault(sid, [])
                if (c.source, c.target) not in found[sid]:
                    found[sid].append((c.source, c.target))
    def named(w):
        return f"{names.get(w) or 'weenie'} ({w})"
    for sid in sorted(found):
        pairs = found[sid]
        s, t = pairs[0]
        if len(pairs) == 1:
            what = f"this pair: {named(s)} used on {named(t)}."
        else:
            what = (f"{len(pairs)} of these pairs (first: {named(s)} used on "
                    f"{named(t)}).")
        add(WARNING, "cook-stock",
            f"recipe {sid} (Base ACE's) already uses {what} ACE keeps one recipe for a pair "
            "and never reaches the other.", "Cook book")


def check(rfile, lookups=None, others=(), stock=None, facts=None):
    """[Problem] for one RecipeFile. `stock` is the Base ACE library's recipes
    (`library.Library`), `facts` {weenie id: usable.Facts or None} of the cook book's
    weenies as far as they have been read."""
    out = []
    add = lambda sev, code, text, where="": out.append(Problem(sev, code, text, where))
    names = getattr(lookups, "weenie_names", None) or {}
    r = rfile.recipe
    rid = rfile.recipe_id

    # ---- the cook book -------------------------------------------------------------
    seen = set()
    for c in rfile.cook:
        pair = (c.source, c.target)
        if pair in seen:
            add(ERROR, "cook-dup",
                f"The pair {c.source} used on {c.target} is listed twice; the table's "
                "unique key refuses the second row, so the whole INSERT fails.",
                "Cook book")
        seen.add(pair)
    if r is not None and not rfile.cook:
        add(WARNING, "cook-empty",
            "The cook book is empty: ACE starts a recipe only from a source and target "
            "pair in the cook book, so nothing can start this recipe.", "Cook book")
    index = others if isinstance(others, SetIndex) else SetIndex(others, skip=rfile)
    clash = sorted(p for p in seen if index.pair_owners(p, rid))
    if clash and r is not None:
        owners = sorted({i for p in clash for i in index.pair_owners(p, rid)})
        add(WARNING, "cook-taken",
            f"{counted(len(clash), 'pair')} (first: {clash[0][0]} used on {clash[0][1]}) "
            f"{'is' if len(clash) == 1 else 'are'} also "
            f"in the cook book of recipe {', '.join(map(str, owners))}. ACE keeps one "
            "recipe for a pair and never reaches the other.", "Cook book")
    if stock is not None and r is not None:
        _stock_pairs(add, rfile, rid, index, stock, names)
    if facts and r is not None:
        for kind, code, text in usable.lines([(c.source, c.target) for c in rfile.cook],
                                             facts, names):
            add(WARNING if kind == "problem" else NOTE, code, text, "Cook book")
    if index.id_taken(rid):
        add(WARNING, "id-taken",
            f"Recipe id {rid} is also the id of another file in this set; importing both "
            "makes the later one replace the earlier (each starts with DELETE FROM "
            "`recipe`).", "Recipe")
    if names:
        gone = sorted({w for c in rfile.cook for w in (c.source, c.target)
                       if w and w not in names})
        if gone:
            add(NOTE, "cook-unknown",
                f"{counted(len(gone), 'weenie id in the cook book is', 'weenie ids in the cook book are')} not in the "
                f"names this program has (first: {gone[0]}); a pair naming a weenie the server lacks "
                "can never match.", "Cook book")
    if r is None:
        return out

    # ---- what is made --------------------------------------------------------------
    for stem, label in (("success", "On success"), ("fail", "On failure")):
        wcid, amount = getattr(r, f"{stem}_wcid"), getattr(r, f"{stem}_amount")
        if amount > 0 and wcid == 0:
            add(NOTE, "make-nothing",
                f"The amount is {amount} but no item is named, so nothing is made.", label)
        if wcid and names and wcid not in names:
            add(WARNING, "make-missing",
                f"Weenie {wcid} is not in the names this program has. If the server has "
                "no such weenie, ACE logs an error and the whole craft stops before "
                "anything is destroyed or changed.", label)

    # ---- chances -------------------------------------------------------------------
    for stem in ("success_destroy_source", "success_destroy_target",
                 "fail_destroy_source", "fail_destroy_target"):
        v = getattr(r, f"{stem}_chance")
        if not 0 <= v <= 1:
            add(WARNING, "chance-range",
                f"The chance is {v}; it is compared with a random number from 0 to 1, so "
                f"{'it always happens' if v > 1 else 'it never happens'}. "
                "Chances are meant to be 0 to 1.", stem.replace("_", " "))

    # ---- skill and roll ------------------------------------------------------------
    if r.skill and not any(v == r.skill for v in ENUMS["Skill"].values()):
        add(ERROR, "skill-unknown",
            f"Skill {r.skill} is not one ACE has; the player has no such skill and the "
            "recipe is refused.", "Skill")
    if r.salvage_type > 0:
        add(NOTE, "tinkering",
            "Tinkering recipe (salvage_Type above 0): the chance comes from the material "
            "and workmanship, the difficulty is not used, and success and failure "
            "messages are replaced by ACE's own broadcast.", "Skill")
    elif (r.skill > 0) != (r.difficulty > 0):
        add(NOTE, "no-roll",
            "There is a roll only when both skill and difficulty are above 0; with one "
            "of them 0 this recipe always succeeds.", "Skill")

    # ---- requirements --------------------------------------------------------------
    for n, q in enumerate(r.requirements, 1):
        where = f"Requirement {n}"
        if q.index not in (0, 1, 2):
            add(WARNING, "req-object",
                f"Object {q.index} is not target (0), source (1) or player (2); ACE only "
                "checks those three, so this row is never checked.", where)
        if not _prop_known(q.kind, q.stat):
            add(WARNING, "prop-unknown",
                f"{OWNERS[q.kind]} has no property {q.stat} in ACE.", where)
        if q.enum not in range(11):
            add(WARNING, "req-compare",
                f"Comparison {q.enum} is not one ACE has; it never blocks.", where)
        elif q.kind == "string" and q.enum not in COMPARE_TEXT:
            add(WARNING, "req-compare",
                f"{name_of('CompareType', q.enum)} is not used on text: ACE only acts on "
                "NotEqual, NotEqualNotExist, Equal, NotExist and Exist for text, so this "
                "row never blocks.", where)

    # ---- mod groups ----------------------------------------------------------------
    makes = {True: bool(r.success_wcid), False: bool(r.fail_wcid)}
    for g_n, g in enumerate(r.groups, 1):
        gname = f"Mod group {g_n}"
        if not g.rows and not (g.health or g.stamina or g.mana or g.data_id):
            add(NOTE, "mod-empty", "This group changes nothing: no rows, no vitals, no "
                "mutation script.", gname)
        for n, m in enumerate(g.rows, 1):
            where = f"{gname}, row {n}"
            if m.index not in range(8):
                add(NOTE, "mod-object",
                    f"Object {m.index} is not one of the eight ACE names; it acts on the "
                    "target item.", where)
            elif (m.index < 4) != g.executes_on_success:
                add(WARNING, "mod-outcome",
                    f"This row is named for {'success' if m.index < 4 else 'failure'} but "
                    f"its group runs on {'success' if g.executes_on_success else 'failure'}; "
                    "only the group decides when it runs, so the row runs then.", where)
            if m.enum not in HANDLED_OPERATIONS[m.kind]:
                add(WARNING, "mod-operation",
                    f"ACE does not handle {name_of('ModificationOperation', m.enum) or m.enum} "
                    f"for {m.kind.replace('_', ' ')} rows: it logs a warning and does "
                    "nothing.", where)
            elif m.enum == 3 and m.kind != "bool" and m.source not in SOURCES_HANDLED:
                add(ERROR, "mod-source",
                    f"Copy from {m.source}: ACE knows only Player (0) and Source (1), so "
                    "there is no object to copy from.", where)
            if m.kind == "int" and m.enum == 7:
                if not any(v == m.stat for v in ENUMS["SpellId"].values()):
                    add(WARNING, "mod-spell",
                        f"{m.stat} is not a spell id ACE has.", where)
            elif not _prop_known(m.kind, m.stat):
                add(WARNING, "prop-unknown",
                    f"{OWNERS[m.kind]} has no property {m.stat} in ACE.", where)
            if m.index in (3, 7) and not makes[g.executes_on_success] \
                    and m.enum != 3 and m.enum in HANDLED_OPERATIONS[m.kind]:
                add(WARNING, "mod-result",
                    "This changes the item that was made, but this outcome makes none: "
                    "a copy to the made item fails, and any other change goes to the "
                    "target.", where)
    return out
