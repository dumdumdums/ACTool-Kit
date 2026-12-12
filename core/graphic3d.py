"""One graphic by itself in 3D, as a player would see it: `GraphicView`, the right
half of the shape window on the Encounters panel's AoE Hot Spots Generators page. It shows the picked graphic, or a Setup selected in the
page's Graphics list, alone at scale 1.

It is core.look3d's `LookView` - the same shared worker and the same decision of how
a weenie's look is shown (its Setup, DefaultScale, ClothingBase and palette) - with
the Setup's default script's particle effects played and played again, a line of
words under it, a 1 m ruler on the ground, and a tick that draws the touch shape.

**Why the effects.** Many graphics are effects with almost no model (500613 Frost
Explosion Graphic is Setup 0x020008C2, one part and default script 0x3300090A): the
look without them shows next to nothing. The effects are what the Appearance editor
plays, from the same core pieces: the worker reads them with the Scene
(core.dat.scenes, "effects"; core.dat.particles.gather_setup), the view uploads
their models (core.view3d `set_particle_models`) and draws what is live
(`set_particles`). Nothing of the Appearance editor's panel is used or moved: its
window-thread timer also runs picked effects and an animation's hooks, which a
graphic seen alone does not have. What a weenie's own PhysicsEffectTable would add
is not played here, nor in the Appearance editor for a weenie shown by itself.

**Where the work happens.** Read, built and measured on the look worker
(core.look3d's `LookWorker`, which calls `facts` here); stepped on a thread of this
view's own (`Runner`, a QObject on a QThread, whose timer steps the effects 30
times a second - simulated time, `particles.RATE` - and sends what is live); the
window thread only uploads and draws. Every frame carries the number of the answer
it plays, and a frame from an older answer is dropped, as is a late answer
(`LookView._answer`). The thread is started when an effect first plays, stopped
when the view is hidden and waited for when it is let go (`release`, and the
application's `aboutToQuit`).

**Playing and again**: the default script plays from its
start; once nothing is running, waiting or alive, the view waits `REPEAT_PAUSE`
and plays it again from its start. An effect that never ends (a bonfire's
flames) simply goes on. The client plays a Setup's default script unasked
(seen in game, Nov 28; Appearance editor's notes, "Decided"), as ACViewer does.

**What it shows**, said under the view: "a model" when the Scene has triangles,
"an effect with almost no model" when it has none but its effects made particles,
"nothing" else - told from what was built and stepped, not from a list.

**How wide it is drawn** - two figures, both across the ground (x, y) as a spot's
graphic stands on the spot's middle. Its *farthest reach*: twice the farthest any of it stands from the
middle - the model's triangles, times DefaultScale, and every particle met in the first
`particles.TRIAL` seconds of one seeded run (`particles.trial`), each with how far its
picture reaches. Its *bright body*: twice the distance within which half of the
effect's light lies - each particle's edge distance (its centre's distance from the
middle plus how far its picture reaches) weighed by how solid it is (1 - its
translucency), over the same run (`body_reach`); for a model with no effect both are the
triangles' reach, and with both the larger of the triangles' and the effect's body. The line says which the figures are from. A run is random; another
seed reaches a little further or less. The page fits a hot spot to the bright body; it
measures it with this same `drawn_width` on a look worker of its own, and nothing is typed.

**An effect is not made larger by DefaultScale; a model is.** Measured in game on a server (another session, Nov 23: side views against posts 10 m apart, "Effect sizes in
game.csv"), against these figures on a real dat: Pillar of Acid 0x02001733 widest 16 to
17 m in game, 16.7 here, bright body 13 to 15 against 14.5; Pillar of Fire 0x020015E1
13 to 14 / 13.9 and 11 to 12 / 11.5; Pillar of Frost 0x02001734 12 to 13 / 11.9 and
10.5 to 11 / 8.0; Floor Frost 0x020006F3 4 to 5 / 4.5 and 1.7 to 1.9 / 1.9. The Pillar
of Acid at DefaultScale 2 was drawn the same size, so the effect's figures are taken
at scale 1 whatever the DefaultScale, and only the triangles' are multiplied.

**The part that hurts** ("Show the part that hurts", off to begin with): the
Setup's own spheres and cylinder spheres, as `core.dat.models.read_setup` reads
them and the touch-shape reader (core.dat.touchshapes) describes them, drawn as a
thin wire at their own place and size, unscaled: the Encounters notes' open item
"Whether scale sizes the damage area" (AoE Hot Spots Generators, in game, 2) is
not yet tried, and the reading so far is that the touch is unscaled.

**Drawn over the GL frame with QPainter** in `paintGL` (the ruler and the wire),
as the Look view's marker is; a failure there is caught and never raised out of
`paintGL`, and the painter is ended in a `finally`. The window must be an OpenGL
one before it shows: the Encounters panel's spec sets `uses_opengl`.
"""
import math

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QVBoxLayout, QWidget

from core import look3d
from core import gcwindow
from core import places as P
from core.dat import graphicsizes as GS
from core.dat import particles
from core.dat import touchshapes as TS
from core.elidedlines import LinesLabel
from core.roomy import Flow

FILL = 2.0 / 3.0                # the part of the view's shorter side what is drawn takes, framed
REPEAT_PAUSE = 1.0              # seconds of nothing between one play of an effect and the next
MODEL, EFFECT, NOTHING = "a model", "an effect with almost no model", "nothing"
NOTHING_PICKED = "No graphic picked, and the hot spot is unseen: nothing to show."
WIRE_TICK = "Show the part that hurts"
TIP_WIRE = ("Draw the touch shape - the part that hurts when the graphic is the hot spot itself - as a "
            "thin wire, at its own place and size (unscaled: whether DefaultScale sizes it is not yet tried)")
_NAMES = []                     # the shipped model names, read once on the worker


MOVING = ("Its effect is laid down only as the thing carrying it moves (a trail): standing still, as a hot spot "
          "does, nothing of it is seen.")
MOVE_TICK = "Move it"
TIP_MOVE = ("Carry the graphic along a straight line at the speed beside, seen from the graphic: what its effect "
            "leaves behind drifts back. On by itself for an effect laid down only while moving")
SPEED_WORDS = "m/s"
TIP_SPEED = (f"How fast it is carried, in metres a second. {GS.SPEED:g} is ACE's run animation at a run rate of 1; "
             "a player with run skill goes faster, a spell's projectile at its own speed")
NO_TRAVEL = "How far the thing carrying it travels is not in the Setup."
SPEED_KEY, carry_speed = GS.SPEED_KEY, GS.carry_speed


def trail_words(tr):
    """A moving effect's trail in words: its width across the way it goes and its length behind,
    at the speed named."""
    least = "at least " if tr.get("longer") else ""
    return (f"Carried at {tr['speed']:g} m/s, its trail is about {TS.size_words(tr['body'])} across (bright "
            f"body; farthest {TS.size_words(tr['widest'])}) and {least}{TS.size_words(tr['length'])} long behind "
            f"it. {NO_TRAVEL}")


def _names():
    if not _NAMES:
        from core.dat import modellib
        _NAMES.append(modellib.load() or None)
    return _NAMES[0]


# ---- worked out on the look worker -------------------------------------------------
# the measuring is core.dat.graphicsizes's, shared with the page's own measure and the shipped library
triangle_reach, body_reach, point_reach, ended = GS.triangle_reach, GS.body_reach, GS.point_reach, GS.ended


def _round_box(pts, box):
    """(low, high) round (x, y, z, reach) points and a box (or None)."""
    lo = [min(p[i] - p[3] for p in pts) for i in range(3)]
    hi = [max(p[i] + p[3] for p in pts) for i in range(3)]
    if box is not None:
        lo = [min(lo[i], box[0][i]) for i in range(3)]
        hi = [max(hi[i], box[1][i]) for i in range(3)]
    return tuple(lo), tuple(hi)


def _framing(lo, hi):
    return tuple((lo[i] + hi[i]) / 2 for i in range(3)), max(math.dist(lo, hi) / 2, 0.05)


def facts(worker, scene, build, box, speed=None):
    """What the view says of a graphic and needs to draw it, worked out on the look
    worker for an answer asked with "effects" (core.look3d): its Setup and name, the
    touch (`core.dat.touchshapes.Touch`) and every shape, what it shows, the effects
    read (`core.dat.particles.Gathered`, None for none), the reach of its triangles and
    of its particles, and a box and a framing sphere round both; with `speed`, an effect laid
    down only while moving is carried at it too (`core.dat.graphicsizes.trail`): "trail", and
    "trail_frame" round it and the model."""
    sid = build.get("setup") or 0
    setup = worker.resolver.setup(sid) if sid and worker.resolver is not None else None
    names = _names()
    out = {"setup": sid, "setup_name": names.label(sid) if names is not None and sid else "",
           "touch": None, "shapes": [], "effects": None, "model_reach": None,
           "effect_reach": None, "effect_body": None, "frame": (tuple(scene.centre), scene.radius)}
    if setup is not None:
        out["touch"] = TS.touch_of(setup)
        out["shapes"] = ([(TS.SPHERE, tuple(s[:3]), s[3], 0.0) for s in setup.spheres]
                         + [(TS.CYLINDER, tuple(c[:3]), c[3], c[4]) for c in setup.cylspheres])
    pts, tpts = [], []
    m = GS.measure(scene, pts, speed=speed, trail_points=tpts)
    out["model_reach"], out["moving"], out["trail"] = m["model_reach"], m["moving"], m["trail"]
    if m["made"]:
        out["effects"] = scene.effects
        out["effect_reach"], out["effect_body"] = m["effect_reach"], m["effect_body"]
        if pts:
            out["box"] = _round_box(pts, box)
            out["frame"] = _framing(*out["box"])
        if tpts:
            out["trail_frame"] = _framing(*_round_box(tpts, out.get("box", box)))
    out["shows"] = {GS.MODEL: MODEL, GS.EFFECT: EFFECT}.get(m["shows"], NOTHING)
    return out


def drawn_width(got):
    """(its bright body across, its farthest reach across, what the figures are from), in
    metres - the module docstring, "How wide it is drawn": the model's triangles times
    DefaultScale, the effect's particles at scale 1 whatever the DefaultScale (measured in
    game, Nov 23) - or (None, None, why not)."""
    m, e = got.get("model_reach"), got.get("effect_reach")
    scale = GS.drawn_scale(got["look"].get("scale"))
    body, widest = GS.widths(m, e, got.get("effect_body"), scale)
    if widest is None:
        return None, None, "it draws nothing"
    secs = f"{particles.TRIAL:g} seconds"
    if e is None:
        which = "the model's triangles"
    elif m is None:
        which = f"its particles in their first {secs}, one run"
    else:
        which = (f"the model's triangles and its particles in their first {secs}, one run; "
                 + ("the particles reach further" if e > m * scale else "the model reaches further"))
    if scale != 1:
        which += (f"; the model at DefaultScale {scale:g}" if m is not None and e is not None else
                  f"; at DefaultScale {scale:g}" if e is None else
                  f"; DefaultScale {scale:g} does not make an effect larger")
    return body, widest, which


def words(got):
    """The line under the view: Setup and name, what it shows, its touch, how wide it is drawn."""
    sid = got.get("setup") or 0
    name = got.get("setup_name") or ""
    bits = [f"Setup 0x{sid:08X}" + (f" {name}" if name else "") + f": {got.get('shows') or NOTHING}."]
    t = got.get("touch")
    if t is not None:
        text, warn = TS.facts(t)
        bits.append("Touch: " + text[0].lower() + text[1:] + (" " + warn if warn else ""))
    else:
        bits.append("No touch shape: it cannot hurt by itself.")
    body, widest, which = drawn_width(got)
    if widest is None:
        bits.append(f"How wide it is drawn cannot be measured: {which}.")
    else:
        bits.append(f"Drawn: its bright body about {TS.size_words(body)} across, its farthest reach "
                    f"{TS.size_words(widest)} ({which}).")
    if got.get("moving"):
        bits.append(MOVING)
    if got.get("trail"):
        bits.append(trail_words(got["trail"]))
    return " ".join(bits)


# ---- stepped on a thread of its own ------------------------------------------------
class Runner(QObject):
    """Steps one graphic's effects on its own thread, `particles.RATE` times a second, and
    sends what is live with the number of the answer it plays."""
    frame = Signal(int, object)         # number, core.dat.particles.Effects.drawn()

    def __init__(self):
        super().__init__()
        self.timer = None               # made on the thread, at the first play
        self.fx = None
        self.g = None
        self.number = 0
        self.quiet = 0                  # steps since the effect played out
        self.plays = 0                  # times this answer's effect has started, again included (for tests)
        self.speed = 0.0                # metres a second it is carried along x; 0 standing

    @Slot(int, object, float)
    def play(self, number, g, speed=0.0):
        if self.timer is None:
            self.timer = QTimer(self)
            self.timer.setInterval(round(1000 / particles.RATE))
            self.timer.timeout.connect(self._tick)
        self.number, self.g, self.speed = number, g, speed
        self.plays = 0
        self._begin()
        self.timer.start()

    def _begin(self):
        g = self.g
        self.fx = particles.Effects(g.emitters, g.scripts, g.parts, g.default)
        self.fx.velocity = (self.speed, 0.0, 0.0) if self.speed > 0 else None
        self.fx.start(g.default, g.frames)
        self.quiet = 0
        self.plays += 1
        self.frame.emit(self.number, self.fx.drawn())

    @Slot()
    def _tick(self):
        if self.fx is None:
            return
        self.fx.step(1.0 / particles.RATE)
        if ended(self.fx):
            self.quiet += 1
            if self.quiet >= REPEAT_PAUSE * particles.RATE:
                self._begin()
                return
        self.frame.emit(self.number, self.fx.drawn())

    @Slot()
    def halt(self):
        if self.timer is not None:
            self.timer.stop()
        self.fx = self.g = None


class GraphicView(look3d.LookView):
    """A graphic weenie's look, alone, with its effects playing (the module docstring).
    `measured(setup, body, widest)` is sent each time a look has been built and measured: its
    bright body and its farthest reach across, in metres (`drawn_width`). (The page measures
    what each spot shows on a worker of its own, so nothing waits on this view being shown.)"""
    EFFECTS = True
    ROWS = False                        # none of the Look tab's rows: no "Clothing mod", no line over a look
    measured = Signal(int, float, float)    # the Setup shown, its bright body and its farthest reach (0: not measured)
    play = Signal(int, object, float)   # to the runner: number, Gathered, the speed it is carried at
    halt = Signal()

    def __init__(self, places, service=None, parent=None):
        super().__init__(places, service, parent)
        self.said.setText(NOTHING_PICKED)
        self.got = None                 # the answer shown, with its facts
        self.width_m = None             # its bright body across, when measured
        self.widest_m = None            # its farthest reach across, when measured
        self.fx_number = 0              # the answer whose effects play; frames of any other are dropped
        self.thread = self.runner = None
        self.below = QWidget()
        bl = QVBoxLayout(self.below)
        bl.setContentsMargins(0, 2, 0, 0)
        self.words = LinesLabel("", 3)
        bl.addWidget(self.words)
        row = QWidget()
        flow = Flow(row)
        self.wire = QCheckBox(WIRE_TICK)
        self.wire.setToolTip(TIP_WIRE)
        self.wire.toggled.connect(self._wire_toggled)
        flow.addWidget(self.wire)
        self.move = QCheckBox(MOVE_TICK)
        self.move.setToolTip(TIP_MOVE)
        self.move.toggled.connect(self._move_toggled)
        flow.addWidget(self.move)
        self.speed = QDoubleSpinBox()
        self.speed.setRange(0.1, 50.0)
        self.speed.setDecimals(1)
        self.speed.setSingleStep(0.5)
        self.speed.setSuffix(" " + SPEED_WORDS)
        self.speed.setValue(carry_speed())
        self.speed.setToolTip(TIP_SPEED)
        self.speed.valueChanged.connect(self._speed_set)
        flow.addWidget(self.speed)
        self.moved_for = None           # the Setup the tick was last set for by itself
        self.raw = None                 # the answer as it came, before the framing chosen
        bl.addWidget(row)
        # before the stretch, which the view takes the place of when it is made (`_ensure_view`)
        self.lay.insertWidget(self.lay.count() - 1, self.below)
        self.below.setVisible(False)    # after it has its parent: before, it is a window

    # ---- what is missing ---------------------------------------------------------
    def missing(self):
        if not self.look:
            return NOTHING_PICKED
        if not self.places.get(P.DAT):
            return f"No dat: to see the graphic, {P.hint(P.DAT)}."
        return super().missing()

    def _ask(self):
        super()._ask()
        if self.asked == 0:             # nothing could be asked: nothing plays, nothing is measured
            self._stop_effects()
            self.got = self.width_m = self.widest_m = None
            self.below.setVisible(False)

    def more_asked(self):
        return {"speed": self.speed.value()}

    # ---- carried along -----------------------------------------------------------------
    def _move_toggled(self, _on):
        """Moved or stood still: the answer shown again, framed on its trail or not, its effect from its start."""
        if self.raw is not None and self.raw.get("number") == self.asked:
            self._answer(self.raw)

    def _speed_set(self, v):
        from core import settings
        settings.save_value(SPEED_KEY, float(v))
        self.key = None                 # the trail is measured at the new speed
        if self.look is not None:
            self.timer.stop()
            self._ask()

    def _answer(self, got):
        """The tick set by itself for a new Setup - on for an effect laid down only while moving -
        and, moving, framed on its trail."""
        if got.get("number") == self.asked and got.get("scene") is not None:
            self.raw = got
            if got.get("setup") != self.moved_for:
                self.moved_for = got.get("setup")
                was = self.move.blockSignals(True)
                self.move.setChecked(bool(got.get("moving")))
                self.move.blockSignals(was)
            if self.move.isChecked() and got.get("trail_frame"):
                got = dict(got, frame=got["trail_frame"])
        super()._answer(got)

    # ---- an answer ---------------------------------------------------------------
    def _answered(self, got):
        self._stop_effects()
        if got.get("scene") is None:
            self.got = self.width_m = self.widest_m = None
            self.below.setVisible(False)
            return
        self.got = got
        self.width_m, self.widest_m, _which = drawn_width(got)
        self.measured.emit(int(got.get("setup") or 0), round(self.width_m or 0.0, 2), round(self.widest_m or 0.0, 2))
        self.words.setText(words(got))
        self.below.setVisible(True)
        self.view.set_wire(self.wire.isChecked())
        g = got.get("effects")
        if g is not None and self.isVisible():
            self._start_effects(got["number"], g)

    def _start_effects(self, number, g):
        self.view.set_particle_models(g.kit, replace=True)
        if self.thread is None:
            gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
            self.thread = QThread()
            self.runner = Runner()
            self.runner.moveToThread(self.thread)
            self.play.connect(self.runner.play)
            self.halt.connect(self.runner.halt)
            self.runner.frame.connect(self._frame)
            self.thread.start()
        self.fx_number = number
        self.play.emit(number, g, self.speed.value() if self.move.isChecked() else 0.0)

    def _stop_effects(self):
        self.fx_number = 0
        if self.thread is not None:
            self.halt.emit()
        if self.view is not None and self.view.particles:
            self.view.set_particles([])

    def _frame(self, number, drawn):
        if number != self.fx_number or self.view is None:
            return                      # an older answer's, or stopped
        self.view.set_particles(drawn)

    def _wire_toggled(self, on):
        if self.view is not None:
            self.view.set_wire(on)

    # ---- shown, hidden, let go -------------------------------------------------------
    def _gl_class(self):
        return _graphic_gl()

    def _ensure_view(self):
        new = self.view is None
        view = super()._ensure_view()
        if new:                         # the words and the tick go under the view, which has the room
            self.lay.removeWidget(self.below)
            self.lay.addWidget(self.below)
            view.setMinimumSize(60, 40)     # the half scrolls below this; it never widens the page
        return view

    def showEvent(self, event):
        super().showEvent(event)
        g = (self.got or {}).get("effects")
        if g is not None and self.fx_number == 0 and self.got["number"] == self.asked:
            self._start_effects(self.got["number"], g)      # played again from its start

    def hideEvent(self, event):
        self._stop_effects()
        super().hideEvent(event)

    def release(self):
        """Stop the effects' thread and wait for it, and free the GL objects."""
        self._stop_effects()
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait()
            self.thread = self.runner = None
        super().release()


_GL = []


def _graphic_gl():
    """The view class, made on first use: OpenGL is imported only once a view is shown."""
    if _GL:
        return _GL[0]
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QVector3D, QVector4D

    from core.view3d import GLView, camera

    class GraphicGL(look3d._look_gl()):
        """The Look view's GL view, framed on the model and its effects together, with a
        1 m ruler on the ground and the touch shape as a wire."""
        WIRE = QColor(255, 60, 200)     # magenta: no colour a model or the background here has
        RULER = QColor(235, 235, 235, 200)
        SEGMENTS = 48

        def __init__(self, parent=None):
            super().__init__(parent)
            self.shapes = []            # (kind, (x, y, z), radius, height), unscaled
            self.sphere = None          # (centre, radius) round the model and its effects
            self.wire = False
            self.auto = None            # the camera as `fill` left it: refilled on a resize while unmoved
            self.paint_trouble = ""     # what failed in the painting over the frame, once

        def base_frame(self):
            if self.sphere is None:
                return super().base_frame()
            c, r = self.sphere
            return QVector3D(*c), r, r * look3d.FRAME * 2.8

        def show_look(self, scene, got, new):
            self.shapes = list(got.get("shapes") or [])
            self.sphere = got.get("frame")
            kept = self.auto is not None and self.framing() == self.auto
            super().show_look(scene, got, new)
            if new or kept or self.auto is None:
                self.fill()             # a new Setup, or the camera not moved by hand since it was framed
            return False

        def marker_ends(self):
            return None                 # the Look tab's human-height bar: the 1 m ruler gives the scale here

        # ---- framed to fill the view --------------------------------------------------
        def drawn_box(self):
            """(low, high) of what is drawn - the model and its effects, never the ruler or the
            wire - in the space the camera works in (times DefaultScale), or None."""
            if self.box is None:
                return None
            s = self.model_scale or 1.0
            lo, hi = self.box
            return tuple(v * s for v in lo), tuple(v * s for v in hi)

        def filled(self, d, box=None, size=None):
            """How much of the view's shorter side the drawn box takes from `d` metres off, at
            the angle shown now (inf when the eye would be inside it)."""
            lo, hi = box or self.drawn_box()
            w, h = size or (max(self.width(), 1), max(self.height(), 1))
            c = tuple((lo[i] + hi[i]) / 2 for i in range(3))
            r = max(math.dist(lo, hi) / 2, 0.05)
            proj, view = camera(c, r, d, self.yaw, self.pitch, w / h)
            m = proj * view
            xs, ys = [], []
            for x in (lo[0], hi[0]):
                for y in (lo[1], hi[1]):
                    for z in (lo[2], hi[2]):
                        p = m.map(QVector4D(x, y, z, 1.0))
                        if p.w() <= 1e-6:
                            return math.inf
                        xs.append(p.x() / p.w() * w / 2)
                        ys.append(p.y() / p.w() * h / 2)
            return max(max(xs) - min(xs), max(ys) - min(ys)) / min(w, h)

        def fill(self):
            """Frame the drawn box so it takes `FILL` of the view's shorter side, at the angle
            shown now; nothing panned. Without a box, the Look tab's framing."""
            box = self.drawn_box()
            if box is None:
                return
            lo, hi = box
            c = tuple((lo[i] + hi[i]) / 2 for i in range(3))
            r = max(math.dist(lo, hi) / 2, 0.05)
            near, far = r * 1.01, r * 4.0
            while self.filled(far, box) > FILL and far < r * 1e6:
                far *= 2.0
            for _ in range(40):          # the share falls as the camera moves off: halve the gap
                mid = (near + far) / 2
                if self.filled(mid, box) > FILL:
                    near = mid
                else:
                    far = mid
            self.centre, self.radius, self.distance = QVector3D(*c), r, far
            self.pan = QVector3D(0, 0, 0)
            self.fitted = False
            self.auto = self.framing()
            self.update()

        def resizeEvent(self, event):
            kept = self.auto is not None and self.framing() == self.auto
            GLView.resizeEvent(self, event)          # not the Look tab's: it frames at scale 1
            if kept and self.box is not None:
                self.fill()

        def set_wire(self, on):
            self.wire = bool(on)
            self.update()

        # ---- what is painted over the frame, in the Scene's own space -----------------
        def wire_lines(self):
            """The touch shapes as polylines of points in the Scene's own space: drawn at
            their own size whatever the DefaultScale (the matrices scale the Scene)."""
            s = self.model_scale or 1.0
            n = self.SEGMENTS
            ring = [(math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
            lines = []
            for kind, (x, y, z), r, h in self.shapes:
                if kind == TS.CYLINDER:
                    for zz in (z, z + h):
                        lines.append([(x + r * a, y + r * b, zz) for a, b in ring])
                    for a, b in ring[:-1:n // 4]:
                        lines.append([(x + r * a, y + r * b, z), (x + r * a, y + r * b, z + h)])
                else:
                    lines.append([(x + r * a, y + r * b, z) for a, b in ring])
                    lines.append([(x + r * a, y, z + r * b) for a, b in ring])
                    lines.append([(x, y + r * a, z + r * b) for a, b in ring])
            return [[(px / s, py / s, pz / s) for px, py, pz in line] for line in lines]

        def ruler_line(self):
            """The 1 m ruler's two ends in the Scene's own space: on the ground, across the
            view, in front of the middle of what is framed."""
            s = self.model_scale or 1.0
            _proj, view = self.matrices()
            right = QVector3D(view.row(0).x(), view.row(0).y(), 0.0)
            toward = QVector3D(view.row(2).x(), view.row(2).y(), 0.0)
            if right.length() < 1e-6:
                right = QVector3D(1, 0, 0)
            right, toward = right.normalized(), (toward.normalized() if toward.length() > 1e-6
                                                 else QVector3D(0, -1, 0))
            c = self.centre / s
            mid = QVector3D(c.x(), c.y(), 0.0) + toward * (0.6 * self.radius / s)
            half = right * (0.5 / s)
            a, b = mid - half, mid + half
            return (a.x(), a.y(), a.z()), (b.x(), b.y(), b.z())

        def to_widget(self, m, p):
            q = m.map(QVector4D(p[0], p[1], p[2], 1.0))
            if q.w() <= 0:
                return None
            return QPointF((q.x() / q.w() + 1) / 2 * self.width(), (1 - q.y() / q.w()) / 2 * self.height())

        def paintGL(self):
            try:
                super().paintGL()
            except Exception as e:      # never out of paintGL
                self._trouble(e)
                return
            if self.scene is None:
                return
            painter = None
            try:
                proj, view = self.matrices()
                m = proj * view
                painter = QPainter(self)
                painter.setRenderHint(QPainter.Antialiasing)
                a, b = (self.to_widget(m, p) for p in self.ruler_line())
                if a is not None and b is not None:
                    painter.setPen(QPen(self.RULER, 2, Qt.SolidLine, Qt.FlatCap))
                    painter.drawLine(a, b)
                    for p in (a, b):
                        painter.drawLine(QPointF(p.x(), p.y() - 4), QPointF(p.x(), p.y() + 4))
                    painter.drawText(QPointF((a.x() + b.x()) / 2 - 8, (a.y() + b.y()) / 2 + 16), "1 m")
                if self.wire:
                    painter.setPen(QPen(self.WIRE, 1.5))
                    for line in self.wire_lines():
                        pts = [self.to_widget(m, p) for p in line]
                        for p, q in zip(pts, pts[1:]):
                            if p is not None and q is not None:
                                painter.drawLine(p, q)
            except Exception as e:
                self._trouble(e)
            finally:
                if painter is not None:
                    painter.end()

        def _trouble(self, e):
            if not self.paint_trouble:
                self.paint_trouble = (str(e) or type(e).__name__).strip().splitlines()[0][:200]

    _GL.append(GraphicGL)
    return GraphicGL

