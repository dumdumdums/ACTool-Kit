"""Touch shapes: every Setup (0x02) of the portal dat that can touch, by size, for the
Encounters panel's "AoE Hot Spots Generators" tab (the new hot spot's shape, and a picked graphic's own
touch size). No Qt here.

**What a touch shape is.** A Setup's spheres (x, y, z, radius) and cylinder spheres
(x, y, z, radius, height), as `core.dat.models.read_setup` reads them (SetupModel's
own order). A hot spot hurts what touches these, unscaled (the Patterns notes and
`core/encounter/patterns.py`, "A hot spot"a graphic made a
HotSpot hurt within its touch sphere, much smaller than the effect drawn). A Setup's
**touch size** is the largest radius among them; the row keeps too which kind the
largest is, how far its centre stands off the ground (a sphere's z; a cylinder's z
is its foot, so its centre is z + height / 2) and off the middle (x, y), how many
shapes there are, and what the Setup shows:

* "model" - a part that is not one of the shipped models that show nothing
  (`core/data/model names.json.gz`, `empty`, built from the retail dat);
* "effect" - every part shows nothing, but the Setup names a default script or
  script table, so what is seen is a particle effect;
* "nothing" - neither: an unseen shape;
* None - not known: no shipped library.

So "shows" is told from the Setup's own bytes and one shipped list: a dat whose
empty models differ from retail's would want the library rebuilt, as for the
Appearance editor.

**Setups with no touch shape of their own** that show something (a model, or an effect
only) are read too, as rows with no shape (`shapes` 0, radius 0): the Graphics list offers
every Setup that shows something, since the page fits an unseen hot spot under any graphic. They are never a touch shape to fit (`best_match` takes round rows
only) and never a graphic that is its own hot spot; the list puts them in a group of their
own after the bands (`GROUPS`). What they show must be known (the shipped names): without
them only the Setups with a shape are read.

**Bands.** Five, by touch radius: `BANDS`, named by what the list's "Touch size" column shows, the width across (twice the radius:, "Medium (0.8 to 1.5 m)" listed 1.85 m). On a real dat the radii run from 0.1 m (1,728 of them) to 15 m. A row is
"round" when it has one shape and that shape is centred (within `CENTRED` of the
middle): a pattern's spacing assumes one centred shape.

**Where the work happens.** Reading every Setup is thousands of small files (5,935 on
a real dat): never on the window's thread. `load` is run on a thread by the panel, and
keeps the answer on disk keyed to the dat's path, size and time and this module's
`VERSION`, as `core.dat.modellib.dat_index` does: a patched dat, or a version of this
code that works it out differently, finds no answer and reads again. The directory is
still walked (0.1 s) to check the kept answer is this dat's. `tools/check touch
shapes.py` prints the counts for a dat.
"""
import hashlib
import json
import math
import os
from dataclasses import asdict, dataclass

from . import container, models, particles

VERSION = 3              # 3: the Setups with no shape that show something
SPHERE, CYLINDER = "sphere", "cylinder"
MODEL, EFFECT, NOTHING = "model", "effect", "nothing"
CENTRED = 0.1           # metres off the middle a shape may be and still count as centred
HIGH = 1.0              # metres: a touch whose lowest point is higher may miss someone standing under it
# The stock hot spot Setups (the 60 of ACE-World on 0x02000638, and the shapes of the tab's stock
# sizes): listed first in their band and marked
STOCK = (0x02000638, 0x02001C1A, 0x02000639, 0x02000BF4)
STOCK_WORDS = "used by stock hot spots"
# (from, to, words): a radius r is in the band from <= r < to
BANDS = ((0.0, 0.4, "Tiny (under 0.8 m across)"),
         (0.4, 0.8, "Small (0.8 to 1.6 m across)"),
         (0.8, 1.5, "Medium (1.6 to 3 m across)"),
         (1.5, 4.0, "Large (3 to 8 m across)"),
         (4.0, math.inf, "Very large (over 8 m across)"))
TINY_WORDS = "Mostly small items: too small for a pattern."
NO_SHAPE_WORDS = "No touch shape of its own (seen, hurts nobody by itself)"
# the list's groups: the five bands, then the Setups with no shape that show something
GROUPS = BANDS + ((None, None, NO_SHAPE_WORDS),)


@dataclass
class Touch:
    setup: int
    radius: float           # the largest radius, metres
    kind: str               # SPHERE or CYLINDER: the largest shape's
    height: float           # a cylinder's height, 0 for a sphere
    centre_z: float         # its centre's height off the ground
    low: float              # its lowest point's height off the ground
    off_middle: float       # its centre's distance from the middle (x, y)
    shapes: int             # spheres and cylinders in all
    both: bool = False      # it has spheres and cylinders
    shows: str = None       # MODEL, EFFECT, NOTHING or None
    name: str = ""
    moving: bool = False    # its default script's emitters all emit by the metre moved (`moving_only`)

    @property
    def width(self):
        """The spot width a pattern gives it: twice the touch radius."""
        return round(2 * self.radius, 6)

    @property
    def is_round(self):
        return self.shapes == 1 and self.off_middle <= CENTRED

    @property
    def stock(self):
        return self.setup in STOCK


@dataclass
class Reading:
    rows: list              # [Touch], every Setup with a shape or that shows something, by setup id
    setups: int = 0         # Setups in the dat
    refused: int = 0        # Setups that would not read
    from_cache: bool = False
    body: tuple = None      # the player's balls (`body`), set by whoever read it; not kept on disk

    def by_setup(self):
        return {t.setup: t for t in self.rows}

    @property
    def shaped(self):
        """The rows with a touch shape."""
        return [t for t in self.rows if t.shapes]

    @property
    def none(self):
        return self.setups - self.refused - len(self.shaped)


def touch_of(s, empty=None, name="", shapeless=False):
    """A `Touch` for a read Setup, or None when it has no sphere or cylinder - unless
    `shapeless` and what it shows is known and is something: then a row with no shape."""
    shapes = [(SPHERE, sp[3], 0.0, sp) for sp in s.spheres] + [(CYLINDER, c[3], c[4], c) for c in s.cylspheres]
    if not shapes and not (shapeless and empty is not None):
        return None
    shows = None
    if empty is not None:
        if any(p not in empty for p in s.parts):
            shows = MODEL
        elif s.default_script or s.default_script_table:
            shows = EFFECT
        else:
            shows = NOTHING
    if not shapes:
        return None if shows == NOTHING else Touch(s.setup_id, 0.0, "", 0.0, 0.0, 0.0, 0.0, 0, False, shows, name)
    kind, radius, height, v = max(shapes, key=lambda k: k[1])          # the first of the largest
    centre_z = v[2] + height / 2 if kind == CYLINDER else v[2]
    low = v[2] if kind == CYLINDER else v[2] - radius
    return Touch(s.setup_id, round(float(radius), 6), kind, round(float(height), 6), round(float(centre_z), 6),
                 round(float(low), 6), round(math.hypot(v[0], v[1]), 6), len(shapes),
                 bool(s.spheres) and bool(s.cylspheres), shows, name)


def moving_only(emitters):
    """Every emitter of an effect emits by the metre its thing has moved (EmitterType 2), none
    by the second: standing still, as a hot spot does, the effect lays down next to nothing.
    `emitters`: the emitters `core.dat.particles.gather` reads for a script. ACE's own test
    (`Physics/Particles/ParticleEmitter.cs:84-92`, `ParticleEmitterInfo.cs:155-171`, read at
    `aadedb3`) takes the distance moved since the last particle for such an emitter; what the
    client draws for one standing still is not known from ACE and is his to try in game."""
    kinds = [e.emitter_type for e in (emitters.values() if hasattr(emitters, "values") else emitters)]
    return bool(kinds) and all(k == particles.PER_METRE for k in kinds)


def _moving(dat, script, cache):
    """`moving_only` for a Setup's default script; False when there is none or it will not read."""
    if not script:
        return False
    try:
        return moving_only(particles.gather(dat, [script], cache=cache)[0])
    except Exception:                   # a script that will not read is not told as moving
        return False


PLAYER_SETUP = 0x02000001       # the player's body


def body(path):
    """The player's balls, ((x, y, z, radius), ...), read from the dat's 0x02000001, or None when
    it has none or it will not read: what a hot spot touches (core/encounter/reach.py)."""
    try:
        dat = container.Dat(path)
    except (container.DatError, OSError):
        return None
    try:
        blob = dat.read(PLAYER_SETUP)
        if not blob:
            return None
        s = models.read_setup(blob)
        got = tuple(tuple(float(v) for v in sp[:4]) for sp in s.spheres)
        return got or None
    except (models.ModelError, container.DatError, ValueError, KeyError, OSError):
        return None
    finally:
        dat.close()


def read_all(dat, empty=None, names=None, should_stop=None):
    """A `Reading` of every Setup in an open `container.Dat`. `empty`: the models that show
    nothing (None: "shows" not known); `names`: a `core.dat.modelnames.Names`, or None."""
    ids = sorted(e.object_id for e in dat.of_kind(models.SETUP))
    rows, refused, kept = [], 0, {}
    for sid in ids:
        if should_stop is not None and should_stop():
            return None
        try:
            blob = dat.read(sid)
            s = models.read_setup(blob)
        except (models.ModelError, container.DatError, ValueError):
            refused += 1
            continue
        t = touch_of(s, empty, names.label(sid) if names is not None else "", shapeless=True)
        if t is not None:
            t.moving = _moving(dat, s.default_script, kept)
            rows.append(t)
    return Reading(rows, len(ids), refused)


def _key(path):
    s = os.stat(path)
    return hashlib.sha1(f"{VERSION}|{os.path.abspath(path)}|{s.st_size}|{s.st_mtime_ns}".encode("utf-8")
                        ).hexdigest()[:16]


def cache_file(path, cache_dir):
    return os.path.join(cache_dir, f"touch shapes {_key(path)}.json")


def load(path, cache_dir=None, should_stop=None, library=None):
    """The `Reading` for the dat at `path`: kept on disk in `cache_dir` (module docstring),
    else read and kept. `library` is the shipped names (`core.dat.modellib.load()`), read
    here when not given; False for none. None when stopped. Raises container.DatError for a
    file that is not a dat."""
    dat = container.Dat(path)
    try:
        setups = sorted(e.object_id for e in dat.of_kind(models.SETUP))
        where = None
        if cache_dir:
            try:
                where = cache_file(path, cache_dir)
                with open(where, encoding="utf-8") as f:
                    got = json.load(f)
                rows = [Touch(**r) for r in got["rows"]]
                # a file of the right name and the wrong contents is not trusted
                known = set(setups)
                if got["setups"] == len(setups) and all(t.setup in known for t in rows):
                    return Reading(rows, got["setups"], int(got["refused"]), from_cache=True)
            except (OSError, ValueError, KeyError, TypeError):
                pass
        if library is None:
            from . import modellib
            library = modellib.load()
        lib = library or None
        got = read_all(dat, lib.empty if lib is not None else None, lib, should_stop)
        if got is None:
            return None
        if where:
            try:
                os.makedirs(cache_dir, exist_ok=True)
                tmp = where + ".part"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"setups": got.setups, "refused": got.refused,
                               "rows": [asdict(t) for t in got.rows]}, f)
                os.replace(tmp, where)
            except OSError:
                pass
        return got
    finally:
        dat.close()


# ---- the bands -----------------------------------------------------------------

def band_of(radius):
    """The index in `BANDS` of a touch radius."""
    for i, (lo, hi, _w) in enumerate(BANDS):
        if lo <= radius < hi:
            return i
    return len(BANDS) - 1


def banded(rows, words="", round_only=True):
    """[[Touch]] a group of `GROUPS`: the rows kept by the search `words` (every word in the
    name, or a Setup id written in hex) and the tick (round only; the rows with no shape are
    kept whatever the tick: they are offered as pictures, never as a shape), the stock ones
    first, then by size and name; the rows with no shape last."""
    want = [w for w in str(words or "").lower().split() if w]
    out = [[] for _ in GROUPS]
    for t in rows:
        if round_only and t.shapes and not t.is_round:
            continue
        if want:
            text = f"{t.name.lower()} 0x{t.setup:08x} {t.setup:08x}"
            if not all(w in text for w in want):
                continue
        out[band_of(t.radius) if t.shapes else len(BANDS)].append(t)
    for band in out:
        band.sort(key=lambda t: (not t.stock, t.radius, t.name.lower(), t.setup))
    return out


# (what a row shows, the folder's words): a band's rows in two folders, and a third for what shows nothing
FOLDERS = ((MODEL, "Models"), (EFFECT, "Effects only"), (NOTHING, "Nothing seen"))


def foldered(rows):
    """[(what it shows, the folder's words, [Touch])] for one band's rows, in their order: the
    two folders always, "Nothing seen" only when it has rows, an effect laid down only while
    moving after the others of its folder; None when what the rows show
    is not known (no shipped names), so the band is listed flat."""
    if not any(t.shows for t in rows) and rows:
        return None
    out = []
    for key, words in FOLDERS:
        got = sorted((t for t in rows if t.shows == key), key=lambda t: t.moving)   # trails last, the order kept
        if got or key != NOTHING:
            out.append((key, words, got))
    return out


def size_words(m):
    return f"{m:.2f}".rstrip("0").rstrip(".") + " m"


def facts(t):
    """A row's touch in words, and a warning or "" ."""
    if not t.shapes:
        return "No touch shape of its own: by itself it hurts nobody.", ""
    if t.kind == CYLINDER:
        text = (f"a round column {size_words(t.width)} across (radius {size_words(t.radius)}), "
                f"{size_words(t.height)} tall, its foot {size_words(t.low)} off the ground")
    else:
        text = (f"a ball {size_words(t.width)} across (radius {size_words(t.radius)}), "
                f"centred {size_words(t.centre_z)} off the ground")
    if t.off_middle > CENTRED:
        text += f", {size_words(t.off_middle)} off the middle"
    if t.shapes > 1:
        more = t.shapes - 1
        text += f"; and {more} smaller shape{'s' if more > 1 else ''}"
    warn = ""
    if t.low > HIGH:
        warn = (f"Its touch starts {size_words(t.low)} off the ground: someone standing under it may not be "
                f"touched.")
    return text[0].upper() + text[1:] + ".", warn


def counts(reading):
    """The figures `tools/check touch shapes.py` prints, as a dict."""
    every = reading.rows
    rows = reading.shaped
    edges = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0)
    spread = [0] * (len(edges) + 1)
    for t in rows:
        spread[sum(1 for e in edges if t.radius >= e)] += 1
    radii = {}
    for t in rows:
        k = f"{t.radius:.2f}"
        radii[k] = radii.get(k, 0) + 1
    return {"setups": reading.setups, "refused": reading.refused, "shaped": len(rows), "none": reading.none,
            "spheres only": sum(1 for t in rows if t.kind == SPHERE and not t.both),
            "cylinders only": sum(1 for t in rows if t.kind == CYLINDER and not t.both),
            "shown, no shape": len(every) - len(rows),
            "both": sum(1 for t in rows if t.both),
            "more than one shape": sum(1 for t in rows if t.shapes > 1),
            "off the middle": sum(1 for t in rows if t.off_middle > CENTRED),
            "round": sum(1 for t in rows if t.is_round),
            "largest": max((t.radius for t in rows), default=0.0),
            "spread": list(zip(("under 0.25",) + tuple(f"{a:g} to {b:g}" for a, b in zip(edges, edges[1:]))
                               + (f"over {edges[-1]:g}",), spread)),
            "distinct": len(radii),
            "commonest": sorted(radii.items(), key=lambda kv: (-kv[1], kv[0]))[:4],
            "bands": [(w, n, r) for (_lo, _hi, w), n, r in zip(
                BANDS, [len(b) for b in banded(rows, round_only=False)], [len(b) for b in banded(rows)])]}


# ---- a hot spot that fits a picture ----
GROUND = 0.3            # metres: a ball whose centre or lowest point, or a column whose foot, is this near the ground
FIT = 0.15              # a touch this much wider or narrower than the picture, as a part of it, still fits it
_SHOWS_ORDER = {NOTHING: 0, EFFECT: 1, MODEL: 2}


def grounded(t):
    """A touch standing on or at the ground: a column's foot, or a ball's centre or lowest point,
    within `GROUND` of it. One high up misses a player standing under it."""
    if t.kind == CYLINDER:
        return abs(t.low) <= GROUND
    return abs(t.centre_z) <= GROUND or abs(t.low) <= GROUND


def best_match(width, rows):
    """The touch shape (a `Touch`) whose width - twice its radius - is nearest to `width`
    metres, among the round ones (one shape, centred) that stand on or at the ground; a tie
    to the one that shows nothing, then an effect, then a model, then the lower Setup id, so
    the answer is the same every time. None for no width or no such row.

    The part that hurts is fixed by the Setup: ACE tests the player's balls against the
    Setup's own spheres and cylinders, neither multiplied by any scale (`Physics/PartArray.cs`
    173-176 and 231-234, used by `Physics/PhysicsObj.cs:478-531`, read at `aadedb3`), and in
    game a DefaultScale of 2 did not make an effect's picture larger either. So a hot spot as
    wide as a picture is a Setup whose touch shape is that wide."""
    if not width or width <= 0:
        return None
    best = None
    for t in rows or ():
        if not t.is_round or not grounded(t):
            continue
        key = (round(abs(t.width - width), 6), _SHOWS_ORDER.get(t.shows, 3), t.setup)
        if best is None or key < best[0]:
            best = (key, t)
    return best[1] if best is not None else None


def fits(touch_width, width):
    """Whether a touch `touch_width` metres across fits a picture `width` across (`FIT`)."""
    return bool(width) and width > 0 and touch_width is not None and abs(touch_width - width) <= FIT * width + 1e-9
