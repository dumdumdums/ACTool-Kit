"""Whether a crafting item can be used on the item it is paired with: the facts of a
weenie that decide it, read from its file, and the Checks lines they give. No Qt.

**What the server checks** (ACEmulator/ACE @ aadedb3, read by the author's
session): before any recipe is looked up, `Player_Use.cs:139-145` refuses the use with
"Cannot use the <source> with the <target>" when
`(source.TargetType ?? ItemType.None) & target.ItemType` is None. A source with no
TargetType, or one that shares no bit with the target's ItemType, can never start a
recipe. ItemUseable is used by the server only for where the items must be
(`RecipeManager.cs:783-821`), and its target half is the upper 16 bits (`Usable.cs:64-67`,
for example SourceContainedTargetContained 0x080008). Whether the game client offers
"use on" at all for an item whose ItemUseable has no target half (No = 1, or a value
below 0x10000) is the client's doing, not ACE's: seen once on a real server (the
Copper Scarab, ItemUseable No, did nothing at all). That is why (a) below is a problem
and (b) only a note.

**Where the facts come from.** `facts_of_text` reads three integer properties of one
weenie file; their numbers are taken from the generated tables by name, never typed.
`project_files` lists the weenie files of a folder by id (a file is named "<id> <name>.sql"),
and `read_facts` takes a weenie from the project's folder when it has one and from the
Base ACE library otherwise. A weenie neither has is left out: the caller skips it (the
cook book's "not in the names this program has" line covers it).
"""
import os
import re
from collections import namedtuple

from ..counting import counted
from .. import readfile
from ..enums._generated import ENUMS
from ..weenie.sqlread import parse

Facts = namedtuple("Facts", "target_type item_type useable")

_INT = ENUMS["PropertyInt"]
P_ITEM_TYPE, P_USEABLE, P_TARGET_TYPE = _INT["ItemType"], _INT["ItemUseable"], _INT["TargetType"]
TARGET_MASK = ENUMS["Usable"]["TargetMask"]
_BITS = sorted((v, k) for k, v in ENUMS["ItemType"].items() if v and v & (v - 1) == 0)
_FILE = re.compile(r"^(\d+)[ .]")


def facts_of_text(text):
    """Facts of one weenie's .sql text, or None when it does not read as a weenie.
    A property the weenie lacks is None."""
    try:
        w = parse(text)
    except Exception:           # a weenie that does not parse is simply not known
        return None
    ints = w.props("weenie_properties_int")
    return Facts(ints.get(P_TARGET_TYPE), ints.get(P_ITEM_TYPE), ints.get(P_USEABLE))


def type_names(value):
    """The ItemType names whose bit is set in `value`, comma separated, "none" for 0."""
    value = value or 0
    got = [name for bit, name in _BITS if value & bit]
    rest = value & ~sum(bit for bit, _ in _BITS)
    if rest:
        got.append(f"0x{rest:X}")
    return ", ".join(got) if got else "none"


def useable_name(value):
    """The Usable name of a value, else its number."""
    value = value or 0
    for name, v in ENUMS["Usable"].items():
        if v == value:
            return name
    return str(value)


def cannot_start(source, target):
    """Whether the server refuses a use of `source` on `target` (both Facts)."""
    return not ((source.target_type or 0) & (target.item_type or 0))


def no_target_half(source):
    return not ((source.useable or 0) & TARGET_MASK)


def project_files(folder):
    """{weenie id: path} of the weenie files under a folder (names "<id> <name>.sql")."""
    out = {}
    for root, _dirs, files in os.walk(folder or ""):
        for f in files:
            m = _FILE.match(f)
            if m and f.lower().endswith(".sql"):
                out.setdefault(int(m.group(1)), os.path.join(root, f))
    return out


def read_facts(wcids, files=None, lib=None, have=None):
    """{wcid: Facts} for each of `wcids` that can be read, adding to `have` (a dict
    already read) when given. `files` is `project_files`' answer, `lib` a base library
    (core.baselib.Library). Run it off the window's thread for a big cook book."""
    got = have if have is not None else {}
    for w in wcids:
        if w in got:
            continue
        text = None
        if files and w in files:
            try:
                text = readfile.read_text(files[w], "replace")
            except OSError:
                text = None
        if text is None and lib is not None:
            text = lib.text("weenies", w)
        f = facts_of_text(text) if text else None
        got[w] = f
    return got


def lines(pairs, facts, names, limit=5):
    """[(severity, code, text)] for the cook book `pairs` [(source, target)]: (a) the
    pairs the server refuses, (b) the sources whose ItemUseable has no target half.
    A pair with a weenie not in `facts` (or None there) is skipped."""
    def named(w):
        return f"{names.get(w) or 'weenie'}"
    out, seen, refused = [], set(), []
    for s, t in pairs:
        fs, ft = facts.get(s), facts.get(t)
        if fs is None or ft is None:
            continue
        if cannot_start(fs, ft):
            refused.append((s, t))
        if s not in seen and no_target_half(fs):
            seen.add(s)
            out.append(("note", "use-no-target",
                        f"{named(s)}'s ItemUseable is {useable_name(fs.useable)}: the game "
                        "did not offer it for use on another item when tried (seen in game, "
                        "Nov 17); an item used on another has an ItemUseable such as "
                        "SourceContainedTargetContained."))
    res = []
    for s, t in refused[:limit]:
        fs, ft = facts[s], facts[t]
        res.append(("problem", "use-refused",
                    f"{named(s)} ({s}) cannot be used on {named(t)}: its TargetType "
                    f"({type_names(fs.target_type)}) does not include the target's ItemType "
                    f"({type_names(ft.item_type)}). The server refuses the use before any "
                    "recipe is looked at (Player_Use.cs:139-145)."))
    if len(refused) > limit:
        res.append(("problem", "use-refused",
                    f"{counted(len(refused) - limit, 'more pair')} in this cook book "
                    f"{'is' if len(refused) - limit == 1 else 'are'} refused "
                    "the same way."))
    return res + out
