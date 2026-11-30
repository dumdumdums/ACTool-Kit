"""Indexing a folder of weenies fast enough to open one.

The list on the left needs two things from each file: its WCID and its name. Getting
them by parsing the file costs about 3 ms, which is nothing for one file and 66
seconds for the 20,773 in ACE-World - spent before the window can be used, because
the panel reopens its last folder on startup.

So the index reads what it needs and nothing else: the `weenie` row for the id, the
class name and the type, and the first type-1 row of the string table for the name.
That is about 0.05 ms a file, and `tests/test_index.py` checks it agrees with the
real parser on every weenie in the corpus rather than on a sample.

It also keeps a few yes-or-no facts about each weenie (`Entry.facts`, the bits
below), read from the same bytes while they are in hand, for the the Project panel
panel to tell a creature from an NPC and a generator from an item without opening
the file again. What each means in ACE (ACEmulator/ACE @ 212e05e):

* `HAS_ROWS`: the file inserts `weenie_properties_generator` rows. Any weenie with
  rows is a generator (`WorldObject_Generators.cs:27, 41-51`).
* `UNATTACKABLE`: PropertyBool Attackable is written False. Unwritten, it is true
  (`WorldObject_Properties.cs:1775-1779`).
* `TARGETS`: PropertyInt TargetingTactic is written and not 0 (unwritten is 0, None:
  `Monster_Awareness.cs:73-77`). A creature is an NPC when it is not attackable and
  its TargetingTactic is None (`Creature.cs:146`, `IsNPC`).
* `STAMPS`: an emote action on the weenie's own quest, any of the generated EmoteType
  names with "MyQuest" in them (StampMyQuest, InqMyQuest, EraseMyQuest,
  SetMyQuestCompletions...): the marks the encounter builder's controllers keep
  (`core/encounter/canvas.py`).
* `STARTS`: an emote action that starts or stops an event (StartEvent, StopEvent), or
  sends a LocalSignal from an emote set whose category is neither Death nor
  Generation - the author's definition of what a controller does, "sets timers so
  certain effects don't trigger all the time, triggers signals if the mob can't send a
  signal for some reason". A creature reporting its own spawning from its Generation
  set (the run when its generator makes it, `EmoteManager.cs:1933-1936`; the waves'
  reports) is not a controller for that. A set is the `weenie_properties_emote` row
  an action's `@parent_id` follows.

Those four are only looked for in the weenie types ACE makes a Creature of
(`WorldObjectFactory.cs:49-58, 127-130`: Creature, Cow, Vendor, Pet, CombatPet).

* hand label (`template_of`, three bits of `facts` from `TEMPLATE_SHIFT`): the
  PropertyString Template (5) when it is one of `TEMPLATES` (case ignored, singular
  or plural), on any weenie type. He writes `Template = 'Controller'` and
  `'Stopgap'` on his own, and the toolkit writes it on what it makes. In ACE the
  property is `[SendOnLogin][AssessmentProperty]`
  (`ACE.Entity/Enum/Properties/PropertyString.cs:5-7, 19-20`: sent to a player who
  appraises the object), the server's only logic that reads it is the `%mt` / `%tt`
  of emote text (`WorldObjects/Managers/EmoteManager.cs:1802-1805`), and
  `Factories/PlayerFactory.cs:136` sets it on players: a label on a weenie changes
  nothing the server does with it.
The property and emote numbers are the generated enums', never typed here.

Nothing here is used to edit or save. Opening a weenie still goes through
`parse_file`, which is the only thing that has been proved to round-trip.
"""
import hashlib
import json
import os
import re
from dataclasses import dataclass

from ..propmeta import ENUMS
from .sqlread import MAX_FILE_BYTES

# Matched against bytes: decoding 171 MB of SQL to find two numbers is most of the
# cost, so only the fragments that are actually wanted get decoded.
_WEENIE = re.compile(
    rb"INSERT\s+INTO\s+`weenie`\s*\([^)]*\)\s*VALUES\s*\(\s*(\d+)\s*,"
    rb"\s*'((?:[^']|'')*)'\s*,\s*(-?\d+)", re.I | re.S)
_STRING_BLOCK = re.compile(
    rb"INSERT\s+INTO\s+`weenie_properties_string`.*?;", re.I | re.S)
# (object_Id, 1, 'the name') - the padding ACE writes is why the \s* are there.
_NAME_ROW = re.compile(rb"\(\s*\d+\s*,\s*1\s*,\s*'((?:[^']|'')*)'", re.S)


HAS_ROWS, UNATTACKABLE, TARGETS, STAMPS, STARTS = 1, 2, 4, 8, 16
# The author's Template labels, in their bits' order (1 to 7; 0 is none recognised).
TEMPLATES = ("Controller", "Generator", "Placeholder", "Graphic", "Lever", "NPC", "Stopgap")
TEMPLATE_SHIFT = 5
TEMPLATE_MASK = 7 << TEMPLATE_SHIFT
_TEMPLATE_CODE = {}
for _i, _t in enumerate(TEMPLATES, 1):
    _TEMPLATE_CODE[_t.casefold()] = _TEMPLATE_CODE[(_t + "s").casefold()] = _i
CREATURE_TYPES = frozenset(ENUMS["WeenieType"][n] for n in ("Creature", "Cow", "Vendor", "Pet", "CombatPet"))
# Found with bytes.find, as ACE writes the table names: a lazy pattern over the whole
# file for each took the read of 50,000 files from 1.2s to 3.5s.
_GEN_TABLE, _BOOL_TABLE, _INT_TABLE = (b"`weenie_properties_generator`", b"`weenie_properties_bool`",
                                       b"`weenie_properties_int`")
_ACTION_TABLE = b"`weenie_properties_emote_action`"
_NOT_ATTACKABLE = re.compile(rb"\(\s*\d+\s*,\s*%d\s*,\s*(?:False|0)\b"
                             % ENUMS["PropertyBool"]["Attackable"], re.I)
_TACTIC = re.compile(rb"\(\s*\d+\s*,\s*%d\s*,\s*(-?\d+)" % ENUMS["PropertyInt"]["TargetingTactic"])
_EMOTE = ENUMS["EmoteType"]
_OWN_QUEST = frozenset(v for n, v in _EMOTE.items() if "MyQuest" in n)
_EVENTS = frozenset(_EMOTE[n] for n in ("StartEvent", "StopEvent"))
_SIGNAL = _EMOTE["LocalSignal"]
_DEATH = ENUMS["EmoteCategory"]["Death"]
_GENERATION = ENUMS["EmoteCategory"]["Generation"]
_TEMPLATE_ROW = re.compile(rb"\(\s*\d+\s*,\s*%d\s*,\s*'((?:[^']|'')*)'" % ENUMS["PropertyString"]["Template"])
_TEMPLATE_TYPE, _ATTACKABLE, _TACTIC_TYPE = (ENUMS["PropertyString"]["Template"], ENUMS["PropertyBool"]["Attackable"],
                                            ENUMS["PropertyInt"]["TargetingTactic"])
_EMOTE_TABLE = b"`weenie_properties_emote`"
# an action row of a type that matters (its type is group 1), and an emote set's category
_ACTION = re.compile(rb"\(\s*@parent_id\s*,\s*\d+\s*,\s*(%s)\b" % b"|".join(
    b"%d" % n for n in sorted(_OWN_QUEST | _EVENTS | {_SIGNAL})), re.I)
_CATEGORY = re.compile(rb"`weenie_properties_emote`[^;]*?VALUES\s*\(\s*\d+\s*,\s*(\d+)", re.I)

CACHE_VERSION = 8    # 6 added the facts, 7 STARTS and every own-quest action in STAMPS,
                     # 8 the Template label and Generation signals left out of STARTS


@dataclass
class Entry:
    path: str
    class_id: int
    name: str
    class_name: str
    type: int
    facts: int = 0          # HAS_ROWS, UNATTACKABLE, TARGETS, STAMPS, STARTS added together, and the label's bits

    def as_row(self):
        """What the file list holds: (path, wcid, name)."""
        return (self.path, self.class_id, self.name or self.class_name or "")


def _text(raw):
    return raw.decode("utf-8", "replace").replace("''", "'")


def _in_block(raw, table, pattern):
    """The pattern's first match inside the statement that names the table, or None."""
    at = raw.find(table)
    if at < 0:
        return None
    end = raw.find(b";", at)
    return pattern.search(raw, at, end if end >= 0 else len(raw))


def template_code(text):
    """The label's number (1 to 7) for a Template string, 0 for one not recognised."""
    return _TEMPLATE_CODE.get(" ".join(str(text or "").split()).casefold(), 0)


def label_of(text):
    """The word for a Template string ("stopgaps" is "Stopgap"), "" for one that is not one."""
    code = template_code(text)
    return TEMPLATES[code - 1] if code else ""


def template_of(facts):
    """hand label kept in the facts ("Controller"...), or "" for none."""
    code = (int(facts or 0) & TEMPLATE_MASK) >> TEMPLATE_SHIFT
    return TEMPLATES[code - 1] if code else ""


def facts_of(raw, wtype, strings=False):
    """The facts bits of one weenie file's bytes (module docstring). `strings`:
    the string table's match when the caller has it already (None for none)."""
    facts = HAS_ROWS if raw.find(_GEN_TABLE) >= 0 else 0
    label = _STRING_BLOCK.search(raw) if strings is False else strings
    if label:
        row = _TEMPLATE_ROW.search(label.group(0))
        if row:
            facts |= template_code(_text(row.group(1))) << TEMPLATE_SHIFT
    if wtype in CREATURE_TYPES:
        if _in_block(raw, _BOOL_TABLE, _NOT_ATTACKABLE):
            facts |= UNATTACKABLE
        row = _in_block(raw, _INT_TABLE, _TACTIC)
        if row and int(row.group(1)) != 0:
            facts |= TARGETS
        at = raw.find(_ACTION_TABLE)
        if at >= 0:
            for m in _ACTION.finditer(raw, at):
                kind = int(m.group(1))
                if kind in _OWN_QUEST:
                    facts |= STAMPS
                elif kind in _EVENTS:
                    facts |= STARTS
                else:
                    # a LocalSignal: sent from the set whose row last came before it
                    set_at = raw.rfind(_EMOTE_TABLE + b" (", 0, m.start())
                    c = _CATEGORY.match(raw, set_at) if set_at >= 0 else None
                    if c is None or int(c.group(1)) not in (_DEATH, _GENERATION):
                        facts |= STARTS
                if facts & STAMPS and facts & STARTS:
                    break
    return facts


def facts_of_weenie(w):
    """`facts_of` read from a weenie already parsed (`sqlread.parse`) instead of its
    file's bytes: the same bits by the same rules, for a reader that has the parsed
    weenie in hand and not the text (the encounter reader, and a draft's weenies,
    which have no file yet). `tests/test_encounter_add.py` holds the two to the same
    answer on every weenie it has."""
    got = HAS_ROWS if w.rows("weenie_properties_generator") else 0
    template = next((r.get("value") for r in w.rows("weenie_properties_string")
                     if r.get("type") == _TEMPLATE_TYPE), None)
    got |= template_code(template) << TEMPLATE_SHIFT
    if w.type in CREATURE_TYPES:
        attackable = next((r.get("value") for r in w.rows("weenie_properties_bool")
                           if r.get("type") == _ATTACKABLE), None)
        if attackable is not None and not attackable:
            got |= UNATTACKABLE
        tactic = next((r.get("value") for r in w.rows("weenie_properties_int")
                       if r.get("type") == _TACTIC_TYPE), None)
        if tactic:
            got |= TARGETS
        for es in w.emotes:
            cat = es.fields.get("category")
            for a in es.actions:
                t = a.get("type")
                if t in _OWN_QUEST:
                    got |= STAMPS
                elif t in _EVENTS:
                    got |= STARTS
                elif t == _SIGNAL and cat not in (_DEATH, _GENERATION):
                    got |= STARTS
    return got


def scan_file(path):
    """An Entry, or None if the file does not define a weenie.

    Deliberately forgiving: a file this cannot read is left out of the list rather
    than reported, because an index is not the place to fail a folder.

    A file over the parser's size limit is left out unread. It could not be opened
    anyway, and reading it would cost its whole size in memory - a stray database
    dump in a weenie folder would be read in full just to be dropped.
    """
    try:
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return None
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    m = _WEENIE.search(raw)
    if not m:
        return None
    name = ""
    block = _STRING_BLOCK.search(raw)
    if block:
        row = _NAME_ROW.search(block.group(0))
        if row:
            name = _text(row.group(1))
    wtype = int(m.group(3))
    return Entry(path, int(m.group(1)), name, _text(m.group(2)), wtype, facts_of(raw, wtype, block))


def iter_sql_files(folder, recursive=True):
    """Every .sql file under a folder, in a stable order, skipping dot-directories."""
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
        for name in sorted(names):
            if name.lower().endswith(".sql"):
                yield os.path.join(dirpath, name)
        if not recursive:
            break


class Cache:
    """Index results from last time, keyed by path, size and mtime.

    A weenie file that has not changed is not read again, which turns reopening a
    large folder from seconds into nothing. The key includes the size as well as the
    mtime because mtime alone has one-second granularity on some filesystems.
    """

    def __init__(self, path):
        self.path = path
        self.data = {}
        self.hits = 0
        self.misses = 0
        # Whether anything differs from the file: reopening an unchanged folder
        # rewrote all of it - 4.1MB and 0.44s for 20,773 weenies - to say the
        # same thing again.
        self.changed = True
        self._load()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as fh:
                blob = json.load(fh)
        except (OSError, ValueError):
            return
        if isinstance(blob, dict) and blob.get("version") == CACHE_VERSION:
            got = blob.get("files")
            if isinstance(got, dict):
                self.data = got
                self.changed = False

    def get(self, path, st):
        row = self.data.get(path)
        if not row or len(row) != 7 or row[0] != st.st_size or row[1] != int(st.st_mtime):
            return None
        if st.st_size > MAX_FILE_BYTES:
            return None             # cached before the limit existed; the rescan drops it
        self.hits += 1
        return Entry(path, row[2], row[3], row[4], row[5], row[6])

    def put(self, entry, st):
        self.misses += 1
        self.changed = True
        self.data[entry.path] = [st.st_size, int(st.st_mtime), entry.class_id,
                                 entry.name, entry.class_name, entry.type, entry.facts]

    def forget(self, path):
        if self.data.pop(path, None) is not None:
            self.changed = True

    def save(self, keep=None):
        """Write the cache, dropping entries for files that are no longer there.

        Never raises: an index that cannot be cached is slower, not broken. Writes
        nothing when nothing changed since it was read.
        """
        if keep is not None:
            kept = {k: v for k, v in self.data.items() if k in keep}
            if len(kept) != len(self.data):
                self.changed = True
            self.data = kept
        if not self.changed:
            return
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                # dumps, not dump: the same text from the C encoder (dump runs
                # Python's own), 0.03s against 0.08s for 50,331 entries
                fh.write(json.dumps({"version": CACHE_VERSION, "files": self.data}))
            os.replace(tmp, self.path)
            self.changed = False
        except (OSError, ValueError, TypeError):
            pass


def index_folder(folder, recursive=True, cache=None, on_batch=None,
                 should_stop=None, batch=1000, entries=None, unread=None):
    """[(path, wcid, name)] for a folder.

    `on_batch(rows, done, total)` is called as results arrive, so a caller can show
    them while the rest is still being read. `should_stop()` ends the walk early and
    whatever has been found so far is returned - which is what makes switching
    folders feel instant rather than making you wait for the one you just left.

    A caller that wants more than the rows hands in lists to fill: `entries` takes
    each file's whole entry (class name and type too), in the order walked, and
    `unread` the path of each file reached that gave none. Asking the cache again
    for them afterwards cost a second `os.stat` of every file and a second walk.
    """
    files = list(iter_sql_files(folder, recursive))
    total = len(files)
    rows, pending, seen = [], [], set()
    for i, path in enumerate(files, 1):
        if should_stop is not None and should_stop():
            break
        seen.add(path)
        entry = None
        if cache is not None:
            try:
                st = os.stat(path)
            except OSError:
                if unread is not None:
                    unread.append(path)
                continue
            entry = cache.get(path, st)
            if entry is None:
                entry = scan_file(path)
                if entry is not None:
                    cache.put(entry, st)
        else:
            entry = scan_file(path)
        if entry is None:
            if cache is not None:
                cache.forget(path)
            if unread is not None:
                unread.append(path)
            continue
        if entries is not None:
            entries.append(entry)
        row = entry.as_row()
        rows.append(row)
        pending.append(row)
        if on_batch is not None and len(pending) >= batch:
            on_batch(pending, i, total)
            pending = []
    if on_batch is not None and pending:
        on_batch(pending, total, total)
    if cache is not None:
        cache.save(keep=seen)
    rows.sort(key=lambda r: (r[1], r[2]))
    return rows, total


def names_said(paths, limit=3):
    """Which files, for a status line: ": A.sql, B.sql, C.sql and 4 more", or ""
    with none. Each of
    `paths` is a path, or a (path, why) pair whose reason follows the name, the
    path taken out of it."""
    said = []
    for p in list(paths)[:limit]:
        path, why = (p, "") if isinstance(p, str) else (p[0], p[1])
        # the reason often begins with the whole path again ("C:\\…\\A.sql, line 5,
        # column 8: …"): a long word with no space in it, which a wrapped status line
        # cannot break
        why = str(why).replace(path, "").lstrip(": ,")
        said.append(os.path.basename(path) + (f" ({why})" if why else ""))
    if not said:
        return ""
    more = len(paths) - len(said)
    return ": " + ", ".join(said) + (f" and {more:,} more" if more > 0 else "")


def cache_path_for(folder, root):
    """Where a folder's cache lives: one file per folder, named after it.

    The digest is sha1 and not `hash()`, which is seeded per process for strings:
    that would hand every run a different filename and the cache would never once
    be read.
    """
    full = os.path.abspath(folder)
    safe = re.sub(r"[^0-9A-Za-z]+", "-", full).strip("-")
    stamp = hashlib.sha1(full.encode("utf-8")).hexdigest()[:10]
    return os.path.join(root, f"{safe[-60:]}-{stamp}.json")
