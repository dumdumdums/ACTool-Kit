"""A saved NPC opened as its weenie tab, with the NPC Builder's headings beside the weenie's
own (step 4 of the window's rebuild, piece 2 and Dec 2). No Qt.

A weenie tab (`panels/weenie/weenietab.py`) whose weenie is an NPC (`is_saved_npc`) is
given the NPC Builder's headings by the shell (`panels/npcbuilder/savedtab.py`): Actions
always, and Look, Clothes and Many where its look reads back. Neither panel imports the
other: the shell hands the weenie tab a maker of those headings (`Frame._npc_headings`),
and what passes between them is only weenies and what this module works out.

**One weenie, one Save, one Undo.** The headings change the tab's own weenie, never a copy
of their own, and only where a pick changed (`delta`, `put`): what the NPC Builder makes
from its picks just before and just after a click is compared, and only the rows that
differ are put on the tab's weenie, so every row the picks do not hold - a property
typed in Properties, a spell, a generator - is left exactly as it is. What it does (the
emotes, a shop's rows for sale and the weenie's type) is the Actions heading's, put on by
`core.npcopen.plan` as "Open an NPC…" did, so other emotes kept beside a quest stay;
`delta` leaves those to it.

**The look file read back** (K25, his "a", Dec 2). An NPC whose ClothingBase (DID 7) is
one of the ids the clothing mod adds (`is_look_id`) points at a look file. `read_look`
reads it from the mod's folder: the toolkit's note, where there is one, must be a creature's
(`core.dat.tailor.note_of`), and the file must read as the mod reads it
(`core.dat.modjson.parse`); then its split (`split_of`, the sub-palettes back into the
three bands' pieces) and its plating (`textures_of`, the texture swaps on the NPC's own
Setup) are given back for the picks, and the next Save writes that same file again. A
file that is not there, has another kind's note or is not JSON is never silently kept or
replaced: `LookBack.why` says so, and the tab and the save line say `NOT_READ`.

**The parts the picks do not make are kept**. A look file may hold more than
the picks make: looks for a second Setup (the old Gear Knight Creator writes both Gear Knight
bodies), colours under a PaletteTemplate key other than 0 or under several, an icon. The picks
read the NPC's own Setup and the one colour set ACE would use for it (`colour_key`); the rest is
`Kept` - the file as read, its own Setup and that key - and `with_kept` writes it back around
what the picks make: every other Setup's block as it was, in the file's order, the colours
under the key they were read from, the other keys and every icon as they were. It is held on
the `LookBack`, read again from the file whenever the file is read (so a file the toolkit has
since written with its note keeps them the same way), and carried through Undo and each Save
of that same look file; a look file of its own ("Save as…") is the toolkit's plain one.

**A look file with no note** is read back as one with a note is (`LookBack.noted` False), and the tab says Save
writes it again as the toolkit's (`NO_NOTE`) - but only when what Save would write (the picks
and the kept parts) gives back the same looks (`lost_in`, compared as the mod reads them).
What would still not survive is refused, `lost_in` naming it, since nothing is silently kept
or replaced. The NPC Builder makes that check once the picks are set from the file
(`panels/npcbuilder/sqltyped.py`). A file with a note is not checked so: it is the toolkit's.
"""
import copy
import os
from dataclasses import dataclass, field

from . import npc, npcsplit, npcsql
from .dat import modjson, tailor

CREATURE, VENDOR = 10, 12            # WeenieType: what the NPC Builder writes (a shop is a Vendor)
CREATE_LIST = "weenie_properties_create_list"
PALETTE_TEMPLATE = 3                 # PropertyInt.PaletteTemplate
I_TARGETING_TACTIC = 68              # PropertyInt.TargetingTactic (is_saved_npc; checked against the enums)
B_LOOKS_LIKE_OBJECT = 83             # PropertyBool.NpcLooksLikeObject
NOT_READ = ("points at look file {file}, which could not be read back ({why}): this save does not change "
            "its colours")
NOT_READ_TAB = "{name} " + NOT_READ + "."
# a look file with no note
NO_NOTE = "Look file {file} has no toolkit note: Save writes it again as the toolkit's."
KEPT_SAID = "Look file {file} also holds {what}: kept as {it_is}, not edited here."
NO_NOTE_LOST = "it has no toolkit note, and Save would not write it again as it is: {lost}"


def is_saved_npc(w):
    """Whether a weenie is an NPC its tab gives the NPC Builder's headings to:

    1. one the NPC Builder made (its Template label "NPC", `core.npc.TEMPLATE_WORD`) is always one;
    2. otherwise a Creature or a Vendor (WeenieType 10 or 12; Cow, Pet and GamePiece stay out) that
       ACE itself calls an NPC: Attackable (bool 19) explicitly False and TargetingTactic (int 68)
       none, absent or 0 - ACE's `IsNPC` (Creature.cs:146-147 at 7aab12b; Attackable's default is
       true, WorldObject_Properties.cs:1777-1781; TargetingTactic's is 0, Monster_Awareness.cs:73-77);
    3. and NpcLooksLikeObject (bool 83) not True. This part is the toolkit's rule, not ACE's (ACE
       reads that flag only for appraisal and an Olthoi's message): an NPC that looks like an object,
       such as 33060 Dark Monolith, is no one the NPC Builder can dress.

    Nothing is read from its Setup."""
    if w is None or int(w.type or 0) not in (CREATURE, VENDOR):
        return False
    if str(w.props(npc.T_STRING).get(npc.S_TEMPLATE) or "") == npc.TEMPLATE_WORD:
        return True
    bools = w.props(npc.T_BOOL)
    att = bools.get(npc.B_ATTACKABLE)
    if att is None or att:
        return False
    if int(w.props(npc.T_INT).get(I_TARGETING_TACTIC) or 0):
        return False
    return not bools.get(B_LOOKS_LIKE_OBJECT)


# ---- the look file read back (K25) --------------------------------------------------------
class LookBackError(Exception):
    """Why a look file's colours cannot be put back into the picks, in words."""


@dataclass
class LookBack:
    """A look file an NPC points at. `cid` its ClothingBase; `file` its name; `path` where it
    was looked for ("" with no mod folder); `split` {band: pieces} and `textures`
    {(part, old texture): new} read back; `shade` the note's Shade (None when it has none);
    `why` "" when it was read, else why not, in words; `text` the file's text as read back, so a
    Save knows the file is still this NPC's own (`core.saveasks.other_look`); `noted` False for
    a file with no toolkit note (`lost_in` decides whether it may be written again)."""
    cid: int
    file: str
    path: str = ""
    split: dict = field(default_factory=dict)
    textures: dict = field(default_factory=dict)
    shade: float = None
    why: str = ""
    text: str = ""
    noted: bool = True
    kept: object = None

    def line(self):
        """The tab's one line for a look file read back with no note or with parts kept, else ""."""
        if not self.ok:
            return ""
        what = kept_words(self.kept)
        it_is = "it is" if len(what) == 1 else "they are"
        if self.noted:
            return KEPT_SAID.format(file=self.file, what=_listed(what), it_is=it_is) if what else ""
        if not what:
            return NO_NOTE.format(file=self.file)
        return NO_NOTE.format(file=self.file)[:-1] + f", keeping {_listed(what)} as {it_is} (not edited here)."

    @property
    def ok(self):
        return not self.why

    def said(self):
        """The save line's words for one not read back ("" when it was)."""
        return NOT_READ.format(file=self.file, why=self.why) if self.why else ""


def is_look_id(cid):
    """Whether a ClothingBase is in the range the clothing mod adds ids in (the dat's own ClothingBases
    share it: `read_look` tells them apart)."""
    try:
        return modjson.FIRST < int(cid) <= modjson.LAST
    except (TypeError, ValueError):
        return False


def look_id_of(w):
    """The look file's ClothingBase an NPC points at, or 0."""
    cid = w.props(npc.T_DID).get(npcsplit.CLOTHING_BASE) if w is not None else None
    return int(cid) if is_look_id(cid) else 0


def colour_key(cloth, template=None):
    """The ClothingSubPalEffects key ACE reads for a weenie with PaletteTemplate `template`
    (None: none, read as 0): that key when the table has it, else the first in the file's order
    (ACE WorldObject_Networking.cs:945-953 at 7aab12b); 0 when it has none."""
    keys = list(cloth.subpalettes)
    want = int(template or 0)
    return want if want in keys else (keys[0] if keys else 0)


def split_of(cloth, key=None):
    """{band: [(first colour, colours, palette or set or 0)]}: a look file's sub-palettes under
    `key` (None: its only key; more than one is LookBackError) put back into the three bands'
    pieces (`core.npcsplit`), the colours between them the band's own. A range outside the
    three bands, across two, or off a multiple of 8 cannot be a piece: LookBackError."""
    if key is None:
        if len(cloth.subpalettes) > 1:
            raise LookBackError("it has more than one set of colours")
        groups = [g for gs in cloth.subpalettes.values() for g in gs]
    else:
        groups = list(cloth.subpalettes.get(key, ()))
    out = {}
    for colour, ranges in groups:
        for o, n in ranges:
            band = next((b for b, (bo, bn) in npcsplit.BANDS.items() if bo <= o and o + n <= bo + bn), None)
            if band is None:
                raise LookBackError(f"colours {o}-{o + n - 1} are not inside the skin's, hair's or eyes' band")
            if o % npcsplit.STEP or n % npcsplit.STEP or n <= 0:
                raise LookBackError(f"colours {o}-{o + n - 1} do not fall on multiples of {npcsplit.STEP}")
            out.setdefault(band, []).append((o, n, int(colour)))
    split = {}
    for band, pieces in out.items():
        bo, bn = npcsplit.BANDS[band]
        pieces.sort()
        whole, at = [], bo
        for o, n, c in pieces:
            if o < at:
                raise LookBackError(f"colours {o}-{o + n - 1} are given twice")
            if o > at:
                whole.append((at, o - at, 0))
            whole.append((o, n, c))
            at = o + n
        if at < bo + bn:
            whole.append((at, bo + bn - at, 0))
        split[band] = whole
    return split


def textures_of(cloth, setup):
    """{(part, old texture): new}: the plating's texture swaps a look file makes on the NPC's
    own Setup. A look file made for another body: LookBackError."""
    effects = cloth.effects
    if not effects:
        return {}
    if setup not in effects:
        raise LookBackError(f"it was made for the body 0x{next(iter(effects)):08X}, not this NPC's "
                            f"0x{int(setup or 0):08X}")
    return {(int(part), int(old)): int(new) for part, _model, swaps in effects[setup] for old, new in swaps}


def read_look(w, mod_folder, dat_ids=()):
    """The look file NPC weenie `w` points at, read back (a LookBack), or None when its
    ClothingBase is not a look file's: none, or one of the dat's (`dat_ids`, the dat's
    ClothingBases) that the mod's folder has no file for. The dat's ids and the mod's share a
    range, so with no `dat_ids` every id of the range is taken for a look file's."""
    cid = look_id_of(w)
    if not cid:
        return None
    name = modjson.file_name(cid)
    if not mod_folder:
        return None if cid in dat_ids else LookBack(cid, name, why="the clothing mod's folder is not set")
    path = os.path.join(modjson.json_dir(mod_folder), name)
    if cid in dat_ids and not os.path.isfile(path):
        return None
    out = LookBack(cid, name, path)
    try:
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8-sig")
    except FileNotFoundError:
        out.why = "it is not in the clothing mod's folder"
        return out
    except (OSError, UnicodeDecodeError) as err:
        out.why = f"it cannot be read: {getattr(err, 'strerror', None) or err}"
        return out
    try:
        note = tailor.note_of(text, cid)
    except tailor.TailorError as err:
        out.why = f"it is {err}" if str(err).startswith("not ") else str(err)
        return out
    if note is not None and note.kind != "creature":
        out.why = "it is not a look file the toolkit made for an NPC"
        return out
    out.noted = note is not None
    try:
        cloth = modjson.parse(text, cid)
        setup = w.props(npc.T_DID).get(npc.D_SETUP)
        key = colour_key(cloth, w.props(npc.T_INT).get(PALETTE_TEMPLATE))
        out.split = split_of(cloth, key)
        out.textures = textures_of(cloth, setup)
        out.kept = Kept(cloth, int(setup or 0), key)
    except (modjson.ModJsonError, LookBackError) as err:
        out.why = str(err)
        out.split, out.textures = {}, {}
        return out
    out.shade = note.shade if note is not None else None
    out.text = text
    return out


@dataclass
class Kept:
    """What a look file holds beside what the picks make: `cloth` the file as read, `setup` the
    NPC's own Setup the picks write, `key` the colours' key the picks edit."""
    cloth: object
    setup: int
    key: int


def kept_words(kept):
    """[words] of what a look file holds that the picks neither make nor edit: other Setups'
    looks, colours under other keys, an icon."""
    if kept is None:
        return []
    c = kept.cloth
    out = [f"a look for Setup 0x{s:08X}" for s in c.effects if s != kept.setup]
    out += [f"colours under PaletteTemplate {k}" for k in c.subpalettes if k != kept.key]
    out += [f"the icon 0x{c.icons[k]:08X}" for k in c.subpalettes if c.icons.get(k)]
    return out


def _listed(words):
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def with_kept(cloth, kept):
    """The look file the picks make (`cloth`, `core.npcsplit.cloth`: their own Setup's effect and
    one colour set) with what `kept` holds put back around it: every other Setup's block as the
    file had it, in its order (the picks' own in its place); the picks' colours under the key
    they were read from, every other key's as the file had them, in its order; every icon kept."""
    if kept is None:
        return cloth
    f = kept.cloth
    own_setup, own = next(iter(cloth.effects.items()), (kept.setup, []))
    effects = {}
    for s, objs in f.effects.items():
        if s == kept.setup:
            effects[own_setup] = own
        elif s != own_setup:
            effects[s] = objs
    effects.setdefault(own_setup, own)
    mine = [g for gs in cloth.subpalettes.values() for g in gs]
    subs = {k: (mine if k == kept.key else gs) for k, gs in f.subpalettes.items()}
    subs.setdefault(kept.key, mine)
    icons = {k: f.icons.get(k, 0) for k in subs}
    return modjson.table(cloth.clothing_id, effects, icons, subs)


def _effects(cloth):
    return {int(s): sorted((int(p), int(m), sorted(tuple(x) for x in sw)) for p, m, sw in objs)
            for s, objs in cloth.effects.items()}


def lost_in(text, cid, written):
    """What writing `written` - the look file the picks make, its text, or None when they make
    none - in place of look file `text` would lose or change, as the mod reads both, in words
    ("; " between them), or "" when it gives back the same looks. Only how the file is laid out
    (ids as numbers or strings, the order of keys, the note) may differ."""
    if written is None:
        return "the picks make no look file from it"
    try:
        his, new = modjson.parse(text, cid), modjson.parse(written, cid)
    except modjson.ModJsonError as err:
        return str(err)
    a, b = _effects(his), _effects(new)
    out = []
    gone = [s for s in a if s not in b]
    if gone:
        out.append("it holds looks for Setup " + ", ".join(f"0x{s:08X}" for s in gone) + " that the picks do not make")
    out += [f"its swaps on Setup 0x{s:08X} are not the ones the picks make" for s in a if s in b and a[s] != b[s]]
    more = [s for s in b if s not in a]
    if more:
        out.append("the picks add looks for Setup " + ", ".join(f"0x{s:08X}" for s in more))
    if list(his.subpalettes) != list(new.subpalettes):
        out.append("its colours are under PaletteTemplate " + ", ".join(map(str, his.subpalettes))
                   + ", the picks write them under " + (", ".join(map(str, new.subpalettes)) or "none"))
    elif any([(int(p), [tuple(r) for r in rs]) for p, rs in his.subpalettes[k]]
             != [(int(p), [tuple(r) for r in rs]) for p, rs in new.subpalettes[k]] for k in his.subpalettes):
        out.append("its colours are not the ones the picks make")
    icons = [k for k in his.subpalettes if k in new.subpalettes and his.icons.get(k, 0) != new.icons.get(k, 0)]
    if icons:
        out.append("its icon 0x%08X is not kept" % his.icons.get(icons[0], 0))
    return "; ".join(out)


# ---- the headings' changes, put on the tab's weenie -----------------------------------------
@dataclass
class Delta:
    """What the picks changed between two weenies the NPC Builder made: `props` {(table,
    type): value or npcsql.GONE}; `whole` {table: rows} the stats tables replaced whole;
    `rows` {table: ([rows taken off], [rows put on])} of the other tables. Never the name,
    the class name, the emotes, the type or a shop's rows: those are the header's and the
    Actions heading's."""
    props: dict = field(default_factory=dict)
    whole: dict = field(default_factory=dict)
    rows: dict = field(default_factory=dict)

    def __bool__(self):
        return bool(self.props or self.whole or self.rows)


def _list_rows(w, table):
    rows = [npcsql._clean(r) for r in w.rows(table)]
    if table == CREATE_LIST:                         # the worn list is the Clothes heading's; a shop's is Actions'
        rows = [r for r in rows if int(r.get("destination_Type") or 0) & npc.WIELD_BIT]
    return rows


def delta(before, after):
    """What differs from weenie `before` to weenie `after` (both as the picks make them): a Delta."""
    out = Delta()
    a, b = npcsql.props_of(before), npcsql.props_of(after)
    for key in set(a) | set(b):
        x, y = a.get(key, npcsql.ABSENT), b.get(key, npcsql.ABSENT)
        if x is npcsql.ABSENT and y is npcsql.ABSENT or (x is not npcsql.ABSENT and y is not npcsql.ABSENT
                                                          and npcsql._same(x, y)):
            continue
        out.props[key] = npcsql.GONE if y is npcsql.ABSENT else y
    for t in npc.STAT_TABLES:
        if [npcsql._clean(r) for r in before.rows(t)] != [npcsql._clean(r) for r in after.rows(t)]:
            out.whole[t] = [npcsql._clean(r) for r in after.rows(t)]
    for t in sorted(set(npcsql._list_tables(before)) | set(npcsql._list_tables(after))):
        left, got = _list_rows(before, t), _list_rows(after, t)
        off, on = [], []
        for r in got:
            if r in left:
                left.remove(r)
            else:
                on.append(r)
        off = left
        if off or on:
            out.rows[t] = (off, on)
    return out


def put(w, d):
    """A copy of weenie `w` with Delta `d` put on: each property changed set or taken off, each
    stats table replaced, each row taken off found and taken (the first that matches) and
    each row put on added at the end of its table."""
    w = copy.deepcopy(w)
    wid = w.class_id
    for (table, k), v in sorted(d.props.items(), key=lambda kv: (str(kv[0][0]), kv[0][1] or 0)):
        if table == npcsql.T_POSITION:
            rows = [r for r in w.rows(table) if r.get("position_Type") != k]
            if v is not npcsql.GONE:
                rows.append(dict(v, object_Id=wid))
                rows.sort(key=lambda r: r.get("position_Type", 0))
            w.tables[table] = rows
        elif v is npcsql.GONE:
            w.tables[table] = [r for r in w.rows(table) if r.get("type") != k]
        else:
            npc._set(w, table, k, v)
    for t, rows in d.whole.items():
        w.tables[t] = [dict(r, object_Id=wid) for r in rows]
    for t, (off, on) in d.rows.items():
        have = w.tables.setdefault(t, [])
        for r in off:
            i = next((i for i, x in enumerate(have) if npcsql._clean(x) == r), None)
            if i is not None:
                del have[i]
        have.extend(dict(r, object_Id=wid) for r in on)
    for t in [t for t, rows in w.tables.items() if not rows]:
        del w.tables[t]
    return w


def same_dress(a, b):
    """Whether two weenies are the same as a tab saves them (every table, the emotes, the
    type, the name and class name); the time it was last modified left out."""
    if a is None or b is None:
        return a is b
    return (a.class_id, a.class_name, int(a.type or 0), a.tables, a.emotes) == \
        (b.class_id, b.class_name, int(b.type or 0), b.tables, b.emotes)
