"""Particle effects out of the portal dat: ParticleEmitterInfo (0x32), PhysicsScript
(0x33) and PhysicsScriptTable (0x34). Read only: nothing here draws.

An emitter (0x32) says how particles are made and move: how often, how many, how
long each lives, its three motion vectors A, B and C each scaled by a random
amount between a min and a max, and how its scale and translucency go from start
to end. A script (0x33) is a timeline: a start time and an animation hook for
each entry - the same hooks an Animation's frames carry (core.dat.models.Hook),
CreateParticle among them, which names an emitter, a part index of the Setup it
plays on, an offset from that part, and a slot (emitter_id) later hooks stop or
destroy it by. A table (0x34) maps a script type (ACE.Entity/Enum/PlayScript) to
scripts, each with a mod: the intensity it is for.

Written from ACE's own readers, ACEmulator/ACE @ aadedb3, ACE.DatLoader:

    FileTypes/ParticleEmitterInfo.cs:46-95   id, a uint ACE names nothing, emitter
                                     and particle type (int32), GfxObj and hardware
                                     GfxObj ids, birthrate (double), max, initial and
                                     total particles (int32), total seconds, lifespan
                                     and its random part (doubles), the offset
                                     direction (3 floats) with min and max, A, B and
                                     C each 3 floats with a min and a max, start,
                                     final and random scale, start, final and random
                                     translucency, is-parent-local (int32)
    FileTypes/PhysicsScript.cs:16-21  id, then a list (a uint32 count,
                                     UnpackableExtensions.cs:174-184) of
    Entity/PhysicsScriptData.cs:10-15  a start time (double) and a hook read by
                                     AnimationHook.ReadHook - so a hook of a type ACE
                                     does not read is None and nothing of it is read,
                                     the next entry's time starting where its type was
    FileTypes/PhysicsScriptTable.cs:16-21  id, then a dictionary (a uint32 count,
                                     UnpackableExtensions.cs:229-241) of a uint32
                                     script type and
    Entity/PhysicsScriptTableData.cs:10-13  a list of
    Entity/ScriptAndModData.cs:10-14  a mod (float) then a script id (uint32)

The dictionary is a C# Dictionary filled with Add, which throws on a key it
already holds, so a table naming one script type twice is refused, as ACE's read
of it would fail. None of these readers seeks or aligns (no Position, Seek or
Align in any of them beyond ReadHook's peek), so every file must be used up
exactly; one that is not is refused with where it went wrong. ACE does not check
that a file's own id is of its kind; these readers do, as core.dat.models does
(a file in the dat under 0x32... that says it is something else is not one).
"""
from .models import ModelError, _Reader, read_hook

EMITTER, SCRIPT, SCRIPT_TABLE = 0x32, 0x33, 0x34

# ACE.Entity/Enum/EmitterType.cs and ParticleType.cs: the names ACE gives the
# values. A value not here is read as it stands (ACE casts the int, :52-53).
EMITTER_TYPES = {0: "Unknown", 1: "BirthratePerSec", 2: "BirthratePerMeter"}
PARTICLE_TYPES = {
    0: "Unknown", 1: "Still", 2: "LocalVelocity", 3: "ParabolicLVGA",
    4: "ParabolicLVGAGR", 5: "Swarm", 6: "Explode", 7: "Implode",
    8: "ParabolicLVLA", 9: "ParabolicLVLALR", 10: "ParabolicGVGA",
    11: "ParabolicGVGAGR", 12: "GlobalVelocity", 13: "NumParticleType",
}

# The emitter's fields after its id, in the order ACE reads them, with the
# struct format of each; a name followed by 3 is a Vector3 (ReadVector3,
# BinaryReaderExtensions.cs:120-127).
_EMITTER = (
    ("unknown", "I"), ("emitter_type", "i"), ("particle_type", "i"),
    ("gfx_obj_id", "I"), ("hw_gfx_obj_id", "I"), ("birthrate", "d"),
    ("max_particles", "i"), ("initial_particles", "i"), ("total_particles", "i"),
    ("total_seconds", "d"), ("lifespan", "d"), ("lifespan_rand", "d"),
    ("offset_dir", "3f"), ("min_offset", "f"), ("max_offset", "f"),
    ("a", "3f"), ("min_a", "f"), ("max_a", "f"),
    ("b", "3f"), ("min_b", "f"), ("max_b", "f"),
    ("c", "3f"), ("min_c", "f"), ("max_c", "f"),
    ("start_scale", "f"), ("final_scale", "f"), ("scale_rand", "f"),
    ("start_trans", "f"), ("final_trans", "f"), ("trans_rand", "f"),
    ("is_parent_local", "i"),
)
_EMITTER_FMT = "<" + "".join(f for _n, f in _EMITTER)


class Emitter:
    """A ParticleEmitterInfo: `emitter_id`, then every field `_EMITTER` names."""
    __slots__ = ("emitter_id",) + tuple(n for n, _f in _EMITTER)


def _own_id(r, kind, name):
    own = r.u32("its id")
    if own >> 24 != kind:
        raise ModelError(f"this file says it is 0x{own:08X}, not a {name}")
    return own


def read_emitter(blob):
    r = _Reader(blob, "a ParticleEmitterInfo")
    e = Emitter()
    e.emitter_id = _own_id(r, EMITTER, "ParticleEmitterInfo")
    values = r.take(_EMITTER_FMT, "its fields")
    i = 0
    for name, fmt in _EMITTER:
        if fmt == "3f":
            setattr(e, name, values[i:i + 3])
            i += 3
        else:
            setattr(e, name, values[i])
            i += 1
    r.done()
    return e


class Script:
    """A PhysicsScript: `script_id`, and `entries`, a list of (start time, Hook or
    None) in file order; `unread` the (type, byte) of each hook ACE reads nothing
    of."""
    __slots__ = ("script_id", "entries", "unread")


def read_script(blob):
    r = _Reader(blob, "a PhysicsScript")
    s = Script()
    s.script_id = _own_id(r, SCRIPT, "PhysicsScript")
    s.entries = []
    # each entry is at least its start time: a hook ACE reads nothing of takes none
    for _ in range(r.count("its entries", 8)):
        start = r.take("<d", "an entry's start time")[0]
        s.entries.append((start, read_hook(r)))
    s.unread = r.unread
    r.done()
    return s


class ScriptTable:
    """A PhysicsScriptTable: `table_id`, and `scripts`, {script type: [(mod,
    script id), ...]} in file order."""
    __slots__ = ("table_id", "scripts")


def read_script_table(blob):
    r = _Reader(blob, "a PhysicsScriptTable")
    t = ScriptTable()
    t.table_id = _own_id(r, SCRIPT_TABLE, "PhysicsScriptTable")
    t.scripts = {}
    for _ in range(r.count("its script types", 8)):
        key = r.u32("a script type")
        if key in t.scripts:
            raise ModelError(f"a PhysicsScriptTable: script type {key} is in it twice, "
                             f"which ACE's Dictionary.Add refuses "
                             f"(UnpackableExtensions.cs:229-241)")
        n = r.count("a script type's scripts", 8)
        t.scripts[key] = [r.take("<fI", "a script and its mod") for _ in range(n)]
    r.done()
    return t
