"""The Appearance editor's effect library: what the portal dat's effect tables
(0x34), effect scripts (0x33) and emitters (0x32) are, who uses each, and which
script an effect *kind* becomes on an object. Read on the panel's worker; no Qt.

**What content can name.** The server only ever sends "play effect kind X on
this object at strength Y": GameMessageScript writes the object's id,
`(uint)PlayScript` and a float, 1.0 unless given (ACEmulator/ACE @ aadedb3,
ACE.Server/Network/GameMessages/Messages/GameMessageScript.cs:8-14). The kinds
are ACE.Entity/Enum/PlayScript.cs (174 of them; `ENUMS["PlayScript"]` here).
No weenie property, emote or column holds a script (0x33) or emitter (0x32) id.
Content writes a kind in three places only:

- a PhysScript emote (EmoteType 7, ACE.Entity/Enum/EmoteType.cs:16): its
  `p_Script` is the kind and its `extent` the strength, played on the emote's
  owner (ACE.Server/WorldObjects/Managers/EmoteManager.cs:1087-1090, through
  WorldObject.PlayParticleEffect, WorldObject.cs:695-698);
- PropertyDataId 30 PhysicsScript (PropertyDataId.cs:48), the object's
  standing default kind, with PropertyFloat 77 PhysicsScriptIntensity
  (PropertyFloat.cs:92) its strength (WorldObject_Properties.cs:949-958,
  sent as the physics description's default script,
  WorldObject_Networking.cs:405-408, 514-518);
- spells, whose kinds are fixed in the client's spell table.

**Which script a kind becomes** is the client's choice, from the object's own
effect table: PropertyDataId 22 PhysicsEffectTable (PropertyDataId.cs:40;
WorldObject_Properties.cs:898-901, sent only when not 0,
WorldObject_Networking.cs:479), a 0x34 file mapping each kind to a list of
(mod, script) (ACE.DatLoader/FileTypes/PhysicsScriptTable.cs:14,
Entity/ScriptAndModData.cs:7-14). ACE's own lookup is a stub. `choose` follows
the rule seen in game
(author's server, Nov 18 and Nov 28): the **smallest version whose strength is at
or above the one asked**, then the first entry in the file with that mod. Below
every mod that is the lowest (Vincadi's AttribDownRed, versions at 0, 0.5 and 1.0,
played by a PhysScript emote at extents -1, -0.25 and 0, all looked like the 0
version); between two it is the upper one. ACViewer differs: it takes the largest mod the strength is at least
(reference/ACViewer-master/ACViewer/ParticleViewer.cs:45-64), so below a mod it
would play the one under. Above every mod `choose` keeps the largest; that is
not yet tried in game. The strength is compared as the float32 it is sent as
(GameMessageScript writes a float), so 0.3 asked meets a mod of 0.3 stored.

**What uses each file** (`summary`, kept in the panel's dat index,
core.dat.modellib.dat_index): every table's kinds and versions, every script's
CreateParticle and CreateBlockingParticle emitters, and which Setups name a
script as their default or a table as their default script table. Worked out
once per dat and kept; `Index` turns it into the questions the panel asks.

an object whose weenie has no PhysicsEffectTable falls back
to its Setup's own default script table (the Setup's DefaultScriptTable,
SetupModel.cs read in core.dat.models) - what the client does there is not
confirmed; and a kind the table lacks plays nothing here (what the client draws
is not confirmed either).
"""
import struct

from . import effects as fx
from . import models

CREATES = (13, 26)                    # CreateParticle, CreateBlockingParticle (core.dat.models)


def f32(x):
    """x as the float32 the server sends (GameMessageScript.cs:12)."""
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def choose(versions, strength):
    """`versions` a kind's [(mod, script id)] in file order; the (index, mod,
    script id) it picks at `strength`, or None for none. The smallest mod at or
    above the strength (seen in game, Nov 18 and 28; ACViewer's rule is the
    opposite way round), so a strength below every mod plays the lowest. Above
    every mod the largest (not yet tried in game). Then the first entry with
    that mod."""
    if not versions:
        return None
    s = f32(strength)
    mods = sorted(m for m, _sid in versions)
    pick = next((m for m in mods if m >= s), mods[-1])
    for i, (m, sid) in enumerate(versions):
        if m == pick:
            return i, m, sid
    return None


def strength_words(versions):
    """What each strength plays, in plain words, from `choose`'s rule: (line,
    whole). A version plays up to and including its own strength, from above the
    one before it; the lowest also plays for anything below it, and the largest
    for anything above it (not yet tried in game). Versions are numbered as the
    status line does (their place in the file). The line is short for more than
    five distinct strengths (first, last and how many between); `whole` lists
    them all. ("", "") for no versions."""
    mods = sorted({m for m, _sid in versions})
    if not mods:
        return "", ""
    num = {m: choose(versions, m)[0] + 1 for m in mods}
    if len(mods) == 1:
        one = f"Strengths: any strength plays version {num[mods[0]]}."
        return one, one
    parts = [f"up to {mods[0]:g} plays version {num[mods[0]]}"]
    parts += [f"above {a:g} up to {b:g} version {num[b]}" for a, b in zip(mods, mods[1:])]
    parts.append(f"above {mods[-1]:g} version {num[mods[-1]]} (not yet tried in game)")
    whole = "Strengths: " + ", ".join(parts) + "."
    if len(mods) <= 4:
        return whole, whole
    skipped = len(parts) - 2
    short = f"Strengths: {parts[0]}, {skipped} more in between, {parts[-1]}."
    return short, whole


_KIND_NAMES = None


def kind_name(kind):
    """The kind's name in ACE (PlayScript.cs), or "" for a number it has none for."""
    global _KIND_NAMES
    if _KIND_NAMES is None:
        from core.enums._generated import ENUMS
        _KIND_NAMES = {v: k for k, v in ENUMS["PlayScript"].items()}
    return _KIND_NAMES.get(kind, "")


def kind_words(kind):
    """"Create  (2)": the name content writes, and the number."""
    name = kind_name(kind)
    return f"{name}  ({kind})" if name else f"kind {kind} (no name in ACE)"


# ---- what uses each file, worked out once per dat ----------------------------
def summary(dat, setup_scripts, setup_tables):
    """The effect files of a dat as plain lists (JSON as it is): {"tables":
    [[table, [[kind, [[mod, script]...]]...]]...], "scripts": [[script,
    [emitters it starts]]...], "emitters": [ids], "setup_scripts": [[Setup,
    script]...], "setup_tables": [[Setup, table]...], "refused": files that would
    not read}. `setup_scripts` and `setup_tables` come from the Setups the caller
    read anyway."""
    refused = 0
    tables = []
    for e in sorted(dat.of_kind(fx.SCRIPT_TABLE), key=lambda e: e.object_id):
        try:
            t = fx.read_script_table(dat.read(e.object_id))
        except (models.ModelError, ValueError, TypeError):
            refused += 1
            continue
        tables.append([e.object_id, [[k, [[m, sid] for m, sid in v]] for k, v in sorted(t.scripts.items())]])
    scripts = []
    for e in sorted(dat.of_kind(fx.SCRIPT), key=lambda e: e.object_id):
        try:
            s = fx.read_script(dat.read(e.object_id))
        except (models.ModelError, ValueError, TypeError):
            refused += 1
            scripts.append([e.object_id, None])
            continue
        starts = sorted({h.fields["emitter_info_id"] for _t, h in s.entries
                         if h is not None and h.kind in CREATES})
        scripts.append([e.object_id, starts])
    emitters = sorted(e.object_id for e in dat.of_kind(fx.EMITTER))
    return {"tables": tables, "scripts": scripts, "emitters": emitters,
            "setup_scripts": [list(p) for p in sorted(setup_scripts)],
            "setup_tables": [list(p) for p in sorted(setup_tables)], "refused": refused}


class Index:
    """`summary` as the panel asks it."""

    def __init__(self, s):
        s = s or {}
        self.tables = {tid: {k: [(m, sid) for m, sid in v] for k, v in kinds}
                       for tid, kinds in s.get("tables") or ()}
        self.table_ids = sorted(self.tables)
        self.script_ids = [sid for sid, _starts in s.get("scripts") or ()]
        self.unread = {sid for sid, starts in s.get("scripts") or () if starts is None}
        self.script_emitters = {sid: list(starts) for sid, starts in s.get("scripts") or () if starts}
        self.emitter_ids = list(s.get("emitters") or ())
        self.setup_script = {a: b for a, b in s.get("setup_scripts") or ()}
        self.setup_table = {a: b for a, b in s.get("setup_tables") or ()}
        self.refused = s.get("refused", 0)
        self.script_tables = {}           # script -> [(table, kind, mod)]
        for tid, kinds in self.tables.items():
            for k, versions in kinds.items():
                for m, sid in versions:
                    self.script_tables.setdefault(sid, []).append((tid, k, m))
        self.script_setups = {}           # script -> [Setups naming it their default]
        for setup, sid in sorted(self.setup_script.items()):
            self.script_setups.setdefault(sid, []).append(setup)
        self.table_setups = {}            # table -> [Setups naming it their default table]
        for setup, tid in sorted(self.setup_table.items()):
            self.table_setups.setdefault(tid, []).append(setup)
        self.emitter_starts = {}          # emitter -> how many scripts start it
        for sid, starts in self.script_emitters.items():
            for eid in starts:
                self.emitter_starts[eid] = self.emitter_starts.get(eid, 0) + 1

    def script_uses(self, sid):
        """What names a script, in plain words."""
        bits = []
        uses = self.script_tables.get(sid) or []
        if uses:
            tabs = sorted({t for t, _k, _m in uses})
            kinds = sorted({k for _t, k, _m in uses})
            bits.append(f"in {len(tabs)} effect table{'s' if len(tabs) != 1 else ''} as "
                        + ", ".join(kind_name(k) or f"kind {k}" for k in kinds[:3])
                        + (f" and {len(kinds) - 3} more kinds" if len(kinds) > 3 else ""))
        setups = self.script_setups.get(sid) or []
        if setups:
            bits.append(f"default of {len(setups)} Setup{'s' if len(setups) != 1 else ''}")
        if sid in self.unread:
            bits.append("will not read")
        return "; ".join(bits) or "nothing names it"

    def emitter_uses(self, eid):
        n = self.emitter_starts.get(eid, 0)
        return f"started by {n} effect script{'s' if n != 1 else ''}" if n else "no effect script starts it"
