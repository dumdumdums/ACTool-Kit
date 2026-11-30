"""How large each graphic is drawn: the measuring the AoE Hot Spots Generators page and its 3D
view do (core/graphic3d.py), and the library of those figures that ships with the toolkit,
`core/data/graphic sizes.json.gz`. No Qt here.

**The measuring.** One set of functions, called by the 3D view's worker (core.graphic3d's
`facts`, on core.look3d's worker), by the page's own measuring worker, and by `measure_all`
here, which `tools/build graphic sizes.py` runs over a whole dat - so the library holds the
figures the view would give (`measure`): the farthest any triangle stands from the middle
across the ground (`triangle_reach`); every particle of the default script's first
`particles.TRIAL` seconds of one seeded run, as far as its picture reaches
(`point_reach`), and the distance within which half its light lies (`body_reach`). What
they mean, and why an effect is not made larger by DefaultScale and a model is, is
core/graphic3d.py's docstring, "How wide it is drawn"; `widths` makes the two widths from
the three reaches and a DefaultScale.

**What a row holds**, per Setup of the portal dat that shows something or has a touch shape,
keyed by its Setup id: its name (the shipped model names'), what it shows (`MODEL`,
`EFFECT` - an effect with almost no model - or `NOTHING`, told from what was built, as the
view tells it), whether its effect is laid down only while moving (`touchshapes.moving_only`),
the three reaches at scale 1 (metres; None for none), how long one play of its effect lasts
(`play_length`: the seconds until nothing is running, waiting or alive, or None when it goes
on `PLAY_LIMIT` seconds or longer), its touch shape as `touchshapes.Touch` has it (None for
none), and `fit`: the Setup of the touch shape that fits its bright body at scale 1
(`touchshapes.best_match` over the table's own rows), so that fit is a lookup. The table
also keeps the player's balls (`touchshapes.body`) and what it was built from.

**Known limits**: the rule matches the game for effects that
stand still (Pillar of Acid, Fire and Frost, Floor Frost: core/graphic3d.py); the farthest
reach overstates a wide thin effect - Frost Explosion 0x020008C2 reaches 38.5 m here and
16.5 to 17.8 m in game - so a fit is made to the bright body, never the reach; an effect that
travels (0x0200179B) is measured standing still, and the trial cannot tell such an effect
from one that stays, so no row says it travels. A run is random: another seed reaches a
little further or less.

**How it is used** (panels/encounters/patterns.py): the page takes a graphic's sizes and fit
from the library at once, with no dat set and without the 3D view; with a dat set it also
measures from the dat, and where the dat's figures differ the dat's win and replace the
library's for the session (`Sizes.replace`). `ACTK_GRAPHIC_SIZES` points elsewhere (the
suites point it at a table of their own, or at none). The table ships empty until it is
built from a real dat; an empty or missing table is a library with no rows, and the page then
measures from the dat alone. Loaded once, when first asked (`load`): about 6,000 short rows.

**The builder** (`tools/build graphic sizes.py`, `measure_all`): opens the dat once
(core.dat.scenes.Builder, the 3D view's own reader), builds each Setup alone at scale 1 with
its effects, measures it, and writes the table. It reads the dat and writes only the table
(and its own --keep file, when asked).
"""
import gzip
import json
import math
import os
import time
from array import array

from . import meshes, particles
from . import touchshapes as TS

VERSION = 1
DEFAULT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data",
                       "graphic sizes.json.gz")
PLAY_LIMIT = 10.0               # seconds an effect is played to see whether it ends
# A thing carrying an effect moves at this many metres a second unless told: ACE's speed of the run
# animation at a run rate of 1 (Physics/Animation/MotionInterp.cs:28, RunAnimSpeed 4.0, read at
# aadedb3); a player with run skill goes faster, a spell's projectile at its own speed
SPEED = 4.0
CARRIED = 6.0                   # seconds an effect is carried to measure its trail
SPEED_KEY = "graphic3d/speed"   # the 3D view's speed box, kept between runs


def carry_speed():
    """The speed a moving effect is carried at, as last set in the 3D view's speed box (the
    settings, read only here: the rest of this module has no Qt)."""
    from core import settings
    v = settings.load_value(SPEED_KEY, SPEED, cast=float)
    return v if v and v > 0 else SPEED
SCALE_MIN = 0.001               # below this ACE sends no scale (WorldObject_Networking.cs:493)
MODEL, EFFECT, NOTHING = TS.MODEL, TS.EFFECT, TS.NOTHING
_TOUCH = ("radius", "kind", "height", "centre_z", "low", "off_middle", "shapes", "both")


def path():
    return os.environ.get("ACTK_GRAPHIC_SIZES") or DEFAULT


def drawn_scale(scale):
    """The scale the client draws at: DefaultScale, or 1 where ACE sends none (unset, or under
    SCALE_MIN: WorldObject_Networking.cs:493-494)."""
    return scale if scale is not None and abs(scale) >= SCALE_MIN else 1.0


# ---- the measuring ------------------------------------------------------------------
def triangle_reach(scene):
    """The farthest any triangle of the Scene stands from the middle, across the ground
    (x, y), or None for none."""
    best = None
    for _part, _key, raw, _n in scene.batches:
        f = array("f", raw)
        xs, ys = f[0::meshes.FLOATS_PER_VERTEX], f[1::meshes.FLOATS_PER_VERTEX]
        for x, y in zip(xs, ys):
            d = math.hypot(x, y)
            if best is None or d > best:
                best = d
    return best


def body_reach(points):
    """The distance from the middle, across the ground, within which half of the light of
    (x, y, z, picture reach, translucency) points lies: each point's edge distance - its
    centre's distance plus its picture's reach - weighed by how solid it is (1 -
    translucency, kept to 0..1). None for none, or none with any light."""
    edges = sorted((math.hypot(p[0], p[1]) + p[3], min(max(1.0 - (p[4] if len(p) > 4 else 0.0), 0.0), 1.0))
                   for p in points)
    total = sum(w for _d, w in edges)
    if not total > 0:
        return None
    got = 0.0
    for d, w in edges:
        got += w
        if got >= total / 2:
            return d
    return edges[-1][0]


def point_reach(points):
    """The farthest any (x, y, z, picture reach) point reaches from the middle, across the
    ground, or None for none."""
    return max((math.hypot(p[0], p[1]) + p[3] for p in points), default=None)


def ended(fx):
    """Nothing running, waiting or alive: the effect has played out."""
    return not fx.running and not fx.waiting and not fx.emitters()


def play_length(g, limit=PLAY_LIMIT, seed=0):
    """How long one play of a `particles.Gathered`'s default script lasts, in seconds, stepped
    as the view steps it (`particles.RATE` a second, a fixed seed): the first step after which
    nothing is running, waiting or alive; None when it goes on `limit` seconds or longer."""
    import random
    fx = particles.Effects(g.emitters, g.scripts, g.parts, g.default, random.Random(seed))
    fx.start(g.default, g.frames)
    for n in range(1, int(round(limit * particles.RATE)) + 1):
        fx.step(1.0 / particles.RATE)
        if ended(fx):
            return round(n / particles.RATE, 3)
    return None


def measure(scene, points=None, play=False, speed=None, trail_points=None):
    """What a built Scene (core.dat.scenes, read with "effects") measures, at scale 1:
    {"shows", "moving", "model_reach", "effect_reach", "effect_body", "made" (its effects made
    something), "ends" (with `play`: `play_length`, else not worked out)}. `points`, a list
    given, gets the particles met (`particles.trial`). With `speed`, an effect laid down only
    while moving also gets "trail" (`trail`, at that speed; its particles into `trail_points`),
    else None."""
    g = scene.effects
    out = {"model_reach": triangle_reach(scene), "effect_reach": None, "effect_body": None, "ends": None,
           "moving": bool(g is not None and TS.moving_only(g.emitters)), "made": bool(g is not None and g.made)}
    if out["made"]:
        pts = points if points is not None else []
        particles.trial(g, points=pts)
        out["effect_reach"] = point_reach(pts)
        out["effect_body"] = body_reach(pts)
        if play:
            out["ends"] = play_length(g)
    out["trail"] = trail(g, speed, points=trail_points) if speed and out["made"] and out["moving"] else None
    out["shows"] = MODEL if scene.batches else (EFFECT if out["made"] else NOTHING)
    return out


def trail(g, speed=SPEED, seconds=CARRIED, seed=0, points=None):
    """A moving effect's trail, carried at `speed` metres a second along x for `seconds` (one
    seeded run, `particles.trial` with a velocity): {"body", "widest" - across the way it goes,
    the bright body (`body_reach`) and the farthest reach, each twice the distance from the line
    it travels on; "length" - how far behind the carrier any of it still shows, each particle
    with its picture's reach; "longer" - something born in the first step still showed at the
    end, so the trail may be longer than the run could show}. None when nothing showed.
    `points`, a list given, gets the particles met, seen from the carrier."""
    pts = points if points is not None else []
    fx, _s, _n = particles.trial(g, seconds=seconds, seed=seed, points=pts, velocity=(speed, 0.0, 0.0))
    if not pts:
        return None
    across = [(0.0, p[1], p[2], p[3], p[4] if len(p) > 4 else 0.0) for p in pts]
    body, widest = body_reach(across), point_reach(across)
    length = max(0.0, max(-p[0] + p[3] for p in pts))
    first = 1.0 / particles.RATE
    longer = any(p.birth <= first for e in fx.emitters() for p in e.live)
    return {"body": 2 * (body or 0.0), "widest": 2 * (widest or 0.0), "length": length, "longer": longer,
            "speed": speed}


def widths(model_reach, effect_reach, effect_body, scale=None):
    """(its bright body across, its farthest reach across) in metres from the three reaches at
    scale 1: the model's triangles times DefaultScale, the effect's particles not (measured in
    game, Nov 23); (None, None) when it draws nothing."""
    m, e = model_reach, effect_reach
    if m is None and e is None:
        return None, None
    m = None if m is None else m * drawn_scale(scale)
    body = effect_body
    if body is None:
        body = e
    return 2 * max(m or 0.0, body or 0.0), 2 * max(m or 0.0, e or 0.0)


# ---- the library ----------------------------------------------------------------------
class Row:
    """One Setup's figures (the module docstring, "What a row holds")."""
    __slots__ = ("setup", "name", "shows", "moving", "model_reach", "effect_reach", "effect_body", "ends",
                 "touch", "fit")

    def __init__(self, setup, name="", shows=NOTHING, moving=False, model_reach=None, effect_reach=None,
                 effect_body=None, ends=None, touch=None, fit=None):
        self.setup, self.name, self.shows, self.moving = setup, name, shows, moving
        self.model_reach, self.effect_reach, self.effect_body = model_reach, effect_reach, effect_body
        self.ends, self.touch, self.fit = ends, touch, fit

    def widths(self, scale=None):
        return widths(self.model_reach, self.effect_reach, self.effect_body, scale)

    def figures(self):
        return (self.model_reach, self.effect_reach, self.effect_body)

    def as_touch(self):
        """The row as the Graphics list has it (`touchshapes.Touch`): its shape, or a row with
        none when it shows something; None for neither."""
        t = self.touch
        if t is None:
            if self.shows == NOTHING:
                return None
            return TS.Touch(self.setup, 0.0, "", 0.0, 0.0, 0.0, 0.0, 0, False, self.shows, self.name, self.moving)
        return TS.Touch(self.setup, *t, shows=self.shows, name=self.name, moving=self.moving)

    def to_list(self):
        r = lambda v: None if v is None else round(v, 6)      # noqa: E731
        return [self.setup, self.name, self.shows, self.moving, r(self.model_reach), r(self.effect_reach),
                r(self.effect_body), self.ends, self.fit, None if self.touch is None else list(self.touch)]

    @classmethod
    def from_list(cls, v):
        return cls(int(v[0]), str(v[1]), v[2], bool(v[3]), v[4], v[5], v[6], v[7], fit=v[8],
                   touch=None if v[9] is None else tuple(v[9]))


class Sizes:
    """The library: `rows` {Setup: Row}, `built` (what it was built from: {"dat", "bytes",
    "setups", "refused", "could not measure", "play limit", "made"}), `body` the player's balls."""

    def __init__(self, rows=None, built=None, body=None, where=""):
        self.rows = rows or {}
        self.built = built or {}
        self.body = body
        self.where = where
        self.replaced = set()           # Setups whose figures the open dat replaced this session
        self._reading = None

    def get(self, setup):
        return self.rows.get(setup)

    def __bool__(self):
        return bool(self.rows)

    def reading(self):
        """The touch rows (`touchshapes.Reading`) the library stands for: every Setup with a shape
        or that shows something, as a dat's reading would list them."""
        if self._reading is None:
            rows = [t for t in (r.as_touch() for _s, r in sorted(self.rows.items())) if t is not None]
            self._reading = TS.Reading(rows, int(self.built.get("setups", 0)), int(self.built.get("refused", 0)),
                                       body=self.body)
        return self._reading

    def fit_for(self, setup, width, rows):
        """The touch row that fits a picture `width` across: the row's own `fit` when `width` is its
        bright body at scale 1 and `rows` are the library's own, else `touchshapes.best_match`."""
        r = self.rows.get(setup)
        if r is not None and r.fit is not None and rows is self.reading().rows and setup not in self.replaced:
            body, _w = r.widths()
            if body is not None and round(body, 2) == round(width, 2):
                return self.reading().by_setup().get(r.fit)
        return TS.best_match(width, rows)

    def replace(self, setup, model_reach, effect_reach, effect_body):
        """The open dat measured this Setup otherwise: its figures replace the library's for the
        session (its fit is then worked out afresh)."""
        r = self.rows.get(setup)
        if r is None:
            return
        r.model_reach, r.effect_reach, r.effect_body = model_reach, effect_reach, effect_body
        self.replaced.add(setup)

    def to_json(self):
        return {"version": VERSION, "built": self.built, "body": self.body,
                "rows": [r.to_list() for _s, r in sorted(self.rows.items())]}


_LOADED = {}


def load(src=None):
    """The shipped library (or `src`'s), read once and kept: an empty `Sizes` when there is no
    table, it will not read, or it is of another version."""
    where = os.path.abspath(src or path())
    if where in _LOADED:
        return _LOADED[where]
    got = Sizes(where=where)
    try:
        with gzip.open(where, "rt", encoding="utf-8") as fh:
            j = json.load(fh)
        if j.get("version") == VERSION:
            rows = {}
            for v in j.get("rows", ()):
                r = Row.from_list(v)
                rows[r.setup] = r
            body = j.get("body")
            got = Sizes(rows, dict(j.get("built") or {}), tuple(tuple(b) for b in body) if body else None, where)
    except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError, EOFError):
        pass
    _LOADED[where] = got
    return got


def forget():
    """Drop what was loaded (the suites, between tables)."""
    _LOADED.clear()


def save(sizes, dest):
    """Write the table to `dest` (a .json.gz), through a file beside it."""
    tmp = dest + ".part"
    with gzip.open(tmp, "wt", encoding="utf-8") as fh:
        json.dump(sizes.to_json(), fh, separators=(",", ":"))
    os.replace(tmp, dest)


# ---- the builder -------------------------------------------------------------------------
def measure_setup(builder, sid, empty=None, name=""):
    """One Setup measured alone at scale 1 with its effects, on an open core.dat.scenes.Builder:
    a Row (None when it neither shows anything nor has a touch shape), or the reason it could
    not be measured, as a string."""
    setup = builder.resolver.setup(sid)
    if setup is None:
        return "not a Setup this can read"
    try:
        scene = builder.build({"number": 0, "highres": False, "setup": sid, "effects": None})
    except Exception as err:            # one Setup that will not build is said, the rest go on
        return f"{type(err).__name__}: {err}"
    if isinstance(scene, str):
        return scene
    got = measure(scene, play=True)
    t = TS.touch_of(setup, empty, name)
    touch = None if t is None else tuple(getattr(t, k) for k in _TOUCH)
    if touch is None and got["shows"] == NOTHING:
        return None
    return Row(sid, name, got["shows"], got["moving"], got["model_reach"], got["effect_reach"], got["effect_body"],
               got["ends"], touch)


def fill_fits(sizes):
    """Each row's `fit`, over the table's own touch rows (`touchshapes.best_match`)."""
    sizes._reading = None
    rows = sizes.reading().rows
    for r in sizes.rows.values():
        body, _w = r.widths()
        m = TS.best_match(round(body, 2), rows) if body else None
        r.fit = m.setup if m is not None else None
    sizes._reading = None


def measure_all(builder, ids, names=None, done=None, should_stop=None, said=None):
    """Measure every Setup of `ids` not in `done` ({Setup: Row or None or reason}, filled as it
    goes): `should_stop()` true stops between Setups. `said(sid, result)` hears each. Returns
    `done`."""
    done = {} if done is None else done
    empty = names.empty if names is not None else None
    for sid in ids:
        if sid in done:
            continue
        if should_stop is not None and should_stop():
            break
        got = measure_setup(builder, sid, empty, names.label(sid) if names is not None else "")
        done[sid] = got
        if said is not None:
            said(sid, got)
    return done


def table(done, setups, refused, body, dat="", size=0):
    """The `Sizes` for a finished `measure_all`: its rows, their fits, and what it was built from."""
    rows = {s: r for s, r in done.items() if isinstance(r, Row)}
    could_not = {s: r for s, r in done.items() if isinstance(r, str)}
    sizes = Sizes(rows, {"dat": os.path.basename(dat), "bytes": size, "setups": setups, "refused": refused,
                         "could not measure": len(could_not), "play limit": PLAY_LIMIT,
                         "made": time.strftime("%Y-%m-%d")}, body)
    fill_fits(sizes)
    return sizes
