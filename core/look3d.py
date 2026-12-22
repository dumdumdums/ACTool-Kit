"""A weenie's look in 3D, for any panel: `LookView` shows what a weenie's
Setup, ClothingBase, PaletteTemplate, Shade and PaletteBase make, as the
Appearance editor's "Edit appearance" shows it; `shared()` is the one worker that
reads the dat for every such view.

**Where the work happens.** Nothing is read or decoded on the window thread.
The view asks; the worker - a core.dat.scenes.Builder on a thread of its own -
opens the dat once per dat (and the highres dat beside it), reads the clothing
mod and the templates once per folder, decides how the look is shown
(`Builder.look_request`, the same decision and the same pieces as the Models
panel's) and builds the Scene; the view only uploads it (core.view3d). One
worker serves every view in the program, started when the first is shown: the
Appearance editor keeps its own, which reads much more of the dat than a look needs.

**Asked often, built once.** `LookView.set_look` may be called on every edit:
it does nothing when the look is the one shown, and otherwise waits
`DELAY_MS` for the edits to stop before asking. Each request carries a number;
the worker skips one older than the newest it has been told of before any work,
and the view drops an answer that is not to its newest question.

**What the weenie's Inspector reads.** `LookService.ask_facts` asks the same worker, on
the same thread and the same open dat, for the vital table (0x0E000003, `core/dat/vitals.py`)
and a Setup's Height (`LookWorker.dat_facts`): the Inspector's pass 2 (`core/weenie/inspectrows.py`)
never reads the dat on the window thread, and the dat is opened once for both.

**Made when first shown.** The GL widget is created on the view's first show,
so a panel that never shows it pays nothing for it, and the dat is not opened
until something is asked. The window must already be an OpenGL one by then
(the shell's anchor, `PanelSpec.uses_opengl`), or Qt makes it again.

**Drawn to scale.** DefaultScale (float 39) is the scale ACE sends with an
object (ObjScale, `WorldObject_Properties.cs:917-921`,
`WorldObject_Networking.cs:374-375, 493-494`), and the client draws the object
that many times its size. The camera frames the Setup at scale 1, with room
round it (`FRAME`), and the model is drawn times DefaultScale about its origin
(`GLView.model_scale`), so a scaled-up creature fills more of the view and a
scaled-down one less. Beside it stands a faint marker the height of the human
male Setup (0x02000001, `slots.HUMAN_MALE`) as this dat builds it - measured
from its triangles, never a number written here; a dat without one gets a
marker of the model's own unscaled height, and the words say "times its own
size". A scaled model that would leave the scale-1 framing at the angle shown
is framed whole instead ("zoomed out to fit"), and goes back to the scale-1
framing when it fits again; neither moves the camera's angle. An edit that
changes neither the Setup nor whether it fits keeps the camera as left.

**A close-up of the head** (`LookView.set_close_up`, the NPC Builder's "Head close
up"): the camera framed on the head as the whole look is framed - its box's sphere
seen from the same number of radii, the angle left as it is. The head is the part a
body's slots name the head (core.dat.slots: slot 16, the same reading of the geometry
for any body); a Setup with none found has the top fifth of its box framed, and the
line's tooltip says so. Its box is worked out on the worker with the look's, from the
Scene's own triangles. Ticked, an answer frames the head only for a new Setup or a new
size; any other edit keeps the camera as left, as for the whole look. Unticked, the
whole look is framed again as an answer would frame it. Nothing is asked of the worker
either way.

**The clothing mod switch.** "Clothing mod" on the tab means what the Models
panel's checkbox of the same words means: the CustomClothingBase mod's JSON
merged over the dat's ClothingBases. Off, the worker is asked with no mod
folder, so the look is the dat's own (templates, shipped and the ones in the mod's folder, still
apply, as in the Appearance editor). It is a setting of its own (`look3d/usemod`),
not the Appearance editor's: core reads no panel's keys, and the workshop and the
weenie's look are switched for different reasons. Hidden when no mod folder is
set.
"""
from array import array

import math

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
from shiboken6 import isValid
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QSizePolicy, QVBoxLayout, QWidget

from core import places as P
from core import gcwindow
from core import roomy
from core import settings
from core.dat import meshes, modjson, slots, tailor, vitals
from core.dat.graphicsizes import SCALE_MIN, drawn_scale  # noqa: F401  (one source: the library's measure too)
from core.dat.container import DatError
from core.dat.scenes import Builder

DELAY_MS = 250                    # edits closer together than this are one redraw
FRAME = 2.0                       # the scale-1 framing holds a sphere this many times the model's
USE_MOD = "look3d/usemod"         # the tab's "Clothing mod" switch
HEAD_SLOT = 16                    # the head's slot in a body (core.dat.slots)
TOP_SHARE = 0.2                   # a close-up with no head part found frames this share of the top
NO_HEAD = "close up on the top of the model: no head part was found in it"


def box_of(scene, parts=None):
    """(low, high) corners of the Scene's triangles, or None when it has none;
    with `parts`, of those parts' triangles only."""
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for part, _key, raw, _n in scene.batches:
        if parts is not None and part not in parts:
            continue
        f = array("f", raw)
        for k in range(3):
            vs = f[k::meshes.FLOATS_PER_VERTEX]
            if vs:
                lo[k], hi[k] = min(lo[k], min(vs)), max(hi[k], max(vs))
    return None if lo[0] == math.inf else (tuple(lo), tuple(hi))


def box_height(box):
    """A box_of's height in metres (z is up); 0.0 for none."""
    return 0.0 if box is None else box[1][2] - box[0][2]


def height_of(scene):
    """The Scene's height in metres, as drawn, from its triangles."""
    return box_height(box_of(scene))


def head_box(scene, box):
    """((low, high), found) of what a close-up of the head frames: the triangles of the
    part a body's slots name the head (core.dat.slots, slot 16, `Scene.body`), found
    True; for a Setup with no head part found, the top `TOP_SHARE` of the whole box,
    found False; (None, False) when nothing is drawn."""
    heads = {part for part, slot in (scene.body or {}).items() if slot == HEAD_SLOT}
    got = box_of(scene, heads) if heads else None
    if got is not None:
        return got, True
    if box is None:
        return None, False
    lo, hi = box
    return ((lo[0], lo[1], hi[2] - TOP_SHARE * (hi[2] - lo[2])), hi), False


def use_mod():
    """Whether the Look tab dresses with the clothing mod (on unless switched off)."""
    return settings.load_value(USE_MOD, True, cast=bool)


class LookWorker(QObject, Builder):
    """Builds a look's Scene on its own thread. `show` is its one slot."""
    ready = Signal(object)        # {"number", "scene" or None, "said"}
    facts_ready = Signal(object)  # `dat_facts`' answer

    def __init__(self):
        QObject.__init__(self)
        Builder.__init__(self)
        self.newest = 0               # set from the window thread: older requests are skipped
        self.opened = None            # (portal dat, highres dat) open now
        self.human = None             # the human male Setup's height in this dat, 0.0 for none
        self.stamp = None             # tailor.files_stamp of the folders when last read
        self.vitals = None            # the dat's vital table (core/dat/vitals.py), None where it has none

    @Slot(object)
    def show(self, req):
        """req: {"number", "dat", "high", "mod", "templates", "look", "new"}."""
        if req["number"] < self.newest:
            return
        out = {"number": req["number"], "scene": None, "look": req["look"]}
        failed = self._open(req)
        if failed:
            self.ready.emit(dict(out, said=failed))
            return
        folders = (req.get("mod") or "", req.get("templates") or "")
        stamp = tailor.files_stamp(folders[1], folders[0])
        if folders != (self.mod_folder, self.templates_folder) or stamp != self.stamp:
            # another folder, or a file in one saved again since it was read:
            # a ClothingBase applied a second time keeps its id and file name
            self.mod_folder, self.templates_folder = folders
            self.read_mod()
            self.stamp = stamp
        build, said = self.look_request(req["look"])
        if build is None:
            self.ready.emit(dict(out, said=said))
            return
        build.update(number=req["number"], new=req.get("new", True))
        if req.get("effects") and build.get("setup"):
            build["effects"] = None   # its default script's effects read with it (core.dat.scenes)
        scene = self.build(build)
        if isinstance(scene, str):
            self.ready.emit(dict(out, said=scene))
            return
        box = box_of(scene)
        if self.human is None:
            self.human = self.human_height()
        extra = {}
        if req.get("effects"):
            from core import graphic3d     # a graphic seen alone (core/graphic3d.py): what it shows, how wide
            extra = graphic3d.facts(self, scene, build, box, req.get("speed"))
            box = extra.pop("box", box)   # round its effects too
        head, found = head_box(scene, box)
        self.ready.emit(dict(out, scene=scene, said=said, box=box, human=self.human,
                             height=box_height(box), head=head, head_found=found, **extra))

    def _open(self, req):
        """The request's dat open (opened now if another or none is): "" or why it is not."""
        key = (req.get("dat") or "", req.get("high") or "")
        if key != self.opened:
            self.opened = None
            try:
                self.open_dat(*key)
            except (DatError, OSError) as exc:
                return f"The dat could not be read: {exc}"
            self.opened = key
            self.human = None
            self.vitals = vitals.from_dat(self.lib.dat)      # 76 bytes, once a dat (core/dat/vitals.py)
        return ""

    @Slot(object)
    def dat_facts(self, req):
        """What the weenie's Inspector reads from the dat (core/weenie/inspectrows.py, pass 2):
        req {"number", "dat", "high", "setup"} -> facts_ready {"number", "dat", "vitals" (None
        where the dat has no vital table or could not be opened), "setup", "height" (the
        Setup's Height, None where it has none), "said"}."""
        sid = req.get("setup") or 0
        out = {"number": req["number"], "dat": req.get("dat") or "", "setup": sid, "vitals": None, "height": None}
        failed = self._open(req)
        if failed:
            self.facts_ready.emit(dict(out, said=failed))
            return
        setup = self.resolver.setup(sid) if sid and self.resolver is not None else None
        self.facts_ready.emit(dict(out, vitals=self.vitals, said="",
                                   height=float(setup.height) if setup is not None else None))

    def human_height(self):
        """The human male Setup's height as this dat builds it, or 0.0."""
        if self.resolver is None or self.resolver.setup(slots.HUMAN_MALE) is None:
            return 0.0
        scene = self.build({"number": 0, "highres": False, "setup": slots.HUMAN_MALE})
        return 0.0 if isinstance(scene, str) else height_of(scene)

    @Slot()
    def stop(self):
        self.close_dat()
        self.opened = None


class LookService(QObject):
    """The one worker every LookView asks, on a thread started when first
    asked. `ask(req, method)` sends a request; the answer goes to every view,
    each keeping only its own."""
    want = Signal(object)
    answered = Signal(object)
    want_facts = Signal(object)
    facts_answered = Signal(object)
    halt = Signal()

    def __init__(self):
        super().__init__()
        self.worker = self.thread = None
        self.number = 0
        self.facts_number = 0

    def start(self):
        if self.thread is not None:
            return
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.thread = QThread()
        self.worker = LookWorker()
        self.worker.moveToThread(self.thread)
        self.want.connect(self.worker.show)
        self.want_facts.connect(self.worker.dat_facts)
        self.worker.facts_ready.connect(self.facts_answered)
        self.halt.connect(self.worker.stop)
        self.worker.ready.connect(self.answered)
        self.thread.start()
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)

    def ask(self, req):
        """Send a request; returns its number."""
        self.start()
        self.number += 1
        self.worker.newest = self.number
        self.want.emit(dict(req, number=self.number))
        return self.number

    def ask_facts(self, req):
        """Ask the worker what the Inspector reads from the dat (`LookWorker.dat_facts`), on the
        same thread and the same open dat as the looks; numbered apart from them, so a look
        asked is never skipped for it. Returns its number; the answer is `facts_answered`."""
        self.start()
        self.facts_number += 1
        self.want_facts.emit(dict(req, number=self.facts_number))
        return self.facts_number

    def shutdown(self):
        if self.thread is not None and self.thread.isRunning():
            self.halt.emit()
            self.thread.quit()
            self.thread.wait()


_SHARED = []


def shared():
    """The program's one LookService."""
    if not _SHARED:
        _SHARED.append(LookService())
    return _SHARED[0]


def look_key(look):
    """What of a look changes the picture (the name and WCID do not)."""
    if not look:
        return None
    return tuple((k, look.get(k)) for k in ("setup", "cloth", "base", "template", "shade", "worn", "scale",
                                            "built", "words"))


class LookView(QWidget):
    """A weenie's look in 3D: a line saying what is shown or what is missing,
    and the view under it, made the first time this is shown. `places` is
    the Folders menu's service (core.places): the portal dat, the highres
    dat and the clothing mod's folder (the templates are read from its json folder)."""
    shown = Signal(object)            # an answer has been shown (for tests): the answer
    EFFECTS = False                   # ask for the Setup's effects too (core.graphic3d.GraphicView)
    ROWS = True                       # its own rows: the "Clothing mod" switch, and the line over a look shown;
                                      # off (core.graphic3d), the line is shown only for a message

    def __init__(self, places, service=None, parent=None):
        super().__init__(parent)
        self.places = places
        self.service = service or shared()
        self.service.answered.connect(self._answer)
        self.view = None              # core.view3d.GLView, once shown
        self.look = None              # the look asked for
        self.key = None               # look_key of what was last asked for
        self.stamp = None             # tailor.files_stamp of the JSON folders when last asked
        self.asked = 0                # the number of the newest question
        self.scene = None
        self.said_text = ""
        self.close_up = False         # framed on the head (`set_close_up`)
        self.shown_got = None         # (the answer shown, whether zoomed out to fit)
        self.least = (120, 90)        # the view's least size, once made; a panel may set it before
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(DELAY_MS)
        self.timer.timeout.connect(self._ask)
        self.said = roomy.loose(QLabel("Open a weenie to see its look"))
        self.said.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        # the Appearance editor's words and meaning (see the module docstring)
        self.use_mod = QCheckBox("Clothing mod")
        self.use_mod.setToolTip("Dress the look as the server does with the CustomClothingBase mod: "
                                "its JSON merged over the dat's ClothingBases. Read only. "
                                "Off, the look is the dat's own.")
        self.use_mod.setChecked(use_mod())
        self.use_mod.toggled.connect(self._use_mod)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 4, 0, 0)
        self.lay.addWidget(self.use_mod)
        self.use_mod.setVisible(self.ROWS and bool(self.places.get(P.MOD)))     # after it has its parent: before, it is a window
        self.lay.addWidget(self.said)
        self.lay.addStretch(1)
        self.places.listen(self._place_changed)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.release)

    # ---- what to show ------------------------------------------------------
    def set_look(self, look, now=False):
        """Show this look - core.dat.scenes.Builder.look_request's, plus
        "scale" (DefaultScale) - or None when no weenie is open ({} for one
        with neither a Setup nor a ClothingBase). A look with "words" (the NPC
        Builder's "Brightfolk male") has them on the line over the view, with
        how tall it is, and the ids and the rest in the line's tooltip. Asked after DELAY_MS, unless
        `now`; nothing is asked while it is the look shown, or while this is
        not shown."""
        self.look = dict(look) if look is not None else None
        key = look_key(self.look)
        if key == self.key:
            return
        if now:
            self.timer.stop()
            self._ask()
        else:
            self.timer.start()

    def forget_asked(self):
        """The view is to show another thing altogether (the Library's preview tab given the next weenie,
        `panels/weenie/weenietab.py`, `take_preview`): an answer on its way for the look before is dropped
        (`_answer` takes only the number asked last), the scene drawn for it put away as a view never asked
        has none, and the next look set is asked even when it is the same look."""
        self.timer.stop()
        self.asked = 0                # no question is numbered 0
        self.key = None
        self.scene = None
        if self.view is not None:
            self.view.hide()

    def read_again(self):
        """A file the look is drawn from was saved again under the same name - the Appearance editor's
        Save over the weenie's own ClothingBase, its id unchanged: the look is asked again
        now when this is shown; hidden, `showEvent` asks once shown, the files having changed since it
        asked. `set_look` alone would not: the look's key is the same, and a view in sight is not shown
        again."""
        if self.look is not None and self.isVisible():
            self.timer.stop()
            self._ask()

    def set_close_up(self, on):
        """Frame the head ("Head close up"), or the whole look again. Only the camera
        moves: nothing is asked of the worker, and the look is as it was."""
        self.close_up = bool(on)
        if self.view is not None:
            self.view.set_close(self.close_up)
        if self.scene is not None and self.shown_got is not None:
            self._say_shown()         # the tooltip says when no head part was found

    def missing(self):
        """A sentence saying what is missing to show the look, or ""."""
        if self.look is None:
            return "Open a weenie to see its look"
        if not self.look.get("setup") and not self.look.get("cloth"):
            return "Nothing to draw: this weenie has no Setup (DID 1) and no ClothingBase (DID 7)"
        if not self.places.get(P.DAT):
            return "No dat: set the client's portal dat in Folders ▸ Client portal dat"
        return ""

    def _ask(self):
        if not self.isVisible():
            return                    # asked again when shown
        self.key = look_key(self.look)
        why = self.missing()
        if why:
            self.asked = 0
            self._say(why, wrap=True)
            self.said.setVisible(True)
            if self.view is not None:
                self.view.hide()
            return
        new = self.scene is None or self.scene.request.get("look_setup") != (self.look or {}).get("setup")
        self.stamp = self._files()
        req = {"dat": self.places.get(P.DAT), "high": self.places.get(P.HIGHDAT),
               "mod": self.mod_in_use(), "templates": self.templates_in(),
               "look": dict(self.look), "new": new}
        if self.EFFECTS:
            req["effects"] = True     # core.graphic3d: the default script's effects played too
        req.update(self.more_asked())
        self.asked = self.service.ask(req)
        if not self.said_text or self.scene is None:
            self._say("Reading the dat…")

    def more_asked(self):
        """What a view adds to its question (core.graphic3d: the speed an effect is carried at)."""
        return {}

    def templates_in(self):
        """The folder the templates are read from: the mod's json folder, whether or not the
        mod's switch is on (a look just saved there is shown at once), "" with no mod folder."""
        mod = self.places.get(P.MOD)
        return modjson.json_dir(mod) if mod else ""

    def _files(self):
        return tailor.files_stamp(self.templates_in(), self.mod_in_use())

    def mod_in_use(self):
        """The clothing mod's folder when the switch is on, else ""."""
        return (self.places.get(P.MOD) or "") if self.use_mod.isChecked() else ""

    def _use_mod(self, on):
        settings.save_value(USE_MOD, bool(on))
        self.key = None               # the same look looks different now
        if self.look is not None:
            self.timer.stop()
            self._ask()

    def _answer(self, got):
        if got["number"] != self.asked:
            return                    # another view's, or overtaken
        scene = got.get("scene")
        if scene is None:
            self.scene = None
            if self.view is not None:
                self.view.hide()
            self._say(got["said"])
            self.said.setVisible(True)
        else:
            scene.request["look_setup"] = got["look"].get("setup")
            self.scene = scene
            self._ensure_view()
            self.view.show()
            self.said.setVisible(self.ROWS)
            fitted = self.view.show_look(scene, got, new=bool(scene.request.get("new")))
            self.shown_got = (got, fitted)
            self._say_shown()
        self._answered(got)
        self.shown.emit(got)

    def _say_shown(self):
        """The line over the look shown, and its tooltip."""
        got, fitted = self.shown_got
        # the height and the marker first, what is shown and its ids after
        full = (self._scale_words(got) + " · " + got["said"]
                + (" · zoomed out to fit: at this scale it is larger than the usual view" if fitted else "")
                + (" · " + NO_HEAD if self.close_up and not got.get("head_found") else ""))
        words = got["look"].get("words")
        if words:                 # plain words on the line, the ids and the rest in its tooltip
            h = (got.get("height") or 0.0) * drawn_scale(got["look"].get("scale"))
            self._say(f"{words}, about {h:.1f} m tall", full)
        else:
            self._say(full)

    def _answered(self, got):
        """An answer to the newest question has been shown (core.graphic3d adds to it)."""

    def _scale_words(self, got):
        """How tall it is and what the faint marker beside it is, for the front of the line."""
        scale = drawn_scale(got["look"].get("scale"))
        h = got.get("height") or 0.0
        human = got.get("human") or 0.0
        if scale != 1:
            said = f"DefaultScale {scale:g}: about {h * scale:.2f} m tall ({h:.2f} m unscaled)"
        else:
            said = f"About {h:.2f} m tall"
        if human:
            return said + f"; the marker beside it is the human male Setup, {human:.2f} m"
        return said + (f"; {scale:g} times its own size, the marker beside it its own size"
                       if scale != 1 else "; the marker beside it is its own size")

    def _say(self, text, tip=None, wrap=False):
        """The line over the view: one line, cut where the pane is narrow (its tip has it whole); `wrap`, what
        is missing to show a look, goes on to the next line, since nothing else is there to read."""
        self.said_text = text
        self.said.setWordWrap(wrap)
        self.said.setText(text)
        self.said.setToolTip(tip or text)

    # ---- made when first shown -----------------------------------------------
    def _ensure_view(self):
        if self.view is None:
            self.view = self._gl_class()(self)
            self.view.close = self.close_up
            self.view.setMinimumSize(*self.least)    # the tab, not the view, sets the least size
            self.lay.takeAt(self.lay.count() - 1)   # the stretch: the view has the room
            self.lay.addWidget(self.view, 1)
        return self.view

    def _gl_class(self):
        return _look_gl()

    def showEvent(self, event):
        super().showEvent(event)
        self._ensure_view()
        if self.scene is None:
            self.view.hide()
        # asked again too when a template or mod file was saved since: the
        # Appearance editor's "Apply to weenie" rewrites the weenie's own
        # ClothingBase under the same id, and then shows this panel
        if (look_key(self.look) != self.key or not self.said_text or self.key is None
                or (self.look is not None and self._files() != self.stamp)):
            self.timer.stop()
            self._ask()

    def _place_changed(self, key):
        if not isValid(self):         # the tab was closed: its widget is gone, this object and the listener are not
            return
        if key == P.MOD:
            self.use_mod.setVisible(self.ROWS and bool(self.places.get(P.MOD)))
        if key in (P.DAT, P.HIGHDAT, P.MOD):
            self.key = None           # the same look looks different now
            if self.look is not None:
                self.timer.start()

    def release(self):
        """Free the GL objects (before the panel closes)."""
        if self.view is not None:
            self.view.release_gl()


_GL = []


def _look_gl():
    """The Look tab's view class, made on first use: OpenGL is imported only
    once a view is shown."""
    if _GL:
        return _GL[0]
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QVector3D, QVector4D

    from core.view3d import GLView, camera

    class LookGL(GLView):
        """core.view3d's view, drawing a Scene at its DefaultScale with a
        height marker beside it, framed at scale 1 (see the module docstring)."""
        MARKER = QColor(90, 210, 220, 150)    # faint cyan: no model colour, nor the background

        def __init__(self, parent=None):
            super().__init__(parent)
            self.box = None               # the Scene's (low, high), unscaled
            self.marker = 0.0             # the marker's height in metres
            self.fitted = False           # framed on the scaled model, not at scale 1
            self.head = None              # (low, high) a close-up frames, unscaled (look3d.head_box)
            self.close = False            # "Head close up": the head framed, not the whole look
            self.on_head = False          # the camera is where `frame_head` put it

        def base_frame(self):
            """(centre, radius, distance) of the scale-1 framing."""
            c = self.scene.centre if self.scene is not None else (0.0, 0.0, 0.0)
            r = self.scene.radius if self.scene is not None else 1.0
            return QVector3D(*c), r, r * FRAME * 2.8

        def fits(self, scale):
            """Whether the model at `scale` stays inside the scale-1 framing,
            seen from the angle shown now."""
            if self.box is None:
                return True
            c, r, d = self.base_frame()
            aspect = max(self.width(), 1) / max(self.height(), 1)
            proj, view = camera((c.x(), c.y(), c.z()), r, d, self.yaw, self.pitch, aspect)
            m = proj * view
            lo, hi = self.box
            for x in (lo[0], hi[0]):
                for y in (lo[1], hi[1]):
                    for z in (lo[2], hi[2]):
                        p = m.map(QVector4D(x * scale, y * scale, z * scale, 1.0))
                        if p.w() <= 0 or abs(p.x() / p.w()) > 0.98 or abs(p.y() / p.w()) > 0.98:
                            return False
            return True

        def frame(self, scale, fitted):
            """Put the camera on the scale-1 framing, or on the scaled model
            when `fitted`; the angle is left as it is."""
            c, r, d = self.base_frame()
            if fitted:
                c, r, d = c * scale, r * scale, d * scale
            self.centre, self.radius, self.distance = c, r, d
            self.pan = QVector3D(0, 0, 0)
            self.fitted = fitted
            self.on_head = False

        def frame_head(self, scale):
            """Put the camera on the head, as the whole look is framed: its sphere
            from FRAME * 2.8 of its radii; the angle is left as it is."""
            lo, hi = self.head
            c = QVector3D(*((a + b) / 2 for a, b in zip(lo, hi))) * scale
            r = max(math.dist(lo, hi) / 2, 0.01) * scale
            self.centre, self.radius, self.distance = c, r, r * FRAME * 2.8
            self.pan = QVector3D(0, 0, 0)
            self.on_head = True

        def set_close(self, on):
            """"Head close up" ticked or not: framed on the head, or on the whole look
            as an answer would frame it. Nothing else changes."""
            if bool(on) == self.close:
                return
            self.close = bool(on)
            if self.scene is None:
                return
            if self.close and self.head is not None:
                self.frame_head(self.model_scale)
            else:
                self.frame(self.model_scale, not self.fits(self.model_scale))
            self.update()

        def show_look(self, scene, got, new):
            """Show a look's Scene at its DefaultScale. Returns whether it is
            zoomed out to fit."""
            scale = drawn_scale(got["look"].get("scale"))
            self.box = got.get("box")
            self.marker = got.get("human") or (got.get("height") or 0.0)
            changed = scale != self.model_scale
            self.model_scale = scale
            self.head = got.get("head")
            self.set_scene(scene, keep_camera=True)
            if self.close and self.head is not None:
                # on the head for a new Setup, a new size, or a close-up not yet framed;
                # otherwise as left, as for the whole look
                if new or changed or not self.on_head:
                    self.frame_head(scale)
                self.update()
                return False
            fits = self.fits(scale)
            # reframed for a new Setup; when it comes to fit, or stops fitting;
            # and when a model framed whole changes size. Otherwise as left.
            if new or fits == self.fitted or (self.fitted and changed):
                self.frame(scale, not fits)
            self.update()
            return self.fitted

        def resizeEvent(self, event):
            super().resizeEvent(event)
            # whether it fits depends on the view's shape: decided again (not while on the head)
            if self.scene is not None and not self.on_head and self.fits(self.model_scale) == self.fitted:
                self.frame(self.model_scale, not self.fitted)

        def marker_ends(self):
            """Where the marker's foot and top land in the widget: beside the
            model on the viewer's right, on the ground (z 0)."""
            if self.box is None or self.marker <= 0:
                return None
            proj, view = self.matrices()
            right = QVector3D(view.row(0).x(), view.row(0).y(), view.row(0).z()).normalized()
            s = self.model_scale
            lo, hi = self.box
            mid = QVector3D((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0.0)
            half = math.dist(lo[:2], hi[:2]) / 2
            foot = mid + right * (half + 0.15 * max(self.marker / s, half))   # in the Scene's own space
            m = proj * view
            ends = []
            for z in (0.0, self.marker / s):
                p = m.map(QVector4D(foot.x(), foot.y(), z, 1.0))
                if p.w() <= 0:
                    return None
                ends.append(QPointF((p.x() / p.w() + 1) / 2 * self.width(),
                                    (1 - p.y() / p.w()) / 2 * self.height()))
            return ends

        def paintGL(self):
            super().paintGL()
            ends = self.marker_ends()
            if ends is None:
                return
            foot, top = ends
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(self.MARKER, 3, Qt.SolidLine, Qt.FlatCap))
            painter.drawLine(foot, top)
            for y in (foot, top):
                painter.drawLine(QPointF(y.x() - 6, y.y()), QPointF(y.x() + 6, y.y()))
            painter.end()

    _GL.append(LookGL)
    return LookGL
