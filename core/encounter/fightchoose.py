"""Choose… on a placeholder of a Scripted fight's wave or boss step ("In order", `panels/encounters/fightorder.py`):
the creature picked takes the placeholder's place and keeps the fight's emotes.
No Qt here. One step of the draft (`choose`, run with `Draft.apply`), so Undo takes it back whole.

**What the creature is.** A Base ACE creature is copied into the project (COPY), as Next copies a wave's or the boss's
creature; the project's own is copied when another fight already spawns it (PROJECT; that one is left as it is), else
used as it is (OWN); a placeholder named in the list is a new placeholder (STUB), Attackable as a fight's wave's or
boss's is (`templates.placeholder`, decision 4). (the project's own copied, unasked, when another
fight uses it - the form asks there.)

**What it keeps** - everything the placeholder holds that a placeholder is not made with (`templates.placeholder` makes
one with no emotes, no create list and no hearing), so what the fight, or he, wrote on it:

* its emote sets: a set that always runs (probability 1, no health band, nothing but a quest name) joins the picked
  creature's own sets of that occasion and name, as the builder's own death rows do (`draft.add_actions`), so the
  creature still has one set an occasion - ACE runs one, the first above its roll (`EmoteManager.cs:1547-1554`, the
  fork at 7aab12b, `Source/ACE.Server/WorldObjects/Managers/`); an action it already has (the same type and message) is
  not added twice. Any other set (a chance, a health band) is added as a set of its own, as it was;
* its drops (create-list rows to ContainTreasure), each a drop of the picked creature, its own open roll closed first
  (`draft.add_drop`, close); any other create-list row is copied as it is;
* its hearing (HearLocalSignals and its radius), as a when that hears writes it (`templates.hear`).

Its generator rows, if he gave it any, are not carried, and the step says so. The spawn row that made the placeholder
now makes the picked creature, its counts kept; the fight's records that named the placeholder (the boss, the creatures
a coordinator counts) name it instead (`_renamed`). The placeholder leaves the draft when the draft made it and nothing
else makes it (`draft.forget_unused`); one with a file is never touched, and the step says its file is left.
"""
import copy

from ..counting import counted
from . import copies as cp
from . import draft as D
from . import model as M
from . import templates as tm

STUB, COPY, PROJECT, OWN = "placeholder", cp.COPY, cp.PROJECT, cp.OWN
CREATE_LIST = "weenie_properties_create_list"
_SET_FIELDS = ("style", "substyle", "vendor_Type", "weenie_Class_Id", "min_Health", "max_Health")


def _plain(es):
    f = es.fields
    p = f.get("probability")
    return isinstance(p, (int, float)) and p >= 1 and all(f.get(k) in (None, "") for k in _SET_FIELDS)


def _renamed(v, old, new):
    """`v` with every WCID `old` in it made `new` (a fight's record: ints, lists, dicts)."""
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return new if v == old else v
    if isinstance(v, list):
        return [_renamed(x, old, new) for x in v]
    if isinstance(v, tuple):
        return tuple(_renamed(x, old, new) for x in v)
    if isinstance(v, dict):
        return {k: _renamed(x, old, new) for k, x in v.items()}
    return v


def carry(d, src, w):
    """Put on `w` what the placeholder `src` holds (module docstring). Returns sentences."""
    said, emotes, drops = [], 0, 0
    for es in src.emotes:
        acts = [copy.deepcopy(a) for a in sorted(es.actions, key=lambda a: (a.get("order") is None, a.get("order") or 0))]
        cat, quest = es.fields.get("category"), es.fields.get("quest") or None
        if _plain(es):
            acts = [a for a in acts if not (a.get("message") not in (None, "")
                                            and D.has_action(w, cat, quest, a.get("type"), a.get("message")))]
            if acts:
                D.add_actions(w, cat, quest, [{k: v for k, v in a.items() if k != "order"} for a in acts])
                emotes += 1
            continue
        got = copy.deepcopy(es)
        got.fields["object_Id"] = w.class_id
        w.emotes.append(got)
        emotes += 1
    for r in src.rows(CREATE_LIST):
        if r.get("destination_Type") == D.CONTAIN_TREASURE and r.get("weenie_Class_Id"):
            D.add_drop(d, w.class_id, int(r["weenie_Class_Id"]), float(r.get("shade") or 1.0),
                       max(1, int(r.get("stack_Size") or 1)), close=True)
        else:
            w.tables.setdefault(CREATE_LIST, []).append(dict(copy.deepcopy(r), object_Id=w.class_id))
        drops += 1
    if D.get_prop(src, D.INT, M.HEAR):
        kept = tm.hear(d, w, D.get_prop(src, D.INT, M.HEAR_RADIUS) or tm.RADIUS)
        said += [kept] if kept else []
    if emotes or drops:
        said.insert(0, f"{d.label(w.class_id)} keeps what the fight wrote on {d.label(src.class_id)}: "
                       f"{counted(emotes, 'emote set')} and {counted(drops, 'create-list row')}.")
    if src.rows(D.GENERATOR):
        said.append(f"{d.label(src.class_id)}'s own generator rows were not carried: add them to "
                    f"{d.label(w.class_id)} if it should make them.")
    return said


def choose(d, parent, row, old, how, wcid=None, path=None, name=""):
    """One step: row `row` of `parent`'s generator rows makes the placeholder `old`; it now makes the creature picked
    (`how`: STUB with `name`, COPY or PROJECT of `wcid` from `path`, OWN `wcid`), which keeps the placeholder's emotes,
    drops and hearing (module docstring). Returns sentences."""
    gen = d.weenie(parent)
    rows = D._row(gen, row)
    r = rows[row]
    if r.get("weenie_Class_Id") != int(old):
        raise ValueError(f"{d.label(parent)} row {row + 1} does not make the placeholder {old} any more. "
                         f"Nothing was changed.")
    src = d.peek(int(old))
    if how == STUB:
        before = set(d.new)
        said = tm.placeholder(d, None, name, "creature", attackable=True)
        new = next(iter(set(d.new) - before))
    elif how in (COPY, PROJECT):
        new, said = cp.make_copy(d, path, int(wcid), own=how == PROJECT)
    elif how == OWN:
        new, said = int(wcid), []
        if not d.editable(new):
            raise ValueError(f"{d.label(new)} is not in this project's folders, so it cannot be given the fight's "
                             f"emotes. Nothing was changed.")
    else:
        raise ValueError("Choose a creature, a placeholder's name, or a Base ACE creature to copy.")
    if new == int(old):
        raise ValueError(f"{d.label(new)} is the placeholder itself. Nothing was changed.")
    w = d.weenie(new)
    if w.type not in M.CREATURE_TYPES:
        raise ValueError(f"{d.label(new)} is not a creature: a wave's or the boss's step makes a creature.")
    said = list(said) + carry(d, src, w)
    r["weenie_Class_Id"] = new
    D._refresh_comment(d, r)
    for k, rec in list(d.made_by.items()):
        d.made_by[k] = _renamed(rec, int(old), new)
    said.append(f"{d.label(parent)} row {row + 1} now makes {d.label(new)} in place of the placeholder "
                f"{d.label(int(old))}, its counts kept.")
    gone = D.forget_unused(d, int(old))
    if not gone and int(old) not in d.new:
        said.append("The placeholder's file is left as it is; nothing in this fight makes it now.")
    return said

