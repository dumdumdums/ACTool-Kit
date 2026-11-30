"""Particle effects run over time, with no Qt: emitters made from a Setup's
scripts, their particles emitted, aged, moved and retired, and what each live
particle draws. The Appearance editor's worker gathers what a Setup's effects
need (`gather`); its window thread steps an `Effects` 30 times a second and
hands the view (core.view3d) what `Effects.drawn` yields. Nothing here reads a
file but `gather` and `kit`, which run on the worker.

**Two sources, and which is followed.** ACE's server never plays an effect: it
sends ids and the client plays them, so ACE's own particle code (Source/
ACE.Server/Physics/Particles, ACEmulator/ACE @ 212e05e) is a port nothing
runs. ACViewer (reference/ACViewer-master/ACViewer, the author's chosen
reference, "it works, it's just clunky") draws them, from the same port with
fixes. Where the two disagree this follows ACViewer, and says so:

    Physics/Particles/Particle.cs:47-107   what each kind sets at birth. ACE's
        ParabolicLVGA sets B to the start frame's turn of b and never sets A;
        ACViewer sets A = turned a, B = b (:54-57). ACE's ParabolicLVGAGR turns
        c into C and stops; ACViewer falls through to Swarm's A, B, C (:58-63).
    Physics/Particles/Particle.cs:122-170  where each kind is at a lifetime t.
        ACE's parabolic-with-turn kinds add to the position every tick (`+=`),
        drifting; ACViewer sets it (:155). ACE's Swarm adds C to the middle and
        swings by 1; ACViewer swings by C (:158-163).
    Particle.cs:117 / ACE :118             the frame a particle is first placed
        by: ACViewer the start frame, ACE the hook's offset frame.

Everything else read is the same in both (diffed line by line):

    ParticleEmitter.cs:46-54    an emitter is tied to a part; one that cannot be
        (ACE PhysicsObj.cs:1934-1943, add_child: a part past the Setup's last) is
        not made, ParticleManager.cs:33-34
    ParticleEmitter.cs:119-140  an emitter with no hardware model (HWGfxObjID 0)
        is not made
    ParticleEmitter.cs:147-173  one emission: the next free slot of MaxParticles,
        then the random offset, A, B and C (in that order), then Init
    ParticleEmitter.cs:183-281  each update: every live particle placed - by its
        part's frame now if IsParentLocal, else the frame it was born in - then
        retired once its lifetime reaches its lifespan (KillParticle :56-76);
        then at most one emission; then the stop test (:78-90). An emitter
        stopped with no particle left is gone (ParticleManager.cs:52-64)
    ParticleEmitter.cs:283-289  made, it emits TotalParticles at once (InitEnd)
    ParticleEmitterInfo.cs:131-137  lifespan: random(-1, 1) * LifeSpanRand +
        LifeSpan, at least 0
    ParticleEmitterInfo.cs:155-171  whether to emit: under TotalParticles (when
        it is above 0) and under MaxParticles live; per second, when more than
        Birthrate seconds have gone since the last; per metre, when the last
        emission's *time* is under the square of the distance the emitter moved
        (sic, "verify" in both; ParticleEmitter.cs:101-109 takes that distance
        from LastEmitOffset, which RecordParticleEmission :92-99 sets to where
        the object stood when it last emitted). Read as written, a client that
        had run for an hour would need to move 60 m between particles, so this
        takes Birthrate as metres moved since the last emission, the shape of the
        per-second rule. Standing still a per-metre emitter makes its TotalParticles
        at once and nothing after; carried (`Effects.velocity`), it emits once
        it has gone Birthrate metres, at most once an update
    ParticleEmitterInfo.cs:173-187  the random offset: a random vector less its
        part along OffsetDir, made unit (none if under EPSILON), times
        ((MaxOffset - MinOffset) + MinOffset) - that is MaxOffset - times
        random(0, 1)
    ParticleEmitterInfo.cs:189-211  A, B, C: the vector times
        (Max - Min) * random(0, 1) + Min
    Particle.cs:30-45           a particle's start frame is its part's frame (the
        whole object's for part -1), its offset the hook's origin plus the random
        offset, turned by that frame
    Particle.cs:172-178         scale and translucency run from start to final
        over its life, interval = min(lifetime / lifespan, 1). Start and final are
        the emitter's own: the random scale and translucency
        (GetRandomStartScale etc., :99-129) are never called
    ParticleManager.cs:26-45    a CreateParticle with a nonzero emitter id first
        removes what holds that id; 0 is given a new id
    ParticleManager.cs:66-81    Stop marks it stopped (no more emitted, the live
        ones finish); Destroy removes it and its particles at once; neither does
        anything for id 0
    AFrame.cs:106-121 (ACE)     a turn by a vector: the vector turned by the
        frame, then a yaw-pitch-roll of it (System.Numerics
        Quaternion.CreateFromYawPitchRoll) multiplied on
    PhysicsObj.cs:277-293 (ACE) CallPES: a pause under EPSILON (0.0002,
        PhysicsGlobals.cs:9) plays the script at once; otherwise at a random
        time within the pause (an FPHook from 0 to 1 over random(0, pause),
        Hooks/FPHook.cs:18-32, playing it when it reaches 1)
    ThreadSafeRandom.cs:17-21 (ACE)  random(min, max) = NextDouble() * (max -
        min) + min: here `rng.random()` the same way, `rng` any object with a
        `random()` (a random.Random, or a test's fixed list)

**Neither source settles these; **
- A script's entries run each once its own start time has come, in time order
  (ScriptManager is empty in both: AddScript returns false). A script is gone
  once its last entry has run.
- CreateBlockingParticle: both sources' CreateBlockingParticleEmitter calls
  itself for ever (ParticleManager.cs:16-24). Here it makes the emitter as
  CreateParticle does, unless its nonzero id is already held, when it does
  nothing.
- An emitter made with id 0 keeps an id of its own apart from the hooks' ids
  (ACViewer counts them from 0, where a hook's id 1 would then replace one).
- The DefaultScript hook (an animation's) plays the Setup's default script again.
- Every other hook is ignored for drawing: Sound, SoundTable, SoundTweaked,
  Attack, AnimationDone, ReplaceObject, Ethereal, Transparent, TransparentPart,
  Luminous, LuminousPart, Diffuse, DiffusePart, Scale, NoDraw,
  DefaultScriptPart, SetOmega, TextureVelocity, TextureVelocityPart, SetLight.
- A kind neither source places (Unknown 0, NumParticleType 13, or any other)
  stays at the object's origin, as ACViewer leaves a part it never places.
- Time is stepped by a fixed amount (1/30 s in the view), not the clock: at most
  one emission a step, as both sources have it, so a Birthrate under a step
  emits once a step.
- Bounds, so no dat can run away with it: at most `most` live particles over
  the whole object (an emission past it is not made and not counted as made),
  `MOST_EMITTERS` emitters, `MOST_SCRIPTS` scripts running or waiting, and
  `MOST_STARTS` scripts started in one step (a script that calls itself
  without a pause would otherwise start for ever in one instant; with a pause
  it repeats, which is allowed). An emitter's numbers that are not finite are
  read as 0, a particle whose place is not finite is dropped, a lifespan of 0
  is a particle that lives one step. Each is counted (`Effects.said`).
"""
import math

from . import effects as fx
from . import meshes, models

EPSILON = 0.0002              # ACE Physics/PhysicsGlobals.cs:9
MOST_LIVE = 1000              # live particles a view draws at most
MOST_EMITTERS = 64            # emitters on one object at most
MOST_SCRIPTS = 32             # scripts running or waiting on one object at most
MOST_STARTS = 16              # scripts started in one step at most
WHOLE = -1                    # a part index of 0xFFFFFFFF: the whole object (ParticleEmitter.cs:40)
SIZE = 1.8                    # ACViewer ParticleViewer.cs:178 ("guessing", its own word)

# hook kinds (core.dat.models.HOOK_FIELDS)
CREATE, DESTROY, STOP, DEFAULT_SCRIPT, CALL_PES, CREATE_BLOCKING = 13, 14, 15, 17, 19, 26
EFFECT_HOOKS = (CREATE, DESTROY, STOP, DEFAULT_SCRIPT, CALL_PES, CREATE_BLOCKING)

# particle kinds (ACE.Entity/Enum/ParticleType.cs, core.dat.effects.PARTICLE_TYPES)
(STILL, LOCAL_VELOCITY, PARABOLIC_LVGA, PARABOLIC_LVGAGR, SWARM, EXPLODE, IMPLODE,
 PARABOLIC_LVLA, PARABOLIC_LVLALR, PARABOLIC_GVGA, PARABOLIC_GVGAGR, GLOBAL_VELOCITY) = range(1, 13)
PER_SECOND, PER_METRE = 1, 2
_GR = (PARABOLIC_LVGAGR, PARABOLIC_LVLALR, PARABOLIC_GVGAGR)
_PARABOLIC = (PARABOLIC_LVGA, PARABOLIC_LVLA, PARABOLIC_GVGA)

# why an emitter was not made, said in plain words by `Effects.said`
NO_MODEL, NO_PART, NOT_IN_DAT, TOO_MANY = "no model", "no part", "not in dat", "too many"
_ZERO, _TURN0 = (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0)
_FLOATS = ("birthrate", "total_seconds", "lifespan", "lifespan_rand", "min_offset", "max_offset",
           "min_a", "max_a", "min_b", "max_b", "min_c", "max_c", "start_scale", "final_scale",
           "start_trans", "final_trans")
_VECTORS = ("offset_dir", "a", "b", "c")


def part_of(index):
    """A hook's part index (a uint32 in the file; the sources cast it to int)."""
    return index - (1 << 32) if index >= 1 << 31 else index


def _finite(v):
    return v == v and v not in (math.inf, -math.inf)


def sane(info):
    """An emitter's numbers with any that are not finite read as 0: (a copy, how
    many were changed). Nothing else is altered."""
    out = fx.Emitter()
    bad = 0
    for name in fx.Emitter.__slots__:
        setattr(out, name, getattr(info, name))
    for name in _FLOATS:
        if not _finite(getattr(out, name)):
            setattr(out, name, 0.0)
            bad += 1
    for name in _VECTORS:
        v = getattr(out, name)
        if not all(_finite(x) for x in v):
            setattr(out, name, tuple(x if _finite(x) else 0.0 for x in v))
            bad += 1
    return out, bad


def turn(q, v):
    return meshes.rotate(q, v)


def _mul(a, b):
    """Quaternion product a * b, (w, x, y, z) (System.Numerics Quaternion.Multiply)."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def yaw_pitch_roll(yaw, pitch, roll):
    """System.Numerics Quaternion.CreateFromYawPitchRoll, as (w, x, y, z): yaw about
    Y, pitch about X, roll about Z."""
    sr, cr = math.sin(roll / 2), math.cos(roll / 2)
    sp, cp = math.sin(pitch / 2), math.cos(pitch / 2)
    sy, cy = math.sin(yaw / 2), math.cos(yaw / 2)
    return (cy * cp * cr + sy * sp * sr,
            cy * sp * cr + sy * cp * sr,
            sy * cp * cr - cy * sp * sr,
            cy * cp * sr - sy * sp * cr)


def rotated(q, v):
    """AFrame.Rotate(Vector3) (ACE AFrame.cs:117-121, 111-115): `v` turned by the
    frame, then that as yaw, pitch and roll multiplied on, normalised."""
    ang = turn(q, v)
    w, x, y, z = _mul(q, yaw_pitch_roll(ang[0], ang[1], ang[2]))
    n = math.sqrt(w * w + x * x + y * y + z * z)
    return (w / n, x / n, y / n, z / n) if n > 0 and _finite(n) else _TURN0


def _unit_or_zero(v):
    """Vec.NormalizeCheckSmall (ACE Physics/Common/Vector.cs:8-16): None when shorter
    than EPSILON, else v made unit."""
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if n < EPSILON or not _finite(n):
        return None
    return (v[0] / n, v[1] / n, v[2] / n)


class Particle:
    __slots__ = ("birth", "lifespan", "frame", "offset", "a", "b", "c",
                 "pos", "rot", "scale", "trans")


class Emitter:
    """One emitter running on the object: made by a CreateParticle hook."""
    __slots__ = ("info", "part", "origin", "slot", "created", "last_emit", "total",
                 "stopped", "live", "moved")

    def __init__(self, info, part, origin, slot, now):
        self.info, self.part, self.origin, self.slot = info, part, origin, slot
        self.created = self.last_emit = now        # ParticleEmitter.cs:37-44, 283-285
        self.total = 0
        self.stopped = False
        self.live = []
        self.moved = 0.0                           # metres carried since it last emitted


class _Running:
    __slots__ = ("script", "start", "todo")

    def __init__(self, script, start):
        self.script, self.start = script, start
        # each entry once its own time has come, in time order
        self.todo = sorted(((t, i, h) for i, (t, h) in enumerate(script.entries)
                            if h is not None), key=lambda e: (e[0], e[1]))


class Effects:
    """One object's effects. `emitters` {0x32 id: core.dat.effects.Emitter},
    `scripts` {0x33 id: core.dat.effects.Script} - what `gather` read; `parts`
    the Setup's part count; `default` its default script (0 for none); `rng`
    anything with `random()`; `most` the live particles allowed."""

    def __init__(self, emitters, scripts, parts, default=0, rng=None, most=MOST_LIVE):
        import random
        self.infos, self.not_finite = {}, 0
        for eid, info in emitters.items():
            self.infos[eid], bad = sane(info)
            self.not_finite += bad
        self.scripts = dict(scripts)
        self.parts = parts
        self.default = default
        self.rng = rng if rng is not None else random.Random()
        self.most = most
        self.now = 0.0
        self.frames = []
        self.held = {}             # a hook's nonzero emitter id -> Emitter
        self.own = []              # emitters made with id 0
        self.running = []          # _Running
        self.waiting = []          # (when, called at, script id): CallPES with a pause
        self.starts = 0            # scripts started this step
        self.not_made = {}         # reason -> how many emitters were not made
        self.refused = 0           # script starts refused (MOST_STARTS, MOST_SCRIPTS)
        self.missing_scripts = set()
        self.held_back = 0         # emissions not made for the live cap
        self.dropped = 0           # particles dropped for a place that is not finite
        self.most_live = 0
        # carried: the object moves at this (x, y, z) metres a second. Drawn as seen from it, so
        # it stays where it is and what it left behind drifts back
        self.velocity = None

    # ---- what is held -------------------------------------------------------
    def add(self, emitters, scripts):
        """More files read (an animation's hooks name their own)."""
        for eid, info in emitters.items():
            if eid not in self.infos:
                self.infos[eid], bad = sane(info)
                self.not_finite += bad
        for sid, s in scripts.items():
            self.scripts.setdefault(sid, s)

    def emitters(self):
        return list(self.held.values()) + self.own

    def live_count(self):
        return sum(len(e.live) for e in self.emitters())

    def _frame(self, part):
        if part == WHOLE:
            return _ZERO, _TURN0
        return self.frames[part] if part < len(self.frames) else (_ZERO, _TURN0)

    # ---- scripts and hooks --------------------------------------------------
    def start(self, sid, frames=None):
        """Play a script from now: its entries at time 0 run at once."""
        if frames is not None:
            self.frames = frames
        self._play(sid)

    def _play(self, sid):
        s = self.scripts.get(sid)
        if s is None:
            self.missing_scripts.add(sid)
            return
        if self.starts >= MOST_STARTS or len(self.running) + len(self.waiting) >= MOST_SCRIPTS:
            self.refused += 1
            return
        self.starts += 1
        r = _Running(s, self.now)
        self.running.append(r)
        self._run_due(r)

    def _run_due(self, r):
        elapsed = self.now - r.start
        while r.todo and r.todo[0][0] <= elapsed:
            _t, _i, h = r.todo.pop(0)
            self.hook(h)

    def hook(self, h):
        """Run one hook now (a script's entry, or an animation frame's)."""
        kind = h.kind
        f = h.fields
        if kind in (CREATE, CREATE_BLOCKING):
            slot = f["emitter_id"]
            slot = slot - (1 << 32) if slot >= 1 << 31 else slot
            if kind == CREATE_BLOCKING and slot != 0 and slot in self.held:
                return
            self.create(f["emitter_info_id"], part_of(f["part_index"]), f["offset"][0], slot)
        elif kind == DESTROY:
            self.held.pop(f["emitter_id"], None)
        elif kind == STOP:
            e = self.held.get(f["emitter_id"])
            if e is not None:
                e.stopped = True
        elif kind == CALL_PES:
            pause = f["pause"]
            if not _finite(pause) or pause < EPSILON:
                self._play(f["script_id"])
            elif len(self.running) + len(self.waiting) >= MOST_SCRIPTS:
                self.refused += 1
            else:
                self.waiting.append((self.now + self.rng.random() * pause, self.now, f["script_id"]))
        elif kind == DEFAULT_SCRIPT and self.default:
            self._play(self.default)

    def _not_made(self, why):
        self.not_made[why] = self.not_made.get(why, 0) + 1

    def create(self, info_id, part, origin, slot):
        """ParticleManager.CreateParticleEmitter (ParticleManager.cs:26-45): the
        emitter at `slot` goes first, whatever follows."""
        if slot != 0:
            self.held.pop(slot, None)
        info = self.infos.get(info_id)
        if info is None:
            self._not_made(NOT_IN_DAT)
            return None
        if not info.hw_gfx_obj_id:
            self._not_made(NO_MODEL)
            return None
        if part != WHOLE and not 0 <= part < self.parts:
            self._not_made(NO_PART)
            return None
        if len(self.held) + len(self.own) >= MOST_EMITTERS:
            self._not_made(TOO_MANY)
            return None
        e = Emitter(info, part, tuple(origin), slot, self.now)
        if slot != 0:
            self.held[slot] = e
        else:
            self.own.append(e)
        for _ in range(max(0, min(info.total_particles, info.max_particles))):
            self._emit(e)
        return e

    # ---- particles ----------------------------------------------------------
    def _emit(self, e):
        """ParticleEmitter.EmitParticle (ParticleEmitter.cs:147-173)."""
        info = e.info
        # a free slot of MaxParticles: asked by `_should_emit` each step, and by
        # `create`, which makes at most MaxParticles at once
        if self.live_count() >= self.most:
            self.held_back += 1
            return
        rnd = self.rng.random
        # GetRandomOffset, ParticleEmitterInfo.cs:173-187
        v = (rnd() * 2 - 1, rnd() * 2 - 1, rnd() * 2 - 1)
        d = info.offset_dir
        dot = d[0] * v[0] + d[1] * v[1] + d[2] * v[2]
        unit = _unit_or_zero((v[0] - d[0] * dot, v[1] - d[1] * dot, v[2] - d[2] * dot))
        if unit is None:
            off = _ZERO
        else:
            k = ((info.max_offset - info.min_offset) + info.min_offset) * rnd()
            off = (unit[0] * k, unit[1] * k, unit[2] * k)
        # GetRandomA/B/C, :189-211
        ka = (info.max_a - info.min_a) * rnd() + info.min_a
        kb = (info.max_b - info.min_b) * rnd() + info.min_b
        kc = (info.max_c - info.min_c) * rnd() + info.min_c
        a = tuple(x * ka for x in info.a)
        b = tuple(x * kb for x in info.b)
        c = tuple(x * kc for x in info.c)
        p = Particle()
        p.birth = self.now
        p.lifespan = max(0.0, (rnd() * 2 - 1) * info.lifespan_rand + info.lifespan)   # :131-137
        frame = self._frame(e.part)
        p.frame = frame
        q = frame[1]
        o = e.origin
        p.offset = turn(q, (o[0] + off[0], o[1] + off[1], o[2] + off[2]))   # Particle.cs:40-45
        kind = info.particle_type
        A = B = C = _ZERO
        if kind == LOCAL_VELOCITY:                                   # Particle.cs:47-107
            A = turn(q, a)
        elif kind == PARABOLIC_LVGA:
            A, B = turn(q, a), b
        elif kind in (PARABOLIC_LVGAGR, SWARM):
            A, B, C = turn(q, a), b, c
        elif kind == EXPLODE:
            A, B = a, b
            ra = rnd() * 2 * math.pi - math.pi
            po = rnd() * 2 * math.pi - math.pi
            rb = math.cos(po)
            C = _unit_or_zero((math.cos(ra) * c[0] * rb, math.sin(ra) * c[1] * rb,
                               math.sin(po) * c[2] * rb)) or _ZERO
        elif kind == IMPLODE:
            A, B = a, b
            p.offset = (p.offset[0] * c[0], p.offset[1] * c[1], p.offset[2] * c[2])
            C = p.offset
        elif kind == PARABOLIC_LVLA:
            A, B = turn(q, a), turn(q, b)
        elif kind == PARABOLIC_LVLALR:
            C = turn(q, c)
        elif kind == PARABOLIC_GVGA:
            B = b
        elif kind == PARABOLIC_GVGAGR:
            C = c
        elif kind == GLOBAL_VELOCITY:
            A = a
        # any other kind: ACViewer sets A, B and C as they are (:102-106), and no
        # kind it does not place reads them, so nothing is kept
        p.a, p.b, p.c = A, B, C
        p.pos, p.rot = _ZERO, _TURN0
        e.live.append(p)
        self._place(info, p, frame)
        e.total += 1                                                  # RecordParticleEmission, :92-99
        e.last_emit = self.now
        e.moved = 0.0

    def _place(self, info, p, parent):
        """Particle.Update (Particle.cs:122-179): its place, turn, scale and
        translucency at its lifetime now."""
        t = self.now - p.birth
        kind = info.particle_type
        (px, py, pz), pq = parent
        ox, oy, oz = p.offset
        A, B, C = p.a, p.b, p.c
        if kind == STILL:
            p.pos = (px + ox, py + oy, pz + oz)
        elif kind in (LOCAL_VELOCITY, GLOBAL_VELOCITY):
            p.pos = (t * A[0] + px + ox, t * A[1] + py + oy, t * A[2] + pz + oz)
        elif kind in _PARABOLIC or kind in _GR:
            h = t * t / 2.0
            p.pos = (h * B[0] + t * A[0] + px + ox, h * B[1] + t * A[1] + py + oy,
                     h * B[2] + t * A[2] + pz + oz)
            if kind in _GR:
                p.rot = rotated(pq, (t * C[0], t * C[1], t * C[2]))
        elif kind == SWARM:
            sx, sy, sz = t * A[0] + px + ox, t * A[1] + py + oy, t * A[2] + pz + oz
            p.pos = (math.cos(t * B[0]) * C[0] + sx, math.sin(t * B[1]) * C[1] + sy,
                     math.cos(t * B[2]) * C[2] + sz)
        elif kind == EXPLODE:
            ax = A[0]
            p.pos = ((t * B[0] + C[0] * ax) * t + ox + px, (t * B[1] + C[1] * ax) * t + oy + py,
                     (t * B[2] + C[2] * ax) * t + oz + pz)
        elif kind == IMPLODE:
            k, tt = math.cos(A[0] * t), t * t
            p.pos = (k * C[0] + tt * B[0] + px + ox, k * C[1] + tt * B[1] + py + oy,
                     k * C[2] + tt * B[2] + pz + oz)
        life = min(t / p.lifespan, 1.0) if p.lifespan > 0 else 1.0
        p.scale = info.start_scale + (info.final_scale - info.start_scale) * life
        p.trans = info.start_trans + (info.final_trans - info.start_trans) * life

    def _should_emit(self, e):
        """ParticleEmitterInfo.ShouldEmitParticle (:155-171); per metre as the module docstring says."""
        info = e.info
        if not ((info.total_particles <= 0 or e.total < info.total_particles)
                and len(e.live) < info.max_particles):
            return False
        if info.emitter_type == PER_SECOND:
            return self.now - e.last_emit > info.birthrate
        if info.emitter_type == PER_METRE:
            return e.moved > info.birthrate     # Birthrate metres carried since the last
        return False

    def _update(self, e):
        """ParticleEmitter.UpdateParticles (:183-281). False when it is done."""
        info = e.info
        here = self._frame(e.part) if info.is_parent_local else None
        keep = []
        for p in e.live:
            self._place(info, p, here if here is not None else p.frame)
            if self.now - p.birth >= p.lifespan:       # KillParticle, :56-76
                continue
            if not all(_finite(x) for x in p.pos) or not _finite(p.scale) or not _finite(p.trans):
                self.dropped += 1
                continue
            keep.append(p)
        e.live = keep
        if e.stopped:
            return bool(e.live)
        if self._should_emit(e):
            self._emit(e)
        # StopEmitter, :78-90
        if info.total_seconds > 0.0 and e.created + info.total_seconds < self.now:
            e.stopped = True
        if info.total_particles > 0 and e.total >= info.total_particles:
            e.stopped = True
        return True

    def step(self, dt, frames=None):
        """Move time on by `dt` seconds: scripts' entries and paused calls whose
        time has come run, then every emitter updates. `frames` is each part's
        (origin, rotation) now, when it has changed (an animation)."""
        if frames is not None:
            self.frames = frames
        if not (_finite(dt) and dt > 0):
            return
        self.now += dt
        self.starts = 0
        due = [w for w in self.waiting if w[0] <= self.now and self.now > w[1]]
        if due:
            self.waiting = [w for w in self.waiting if not (w[0] <= self.now and self.now > w[1])]
            for _when, _at, sid in due:
                self._play(sid)
        if self.velocity is not None:
            self._carry(dt)
        for r in list(self.running):
            self._run_due(r)
        self.running = [r for r in self.running if r.todo]
        for slot, e in list(self.held.items()):
            if not self._update(e):
                del self.held[slot]
        self.own = [e for e in self.own if self._update(e)]
        self.most_live = max(self.most_live, self.live_count())

    def _carry(self, dt):
        """The object carried `dt` seconds on at `velocity`: each emitter has gone that far, and
        every particle was left where it was born, so seen from the object it moves back by as
        much. (One tied to its part, IsParentLocal, is placed by its part's frame now, not the
        frame it was born in - `_update` - so it goes with the object whatever is done here.)"""
        vx, vy, vz = self.velocity
        dx, dy, dz = vx * dt, vy * dt, vz * dt
        far = math.sqrt(dx * dx + dy * dy + dz * dz)
        for e in self.emitters():
            e.moved += far
            for p in e.live:
                (fx, fy, fz), q = p.frame
                p.frame = ((fx - dx, fy - dy, fz - dz), q)

    # ---- what is drawn ------------------------------------------------------
    def drawn(self):
        """Every live particle as (model id, (x, y, z), rotation (w, x, y, z),
        scale, translucency), translucency 0 solid to 1 gone (Particle.cs:177-178)."""
        out = []
        for e in self.emitters():
            model = e.info.hw_gfx_obj_id
            for p in e.live:
                out.append((model, p.pos, p.rot, p.scale, p.trans))
        return out

    def said(self):
        """What could not be shown, in plain words, or ""."""
        bits = []
        n = self.not_made.get(NO_PART, 0)
        if n:
            bits.append(f"{n} of its effects {'is' if n == 1 else 'are'} tied to a part this model "
                        f"does not have and {'is' if n == 1 else 'are'} not shown")
        n = self.not_made.get(NO_MODEL, 0)
        if n:
            bits.append(f"{n} of its effects {'names' if n == 1 else 'name'} no model to draw "
                        f"(the game makes nothing of {'it' if n == 1 else 'them'} either)")
        # the default script missing is said by whoever shows the Setup
        n = self.not_made.get(NOT_IN_DAT, 0) + len(self.missing_scripts - {self.default})
        if n:
            bits.append(f"{n} of the effect files it names {'is' if n == 1 else 'are'} not in this dat")
        n = self.not_made.get(TOO_MANY, 0) + self.refused
        if n:
            bits.append(f"{n} more effects than the view runs at once were left out")
        return "; ".join(bits)


# ---- reading, on the worker ----------------------------------------------------
def _read(dat, oid, reader):
    blob = dat.read(oid)
    if blob is None:
        return None
    try:
        return reader(blob)
    except (models.ModelError, ValueError):
        return None


def gather(dat, script_ids=(), hooks=(), cache=None, most_scripts=256, emitter_ids=()):
    """Every script and emitter `script_ids` and `hooks` lead to, through CallPES
    and CreateParticle, and the emitters `emitter_ids` themselves: ({0x32 id:
    Emitter}, {0x33 id: Script}). `cache` a dict kept between calls, so each
    file is read once."""
    cache = {} if cache is None else cache
    emitters, scripts = {}, {}
    todo = list(script_ids)

    def emitter(eid):
        key = ("e", eid)
        if key not in cache:
            cache[key] = _read(dat, eid, fx.read_emitter)
        if cache[key] is not None:
            emitters[eid] = cache[key]

    def follow(h):
        if h is None:
            return
        if h.kind in (CREATE, CREATE_BLOCKING):
            emitter(h.fields["emitter_info_id"])
        elif h.kind == CALL_PES:
            todo.append(h.fields["script_id"])

    for eid in emitter_ids:
        emitter(eid)
    for h in hooks:
        follow(h)
    seen = set()
    while todo and len(seen) < most_scripts:
        sid = todo.pop()
        if sid in seen:
            continue
        seen.add(sid)
        key = ("s", sid)
        if key not in cache:
            cache[key] = _read(dat, sid, fx.read_script)
        s = cache[key]
        if s is None:
            continue
        scripts[sid] = s
        for _t, h in s.entries:
            follow(h)
    return emitters, scripts


class Model:
    """How one particle model is drawn (ACViewer ParticleViewer.cs:160-253): as a
    sprite facing the camera when its GfxObj's sort centre is within 1 of 0 on
    every axis (Vector3Extensions.cs:34-38, NearZero) and it is not 0x0100283B,
    its first surface's picture over a square `half` * scale each way from its
    middle (:180-211: 1.8 times its box's largest side, half of that drawn,
    PointSpriteVS texture.fx:404-406); else its mesh, scaled and turned. Additive
    when its first surface is (:202-205, 230-233), else blended by alpha; how
    see-through is 1 - translucency (:198, 224). The surface's own translucency
    is not used (ACViewer's shader takes the picture's alpha alone)."""
    __slots__ = ("model_id", "sprite", "half", "additive", "look", "batches", "looks")

    def __init__(self, model_id):
        self.model_id = model_id
        self.sprite = True
        self.half = 0.0
        self.additive = False
        self.look = None           # meshes.Look of the first surface, for a sprite
        self.batches = []          # (surface id, float32 bytes, vertex count), for a mesh
        self.looks = {}            # surface id -> meshes.Look, for a mesh


def kit(resolver, model_ids):
    """{model id: Model} for each particle model the dat has and that reads."""
    out = {}
    for mid in model_ids:
        g = resolver.gfx(mid)
        if g is None or not g.surfaces:
            continue
        m = Model(mid)
        sc = g.sort_center
        m.sprite = all(abs(x) <= 1.0 for x in sc) and mid != 0x0100283B
        pts = [v[0] for v in g.vertices.values()]
        if pts:
            big = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
            m.half = SIZE * big / 4.0          # sizeX = scale * MaxSize * 1.8; drawn +-0.25 of it
        s = resolver.surface(g.surfaces[0])
        m.additive = bool(s is not None and s.type & models.ADDITIVE)
        if m.sprite:
            m.look = resolver.look(g.surfaces[0])
        else:
            placed = meshes.place(g, _ZERO, _TURN0)
            for sid, floats in placed.batches.items():
                m.looks[sid] = resolver.look(sid)
                m.batches.append((sid, meshes.pack(floats), len(floats) // meshes.FLOATS_PER_VERTEX))
        out[mid] = m
    return out


def sphere(points):
    """(centre, radius) round (x, y, z, reach) points, or None for none."""
    if not points:
        return None
    lo = [min(p[i] - p[3] for p in points) for i in range(3)]
    hi = [max(p[i] + p[3] for p in points) for i in range(3)]
    return (tuple((lo[i] + hi[i]) / 2 for i in range(3)), max(math.dist(lo, hi) / 2, 0.05))


class Gathered:
    """What a Setup's effects need, read on the worker: `emitters`, `scripts`,
    `parts`, `frames` (each part's (origin, rotation) in the pose), `default`
    (its default script; whether the dat has it is `default in scripts`), `kit` ({model: Model}), `sphere` (round where the
    effects go in their first `TRIAL` seconds, or None), `said` (what could not
    be shown), `made` (emitters made in that time), `key` ((setup, placement))."""
    __slots__ = ("emitters", "scripts", "parts", "frames", "default", "kit", "sphere",
                 "said", "made", "key")


TRIAL = 2.0                     # seconds run on the worker, to frame and to say
RATE = 30                       # steps a second, as the panel's timer


def trial(g, seconds=TRIAL, seed=0, most=MOST_LIVE, begin=None, points=None, velocity=None):
    """Run `g` from its default script - or from `begin(effects)`, given one, on
    `g`'s frames - for `seconds` with a fixed seed: (the Effects as it ended, the
    sphere round every particle met, emitters made). `points`, a list given, gets
    every particle met as (x, y, z, how far its picture reaches, its translucency: 0 solid,
    1 gone), so a measure can weigh each by how solid it is (core.graphic3d's bright body)."""
    import random
    e = Effects(g.emitters, g.scripts, g.parts, g.default, random.Random(seed), most)
    e.velocity = velocity       # carried (`Effects._carry`), or None standing
    made = [0]
    real = e.create

    def counted(*a):
        got = real(*a)
        made[0] += got is not None
        return got
    e.create = counted
    pts = points if points is not None else []

    def keep():
        for model, pos, _rot, scale, trans in e.drawn():
            m = g.kit.get(model)
            pts.append((pos[0], pos[1], pos[2], abs(scale) * (m.half if m is not None else 0.0), trans))
    if begin is None:
        e.start(g.default, g.frames)
    else:
        e.frames = list(g.frames)
        begin(e)
    keep()
    for _ in range(int(seconds * RATE)):
        e.step(1.0 / RATE)
        keep()
    return e, sphere(pts), made[0]


def gather_setup(resolver, setup, setup_id, placement=models.DEFAULT_PLACEMENT, cache=None):
    """A Setup's effects, read: a Gathered, or None when it names no default script."""
    if not setup.default_script:
        return None
    g = Gathered()
    g.key = (setup_id, placement)
    g.default = setup.default_script
    g.parts = len(setup.parts)
    g.frames = list(setup.frames(placement))
    g.emitters, g.scripts = gather(resolver.dat, [setup.default_script], cache=cache)
    g.kit = kit(resolver, sorted({e.hw_gfx_obj_id for e in g.emitters.values() if e.hw_gfx_obj_id}))
    run, g.sphere, g.made = trial(g)
    g.said = run.said()
    return g
