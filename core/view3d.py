"""The 3D view: a QOpenGLWidget that draws a Scene the worker made.

**Only uploading happens here.** Meshes arrive as float32 bytes and pictures as
RGBA bytes, built and decoded on the worker; this turns them into GPU buffers
and textures and draws them. Nothing is read from the dat on this thread.

**Kept old on purpose:** GLSL 1.20 and plain attribute arrays, which every
desktop driver Qt can open runs - including the software renderer a machine
without a GPU driver falls back to. Nothing here needs more.

Pictures are uploaded row by row from the top, which is how the dat stores
them, so a UV's v of 0 is the picture's top row, as the client has it.

`GLView.model_scale` draws the Scene that many times its own size about its
origin (the Weenie panel's Look tab, for DefaultScale; 1 everywhere else).
`matrices()` carries it, so a ray, a pick, `point_at` and `screen_point` are
all in the Scene's own space, unscaled; the camera's centre, distance and pan
stay in the space drawn (a zoom scales its point; a drag moves by unit vectors).
`point_at` off the model is some point on the ray under the cursor; which one
does not matter to a zoom, which keeps that whole ray still.

**A view put into another window** (a tab popped out with its ▢, `shell/popout.py`): Qt makes the
view's context again there and calls `initializeGL` once more. What the old context held - the
scene's buffers and textures, the particle models - goes with it (`_context_going`, run as the old
context is let go, while it is still current), and the new context is given the scene shown and the
particle models again. Before this, the first frame in the new window bound the old context's
textures and the process died (step 10 of the window's rebuild, piece 3: the Appearance editor's tab
popped out).

`GLView.set_motion` moves parts without building anything again: a part's
mesh stays as uploaded and is drawn through a matrix of its own (the Appearance
editor playing a Setup's animation, core.dat.meshes.motion). Picking reads the
meshes as built, the pose they were built in.

**Particles** (`Sparks`) are drawn after the model, from what
core.dat.particles yields each step: `GLView.set_particle_models` uploads each
particle model the worker prepared (core.dat.particles.kit: its picture through
the same `Drawer._texture` as any surface, its mesh as bytes), and
`GLView.set_particles` takes the live particles and repaints. As ACViewer draws
them (ParticleViewer.cs:147-253): a model whose sort centre is near 0 is a
square facing the camera, its first surface's picture, `half` * scale each way
from the particle; any other is its mesh, scaled, turned and moved to the
particle; no light on either ("NoShading"); the picture's alpha times 1 -
translucency is how much shows; an Additive first surface adds its colour, any
other blends by alpha. the squares face the camera's own
plane (ACViewer turns each to the line from the eye to it, texture.fx:396-402,
which differs only towards the edges of the view); depth is tested but not
written, so particles hide behind the model and never hide each other; as with
see-through surfaces, only colour blends, so nothing behind the widget shows
through. The sprites of a frame go up in one buffer, one draw call per model;
a mesh particle is a draw call per surface. A mesh particle's constant alpha is
set with `glVertexAttrib1f` on the context's functions (attribute 2 has no array
on then), never with QOpenGLShaderProgram.setAttributeValue, whose overload
PySide6 6.12 could not choose for (2, 1.0) and which raised every frame there.
A failure in the particle pass puts the GL state back (`Sparks._restore`), leaves
the model drawn, stops the particles until the effect ends (`GLView.trouble` says
so once) and is never raised out of paintGL.

**Something beside the model, for size** (`GLView.set_beside`; the Appearance editor's "Show a
player for size", the decision 1, Dec 14): a second Scene drawn after the model by a Drawer of its own,
moved to stand beside it (`beside_offset`): origins on the same ground plane (z) and in the same
line (y), unturned, so it faces the way the model faces, to the model's side (+x) with a gap
worked out from the two boxes (`Scene.box`). It is never picked, moved by an animation or
tinted, and the camera, when framed (`set_scene`, `frame`), takes it in too (`take_in`). It is
drawn in the Scene's own space: for a view whose `model_scale` is 1, as the Appearance editor's
are. A model swapped keeps the camera but places it again, from the model's new box.

Controls: drag to turn, right-drag or middle-drag to move, wheel to zoom, click
a part to pick it. The wheel zooms towards the point under the cursor: the part
there if there is one, else the point on the plane through the centre of view,
facing the camera. The camera is scaled about that point, which keeps it under
the cursor.
"""
import math
import struct
import weakref

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import (QImage, QMatrix4x4, QOffscreenSurface, QOpenGLContext,
                           QQuaternion, QVector3D, QVector4D)
from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLFramebufferObject,
                              QOpenGLFramebufferObjectFormat, QOpenGLShader,
                              QOpenGLShaderProgram, QOpenGLTexture)
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from core.dat import meshes

GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT = 0x4000, 0x0100
GL_DEPTH_TEST, GL_TRIANGLES, GL_FLOAT = 0x0B71, 0x0004, 0x1406
GL_BLEND, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA = 0x0BE2, 0x0302, 0x0303
GL_ZERO, GL_ONE = 0, 1
GL_LESS, GL_LEQUAL = 0x0201, 0x0203
GL_TEXTURE_2D, GL_ARRAY_BUFFER = 0x0DE1, 0x8892

VERTEX = """#version 120
attribute vec3 pos;
attribute vec3 nrm;
attribute vec2 uv;
uniform mat4 mvp;
varying vec2 v_uv;
varying float v_light;
void main() {
    gl_Position = mvp * vec4(pos, 1.0);
    v_uv = uv;
    vec3 l = normalize(vec3(0.4, -0.6, 0.7));
    v_light = 0.45 + 0.55 * abs(dot(normalize(nrm), l));
}
"""
FRAGMENT = """#version 120
uniform sampler2D tex;
uniform float use_tex;
uniform vec4 colour;
uniform vec4 tint;
uniform float opacity;
varying vec2 v_uv;
varying float v_light;
void main() {
    vec4 c = use_tex > 0.5 ? texture2D(tex, v_uv) : colour;
    if (c.a < 0.1) discard;
    gl_FragColor = vec4(mix(c.rgb * v_light, tint.rgb, tint.a), opacity);
}
"""
STRIDE = meshes.FLOATS_PER_VERTEX * 4

# Particles: no light (ACViewer's "TexturedNoShading..." and "PointSprite"
# techniques, Content/texture.fx:351-460); how much shows is the picture's
# alpha times the particle's (1 - translucency)
SPARK_VERTEX = """#version 120
attribute vec3 pos;
attribute vec2 uv;
attribute float alpha;
uniform mat4 mvp;
varying vec2 v_uv;
varying float v_alpha;
void main() {
    gl_Position = mvp * vec4(pos, 1.0);
    v_uv = uv;
    v_alpha = alpha;
}
"""
SPARK_FRAGMENT = """#version 120
uniform sampler2D tex;
uniform float use_tex;
uniform vec4 colour;
uniform float opacity;
varying vec2 v_uv;
varying float v_alpha;
void main() {
    vec4 c = use_tex > 0.5 ? texture2D(tex, v_uv) : colour;
    float a = c.a * v_alpha * opacity;
    if (a <= 0.0) discard;
    gl_FragColor = vec4(c.rgb, a);
}
"""
SPARK_FLOATS = 6                  # x y z, u v, alpha
# a square's two triangles: (side, up, u, v), v = 0 the picture's top row
_CORNERS = ((-1, -1, 0.0, 1.0), (1, -1, 1.0, 1.0), (1, 1, 1.0, 0.0),
            (-1, -1, 0.0, 1.0), (1, 1, 1.0, 0.0), (-1, 1, 0.0, 0.0))


class Drawer:
    """The GL side of drawing a Scene: one shader program, a buffer per batch,
    a texture per look. The view uses one, and so does the thumbnailer; each
    must be used with its own context current."""

    def __init__(self):
        self.program = None
        self.loc = {}
        self.buffers = []            # (part index, look key, QOpenGLBuffer, count)
        self.textures = {}           # look key -> QOpenGLTexture or (r, g, b, a)
        self.opacity = {}            # look key -> 0-1, for the ones below 1

    def build(self, parent=None):
        """Compile the shaders. Returns (ok, what was said)."""
        p = QOpenGLShaderProgram(parent)
        ok = (p.addShaderFromSourceCode(QOpenGLShader.Vertex, VERTEX)
              and p.addShaderFromSourceCode(QOpenGLShader.Fragment, FRAGMENT))
        p.bindAttributeLocation("pos", 0)
        p.bindAttributeLocation("nrm", 1)
        p.bindAttributeLocation("uv", 2)
        ok = ok and p.link()
        self.program = p if ok else None
        self.loc = {n: p.uniformLocation(n) for n in ("mvp", "tex", "use_tex", "colour", "tint", "opacity")}
        return ok, p.log()

    def clear(self):
        for _i, _k, buf, _n in self.buffers:
            buf.destroy()
        for t in self.textures.values():
            if isinstance(t, QOpenGLTexture):
                t.destroy()
        self.buffers, self.textures, self.opacity = [], {}, {}

    def upload(self, scene):
        self.clear()
        for part, key, data, count in scene.batches:
            buf = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
            buf.create()
            buf.bind()
            buf.allocate(data, len(data))
            buf.release()
            self.buffers.append((part, key, buf, count))
        for key, look in scene.looks.items():
            self.textures[key] = self._texture(look)
            if look.opacity < 1.0:
                self.opacity[key] = look.opacity
        # see-through surfaces last, so what is behind them is already drawn
        self.buffers.sort(key=lambda b: b[1] in self.opacity)

    @staticmethod
    def _texture(look):
        img = None
        if look.jpeg:
            img = QImage.fromData(look.jpeg)
            if img.isNull():
                return (255, 0, 255, 255)
            img = img.convertToFormat(QImage.Format_RGBA8888)
            w, h, data = img.width(), img.height(), bytes(img.constBits())
        elif look.rgba is not None and look.width and look.height:
            w, h, data = look.width, look.height, look.rgba
        else:
            return look.colour or (255, 0, 255, 255)
        t = QOpenGLTexture(QOpenGLTexture.Target2D)
        t.setFormat(QOpenGLTexture.RGBA8_UNorm)
        t.setSize(w, h)
        t.allocateStorage(QOpenGLTexture.RGBA, QOpenGLTexture.UInt8)
        t.setData(QOpenGLTexture.RGBA, QOpenGLTexture.UInt8, data)
        t.setMinificationFilter(QOpenGLTexture.Linear)
        t.setMagnificationFilter(QOpenGLTexture.Linear)
        t.setWrapMode(QOpenGLTexture.Repeat)
        return t

    def draw(self, f, mvp, selected=None, highlight=False, background=(0.16, 0.17, 0.19, 1.0),
             motion=None, clear=True, translucency=0.0):
        """`motion`: {part index: QMatrix4x4} moving those parts, or None. `clear` False draws
        over what is there (what stands beside the model, `GLView.set_beside`). `translucency`
        (0 opaque to 1 not drawn, the weenie's PropertyFloat 76 as ACE sends it) fades the whole
        model: drawn first into the depth buffer alone, then in colour where it is nearest, blended
        at 1 - translucency of each surface's own opacity (`GLView.set_translucency`)."""
        # the state this draws with, set every frame: Qt hands a QOpenGLWidget's frame over
        # with blending already on (seen in the linked VM, Dec 1), and whatever blend or
        # depth mask was used last - here, by the particle pass, or by Qt - would otherwise
        # carry into the next model (a tester's note 2: models drawn see-through after a
        # see-through texture, then another model). The depth mask also decides whether
        # the clear below empties the depth buffer.
        f.glDisable(GL_BLEND)
        f.glDepthMask(True)
        f.glClearColor(*background)
        if clear:
            f.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        if self.program is None or not self.buffers:
            return
        fade = min(1.0, max(0.0, 1.0 - translucency))
        if fade <= 0.0:
            return                   # 1 is not drawn at all (ACE's PhysicsPart.SetTranslucency: NoDraw)
        f.glEnable(GL_DEPTH_TEST)
        p = self.program
        p.bind()
        try:
            if fade < 1.0:
                self._depth_only(f, p, mvp, motion)
            self._colour(f, p, mvp, selected, highlight, motion, fade)
        finally:
            f.glColorMask(True, True, True, True)
            f.glDepthFunc(GL_LESS)
            f.glDepthMask(True)
            f.glDisable(GL_BLEND)
            p.release()

    def _depth_only(self, f, p, mvp, motion):
        """The faded model's first pass: its nearest surfaces into the depth buffer, no colour, so the
        colour pass blends only those and the model's own far side and inner parts stay hidden, as one
        faded object rather than a muddle of every face."""
        f.glColorMask(False, False, False, False)
        loc = self.loc
        p.setUniformValue1i(loc["tex"], 0)
        p.setUniformValue1f(loc["opacity"], 1.0)
        p.setUniformValue(loc["tint"], QVector4D(0.0, 0.0, 0.0, 0.0))
        moved = False
        for part, key, buf, count in self.buffers:
            if key in self.opacity:
                continue                   # see-through of its own: hides nothing behind it, as when solid
            look = self.textures.get(key, (255, 0, 255, 255))
            self._bind_look(p, look)       # a picture's clear texels are discarded here as in colour
            m = motion.get(part) if motion else None
            if m is not moved:
                p.setUniformValue(loc["mvp"], mvp * m if m is not None else mvp)
                moved = m
            self._draw_buffer(f, p, buf, count)
            if isinstance(look, QOpenGLTexture):
                look.release()
        f.glColorMask(True, True, True, True)

    def _bind_look(self, p, look):
        loc = self.loc
        if isinstance(look, QOpenGLTexture):
            look.bind(0)
            p.setUniformValue1f(loc["use_tex"], 1.0)
        else:
            p.setUniformValue1f(loc["use_tex"], 0.0)
            p.setUniformValue(loc["colour"], QVector4D(*(c / 255 for c in look)))

    @staticmethod
    def _draw_buffer(f, p, buf, count):
        buf.bind()
        p.enableAttributeArray(0)
        p.enableAttributeArray(1)
        p.enableAttributeArray(2)
        p.setAttributeBuffer(0, GL_FLOAT, 0, 3, STRIDE)
        p.setAttributeBuffer(1, GL_FLOAT, 12, 3, STRIDE)
        p.setAttributeBuffer(2, GL_FLOAT, 24, 2, STRIDE)
        f.glDrawArrays(GL_TRIANGLES, 0, count)
        buf.release()

    def _colour(self, f, p, mvp, selected, highlight, motion, fade):
        loc = self.loc
        p.setUniformValue(loc["mvp"], mvp)
        moved = None
        p.setUniformValue1i(loc["tex"], 0)
        blending = False
        if fade < 1.0:
            # the depth pass laid the nearest surfaces: colour only where a fragment is that one
            f.glDepthFunc(GL_LEQUAL)
        for part, key, buf, count in self.buffers:
            alpha = self.opacity.get(key, 1.0) * fade
            if alpha < 1.0 and not blending:
                blending = True
                f.glEnable(GL_BLEND)
                # colour blends; the picture stays opaque, so nothing behind
                # the widget shows through
                f.glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ZERO, GL_ONE)
                f.glDepthMask(False)
            p.setUniformValue1f(loc["opacity"], alpha)
            look = self.textures.get(key, (255, 0, 255, 255))
            self._bind_look(p, look)
            m = motion.get(part) if motion else None
            if m is not moved:
                p.setUniformValue(loc["mvp"], mvp * m if m is not None else mvp)
                moved = m
            sel = highlight and selected is not None and part == selected
            p.setUniformValue(loc["tint"], QVector4D(1.0, 0.75, 0.2, 0.35 if sel else 0.0))
            self._draw_buffer(f, p, buf, count)
            if isinstance(look, QOpenGLTexture):
                look.release()
        # `draw` puts back blending, the depth mask and the depth test after this, whether it
        # ended or raised: blending left on carried into the next frame and every model after,
        # until a particle pass turned it off (a tester's note 2, models drawn see-through
        # after a helm, on and off)


class Sparks:
    """The GL side of drawing particles: one shader program, each particle
    model's picture or mesh, and one buffer the frame's sprites are written
    into. Used with the view's context current."""

    def __init__(self):
        self.program = None
        self.loc = {}
        self.models = {}             # model id -> (Model, texture or colour, [(buf, count, texture or colour)])
        self.buffer = None
        self.drawn = 0               # particles drawn in the last frame

    def build(self, parent=None):
        p = QOpenGLShaderProgram(parent)
        ok = (p.addShaderFromSourceCode(QOpenGLShader.Vertex, SPARK_VERTEX)
              and p.addShaderFromSourceCode(QOpenGLShader.Fragment, SPARK_FRAGMENT))
        p.bindAttributeLocation("pos", 0)
        p.bindAttributeLocation("uv", 1)
        p.bindAttributeLocation("alpha", 2)
        ok = ok and p.link()
        self.program = p if ok else None
        self.loc = {n: p.uniformLocation(n) for n in ("mvp", "tex", "use_tex", "colour", "opacity")}
        return ok

    def clear(self):
        for _m, look, batches in self.models.values():
            for t in [look] + [b[2] for b in batches]:
                if isinstance(t, QOpenGLTexture):
                    t.destroy()
            for buf, _n, _t in batches:
                buf.destroy()
        self.models = {}
        if self.buffer is not None:
            self.buffer.destroy()
            self.buffer = None

    def upload(self, kit):
        """Particle models (core.dat.particles.Model) by id, added to those held."""
        for mid, m in kit.items():
            if mid in self.models:
                continue
            look = Drawer._texture(m.look) if m.look is not None else None
            batches = []
            for sid, data, count in m.batches:
                buf = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
                buf.create()
                buf.bind()
                buf.allocate(data, len(data))
                buf.release()
                batches.append((buf, count, Drawer._texture(m.looks[sid])))
            self.models[mid] = (m, look, batches)

    def _look(self, f, look):
        p, loc = self.program, self.loc
        if isinstance(look, QOpenGLTexture):
            look.bind(0)
            p.setUniformValue1f(loc["use_tex"], 1.0)
        else:
            p.setUniformValue1f(loc["use_tex"], 0.0)
            p.setUniformValue(loc["colour"], QVector4D(*(c / 255 for c in (look or (255, 0, 255, 255)))))

    def _blend(self, f, additive):
        if additive:
            f.glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE, GL_ZERO, GL_ONE)
        else:
            f.glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ZERO, GL_ONE)

    def draw(self, f, mvp, view, particles):
        """`particles`: (model id, (x, y, z), rotation, scale, translucency), as
        core.dat.particles.Effects.drawn gives them; `view` the camera's view
        matrix, whose first two rows are its right and up.

        Whatever goes wrong inside, the GL state this pass changed (blend, the
        depth mask, the program, the buffer, the picture and the attribute
        arrays) is put back before the error goes on to the caller, so the frame
        the model was drawn in is left as it was."""
        self.drawn = 0
        if self.program is None or not particles:
            return
        try:
            self._draw(f, mvp, view, particles)
        finally:
            self._restore(f)

    def _restore(self, f):
        """Put back what `_draw` may have changed, step by step: one that fails
        (the cause of the error being handled, perhaps) does not stop the rest."""
        steps = [lambda: f.glDepthMask(True), lambda: f.glDisable(GL_BLEND)]
        steps += [lambda i=i: f.glDisableVertexAttribArray(i) for i in range(3)]
        steps += [lambda: f.glBindBuffer(GL_ARRAY_BUFFER, 0),
                  lambda: f.glBindTexture(GL_TEXTURE_2D, 0),
                  lambda: self.program.release()]
        for step in steps:
            try:
                step()
            except Exception:
                pass

    def _draw(self, f, mvp, view, particles):
        right = QVector3D(view.row(0).x(), view.row(0).y(), view.row(0).z()).normalized()
        up = QVector3D(view.row(1).x(), view.row(1).y(), view.row(1).z()).normalized()
        rx, ry, rz = right.x(), right.y(), right.z()
        ux, uy, uz = up.x(), up.y(), up.z()
        sprites, meshes_ = {}, []
        for item in particles:
            got = self.models.get(item[0])
            if got is None:
                continue
            if got[0].sprite:
                sprites.setdefault(item[0], []).append(item)
            else:
                meshes_.append((got, item))
        floats, runs = [], []
        for mid, items in sprites.items():
            half = self.models[mid][0].half
            first = len(floats) // SPARK_FLOATS
            for _mid, (x, y, z), _rot, scale, trans in items:
                h = half * scale
                alpha = min(1.0, max(0.0, 1.0 - trans))
                for sx, sy, u, v in _CORNERS:
                    floats += (x + (sx * rx + sy * ux) * h, y + (sx * ry + sy * uy) * h,
                               z + (sx * rz + sy * uz) * h, u, v, alpha)
            runs.append((mid, first, len(floats) // SPARK_FLOATS - first))
        p = self.program
        f.glEnable(GL_DEPTH_TEST)
        f.glEnable(GL_BLEND)
        f.glDepthMask(False)
        p.bind()
        p.setUniformValue1i(self.loc["tex"], 0)
        p.setUniformValue(self.loc["mvp"], mvp)
        p.setUniformValue1f(self.loc["opacity"], 1.0)
        if runs:
            data = struct.pack(f"<{len(floats)}f", *floats)
            if self.buffer is None:
                self.buffer = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
                self.buffer.setUsagePattern(QOpenGLBuffer.DynamicDraw)
                self.buffer.create()
            self.buffer.bind()
            self.buffer.allocate(data, len(data))
            p.enableAttributeArray(0)
            p.enableAttributeArray(1)
            p.enableAttributeArray(2)
            stride = SPARK_FLOATS * 4
            p.setAttributeBuffer(0, GL_FLOAT, 0, 3, stride)
            p.setAttributeBuffer(1, GL_FLOAT, 12, 2, stride)
            p.setAttributeBuffer(2, GL_FLOAT, 20, 1, stride)
            for mid, first, count in runs:
                m, look, _b = self.models[mid]
                self._blend(f, m.additive)
                self._look(f, look)
                f.glDrawArrays(GL_TRIANGLES, first, count)
                if isinstance(look, QOpenGLTexture):
                    look.release()
            p.disableAttributeArray(2)
            self.buffer.release()
            self.drawn += sum(len(v) for v in sprites.values())
        for (m, _look, batches), (_mid, (x, y, z), (qw, qx, qy, qz), scale, trans) in meshes_:
            place = QMatrix4x4()
            place.translate(float(x), float(y), float(z))
            place.rotate(QQuaternion(float(qw), float(qx), float(qy), float(qz)))
            place.scale(float(scale))
            p.setUniformValue(self.loc["mvp"], mvp * place)
            p.setUniformValue1f(self.loc["opacity"], min(1.0, max(0.0, 1.0 - trans)))
            # a constant alpha for the mesh: attribute 2 must have no array on (the
            # model's own pass leaves one on), or the constant is ignored
            f.glDisableVertexAttribArray(2)
            f.glVertexAttrib1f(2, 1.0)
            self._blend(f, m.additive)
            for buf, count, look in batches:
                self._look(f, look)
                buf.bind()
                p.enableAttributeArray(0)
                p.enableAttributeArray(1)
                p.setAttributeBuffer(0, GL_FLOAT, 0, 3, STRIDE)
                p.setAttributeBuffer(1, GL_FLOAT, 24, 2, STRIDE)
                f.glDrawArrays(GL_TRIANGLES, 0, count)
                buf.release()
                if isinstance(look, QOpenGLTexture):
                    look.release()
            self.drawn += 1
        f.glDepthMask(True)
        f.glDisable(GL_BLEND)
        p.release()


BESIDE_GAP = 0.1                 # of the taller of the two, between them; never under BESIDE_LEAST
BESIDE_LEAST = 0.2               # metres


def _box(scene):
    """(low, high) corners of a Scene: its `box`, or the cube round its sphere when it has none."""
    box = getattr(scene, "box", None)
    if box is not None:
        return box
    (cx, cy, cz), r = scene.centre, scene.radius
    return (cx - r, cy - r, cz - r), (cx + r, cy + r, cz + r)


def beside_offset(model_box, other_box):
    """Where to move what stands beside the model (its origin's offset, x y z): to the model's
    +x side, the gap between them a share of the taller one (`BESIDE_GAP`, at least
    `BESIDE_LEAST`); y and z 0, so both origins stand on the same ground and line."""
    (mlo, mhi), (olo, ohi) = model_box, other_box
    tall = max(mhi[2] - mlo[2], ohi[2] - olo[2])
    gap = max(BESIDE_LEAST, BESIDE_GAP * tall)
    return (mhi[0] + gap - olo[0], 0.0, 0.0)


def take_in(centre, radius, other_centre, other_radius):
    """The smallest sphere round two spheres: (centre, radius)."""
    d = math.dist(centre, other_centre)
    if d + other_radius <= radius:
        return tuple(centre), radius
    if d + radius <= other_radius:
        return tuple(other_centre), other_radius
    r = (d + radius + other_radius) / 2
    t = (r - radius) / d
    return tuple(c + (o - c) * t for c, o in zip(centre, other_centre)), r


def camera(centre, radius, distance, yaw, pitch, aspect, pan=(0.0, 0.0, 0.0)):
    """(projection, view) looking at a point from yaw and pitch, Z up."""
    proj = QMatrix4x4()
    proj.perspective(35.0, aspect, max(radius * 0.01, 1e-3), radius * 100 + distance)
    target = QVector3D(*centre) + QVector3D(*pan)
    eye = target + QVector3D(math.cos(pitch) * math.cos(yaw),
                             math.cos(pitch) * math.sin(yaw),
                             math.sin(pitch)) * distance
    view = QMatrix4x4()
    view.lookAt(eye, target, QVector3D(0, 0, 1))
    return proj, view


class Thumbnailer:
    """Small pictures of Scenes, drawn off screen in a context of its own, on
    the GUI thread (the only thread that may use GL here). The worker builds
    the Scene; this only uploads, draws one frame and reads it back."""

    def __init__(self, size=96):
        self.size = size
        self.ctx = self.surface = self.fbo = None
        self.drawer = Drawer()
        self.ok = None

    def _ready(self):
        if self.ok is not None:
            return self.ok
        self.ctx = QOpenGLContext()
        self.ok = self.ctx.create()
        if self.ok:
            self.surface = QOffscreenSurface()
            self.surface.setFormat(self.ctx.format())
            self.surface.create()
            self.ok = self.ctx.makeCurrent(self.surface)
        if self.ok:
            fmt = QOpenGLFramebufferObjectFormat()
            fmt.setAttachment(QOpenGLFramebufferObject.CombinedDepthStencil)
            self.fbo = QOpenGLFramebufferObject(self.size, self.size, fmt)
            self.ok, _log = self.drawer.build()
            self.ctx.doneCurrent()
        return self.ok

    def render(self, scene):
        """A QImage of the Scene from the view's starting angle, or None."""
        if not self._ready():
            return None
        self.ctx.makeCurrent(self.surface)
        self.fbo.bind()
        f = self.ctx.functions()
        f.glViewport(0, 0, self.size, self.size)
        self.drawer.upload(scene)
        proj, view = camera(scene.centre, scene.radius, scene.radius * 2.8,
                            math.radians(200), math.radians(15), 1.0)
        self.drawer.draw(f, proj * view)
        img = self.fbo.toImage()
        self.drawer.clear()
        self.fbo.release()
        self.ctx.doneCurrent()
        return img

    def close(self):
        if self.ctx is not None and self.ok:
            self.ctx.makeCurrent(self.surface)
            self.drawer.clear()
            self.fbo = None
            self.ctx.doneCurrent()
        self.ok = None


class GLView(QOpenGLWidget):
    picked = Signal(object)          # a part index, or None
    ready = Signal(bool, str)        # whether GL works here, and what it is
    trouble = Signal(str)            # the particle pass failed: said once, in words, until the effect ends

    # How far off the camera stands, in radii of what it frames. 2.8 leaves a tall
    # model's head and feet outside the picture (the 35 degree view holds a sphere
    # from 3.33 radii off); the Appearance editor sets `FITTING` on its views.
    reach = 2.8
    FITTING = 1.05 / math.sin(math.radians(17.5))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(240, 200)
        self.drawer = Drawer()
        self.scene = None
        self.pending = None
        self.selected = None
        self.highlight = True
        self.yaw, self.pitch, self.distance = math.radians(200), math.radians(15), 3.0
        self.centre = QVector3D(0, 0, 0)
        self.radius = 1.0
        self.model_scale = 1.0       # the Scene drawn this many times its size, about its origin
        self.motion = None           # {part index: QMatrix4x4} moving parts as drawn, or None
        self.sparks = Sparks()
        self.particles = []          # what core.dat.particles.Effects.drawn gave, drawn after the model
        self.pending_kit = {}        # particle models sent before GL started
        self.sparks_stopped = False  # the particle pass failed: not run again until the effect ends
        self.pan = QVector3D(0, 0, 0)
        self.press = None
        self.moved = False
        self.gl_ok = False
        self.gl_said = ""
        self.released = False        # `release_gl` called: nothing is uploaded after it
        self.beside = None           # a Scene drawn beside the model, for size (`set_beside`), or None
        self.beside_at = (0.0, 0.0, 0.0)   # where its origin is moved to (`beside_offset`)
        self.beside_drawer = Drawer()
        self.beside_pending = False  # set before GL started: uploaded in initializeGL
        self.translucency = 0.0      # the model faded, 0 opaque to 1 not drawn (`set_translucency`)

    # ---- GL ------------------------------------------------------------------
    def initializeGL(self):
        kept = getattr(self, "_kept", None)
        if kept is not None and kept.get("gone"):      # a context made again: the view in another window
            self.pending_kit = {**kept.get("kit", {}), **self.pending_kit}
            if self.pending is None and self.scene is not None:
                self.pending = self.scene
            self.beside_pending = self.beside is not None
        self._kept = kept = {}
        ctx = self.context()
        # weakly: the connection, let go inside Qt's own destructors, must not be what ends them
        ctx.aboutToBeDestroyed.connect(
            lambda c=ctx, d=weakref.ref(self.drawer), s=weakref.ref(self.sparks), k=kept,
            b=weakref.ref(self.beside_drawer): _context_going(c, d(), s(), k, b()),
            Qt.DirectConnection)
        ok, log = self.drawer.build(self)
        ok = self.beside_drawer.build(self)[0] and ok
        ok = self.sparks.build(self) and ok
        fmt = self.context().format()
        self.gl_ok = ok
        self.gl_said = (f"OpenGL {fmt.majorVersion()}.{fmt.minorVersion()}"
                        if ok else f"the shaders would not build: {log}")
        self.ready.emit(self.gl_ok, self.gl_said)
        if self.pending is not None:
            scene, self.pending = self.pending, None
            self.drawer.upload(scene)
        if self.beside_pending and self.beside is not None:
            self.beside_drawer.upload(self.beside)
        self.beside_pending = False
        if self.pending_kit:
            kit, self.pending_kit = self.pending_kit, {}
            self.sparks.upload(kit)

    def set_scene(self, scene, keep_camera=False):
        """Show a Scene. The camera is reframed unless `keep_camera`; what stands beside it
        (`set_beside`) is placed again from its box either way."""
        self._place_beside(scene)
        if not keep_camera:
            centre, self.radius = self._taking_in(scene.centre, scene.radius)
            self.centre = QVector3D(*centre)
            self.distance = self.radius * self.reach
            self.pan = QVector3D(0, 0, 0)
        self.scene = scene
        if self.released:
            return
        if self.context() is None or not self.isValid():
            self.pending = scene
            return
        self.makeCurrent()
        self.drawer.upload(scene)
        self.doneCurrent()
        self.update()

    def _place_beside(self, scene):
        if self.beside is not None and scene is not None:
            self.beside_at = beside_offset(_box(scene), _box(self.beside))
        else:
            self.beside_at = (0.0, 0.0, 0.0)

    def _taking_in(self, centre, radius):
        """(centre, radius) to frame: the sphere given, with what stands beside the model in it too."""
        if self.beside is None:
            return tuple(centre), radius
        b = self.beside
        return take_in(centre, radius, tuple(c + o for c, o in zip(b.centre, self.beside_at)), b.radius)

    def set_beside(self, scene):
        """Draw a Scene beside the model, for size, or None for nothing: placed by `beside_offset`,
        never picked or moved, and the camera framed again on the model shown with it in too."""
        self.beside = scene
        self._place_beside(self.scene)
        if self.released:
            return
        if self.context() is None or not self.isValid():
            self.beside_pending = scene is not None
        else:
            self.makeCurrent()
            if scene is None:
                self.beside_drawer.clear()
            else:
                self.beside_drawer.upload(scene)
            self.doneCurrent()
        if self.scene is not None:
            self.frame(self.scene.centre, self.scene.radius)
        self.update()

    def frame(self, centre, radius):
        """Frame a sphere as `set_scene` frames a Scene: look at its centre from
        `reach` radii, nothing panned, with what stands beside the model in it too
        (`set_beside`). The near and far planes follow the radius
        (`camera`). Yaw and pitch are left as they are."""
        centre, radius = self._taking_in(centre, radius)
        self.centre = QVector3D(*centre)
        self.radius = radius
        self.distance = radius * self.reach
        self.pan = QVector3D(0, 0, 0)
        self.update()

    def framing(self):
        """(centre, radius, distance, pan) as plain numbers, to tell later whether
        the camera is still where `frame` or `set_scene` put it."""
        c, p = self.centre, self.pan
        return ((c.x(), c.y(), c.z()), self.radius, self.distance, (p.x(), p.y(), p.z()))

    def set_framing(self, framing):
        """Put the camera back where `framing()` found it (File ▸ Reload from disk
        keeps the camera where it was)."""
        centre, self.radius, self.distance, pan = framing
        self.centre, self.pan = QVector3D(*centre), QVector3D(*pan)
        self.update()

    def matrices(self):
        """(projection, view) for the camera now."""
        aspect = max(self.width(), 1) / max(self.height(), 1)
        c, p = self.centre, self.pan
        proj, view = camera((c.x(), c.y(), c.z()), self.radius, self.distance, self.yaw,
                            self.pitch, aspect, (p.x(), p.y(), p.z()))
        if self.model_scale != 1.0:
            view.scale(self.model_scale)
        return proj, view

    def set_translucency(self, value):
        """Draw the model faded: 0 opaque to 1 not drawn (PropertyFloat 76 Translucency, as ACE
        sends it), clamped to that. What stands beside it and the particles are not faded."""
        value = min(1.0, max(0.0, float(value)))
        if value != self.translucency:
            self.translucency = value
            self.update()

    def paintGL(self):
        proj, view = self.matrices()
        f = self.context().functions()
        beside = self.beside is not None and self.scene is not None
        if beside:
            moved = QMatrix4x4()
            moved.translate(*self.beside_at)
        if beside and self.translucency > 0.0:
            # a faded model blends over what is drawn already: the body beside it goes first
            self.beside_drawer.draw(f, proj * view * moved)
            self.drawer.draw(f, proj * view, self.selected, self.highlight, motion=self.motion,
                             clear=False, translucency=self.translucency)
        else:
            self.drawer.draw(f, proj * view, self.selected, self.highlight, motion=self.motion,
                             translucency=self.translucency)
            if beside:
                self.beside_drawer.draw(f, proj * view * moved, clear=False)
        if self.sparks_stopped:
            return
        try:
            self.sparks.draw(f, proj * view, view, self.particles)
        except Exception as e:
            # The model is drawn already and `Sparks.draw` put the GL state back:
            # stop the particles for this effect and say so once, not every frame
            self.sparks_stopped = True
            self.sparks.drawn = 0
            why = (str(e) or type(e).__name__).strip().splitlines()[0][:200]
            self.trouble.emit(f"This effect could not be drawn: {why}")

    def set_particle_models(self, kit, replace=False):
        """Upload particle models (core.dat.particles.kit): added to those held, or
        in place of them all when `replace`."""
        if self.released:
            return
        if self.context() is None or not self.isValid():
            self.pending_kit = dict(kit) if replace else {**self.pending_kit, **kit}
            return
        self.makeCurrent()
        if replace:
            self.sparks.clear()
        self.sparks.upload(kit)
        self.doneCurrent()

    def set_particles(self, particles):
        """Draw these particles from the next frame on ([] for none)."""
        self.particles = particles or []
        if not self.particles:
            self.sparks_stopped = False      # the effect has ended: the next one is tried afresh
        self.update()

    # ---- picking and the camera ----------------------------------------------
    def ray(self, x, y):
        """(origin, direction) in the model's space through a widget point."""
        proj, view = self.matrices()
        inv, ok = (proj * view).inverted()
        if not ok:
            return None
        nx = 2.0 * x / max(self.width(), 1) - 1.0
        ny = 1.0 - 2.0 * y / max(self.height(), 1)
        near = inv.map(QVector4D(nx, ny, -1.0, 1.0))
        far = inv.map(QVector4D(nx, ny, 1.0, 1.0))
        a = near.toVector3DAffine()
        b = far.toVector3DAffine()
        d = (b - a).normalized()
        return (a.x(), a.y(), a.z()), (d.x(), d.y(), d.z())

    def _parts(self):
        parts = []
        for index, _gfx, _surfs, triangles in self.scene.parts:
            m = meshes.PartMesh(index, 0)
            m.triangles = triangles
            parts.append(m)
        return parts

    def pick_at(self, x, y):
        if self.scene is None:
            return None
        got = self.ray(x, y)
        if got is None:
            return None
        return meshes.pick(self._parts(), *got)

    def point_at(self, x, y):
        """The point under a widget position: on a part, else on the plane
        through the centre of view facing the camera; None if neither."""
        got = self.ray(x, y)
        if got is None:
            return None
        (ox, oy, oz), (dx, dy, dz) = got
        o, d = QVector3D(ox, oy, oz), QVector3D(dx, dy, dz)
        if self.scene is not None:
            _index, dist = meshes.hit(self._parts(), (ox, oy, oz), (dx, dy, dz))
            if dist is not None:
                return o + d * dist
        target = self.centre + self.pan
        _proj, view = self.matrices()
        normal = QVector3D(view.row(2).x(), view.row(2).y(), view.row(2).z())
        along = QVector3D.dotProduct(d, normal)
        if abs(along) < 1e-9:
            return None
        return o + d * (QVector3D.dotProduct(target - o, normal) / along)

    def zoom_at(self, x, y, steps):
        """Zoom by wheel steps towards the point under (x, y)."""
        new = max(self.radius * 0.1, self.distance * (0.85 ** steps))
        p = self.point_at(x, y)
        if p is not None:
            p = p * self.model_scale           # in the Scene's own space: where it is drawn
            f = new / self.distance
            target = self.centre + self.pan
            self.pan = p + (target - p) * f - self.centre
        self.distance = new
        self.update()

    def mousePressEvent(self, e):
        self.press = (e.position().toPoint(), e.button())
        self.moved = False

    def mouseMoveEvent(self, e):
        if self.press is None:
            return
        pt = e.position().toPoint()
        last, button = self.press
        dx, dy = pt.x() - last.x(), pt.y() - last.y()
        if abs(dx) + abs(dy) > 2:
            self.moved = True
        if button == Qt.LeftButton:
            self.yaw -= dx * 0.01
            self.pitch = max(-1.5, min(1.5, self.pitch + dy * 0.01))
        else:
            _proj, view = self.matrices()
            right = QVector3D(view.row(0).x(), view.row(0).y(), view.row(0).z()).normalized()
            up = QVector3D(view.row(1).x(), view.row(1).y(), view.row(1).z()).normalized()
            scale = self.distance * 0.0015
            self.pan += (right * -dx + up * dy) * scale
        self.press = (pt, button)
        self.update()

    def mouseReleaseEvent(self, e):
        if self.press is not None and not self.moved and self.press[1] == Qt.LeftButton:
            pt = e.position().toPoint()
            self.picked.emit(self.pick_at(pt.x(), pt.y()))
        self.press = None

    def wheelEvent(self, e):
        pos = e.position()
        self.zoom_at(pos.x(), pos.y(), e.angleDelta().y() / 120.0)

    def reset_camera(self):
        self.yaw, self.pitch = math.radians(200), math.radians(15)
        self.distance = self.radius * self.reach
        self.pan = QVector3D(0, 0, 0)
        self.update()

    def turn(self, degrees):
        self.yaw += math.radians(degrees)
        self.update()

    def set_motion(self, moves):
        """Draw parts moved: {part index: 16 floats, a 4x4 matrix row by row}, or
        None to draw every part where it was built."""
        self.motion = {part: QMatrix4x4(*m) for part, m in moves.items()} if moves else None
        self.update()

    def set_highlight(self, on):
        self.highlight = bool(on)
        self.update()

    def set_selected(self, index):
        self.selected = index
        self.update()

    def release_gl(self):
        """Free the GL objects, for good: the view's panel is closing. A scene or particle models a
        worker sends after this are not uploaded (one answering a tab just closed was, into a context
        about to go), and a context made again is given nothing back."""
        self.released = True
        self._kept = None
        self.pending, self.pending_kit = None, {}
        if self.context() is None:
            return
        self.makeCurrent()
        self.drawer.clear()
        self.beside_drawer.clear()
        self.sparks.clear()
        self.doneCurrent()


def _context_going(ctx, drawer, sparks, kept, beside=None):
    """A view's context let go (its widget put into another window, or gone): what it held freed with
    that context current (on a surface of its own when Qt has not left it current), the particle
    models kept for the next one. Touches no widget: at the widget's own end this runs inside its
    destructor."""
    if drawer is None or sparks is None:
        return
    kept["kit"] = {mid: m for mid, (m, _look, _batches) in sparks.models.items()}
    kept["gone"] = True
    if not (drawer.buffers or drawer.textures or sparks.models or sparks.buffer is not None
            or (beside is not None and (beside.buffers or beside.textures))):
        return
    surface = None
    try:
        if QOpenGLContext.currentContext() is not ctx:
            surface = QOffscreenSurface()
            surface.setFormat(ctx.format())
            surface.create()
            current = ctx.makeCurrent(surface)
        else:
            current = True
    except RuntimeError:          # the context's wrapper already gone (the widget's own end)
        current = False
    if not current:               # nothing can free them now: left as they were, as before
        return
    drawer.clear()
    if beside is not None:
        beside.clear()
    sparks.clear()
    if surface is not None:
        ctx.doneCurrent()


def screen_point(view, point):
    """Where a point in the model's space lands in the widget (for tests)."""
    proj, v = view.matrices()
    p = (proj * v).map(QVector4D(point[0], point[1], point[2], 1.0))
    if p.w() == 0:
        return None
    x = (p.x() / p.w() + 1) / 2 * view.width()
    y = (1 - p.y() / p.w()) / 2 * view.height()
    return QPoint(int(x), int(y))
