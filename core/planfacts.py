"""What the Plan works out from the project's files ("Home and Plan", piece 5): for each made row, which of its
ticked needs are there, whether it is still the placeholder Make wrote, whether players can see it, and where it
ended up. The rule he accepted: what a row needs (the ticks) is his and saved in the plan; whether each
is there is never saved, it is worked out from the files each time it is shown.

**A weenie's own facts** (`WeenieFacts`, `of_weenie`) are read with everything else the project's index reads
(`core.references`, `facts_of`: one read of each file, on its thread, again only when its time or size changes):

* **the look**: the fields the Appearance editor's Save puts on a weenie (`core.dat.tailor.Note.properties` and
  `panels/models/apptab.py` `SETUP_TABLES`): PropertyDataId Setup (1), MotionTable (2), SoundTable (3),
  PaletteBase (6), ClothingBase (7), PhysicsEffectTable (22), PropertyInt PaletteTemplate (3), PropertyFloat
  Shade (12); and, the weenie's own part and texture swaps (`weenie_properties_anim_part`,
  `weenie_properties_texture_map`), what a creature nothing dresses is drawn with;
* **the icon**: the layers the Icon Editor puts on a weenie (`core.dat.iconlayers.LAYERS`): PropertyDataId Icon
  (8), IconUnderlay (52), IconOverlay (50), IconOverlaySecondary (51) and PropertyInt UiEffects (18);
* **emotes**: how many emote sets it has; **quests** and **events**: what it names (`references.names_of`);
* **loot**. In ACE at `7aab12b`, under
  `Source/ACE.Server/WorldObjects/`: PropertyDataId DeathTreasureType (35) is a creature's death loot
  (`Creature_Properties.cs:255-258`, `Creature_Death.cs:24, 653-655`), WieldedTreasureType (32) what it is made
  wielding (`Creature_Equipment.cs:731-754`), and create-list rows are put in its pack or dropped
  (`Creature_Death.cs:690-693`, `Creature_Equipment.cs:618`, `Container.cs:902`, `Vendor.cs:133`). So any of
  the three;
* **hidden**: PropertyBool Visibility (18) true. The name runs backwards: "If Visibility is true, do
  not send object to client" (`Player_Tracking.cs:59-61`; the same test before every send,
  `WorldObject_Networking.cs:1053, 1362, 1401, 1439, 1460`), unset reading false
  (`WorldObject_Properties.cs:2410-2415`);
* **its fingerprint** (`fingerprint`): a SHA-256 of its text as the index reads it, to tell the file Make wrote
  (`WeenieRow.made_as`, kept by `core.planmake`) or the encounter builder's stub as written
  (`core.encounter.stubs.recorded`) from one edited since: "Placeholder" while it is either.

**Look and Icon are there** when they differ from what the row started from: the weenie it starts
from (this project's file, as the index has it; a template or Base ACE's, read on `SourceReader`'s thread), or
for "A blank placeholder" the encounter builder's stub of its kind, built once in memory (`stub_facts`). When
what it started from cannot be found any more (or nothing is picked), it is said and the need is there when the
weenie has one.

**Around it** comes from the index's "Named by" (`Kept.naming`): Generator when a generator row of one of the
project's weenies names it, Placed when a landblock file of the project does, Recipe when a recipe of the
project does. **Where it ended up** (`ended_up`): the generators that make it and the landblocks they and it
are placed on. This project only: Base ACE's generators and landblocks are not searched.

No Qt here but `SourceReader`, the thread that reads what rows start from.
"""
import hashlib
import os
import threading
from dataclasses import dataclass, field

from PySide6.QtCore import QCoreApplication, QObject, Signal

from . import gcwindow, questuse
from . import references as RF
from .dat.iconlayers import LAYERS
from .projectplan import BLANK, NEEDS

DID, INT, FLOAT, BOOL = ("weenie_properties_d_i_d", "weenie_properties_int", "weenie_properties_float",
                         "weenie_properties_bool")
ANIM, TEXTURE = "weenie_properties_anim_part", "weenie_properties_texture_map"
LOOK_FIELDS = ((DID, 1, "Setup"), (DID, 7, "ClothingBase"), (DID, 6, "PaletteBase"), (INT, 3, "PaletteTemplate"),
               (FLOAT, 12, "Shade"), (DID, 2, "MotionTable"), (DID, 3, "SoundTable"),
               (DID, 22, "PhysicsEffectTable"))
_LAYER_WORDS = {"Effect glow": "UiEffects", "Underlay": "Underlay", "Icon": "Icon", "Overlay": "Overlay",
                "Secondary overlay": "Secondary overlay"}
ICON_FIELDS = tuple((DID if layer.table.endswith("d_i_d") or layer.table == "did" else INT, layer.type,
                     _LAYER_WORDS.get(layer.title, layer.title))
                    for layer in sorted(LAYERS, key=lambda l: l.key != "icon"))          # Icon first
DEATH_TREASURE, WIELDED_TREASURE, VISIBILITY = 35, 32, 18
CREATE_LIST = "weenie_properties_create_list"

# what a ticked need's tip says
THERE, NOT_THERE = "✓", "✗"
READING = "Reading the project…"
NOT_READ = "its file does not read"
HAS_EMOTES, NO_EMOTES = "Has emotes", "no emotes"
SAME_AS = "the same as {start}"
LOST = "what it started from, {wcid}, cannot be found any more: {how}"
NOTHING_PICKED = "what it starts from is not picked: {how}"
HAS_ONE, HAS_NONE = "it has one", "it has none"
NO_GENERATOR = "no generator of this project names it"
NOT_PLACED = "on no landblock of this project"
NO_RECIPE = "no recipe of this project names it"
NO_QUEST, NO_EVENT = "it names no quest", "it names no event"
NO_LOOT = "no treasure table and no create list"
STUB_WORDS = "the blank placeholder"

# Where it ended up
MADE_BY = "Made by {weenie}"
NO_MAKER = "Made by no generator of this project"
GEN_PLACED = "That generator is placed on {where}"
GEN_NOT_PLACED = "That generator is not placed on a landblock of this project"
PLACED = "Placed on {where}"
NOT_PLACED_ITSELF = "Not placed by itself"


@dataclass
class WeenieFacts:
    look: tuple = ()
    icon: tuple = ()
    emotes: int = 0
    quests: tuple = ()
    events: tuple = ()
    loot: tuple = ()
    hidden: bool = False
    sha: str = ""


def fingerprint_text(text):
    return hashlib.sha256(str(text or "").encode("utf-8", "surrogateescape")).hexdigest()


def fingerprint(path):
    """The fingerprint of a file as the index reads it (`questuse._read`): what Make keeps for what it wrote."""
    return fingerprint_text(questuse._read(path))


def _num(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return v
    try:
        return int(str(v).strip(), 0)
    except (TypeError, ValueError):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None


def _values(w, fields):
    props = {}
    out = []
    for table, ty, _words in fields:
        if table not in props:
            props[table] = w.props(table)
        v = _num(props[table].get(ty))
        out.append(None if v in (None, 0) and table == DID else v)
    return tuple(out)


def of_weenie(w, text=None):
    """The `WeenieFacts` of a parsed weenie (`text` its file's text, for the fingerprint)."""
    look = _values(w, LOOK_FIELDS)
    anim = tuple(sorted((_num(r.get("index")), _num(r.get("animation_Id"))) for r in w.rows(ANIM)))
    tex = tuple(sorted((_num(r.get("index")), _num(r.get("old_Id")), _num(r.get("new_Id"))) for r in w.rows(TEXTURE)))
    names = RF.names_of(w)
    dids = w.props(DID)
    loot = []
    for ty, words in ((DEATH_TREASURE, "DeathTreasureType {v}"), (WIELDED_TREASURE, "WieldedTreasureType {v}")):
        v = _num(dids.get(ty))
        if v:
            loot.append(words.format(v=v))
    rows = len(w.rows(CREATE_LIST))
    if rows:
        loot.append(f"a create list of {rows} row{'s' if rows != 1 else ''}")
    hidden = bool(_num(w.props(BOOL).get(VISIBILITY)))
    return WeenieFacts(look + (anim, tex), _values(w, ICON_FIELDS), len(w.emotes or ()),
                       tuple(n for n, _w in names[RF.QUESTS]), tuple(n for n, _w in names[RF.EVENTS]),
                       tuple(loot), hidden, fingerprint_text(text) if text is not None else "")


def _shown(table, ty, v):
    if table == DID:
        return f"0x{int(v):08X}"
    if table == FLOAT:
        return f"{v:g}"
    return str(v)


def field_words(fields, values, other=None):
    """"Setup 0x0200004E": the first field set (or, given `other`, the first that differs from it)."""
    for i, (table, ty, words) in enumerate(fields):
        v = values[i] if i < len(values) else None
        if other is not None and i < len(other) and other[i] == v:
            continue
        if v is not None and v != 0:
            return f"{words} {_shown(table, ty, v)}"
        if other is not None:
            return f"{words} taken off"
    if other is not None and len(values) > len(fields):         # the part or texture swaps alone differ
        return "its own part or texture swaps"
    if len(values) > len(fields) and any(values[len(fields):]):
        return "part or texture swaps"
    return ""


def has_look(f):
    return any(v not in (None, 0) for v in f.look[:len(LOOK_FIELDS)]) or any(f.look[len(LOOK_FIELDS):])


def has_icon(f):
    return f.icon[0] not in (None, 0)          # Icon (8) itself


# ---- what it started from ------------------------------------------------------------------------
@dataclass
class Start:
    """What a row started from, for Look and Icon: `state` "found", "reading", "lost" (cannot be found any
    more) or "none" (not picked); `facts` when found; `label` its words ("1629 Tusker Guard")."""
    state: str
    facts: object = None
    label: str = ""


_stubs = {}


def stub_facts(kind, projects, name, lookups=None):
    """The `WeenieFacts` of the encounter builder's stub of `kind` ("creature" or "item"), built once in memory
    as Make builds it (`core.planmake._blank`), or None when it cannot be built."""
    if kind in _stubs:
        return _stubs[kind]
    got = None
    try:
        from .encounter import templates
        from .encounter.draft import Draft
        from .weenie.sqlread import parse
        project = projects.registry.get(name)
        d = Draft(None, None, lookups, projects, own_project=project.name, by_kind=project)
        d.wcid_queue = [1]
        templates.placeholder(d, None, "Placeholder", kind)
        got = of_weenie(parse(d.sql_of(1), None))
        _stubs[kind] = got
    except Exception:          # noqa: BLE001 - no stub: Look and Icon fall back to "has one"
        got = None
    return got


# ---- the ticked needs ----------------------------------------------------------------------------
@dataclass
class Check:
    need: str
    there: bool
    words: str

    def line(self):
        return f"{THERE if self.there else NOT_THERE} {self.need}: {self.words}"


def _generators(wcid, kept, folders):
    out = []
    for path, f in kept.naming(wcid, folders):
        if f is not None and f.kind == RF.WEENIES and any(w == wcid and RF.GENERATOR_ROW in words
                                                         for w, words in f.names):
            out.append((path, f))
    return out


def _of_kind(wcid, kept, folders, kind):
    return [(p, f) for p, f in kept.naming(wcid, folders) if f is not None and f.kind == kind]


def checks(row, facts, start, kept, folders):
    """[Check] for each need ticked on a made row, in NEEDS order. `facts` the weenie's `WeenieFacts`, `start`
    a `Start`, `kept` the index (`references.Kept`, read), `folders` the project's."""
    out = []
    wcid = row.wcid
    for need in NEEDS:
        if not row.needs_tick(need):
            continue
        if need in ("Look", "Icon"):
            fields, values = (LOOK_FIELDS, facts.look) if need == "Look" else (ICON_FIELDS, facts.icon)
            has = has_look(facts) if need == "Look" else has_icon(facts)
            if start.state == "found" and start.facts is not None:
                other = start.facts.look if need == "Look" else start.facts.icon
                there = values != other
                words = field_words(fields, values, other) if there else SAME_AS.format(start=start.label)
            else:
                how = HAS_ONE if has else HAS_NONE
                there = has
                lead = (LOST.format(wcid=start.label, how=how) if start.state == "lost"
                        else NOTHING_PICKED.format(how=how))
                words = f"{field_words(fields, values)} ({lead})" if has else lead
            out.append(Check(need, there, words))
        elif need == "Emotes":
            out.append(Check(need, facts.emotes > 0, HAS_EMOTES if facts.emotes else NO_EMOTES))
        elif need == "Generator":
            gens = _generators(wcid, kept, folders)
            out.append(Check(need, bool(gens), ", ".join(f.label for _p, f in gens) if gens else NO_GENERATOR))
        elif need == "Placed":
            lbs = _of_kind(wcid, kept, folders, RF.LANDBLOCKS)
            out.append(Check(need, bool(lbs), places_words(wcid, lbs) if lbs else NOT_PLACED))
        elif need == "Recipe":
            rs = _of_kind(wcid, kept, folders, RF.RECIPES)
            out.append(Check(need, bool(rs), ", ".join(f.label for _p, f in rs) if rs else NO_RECIPE))
        elif need == "Quest":
            out.append(Check(need, bool(facts.quests), ", ".join(facts.quests) if facts.quests else NO_QUEST))
        elif need == "Event":
            out.append(Check(need, bool(facts.events), ", ".join(facts.events) if facts.events else NO_EVENT))
        elif need == "Loot":
            out.append(Check(need, bool(facts.loot), ", ".join(facts.loot) if facts.loot else NO_LOOT))
    return out


# ---- where it ended up -----------------------------------------------------------------------------
def _landblock(path, f):
    stem = os.path.splitext(os.path.basename(path))[0]
    try:
        if len(stem) == 4:
            return f"0x{int(stem, 16):04X}"
    except ValueError:
        pass
    return f.label


def _places(n):
    return f"{n} place{'s' if n != 1 else ''}"


def places_words(wcid, landblocks):
    """"landblock 0xC6A9, 2 places", or "landblocks 0xC6A9 (2 places), 0xC6AA (1 place)"."""
    each = [(_landblock(p, f), f.counts.get(wcid, 1)) for p, f in landblocks]
    if len(each) == 1:
        return f"landblock {each[0][0]}, {_places(each[0][1])}"
    return "landblocks " + ", ".join(f"{lb} ({_places(n)})" for lb, n in each)


def ended_up(wcid, kept, folders):
    """[(words, path to open or None)]: the generators of this project that make it (each with where it is
    placed), then where it is placed itself."""
    out = []
    gens = _generators(wcid, kept, folders)
    for path, f in gens:
        out.append((MADE_BY.format(weenie=f.label), path))
        lbs = _of_kind(f.wcid, kept, folders, RF.LANDBLOCKS) if f.wcid is not None else []
        out.append((GEN_PLACED.format(where=places_words(f.wcid, lbs)) if lbs else GEN_NOT_PLACED, None))
    if not gens:
        out.append((NO_MAKER, None))
    lbs = _of_kind(wcid, kept, folders, RF.LANDBLOCKS)
    out.append((PLACED.format(where=places_words(wcid, lbs)) if lbs else NOT_PLACED_ITSELF, None))
    return out


# ---- reading what rows start from -------------------------------------------------------------------
def read_source(job):
    """The `WeenieFacts` of a template's file ("file", path, stamp) or Base ACE's weenie ("base", wcid), or None."""
    from .weenie.newweenie import read_start
    text, w = read_start(None, "base" if job[0] == "base" else "file", job[1])
    return of_weenie(w) if text is not None else None


class SourceReader(QObject):
    """What rows start from that is not in the project, read on a thread of its own
    and kept by (kind, key, stamp) for as long as the program runs: `ask(jobs)`, `get(job)`, `changed` on the
    window's thread when a read is in, `stop` stops and waits."""
    changed = Signal()
    _came = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.kept = {}
        self._job = 0
        self._thread = None
        self._stop = False
        self._again = None
        self.reads = 0
        self._came.connect(self._in)

    @property
    def busy(self):
        return self._thread is not None

    def has(self, job):
        return job in self.kept

    def get(self, job):
        return self.kept.get(job)

    def ask(self, jobs):
        """Read the jobs not kept yet, on the thread. Whether a read was started."""
        jobs = [j for j in dict.fromkeys(jobs) if j not in self.kept]
        if not jobs:
            return False
        if self.busy:
            self._again = jobs
            return False
        self._stop = False
        self._job += 1
        self.reads += 1
        number, me = self._job, self

        def run():
            got = {}
            for j in jobs:
                if me._stop or me._job != number:
                    return
                try:
                    got[j] = read_source(j)
                except Exception:      # noqa: BLE001 - one that does not read is not found
                    got[j] = None
            if not me._stop:
                me._came.emit(number, got)

        gcwindow.install()
        self._thread = threading.Thread(target=run, name="plan-sources", daemon=True)
        self._thread.start()
        return True

    def _in(self, number, got):
        if number != self._job or self._stop:
            return
        self.kept.update(got)
        again, self._again = self._again, None
        if self._thread is not None:
            self._thread.join(1)
            self._thread = None
        self.changed.emit()
        if again:
            self.ask(again)

    def stop(self):
        self._stop = True
        self._again = None
        t, self._thread = self._thread, None
        if t is not None:
            t.join(5)


_shared = None


def shared_sources():
    global _shared
    if _shared is None:
        _shared = SourceReader()
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(_shared.stop)
    return _shared


# ---- one row, worked out ---------------------------------------------------------------------------------
@dataclass
class Worked:
    """What the Plan worked out for one row: `state` "planned" (not made), "reading" (the project or what it
    starts from not read yet), "unread" (its file does not read) or "read"; then its checks, whether it is
    still the placeholder written, and whether it is hidden from players."""
    state: str
    checks: list = field(default_factory=list)
    placeholder: bool = False
    hidden: object = None

    @property
    def missing(self):
        return [c for c in self.checks if not c.there]


def _start_job(row, projects, name, templates_of):
    """("kept", path) | ("file", path, stamp) | ("base", wcid) | ("stub", kind) | ("lost",) | ("none",)."""
    s = row.starts_from
    if s is None:
        return ("none",)
    if s == BLANK:
        from .planmake import stub_kind
        return ("stub", stub_kind(row))
    own = next((i for i in projects.who_has(s) if i.project == name and not getattr(i, "reference", False)), None)
    if own is not None:
        return ("kept", own.found.path)
    tpl = next((path for w, _n, path, _k in templates_of() if w == s), None)
    if tpl is not None:
        try:
            st = os.stat(tpl)
            return ("file", tpl, (st.st_mtime_ns, st.st_size))
        except OSError:
            return ("lost",)
    from . import baseace
    lib = baseace.library()
    if lib is not None and lib.has("weenies", s):
        return ("base", s)
    return ("lost",)


def work_out(rows, made, projects, name, folders, index, sources, lookups=None, name_of=None, record=None):
    """{wcid: Worked} for the plan's rows. `made` {wcid: the project's Item of its file}, `index` the project's
    `RefsIndex` (asked by the caller), `sources` a `SourceReader` (asked here for what is not read yet), `record`
    the encounter builder's stubs (`stubs.recorded()`)."""
    kept = index.kept if index is not None else None
    read = kept is not None and bool(folders) and kept.has_read(folders)
    out, wanted, tpls = {}, [], []

    def templates_of():
        if not tpls:
            from .weenie.newweenie import template_rows
            tpls.append(template_rows(projects))
        return tpls[0]

    for row in rows:
        item = made.get(row.wcid)
        if item is None:
            out[row.wcid] = Worked("planned")
            continue
        facts = kept.facts_at(item.found.path) if read else None
        if not read or (facts is None and index.busy):
            out[row.wcid] = Worked("reading")
            continue
        if facts is None or facts.plan is None:
            out[row.wcid] = Worked("unread")
            continue
        wf = facts.plan
        start = Start("none")
        if row.needs_tick("Look") or row.needs_tick("Icon"):
            job = _start_job(row, projects, name, templates_of)
            label = str(row.starts_from or "")
            if name_of is not None and isinstance(row.starts_from, int):
                label = f"{row.starts_from} {name_of(row.starts_from) or ''}".strip()
            if job[0] == "kept":
                sf = kept.facts_at(job[1])
                start = Start("found", sf.plan, label) if sf is not None and sf.plan is not None else Start("lost", None, label)
            elif job[0] == "stub":
                sf = stub_facts(job[1], projects, name, lookups)
                start = Start("found", sf, STUB_WORDS) if sf is not None else Start("lost", None, STUB_WORDS)
            elif job[0] in ("file", "base"):
                if sources is not None and sources.has(job):
                    sf = sources.get(job)
                    start = Start("found", sf, label) if sf is not None else Start("lost", None, label)
                else:
                    wanted.append(job)
                    out[row.wcid] = Worked("reading")
                    continue
            elif job[0] == "lost":
                start = Start("lost", None, label)
        placeholder = bool(wf.sha) and (wf.sha == row.made_as or _stub_still(item.found.path, wf.sha, record))
        out[row.wcid] = Worked("read", checks(row, wf, start, kept, folders), placeholder, wf.hidden)
    if wanted and sources is not None:
        sources.ask(wanted)
    return out


def _stub_still(path, sha, record):
    if not record:
        return False
    want = record.get(os.path.normcase(os.path.abspath(path)))
    return want is not None and not want[2] and want[1] == sha
