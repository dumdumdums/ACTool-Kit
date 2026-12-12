"""The Landblock editor's Traps tab, the parts that need no Qt: the words of the kinds and of
what a trap comes to, the line of fire and where a wall stops it, and what a base ACE example
fills in. `traps.py` is the tab; `core/traps.py` is the model and cites ACE for every rule.


* *A line of fire* is a caster's facing, ending at the first wall: walls stop shots. The walls are the floor plan's outline of the level the trap stands on, the same
  segments the map draws (`Plan.outline`), tested as a ray against each segment. A trap with no
  floor plan under it (open land) has no walls here and is drawn to the landblock's edge, where
  `core.traps` warns that the shot crosses it. The outline is a floor's edge, which is a wall or
  a drop; the editor cannot tell which, so a ledge stops the drawn line as a wall does.
* *How often it fires* is read from the delays: a caster fires once a round, a round being
  the delays between the casters plus "Between rounds" (`core.traps._round`).
* *Start from one* copies a weenie's own settings into the trap being set up - its spell, its
  damage, its reset time - where it has them; what it does not have stays as it was. It never
  copies the weenie itself: the trap's own weenies are made new by `core.traps.build`.

the one-line meaning of each kind; the names of the base ACE examples
(by function; the weenie's own name is only in the tooltip - his); "Every N s less up to M s"
for a Hotspot is asked in seconds and written as the fraction of the cycle that
HotspotCycleTimeVariance is (`Hotspot.cs:91-100`, read by `core.traps`); a spell is described
without a speed, because the dat reader does not read one.
"""
import math
from dataclasses import dataclass

from core import traps as TR
from core.encounter import draft as D
from core.encounter import patterns as PT
from core.propmeta import ENUMS

EDGE = TR.EDGE
FAR = 400.0                       # a ray looks no further than this, metres

KIND_ORDER = (TR.HALL, TR.FOUR, TR.SWITCH, TR.PLATE, TR.HOTSPOT)
KIND_LINES = {
    TR.HALL: "Hidden casters in a row, each firing straight ahead in turn, over and over, while a player is near.",
    TR.FOUR: "One spot that fires a shot north, east, south and west in turn, over and over, while a player is near.",
    TR.SWITCH: "A lever or button a player uses; it casts a spell on whoever used it, then resets.",
    TR.PLATE: "A plate that a player stepping on sets off: it casts a spell on him, says a line or turns something on.",
    TR.HOTSPOT: "A spot of floor that hurts whoever stands on it, over and over.",
}
# the base ACE weenies the examples start from: (kind, WCID, what it is by function)
EXAMPLES = (
    (TR.HALL, 87496, "A chain of shots down a hall, one after another"),
    (TR.FOUR, 72523, "Shots out in four directions from one spot"),
    (TR.SWITCH, 4047, "A switch that casts a spell on whoever pulls it"),
    (TR.PLATE, 72117, "A plate that sets something off when stepped on"),
    (TR.HOTSPOT, 36180, "A pool of floor that burns whoever stands in it"),
)
WEENIE_TYPES = {TR.SWITCH: TR.SWITCH_TYPE, TR.PLATE: TR.PLATE_TYPE, TR.HOTSPOT: PT.HOTSPOT}
SOURCES = ("Base ACE's own", "A template", "Your project's")
BASE_OWN, TEMPLATE, PROJECT = range(3)

NEVER_COLOUR = (255, 110, 110)
ASDRAWN_COLOUR = (255, 220, 90)


def off_words(spec):
    """What "No players near" comes to: the figures follow the heartbeat. The check stops the trap
    between `beats` and `beats + 1` heartbeats after a player was last seen (`templates.player_check`)."""
    n, sec = int(spec.beats), float(spec.beat)
    return (f"No players near for {n} heartbeats of {sec:g} s "
            f"(about {n * sec:g} to {(n + 1) * sec:g} s).")


@dataclass
class Pin:
    """A trap stood on the map and not yet written: what it is and where."""
    spec: TR.Spec
    x: float
    y: float
    z: float = 0.0
    cell: int = 0
    level: object = None          # the level of the floor plan it stands on, None: every level


def names_taken(pins):
    return [TR.stem(p.spec) for p in pins]


# ---- the line of fire ------------------------------------------------------------------

def first_wall(x, y, heading, outline, limit=FAR):
    """(how far, whether a wall stopped it): a ray from (x, y) along a bearing (0 north, 90 east)
    to the first wall of `outline`, [(x1, y1, x2, y2)]; `limit` when none is in the way."""
    b = math.radians(heading)
    dx, dy = math.sin(b), math.cos(b)
    best, hit = float(limit), False
    for x1, y1, x2, y2, *_ in outline:
        ex, ey = x2 - x1, y2 - y1
        den = dx * ey - dy * ex
        if abs(den) < 1e-9:
            continue                       # parallel: it never meets it
        t = ((x1 - x) * ey - (y1 - y) * ex) / den
        u = ((x1 - x) * dy - (y1 - y) * dx) / den
        if 1e-6 < t < best and -1e-9 <= u <= 1 + 1e-9:
            best, hit = t, True
    return best, hit


def to_edge(x, y, heading, edge=EDGE):
    """How far from (x, y) along a bearing to the landblock's edge."""
    b = math.radians(heading)
    dx, dy = math.sin(b), math.cos(b)
    far = []
    for d, p in ((dx, x), (dy, y)):
        if d > 1e-9:
            far.append((edge - p) / d)
        elif d < -1e-9:
            far.append((0.0 - p) / d)
    return max(min(far), 0.0) if far else edge


def arrows(pin, outline):
    """[(x0, y0, x1, y1, stopped, long)] of each caster's line of fire in the map's metres:
    to the first wall (`stopped`), else on to the landblock's edge, `long` when that is past it."""
    out = []
    for cx, cy, h in TR.casters_at(pin.spec):
        x0, y0 = pin.x + cx, pin.y + cy
        t, hit = first_wall(x0, y0, h, outline)
        if not hit:
            t = to_edge(x0, y0, h)
        dx, dy = TR._along(h, t)
        out.append((x0, y0, x0 + dx, y0 + dy, hit, not hit))
    return out


def reach_of(pin, outline):
    """The metres `Spec.reach` is to be: the longest line of fire, a wall's distance, or - with
    none in the way - to the landblock's edge and a metre past it, which `core.traps` then warns of."""
    best = 0.0
    for cx, cy, h in TR.casters_at(pin.spec):
        x0, y0 = pin.x + cx, pin.y + cy
        t, hit = first_wall(x0, y0, h, outline)
        best = max(best, t if hit else to_edge(x0, y0, h) + 1.0)
    return round(best, 3)


def geometry_of(pin):
    return TR.Geometry(pin.x, pin.y)


def hearing_circles(pin):
    """[(x, y, radius)] where each hidden caster hears its signal, as `core.traps.build` sets it."""
    spots = TR.casters_at(pin.spec)
    if not spots:
        return []
    reach = max(math.hypot(x, y) for x, y, _h in spots)
    r = int(math.ceil(reach)) + PT.RING_HEARING
    return [(pin.x + x, pin.y + y, r) for x, y, _h in spots]


def room_problems(pins, spot, plan_known=True):
    """[(pin index, text, position)] for each piece of each trap the server would not make where
    it stands: the room test of the panel's `spot` (a floor with room over it and a cell holding
    it), the same as "No room here"; `spot(x, y, level)` is the panel's. With no floor plan nothing
    can be found, and each trap says so."""
    out = []
    for i, pin in enumerate(pins):
        if not plan_known:
            out.append((i, f"{pin.spec.name}: Not checked: no floor plan to find a floor under it.", None))
            continue
        pieces = [("it", 0.0, 0.0)] + [(f"hidden caster {k}", x, y) for k, (x, y, _h)
                                       in enumerate(TR.casters_at(pin.spec), 1) if (x, y) != (0.0, 0.0)]
        for role, ox, oy in pieces:
            z, cell = spot(pin.x + ox, pin.y + oy, pin.level)
            if z is None or cell is None:
                out.append((i, f"{pin.spec.name}: {role} at {pin.x + ox:.1f}, {pin.y + oy:.1f}: the server will not "
                               f"make it here (no room: no floor under its sphere).", (pin.x + ox, pin.y + oy)))
    return out


# ---- how often, and in words -----------------------------------------------------------

def round_seconds(spec):
    """Seconds from one shot of a caster to its next: the delays between the casters, then
    "Between rounds" (`core.traps._round`)."""
    n = len(TR.casters_at(spec))
    return max(n - 1, 0) * float(spec.delay) + TR.between_rounds(spec)


def often_text(spec):
    if not TR.is_projectile(spec):
        return ""
    return f"every {round_seconds(spec):g} s"


def spell_name(spec, spells):
    got = (spells or {}).get(int(spec.spell)) if spec.spell else None
    if got is not None:
        return got.name
    return f"spell {spec.spell}" if spec.spell else "no spell yet"


def harm_word(hot):
    for label, name in PT.DAMAGE_TYPES:
        if name == hot.damage_type:
            return label.split(" (")[0].lower()
    return str(hot.damage_type).lower()


def sentence(spec, spells=None):
    """What the trap comes to, in a line."""
    sp = spell_name(spec, spells)
    if spec.kind == TR.HALL:
        n = len(TR.casters_at(spec))
        return (f"Casts {sp} straight ahead from {n} hidden casters {spec.spacing:g} m apart, one after another "
                f"{spec.delay:g} s apart; the chain starts again every {round_seconds(spec):g} s. A shot flies on "
                f"until it hits someone or a wall.")
    if spec.kind == TR.FOUR:
        return (f"Casts {sp} from one spot to the north, east, south and west in turn, {spec.delay:g} s apart; "
                f"round again every {round_seconds(spec):g} s. A shot flies on until it hits someone or a wall.")
    if spec.kind == TR.SWITCH:
        return f"Whoever pulls it is cast {sp}; it can be pulled again {spec.reset:g} s after."
    if spec.kind == TR.PLATE:
        gap = max(float(spec.reset), TR.PLATE_AT_MOST)
        if spec.response == TR.R_SPELL:
            return (f"A player stepping on it is cast {sp}, at most once every {gap:g} s; monsters never set it off.")
        if spec.response == TR.R_EMOTE:
            return (f"A player stepping on it hears \"{spec.say or 'Click.'}\", at most once every {gap:g} s; "
                    f"monsters never set it off.")
        return (f"A player stepping on it sets off what it is linked to, at most once every {gap:g} s; "
                f"monsters never set it off.")
    hot = spec.hotspot or PT.NewHotSpot()
    cycle = max(float(hot.seconds), TR.HOT_LEAST)
    low = cycle * (1.0 - float(spec.cycle_variance or 0.0))
    every = f"{cycle:g} s" if low >= cycle - 1e-9 else f"{low:.1f} to {cycle:.1f} s"
    who = "players and monsters" if hot.monsters else "players"
    return (f"Hurts {who} standing on it by up to {int(hot.damage)} {harm_word(hot)} every {every}"
            + ("" if spec.is_hot else ", once Is hot is ticked") + ".")


def signals_of(spec):
    """(on, stop) as written, CamelCase."""
    return TR.on_signal(spec), TR.stop_signal(spec)


# ---- starting from a weenie ------------------------------------------------------------

def _emote_spell(w):
    for es in w.emotes:
        for a in es.actions:
            if a.get("spell_Id"):
                return int(a["spell_Id"])
    return 0


def seed(spec, w):
    """The `spec` with what the parsed weenie `w` holds filled in, where it has it. Returns
    (the spec, [what was taken], in words). The kind is not changed."""
    took = []
    pi, pf, ps, pd = (ENUMS["PropertyInt"], ENUMS["PropertyFloat"], ENUMS["PropertyString"],
                      ENUMS["PropertyDataId"])
    if spec.kind in (TR.SWITCH, TR.PLATE):
        sp = D.get_prop(w, D.DID, pd["Spell"])
        if sp:
            spec.spell = int(sp)
            took.append("its spell")
        rs = D.get_prop(w, D.FLOAT, pf["ResetInterval"])
        if rs:
            spec.reset = float(rs)
            took.append("its reset time")
        fail = D.get_prop(w, D.STRING, ps["ActivationFailure"])
        if fail:
            spec.failure = str(fail)
            took.append("its line when locked")
    elif spec.kind == TR.HOTSPOT:
        hot = spec.hotspot or PT.NewHotSpot()
        dmg = D.get_prop(w, D.INT, pi["Damage"])
        if dmg:
            hot.damage = int(dmg)
            took.append("its damage")
        var = D.get_prop(w, D.FLOAT, pf["DamageVariance"])
        if var is not None:
            hot.variance = float(var)
        kind = D.get_prop(w, D.INT, pi["DamageType"])
        for label, name in PT.DAMAGE_TYPES:
            if kind is not None and PT.DAMAGE.get(name) == kind:
                hot.damage_type = name
                took.append("its kind of harm")
        cyc = D.get_prop(w, D.FLOAT, pf["HotspotCycleTime"])
        if cyc:
            hot.seconds = float(cyc)
            took.append("its cycle")
        cv = D.get_prop(w, D.FLOAT, pf["HotspotCycleTimeVariance"])
        if cv is not None:
            spec.cycle_variance = float(cv)
        talk = D.get_prop(w, D.STRING, ps["ActivationTalk"])
        if talk:
            hot.message = str(talk)
            took.append("what it says")
        ais = D.get_prop(w, D.BOOL, ENUMS["PropertyBool"]["AffectsAis"])
        hot.monsters = bool(ais)
        spec.hotspot = hot
    else:
        sp = _emote_spell(w)
        if sp:
            spec.spell = sp
            took.append("its spell")
        hb = D.get_prop(w, D.FLOAT, pf["HeartbeatInterval"])
        if hb and spec.kind == TR.HALL:
            spec.delay = float(hb)
            took.append("its heartbeat as the delay between shots")
    return spec, took
