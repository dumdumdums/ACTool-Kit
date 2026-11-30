"""Editing a recipe's cook book: sources, their targets, and refusing repeats.

A cook_book row is one pair, "this source used on this target". A recipe made for
every melee weapon is one source and hundreds of rows. The table's unique key is
(recipe, source, target) (`Database/Base/WorldBase.sql:42`), so a pair twice in one recipe
is an INSERT MySQL refuses; every add here says which pairs it skipped for being
there already, in a sentence, rather than adding them or dropping them quietly.

Pure data work, no Qt: the panel calls these and tests call them directly.
"""
from .model import CookRow


def sources(rfile):
    """The sources in the cook book, in the order they first appear."""
    seen, out = set(), []
    for c in rfile.cook:
        if c.source not in seen:
            seen.add(c.source)
            out.append(c.source)
    return out


def targets_of(rfile, source):
    return [c.target for c in rfile.cook if c.source == source]


def add_targets(rfile, source_ids, target_ids, stamp=None):
    """Add every target to every source. Returns (added, repeats): the pairs made and
    the pairs already there (or repeated within the request) that were not."""
    have = {(c.source, c.target) for c in rfile.cook}
    stamp = stamp or (rfile.recipe.last_modified if rfile.recipe is not None
                      else CookRow().last_modified)
    added, repeats = [], []
    for s in source_ids:
        for t in target_ids:
            if (s, t) in have:
                repeats.append((s, t))
                continue
            have.add((s, t))
            rfile.cook.append(CookRow(s, t, stamp))
            added.append((s, t))
    return added, repeats


def remove_targets(rfile, source, target_ids):
    """Take these targets off one source. Returns how many rows went."""
    gone = set(target_ids)
    keep = [c for c in rfile.cook if not (c.source == source and c.target in gone)]
    n = len(rfile.cook) - len(keep)
    rfile.cook[:] = keep
    return n


def remove_source(rfile, source):
    """Take a source and all its targets out. Returns how many rows went."""
    keep = [c for c in rfile.cook if c.source != source]
    n = len(rfile.cook) - len(keep)
    rfile.cook[:] = keep
    return n


def change_source(rfile, old, new):
    """Make `new` the source of every pair `old` had. Pairs that would then repeat one
    `new` already has are not made: returns (moved, repeats)."""
    if old == new:
        return 0, []
    have = {(c.source, c.target) for c in rfile.cook if c.source != old}
    moved, repeats, keep = 0, [], []
    for c in rfile.cook:
        if c.source != old:
            keep.append(c)
        elif (new, c.target) in have:
            repeats.append((new, c.target))
        else:
            have.add((new, c.target))
            c.source = new
            keep.append(c)
            moved += 1
    rfile.cook[:] = keep
    return moved, repeats


def sentence(added, repeats, names=None, limit=6):
    """What an add did, in words: how many went in, and which were already there."""
    names = names or {}
    parts = [f"Added {len(added)} pair{'s' if len(added) != 1 else ''}."]
    if repeats:
        shown = ", ".join(
            f"{t}" + (f" ({names[t]})" if names.get(t) else "") for _s, t in repeats[:limit])
        more = f" and {len(repeats) - limit} more" if len(repeats) > limit else ""
        parts.append(f"Not added, already in the cook book: {shown}{more}.")
    return " ".join(parts)
