"""What is placed on a landblock, read from SQL: landblock instances, generator
rows that put something at a spot, and the weenies they name. No Qt.

**Reading.** Every row of every INSERT is read - one INSERT holding many rows as
well as one per row, the way ACE writes landblock files - with each field's text
kept exactly as written (`Row.text`) beside its value (`Row.value`): nothing is
rounded. The tokens are the weenie parser's own (`core.weenie.sqlread.tokenize`),
so strings, `/* */` comments - ACE writes a `/* @teleloc ... */` after every
instance - and `--` comments are told apart the same way; any statement that is
not an INSERT is passed over to its `;`. An INSERT's header and each row written
the way ACE writes one are taken whole by that parser's patterns (`plain_header`,
`plain_row`) and the tokens are run only from the first row that is anything else;
the plain rows of a table nothing is taken from are passed over unbuilt.
`tools/check placement reader.py` reads a folder both ways (`FAST_ROWS` off for
the second) and compares all that `read_sql` hands on. Tables read:

    landblock_instance        guid, weenie_Class_Id, obj_Cell_Id, origin, angles,
                              is_Link_Child, last_Modified (WorldBase.sql:119-135;
                              the landblock is obj_Cell_Id >> 16, :121)
    landblock_instance_link   parent_GUID, child_GUID (WorldBase.sql:145-154)
    weenie_properties_generator  every column (WorldBase.sql:1074-1098)
    weenie (its `type`, the WeenieType: a Storage or a Corpse is put in its cell
    with no collision check, core/placephysics.py), weenie_properties_string 1
    (Name), _d_i_d 1 (Setup), _float 39 (DefaultScale, the object's scale) and 43
    (GeneratorRadius), _int 100 (GeneratorType) and 93 (PhysicsState), _bool 11
    (IgnoreCollisions) and 13 (Ethereal): what a weenie looks like, how its generator
    places things, and what it collides with (core/placeworld.py)

**Where a generator row puts a thing** - ACE.Server/Entity/GeneratorProfile.cs at
ACEmulator/ACE @ aadedb3 212e05e. `where_Create` is a RegenLocationType, tested with
HasFlag in this order (:285-298):

    Specific (4)   :320-350. obj_Cell_Id above 0: exactly that cell and origin,
                   facing as written. obj_Cell_Id 0 (or NULL, read as 0): relative
                   to the generator - the origin is an offset turned by the
                   generator's own rotation and added to its position, in its
                   cell, when the server setting use_generator_rotation_offset is
                   on (PropertyManager.cs:606: on by default); facing as written,
                   unless the generator's GeneratorType (int 100) is Relative (1),
                   when it is the row's rotation times the generator's. With the
                   setting off, the offset is added unturned and the facing is as
                   written. So "Specific, cell 0" is relative to the generator, as
                   one old tool wrote it on purpose; the other tool's error for it
                   was wrong. Either way the spot must be in the generator's
                   landblock, or the spawn fails (VerifyLandblock, :414-420).
    Scatter (2)    :352-397. The generator's position (plus the origin as an
                   offset, unturned, when obj_Cell_Id is 0; a cell above 0 throws
                   the row's position away), then scattered at random within
                   GeneratorRadius: no fixed place to draw.
    Contain (8), Shop (32)   into the generator's inventory or its shop.
    anything else  :414-421 (Spawn_Default): the generator's own position and
                   rotation.

A row with the Treasure flag (64) creates from a death-treasure table, and its
weenie_Class_Id is that table's id, not a weenie (:240-249).

**Heading.** ACE's heading is a compass bearing: 0 faces +Y (north), 90 faces +X
(east), turning clockwise seen from above. AFrame.get_heading
(ACE.Server/Physics/Animation/AFrame.cs:147-152) takes the rotation's matrix row
M21, M22 - the object's +Y axis turned by its rotation - and returns
(450 - atan2(M22, M21) in degrees) % 360. set_heading (:179-191) and
set_vector_heading (:204-216) go back: the facing (sin h, cos h, 0) becomes
zRot = -((450 - atan2(cos h, sin h)) % 360) degrees, made a rotation about Z
(Quaternion.CreateFromYawPitchRoll(0, 0, zRot)): (w, x, y, z) =
(cos(zRot/2), 0, 0, sin(zRot/2)). A positive turn about +Z in the quaternion
lowers the heading. Done here in double precision; ACE's floats agree to theirs.
"""
import bisect
import functools
import math
import os
import re

from core import linkable
from core.dat import datmath
from core.weenie.sqlread import (BAD, COMMENT, LINE, PUNCT, WORD, plain_header, plain_row,
                                 read_text, tokenize)

INSTANCE = "landblock_instance"
LINK = "landblock_instance_link"
GENERATOR = "weenie_properties_generator"
WEENIE = "weenie"

# RegenLocationType (ACE.Entity/Enum/RegenLocationType.cs)
ON_TOP, SCATTER, SPECIFIC, CONTAIN, WIELD, SHOP, TREASURE = 1, 2, 4, 8, 16, 32, 64
# GeneratorType (ACE.Entity/Enum/GeneratorType.cs)
RELATIVE = 1

NAME_STRING, SETUP_DID = 1, 1
DEFAULT_SCALE, GENERATOR_RADIUS = 39, 43
GENERATOR_TYPE = 100
PHYSICS_STATE = 93                      # PropertyInt.PhysicsState
# what a generator makes as its landblock loads (core/placeworld.py, `first_spawn`):
# PropertyInt MaxGeneratedObjects 81, InitGeneratedObjects 82; PropertyFloat
# RegenerationInterval 41; PropertyString GeneratorEvent 34 (ACE.Entity/Enum/Properties)
MAX_GENERATED, INIT_GENERATED, REGENERATION, GENERATOR_EVENT = 81, 82, 41, 34
HEAR_SIGNALS, HEAR_SIGNALS_RADIUS = 290, 291   # PropertyInt HearLocalSignals, HearLocalSignalsRadius
ETHEREAL = 13                           # PropertyBool

# How a thing came to be where it is drawn
FROM_INSTANCE = "landblock instance"
FROM_CELL = "generator row, in its own cell"
FROM_RELATIVE = "generator row, relative to the generator"
FROM_GENERATOR = "generator row, at the generator"

# Off only in `tools/check placement reader.py`, which reads every file both ways.
FAST_ROWS = True
_COLUMN = re.compile(r"`(\w+)`")
# The tables `read_sql` takes anything from
_READ = frozenset((INSTANCE, LINK, GENERATOR, WEENIE, "weenie_properties_string",
                   "weenie_properties_d_i_d", "weenie_properties_float", "weenie_properties_int",
                   "weenie_properties_bool"))

MAX_DEPTH = 4                   # generators placed by generators, followed this far


# ---- reading SQL ------------------------------------------------------------
class Row:
    """One row of one INSERT: each field's text as written, and its value, and the
    /* */ comments that follow it up to the next row or statement (`notes`, each
    whole with its delimiters) - ACE's name label and its @teleloc."""
    __slots__ = ("table", "text", "path", "line", "notes")

    def __init__(self, table, text, path, line, notes=None):
        self.table, self.text, self.path, self.line = table, text, path, line
        self.notes = notes if notes is not None else []

    def value(self, col, default=None):
        got = value_of(self.text.get(col))
        return default if got is None else got

    def where(self):
        """"MyProject.sql line 12", or "pasted text line 12"."""
        name = os.path.basename(self.path) if self.path else "pasted text"
        return f"{name} line {self.line}"

    def __repr__(self):
        return f"Row({self.table}, {self.where()})"


@functools.lru_cache(maxsize=1 << 16)
def value_of(text):
    """A field's text -> None, an int (decimal or 0x), a float, True/False, or the
    string inside its quotes. Each text worked out once and kept (the last 65,536): a
    landblock laid out again for each answer from the worker asked every thing's
    position and turn of its row's text again, about 50,000 times on 0x0116, each
    the same few hundred texts. The answers are ints, floats, strings, bools or None,
    which nothing changes in place."""
    if text is None:
        return None
    t = text.strip()
    if t.isdecimal():
        return int(t)                   # most fields; the same answer as below, sooner
    if not t or t.upper() == "NULL":
        return None
    if t.startswith("'"):
        return t[1:-1].replace("''", "'")
    if "." in t:
        # a number with a point is never an int, and what float() takes whole it
        # takes the same lower-cased; anything it refuses goes the long way
        try:
            return float(t)
        except ValueError:
            pass
    low = "".join(t.split()).lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        if low.startswith(("0x", "-0x", "+0x")):
            return int(low, 16)
        return int(low)
    except ValueError:
        pass
    try:
        return float(low)
    except ValueError:
        return t


class Facts:
    """What placing a weenie needs to know about it."""
    __slots__ = ("wcid", "name", "setup", "scale", "radius", "generator_type", "path",
                 "weenie_type", "physics_state", "bools", "max_generated", "init_generated",
                 "regeneration", "generator_event", "hears", "hear_radius")

    def __init__(self, wcid):
        self.wcid = wcid
        self.weenie_type = None         # the weenie row's `type`: the class ACE makes
        self.physics_state = None       # int 93, PhysicsState, when the weenie sets it
        self.bools = {}                 # bool 13 (Ethereal), when set
        self.name = ""
        self.setup = 0
        self.scale = None
        self.radius = None
        self.generator_type = None
        self.path = None
        # as ACE reads them, a property not written being 0 (WorldObject_Properties.cs:
        # 2337-2364, 2814-2817)
        self.max_generated = self.init_generated = 0
        self.regeneration = 0.0
        self.generator_event = ""
        # PropertyInt HearLocalSignals 290 and HearLocalSignalsRadius 291, an unset one reading 0
        # (WorldObject_Properties.cs:3076-3079 at ACEmulator/ACE @ aadedb3 7aab12b)
        self.hears = self.hear_radius = 0


class Reading:
    """Everything read from some SQL."""

    def __init__(self):
        self.instances, self.links, self.generators = [], [], []
        self.weenies = {}               # wcid -> Facts, from weenie rows in the SQL
        self.problems = []              # "file line: what"
        self.files = []

    def merge(self, other):
        self.instances += other.instances
        self.links += other.links
        self.generators += other.generators
        for wcid, f in other.weenies.items():
            self.weenies.setdefault(wcid, f)
        self.problems += other.problems
        self.files += other.files

    def generator_rows(self, wcid):
        return [r for r in self.generators if r.value("object_Id") == wcid]


def _lines(text):
    starts = [0]
    i = text.find("\n")
    while i >= 0:
        starts.append(i + 1)
        i = text.find("\n", i + 1)
    return lambda at: bisect.bisect_right(starts, at)


def _inserts(text, path, problems, only=None):
    """Yield (table, cols, [(fields, line, notes)]) for every INSERT; pass over the
    rest. With `only` (table names), the rows of another table that are written
    the plain way are passed over unread: the INSERT is still yielded, with no rows."""
    line_of = _lines(text)
    toks = tokenize(text)
    tok = next(toks, None)

    def word(t, w=None):
        return t is not None and t[0] == WORD and (
            w is None or text[t[1]:t[2]].upper() == w)

    def punct(t, ch):
        return t is not None and t[0] == PUNCT and text[t[1]] == ch

    def skip_comments(t):
        while t is not None and t[0] in (COMMENT, LINE):
            t = next(toks, None)
        return t

    def gather(t, notes):
        """skip_comments, keeping each /* */ comment's text in notes."""
        while t is not None and t[0] in (COMMENT, LINE):
            if t[0] == COMMENT:
                notes.append(text[t[1]:t[2]])
            t = next(toks, None)
        return t

    def to_end(t):
        """Past the statement's ';'."""
        depth = 0
        while t is not None and t[0] != BAD:
            if t[0] == PUNCT:
                c = text[t[1]]
                depth += c == "("
                depth -= c == ")"
                if c == ";" and depth <= 0:
                    return next(toks, None)
            t = next(toks, None)
        return t

    while True:
        tok = skip_comments(tok)
        if tok is None:
            return
        if tok[0] == BAD:
            problems.append(f"{_name(path)} line {line_of(tok[1])}: {tok[3]}; read no further")
            return
        start = tok[1]
        if not word(tok, "INSERT"):
            tok = to_end(tok)
            continue
        rows = []
        head = plain_header(text, start) if FAST_ROWS else None
        if head is not None:
            # The header and the rows ACE's writer makes, each taken whole by the
            # weenie parser's own patterns; reading goes on token by token from
            # the first row that is anything else, so every problem is still
            # found, and worded, below.
            table = head.group(1).lower()
            cols = _COLUMN.findall(head.group(2))
            pos, done = _plain_rows(text, cols, rows, head.end(), line_of,
                                    only is None or table in only)
            toks = tokenize(text, None, pos)
            if done:
                yield table, cols, rows
                last = rows[-1][2] if rows else []
                tok = gather(next(toks, None), last)
                continue
            tok = skip_comments(next(toks, None))
        else:
            tok = skip_comments(next(toks, None))
            if word(tok, "INTO"):
                tok = skip_comments(next(toks, None))
            if not word(tok):
                problems.append(f"{_name(path)} line {line_of(start)}: an INSERT with no table")
                tok = to_end(tok)
                continue
            table = text[tok[1]:tok[2]].strip("`").lower()
            tok = skip_comments(next(toks, None))
            cols = []
            if punct(tok, "("):
                tok = next(toks, None)
                while tok is not None and not punct(tok, ")"):
                    if tok[0] == WORD:
                        cols.append(text[tok[1]:tok[2]].strip("`"))
                    tok = next(toks, None)
                tok = skip_comments(next(toks, None))
            if not word(tok, "VALUES") or not cols:
                problems.append(f"{_name(path)} line {line_of(start)}: an INSERT INTO "
                                f"`{table}` without its columns and VALUES; passed over")
                tok = to_end(tok)
                continue
            tok = skip_comments(next(toks, None))
        while punct(tok, "("):
            line = line_of(tok[1])
            fields, spans, cuts, depth = [], [], [], 0
            tok = next(toks, None)
            while tok is not None and tok[0] != BAD:
                if tok[0] == PUNCT and depth == 0 and text[tok[1]] in ",)":
                    fields.append(_field(text, spans, cuts))
                    spans, cuts = [], []
                    if text[tok[1]] == ")":
                        break
                elif tok[0] == COMMENT:
                    cuts.append((tok[1], tok[2]))
                else:
                    if tok[0] == PUNCT:
                        depth += text[tok[1]] == "("
                        depth -= text[tok[1]] == ")"
                    spans.append((tok[1], tok[2]))
                tok = next(toks, None)
            if tok is None or tok[0] == BAD:
                problems.append(f"{_name(path)} line {line}: a row of `{table}` "
                                f"that never closes; read no further")
                return
            notes = []
            if len(fields) != len(cols):
                problems.append(f"{_name(path)} line {line}: a row of `{table}` with "
                                f"{len(fields)} values for {len(cols)} columns; passed over")
            else:
                rows.append((fields, line, notes))
            tok = gather(next(toks, None), notes)
            if punct(tok, ","):
                tok = skip_comments(next(toks, None))
        yield table, cols, rows
        if punct(tok, ";"):
            # what follows the ';' on its own lines is the last row's too: ACE writes
            # an instance's name and its @teleloc there
            tok = gather(next(toks, None), rows[-1][2] if rows else [])
        elif tok is not None:
            tok = to_end(tok)


def _plain_rows(text, cols, rows, pos, line_of, keep):
    """Rows written the plain way (`sqlread.plain_row`: one word or simple string a
    field, at most one comment after the row), from `pos`, each added to `rows` as
    (fields, line, notes) when `keep`. Returns (where it stopped, whether that was
    just past the statement's ';'); a row that is anything else is left unread."""
    n = len(cols)
    match = plain_row(n)
    n2 = n + n
    while True:
        m = match(text, pos)
        if m is None:
            return pos, False
        g = m.groups()
        if keep:
            note = g[n2]
            rows.append((list(g[0:n2:2]), line_of(text.index("(", pos)),
                         [] if note is None else [f"/*{note}*/"]))
        pos = m.end()
        if g[n2 + 1] == ";":
            return pos, True


def _field(text, spans, cuts):
    """A field's text as written, from its first token to its last, with any
    /* */ comments inside it taken out."""
    if not spans:
        return ""
    a, b = spans[0][0], spans[-1][1]
    out, at = [], a
    for x, y in cuts:
        if a <= x and y <= b:
            out.append(text[at:x])
            at = y
    out.append(text[at:b])
    return "".join(out).strip()


def _name(path):
    return os.path.basename(path) if path else "pasted text"


def read_sql(text, path=None):
    """A Reading of one block of SQL."""
    got = Reading()
    if path:
        got.files.append(path)
    facts = got.weenies

    def fact(wcid):
        if wcid not in facts:
            facts[wcid] = Facts(wcid)
            facts[wcid].path = path
        return facts[wcid]

    for table, cols, rows in _inserts(text, path, got.problems, _READ if FAST_ROWS else None):
        for fields, line, notes in rows:
            row = Row(table, dict(zip(cols, fields)), path, line, notes)
            if table == INSTANCE:
                got.instances.append(row)
            elif table == LINK:
                got.links.append(row)
            elif table == GENERATOR:
                got.generators.append(row)
            elif table == WEENIE:
                wcid = row.value("class_Id")
                if isinstance(wcid, int):
                    f = fact(wcid)
                    f.name = f.name or str(row.value("class_Name", ""))
                    kind = row.value("type")
                    f.weenie_type = kind if isinstance(kind, int) else None
            elif table.startswith("weenie_properties_"):
                wcid, kind = row.value("object_Id"), row.value("type")
                if not isinstance(wcid, int) or not isinstance(kind, int):
                    continue
                v = row.value("value")
                if table == "weenie_properties_string" and kind == NAME_STRING:
                    fact(wcid).name = str(v)
                elif table == "weenie_properties_d_i_d" and kind == SETUP_DID:
                    fact(wcid).setup = v if isinstance(v, int) else 0
                elif table == "weenie_properties_float" and kind == DEFAULT_SCALE:
                    fact(wcid).scale = float(v)
                elif table == "weenie_properties_float" and kind == GENERATOR_RADIUS:
                    fact(wcid).radius = float(v)
                elif table == "weenie_properties_float" and kind == REGENERATION:
                    fact(wcid).regeneration = float(v)
                elif table == "weenie_properties_int" and kind == MAX_GENERATED:
                    fact(wcid).max_generated = v if isinstance(v, int) else 0
                elif table == "weenie_properties_int" and kind == INIT_GENERATED:
                    fact(wcid).init_generated = v if isinstance(v, int) else 0
                elif table == "weenie_properties_string" and kind == GENERATOR_EVENT:
                    fact(wcid).generator_event = str(v or "")
                elif table == "weenie_properties_int" and kind == GENERATOR_TYPE:
                    fact(wcid).generator_type = v
                elif table == "weenie_properties_int" and kind == HEAR_SIGNALS:
                    fact(wcid).hears = v if isinstance(v, int) else 0
                elif table == "weenie_properties_int" and kind == HEAR_SIGNALS_RADIUS:
                    fact(wcid).hear_radius = v if isinstance(v, int) else 0
                elif table == "weenie_properties_int" and kind == PHYSICS_STATE:
                    fact(wcid).physics_state = v if isinstance(v, int) else None
                elif table == "weenie_properties_bool" and kind == ETHEREAL:
                    fact(wcid).bools[kind] = bool(v)
    return got


def read_files(paths):
    """A Reading of several files; one that will not open is a problem, not a stop.
    A file of the base ACE library (`core.baseace.LibPath`) is read from it."""
    got = Reading()
    for p in paths:
        try:
            text = p.text() if hasattr(p, "text") else read_text(p)[0]
        except (OSError, UnicodeDecodeError, ValueError) as err:
            got.problems.append(f"{_name(p)}: could not be read - {err}")
            continue
        got.merge(read_sql(text, p))
    return got


# ---- rotations --------------------------------------------------------------
def heading_of(w, x, y, z):
    """ACE's get_heading, in degrees: 0 north (+Y), 90 east (+X)."""
    m21 = 2 * (x * y - w * z)
    m22 = 1 - 2 * (x * x + z * z)
    return (450.0 - math.degrees(math.atan2(m22, m21))) % 360.0


def facing_of(w, x, y, z):
    """The way an object faces, flat on the map: its +Y turned by its rotation
    (M21, M22), as a unit (x, y); (0, 1) when it faces straight up or down."""
    fx, fy = 2 * (x * y - w * z), 1 - 2 * (x * x + z * z)
    mag = math.hypot(fx, fy)
    return (fx / mag, fy / mag) if mag > 1e-9 else (0.0, 1.0)


def rotation_for_heading(degrees):
    """ACE's set_heading on a level object: (w, x, y, z) facing that bearing."""
    rads = math.radians(degrees)
    hx, hy = math.sin(rads), math.cos(rads)
    z_deg = 450.0 - math.degrees(math.atan2(hy, hx))
    z_rot = -math.radians(math.fmod(z_deg, 360.0))
    return (math.cos(z_rot / 2), 0.0, 0.0, math.sin(z_rot / 2))


rotate = datmath.rotate           # others import it from here


def multiply(a, b):
    """System.Numerics a * b, (w, x, y, z): b's turn first, then a's."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            ax * bw + bx * aw + (ay * bz - az * by),
            ay * bw + by * aw + (az * bx - ax * bz),
            az * bw + bz * aw + (ax * by - ay * bx))


BLOCK_LENGTH = 192.0                   # Position.BlockLength


def landblock_after(cell, x, y):
    """The landblock a position ends in (Position.SetLandblock): its cell's, unless
    the cell is outdoors and x or y leaves 0 to 192, when it moves over - and stays
    at the world's edge (x or y block 0 to 254)."""
    lb = (cell >> 16) & 0xFFFF
    if (cell & 0xFFFF) >= 0x0100:
        return lb
    bx, by = lb >> 8, lb & 0xFF
    for axis, v in ((0, x), (1, y)):
        if v < 0:
            off = int(v / BLOCK_LENGTH) - 1
        elif v >= BLOCK_LENGTH:
            off = int(v / BLOCK_LENGTH)
        else:
            continue
        if axis == 0 and 0 <= bx + off <= 254:
            bx += off
        elif axis == 1 and 0 <= by + off <= 254:
            by += off
    return (bx << 8) | by


# ---- laying things out ------------------------------------------------------
class Thing:
    """One thing drawn on the map."""
    __slots__ = ("wcid", "cell", "origin", "rotation", "row", "how", "anchor",
                 "treasure", "depth", "refused", "base")

    def __init__(self, wcid, cell, origin, rotation, row, how, anchor=None, treasure=False):
        self.refused = ""               # why the server never makes it (VerifyLandblock)
        self.base = None                # a generator's thing: the spot it is measured from
        self.wcid, self.cell = wcid, cell
        self.origin, self.rotation = origin, rotation
        self.row, self.how, self.anchor = row, how, anchor
        self.treasure = treasure
        self.depth = 0 if anchor is None else anchor.depth + 1

    @property
    def heading(self):
        return heading_of(*self.rotation)

    @property
    def landblock(self):
        return (self.cell >> 16) & 0xFFFF

    def base_for_rows(self, settled):
        """The spot this thing's generator rows are measured from: where the server
        leaves it, for a landblock instance the check has an answer for (`settled`);
        else where it stands here. None: the server does not make it."""
        if self.how == FROM_INSTANCE and self.row is not None:
            guid = self.row.value("guid")
            if guid in settled:
                got = settled[guid]
                return None if got is None else (got[0], tuple(got[1]), self.rotation)
        return self.cell, self.origin, self.rotation

    def __repr__(self):
        return f"Thing({self.wcid} 0x{self.cell:08X} {self.origin})"


def _position(row):
    return (tuple(float(row.value(c, 0.0)) for c in ("origin_X", "origin_Y", "origin_Z")),
            tuple(float(row.value(c, 0.0)) for c in ("angles_W", "angles_X", "angles_Y",
                                                     "angles_Z")))


def position_of(row):
    """(origin, rotation) as a row writes them."""
    return _position(row)


def where_text(where):
    """A where_Create value in ACE's names: "Specific", "Scatter, Treasure"."""
    names = [(SPECIFIC, "Specific"), (SCATTER, "Scatter"), (CONTAIN, "Contain"),
             (SHOP, "Shop"), (WIELD, "Wield"), (ON_TOP, "OnTop"), (TREASURE, "Treasure")]
    got = [n for bit, n in names if where & bit]
    return ", ".join(got) if got else "Undef"


def lay_out(reading, landblock, facts=None, rotation_offset=True, settled=None):
    """(things on this landblock, [(row, why it is not drawn)]). A generator row naming
    WCID 3666 is a placeholder, never made: it is laid out as nothing and listed with
    the others not drawn, however many copies of its generator stand here.

    `facts` is {wcid: Facts}, for the generators' GeneratorType;
    `rotation_offset` is the server's use_generator_rotation_offset. `settled` is
    {instance GUID: (cell, origin) where the server's placement check leaves it, or
    None when the server does not make it}: a generator instance's rows are measured
    from where it is left (`offset_from`), and the rows of one not made are refused
    with NOT_MADE_GENERATOR - it never enters the world, so it never ticks
    (Landblock.cs:867-891 return before pendingAdditions, which alone puts it in the
    generator lists, :632-647). A generator not in it is taken where written."""
    settled = settled or {}
    facts = facts or {}
    things = []
    for row in reading.instances:
        cell = row.value("obj_Cell_Id", 0)
        if not isinstance(cell, int) or (cell >> 16) & 0xFFFF != landblock:
            continue
        origin, rot = _position(row)
        things.append(Thing(row.value("weenie_Class_Id"), cell, origin, rot, row,
                            FROM_INSTANCE))
    follow = {}                     # generator WCID -> its rows that follow it
    for row in reading.generators:
        if row.value("weenie_Class_Id") == linkable.PLACEHOLDER:
            continue                # a placeholder is never made (GeneratorProfile.cs:50-54)
        where = row.value("where_Create", 0) or 0
        cell = row.value("obj_Cell_Id", 0) or 0
        if where & SPECIFIC and cell > 0:
            if (cell >> 16) & 0xFFFF == landblock:
                origin, rot = _position(row)
                things.append(Thing(row.value("weenie_Class_Id"), cell, origin, rot, row,
                                    FROM_CELL, treasure=bool(where & TREASURE)))
        elif where & SPECIFIC or not where & (SCATTER | CONTAIN | SHOP):
            follow.setdefault(row.value("object_Id"), []).append(row)
    # Each copy of a generator places its rows; what they place may itself be a
    # generator, followed MAX_DEPTH deep (a generator that makes itself stops there).
    frontier = list(things)
    for _depth in range(MAX_DEPTH):
        new = []
        for anchor in frontier:
            spot = anchor.base_for_rows(settled)
            for row in follow.get(anchor.wcid, ()):
                t = _from_generator(row, anchor, facts.get(anchor.wcid), rotation_offset,
                                    spot or (anchor.cell, anchor.origin, anchor.rotation))
                if spot is None or anchor.refused == NOT_MADE_GENERATOR:
                    t.refused = NOT_MADE_GENERATOR
                new.append(t)
        if not new:
            break
        things += new
        frontier = new
    standing = {t.wcid for t in things}          # every thing laid out is on this landblock
    for t in things:
        if t.refused != NOT_MADE_GENERATOR:
            t.refused = _off_its_landblock(t, standing)
    placed = {id(t.row) for t in things}
    unplaced = []
    for row in reading.generators:
        if id(row) in placed:
            continue
        where = row.value("where_Create", 0) or 0
        cell = row.value("obj_Cell_Id", 0) or 0
        if row.value("weenie_Class_Id") == linkable.PLACEHOLDER:
            why = linkable.PLACEHOLDER_WHY
        elif where & SPECIFIC and cell > 0:
            why = f"in cell 0x{cell:08X}, on another landblock"
            if row.value("object_Id") in standing:
                why += (f"; its generator, {row.value('object_Id')}, stands on this landblock, "
                        f"so {NEVER_MADE}")
        elif not where & SPECIFIC and where & (SCATTER | CONTAIN | SHOP):
            why = _no_place(where)
        elif row.value("object_Id") in standing:
            why = (f"made by {row.value('object_Id')} when it runs, not as the landblock "
                   f"loads")
        else:
            why = (f"placed by its generator, {row.value('object_Id')}, which is not "
                   f"placed on this landblock")
        unplaced.append((row, why))
    return things, unplaced


NOT_MADE_GENERATOR = "the server will not make this: its generator is not made"
NEVER_MADE = ("the server never makes it: it makes a thing only on its generator's own "
              "landblock (VerifyLandblock)")


def _off_its_landblock(t, standing):
    """Why the server never makes a generator's thing laid out here, or "".
    GeneratorProfile.VerifyLandblock (GeneratorProfile.cs:426-434, ACE aadedb3)
    refuses a Specific spawn whose position's landblock is not the generator's: a row
    in its own cell is made only by a copy of its generator on that cell's landblock;
    a relative row only where its offset keeps it on its generator's landblock."""
    if t.how == FROM_CELL and t.row.value("object_Id") not in standing:
        return (f"no generator {t.row.value('object_Id')} stands on this landblock, and "
                + NEVER_MADE)
    if t.how == FROM_RELATIVE:
        cell, origin, _r = t.base
        lb = landblock_after(t.cell, t.origin[0], t.origin[1])
        gen = landblock_after(cell, origin[0], origin[1])
        if lb != gen:
            return f"its spot is on landblock 0x{lb:04X}, not its generator's 0x{gen:04X}: " \
                   + NEVER_MADE
    return ""


def _from_generator(row, anchor, gen_facts, rotation_offset, spot):
    where = row.value("where_Create", 0) or 0
    wcid, treasure = row.value("weenie_Class_Id"), bool(where & TREASURE)
    if not where & SPECIFIC:                 # Spawn_Default: the generator's own place
        t = Thing(wcid, spot[0], spot[1], spot[2], row, FROM_GENERATOR, anchor, treasure)
        t.base = spot
        return t
    origin, rot = _position(row)
    return _relative(row, anchor, origin, rot, gen_facts, rotation_offset, wcid, treasure,
                     spot)


def _no_place(where):
    if where & SCATTER:
        return "scattered at random around its generator (Scatter): no fixed place"
    if where & CONTAIN:
        return "made in its generator's inventory (Contain)"
    return "made in its generator's shop (Shop)"


def offset_from(spot, off, rot, rotation_offset=True, turns=False):
    """(cell, origin, rotation) of a row written relative to its generator (Specific,
    obj_Cell_Id 0: GeneratorProfile.cs:326-344, aadedb3), the generator standing at
    `spot` (cell, origin, rotation): the offset `off` turned by the generator's
    rotation when `rotation_offset` (use_generator_rotation_offset), the row's facing
    `rot` times the generator's when also `turns` (GeneratorType Relative). `spot` is
    Generator.Location, which is where the server left the generator - its own
    placement and drop (WorldObject.cs:220-237, SyncLocation after enter_world, :209-220)
    - not where it is written: a generator makes nothing until it is in the world
    (`settled`, `lay_out`)."""
    cell, (ax, ay, az), grot = spot
    if rotation_offset:
        off = rotate(grot, off)
        if turns:
            rot = multiply(rot, grot)
    return cell, (ax + off[0], ay + off[1], az + off[2]), rot


def _relative(row, anchor, origin, rot, gen_facts, rotation_offset, wcid, treasure, spot):
    """Spawn_Specific with obj_Cell_Id 0 (GeneratorProfile.cs:326-344)."""
    turns = gen_facts is not None and gen_facts.generator_type == RELATIVE
    cell, at, rot = offset_from(spot, origin, rot, rotation_offset, turns)
    t = Thing(wcid, cell, at, rot, row, FROM_RELATIVE, anchor, treasure)
    t.base = spot
    return t


def _meant_together(a, b):
    """A generator and a thing it makes itself, or two made on the generator's own spot."""
    if a.anchor is b or b.anchor is a:
        return True
    return (a.anchor is not None and a.anchor is b.anchor
            and a.how == FROM_GENERATOR and b.how == FROM_GENERATOR)


def too_close(things, distance):
    """Pairs of things (by index) whose positions are under `distance` apart, in
    3D. Sorted by x so only near neighbours are compared. A generator and what it itself
    makes are not a pair, nor two things one copy of a generator
    makes on its own spot (Spawn_Default): they are meant to stand
    together. Two unrelated things, or two made at different offsets, still are."""
    order = sorted(range(len(things)), key=lambda i: things[i].origin[0])
    out = []
    for a in range(len(order)):
        i = order[a]
        xi, yi, zi = things[i].origin
        for b in range(a + 1, len(order)):
            j = order[b]
            xj, yj, zj = things[j].origin
            if xj - xi >= distance:
                break
            if (xi - xj) ** 2 + (yi - yj) ** 2 + (zi - zj) ** 2 < distance * distance:
                if _meant_together(things[i], things[j]):
                    continue
                out.append((min(i, j), max(i, j)))
    return sorted(out)


# ---- weenies from folders ---------------------------------------------------
def facts_from_files(paths_by_wcid, wanted):
    """{wcid: Facts} for the WCIDs wanted, each read from the first file that has
    it, with the generator rows its file holds as a Reading beside."""
    facts, rows = {}, Reading()
    for wcid in sorted(wanted):
        for path in paths_by_wcid.get(wcid, ()):
            got = read_files([path])
            f = got.weenies.get(wcid)
            if f is None:
                continue
            f.path = path
            facts[wcid] = f
            rows.generators += [r for r in got.generators if r.value("object_Id") == wcid]
            break
    return facts, rows
