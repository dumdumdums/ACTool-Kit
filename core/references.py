"""A weenie's References, both ways (step 7 of the window's rebuild, piece 3, "mock ups look good", the drawing "References"): what a weenie names, and what in
the current project names it. The weenie tab shows them under its right pane's second heading,
"References" (`panels/weenie/references.py`); this module works them out and keeps the project's part.

**This weenie names** (`names_of`, pure, worked from the tab's weenie as it is now, unsaved edits and
all): quests, events and other weenies, each with a small word saying why. Only fields ACE's own code
reads as such, confirmed in his fork (ACEmulator/ACE @ 7aab12b, paths under `Source/`):

* a quest: an emote action's `message` in the types that hand it to a QuestManager - Inq(My)Quest,
  Inq(My)QuestSolves, Inq(My)QuestBitsOn/Off, InqFellowQuest, Stamp(My)Quest, StampFellowQuest,
  Update(My)Quest, UpdateFellowQuest, Erase(My)Quest, Increment(My)Quest, Decrement(My)Quest,
  Set(My)QuestBitsOn/Off, Set(My)QuestCompletions (`ACE.Server/WorldObjects/Managers/
  EmoteManager.cs:304-310, 345-351, 420-426, 501-516, 621-676, 1206-1232, 1253-1278, 1431-1486`),
  its name what comes before any "@" (`QuestManager.GetQuestName`, `ACE.Server/Managers/
  QuestManager.cs:495-503`); and PropertyString Quest (33), stamped when the thing is picked up or
  opened (`ACE.Server/WorldObjects/Player_Inventory.cs:1256-1262`, `Chest.cs:150-160`), and
  QuestRestriction (37), asked before a portal or a pick-up (`Portal.cs:247-256`,
  `Player_Inventory.cs:1209`);
* an event: StartEvent (23), StopEvent (24) and InqEvent (51), the name in `message`
  (`EmoteManager.cs:478-481, 1288-1295`), and the generator property GeneratorEvent (34), which ACE
  follows only with GeneratorTimeType (142) Event (`ACE.Server/WorldObjects/WorldObject_Generators.cs:
  345-355, 400-411`): with any other time type it is listed with a word saying it is not followed.
  An event's name is what comes before any "@", told apart ignoring case (`core.encounter.model`'s
  `event_name`, `event_key`, cited there);
* a weenie by WCID: the fields Rename… changes, each cited in `core/weenie/rename.py` (`FIELDS`):
  a generator row (not one with the Treasure bit, whose number is a treasure table), a create-list
  row, an emote set's item (a Give or Refuse set), the Give, TakeItems and InqOwnsItems actions,
  PropertyDataId UseCreateItem (38) and AlternateCurrency (57), PropertyInt PetClass (266).

**Named by** (`Kept.named_by`, of the saved files): the current project's files that name the WCID -
Weenies (the fields above), EmoteScript files (the same emote fields, an `.es` read by
`core.weenie.emotescript.parse`; an `.es` that is the copy beside a weenie already listed is not
listed again, as the Quest row tab's Used by does, `core/questuse.py`), Landblocks
(`landblock_instance.weenie_Class_Id`, what ACE creates there: `ACE.Server/Factories/
WorldObjectFactory.cs:283`), Recipes (`recipe.success_W_C_I_D` and `fail_W_C_I_D`, what a success or
a failure makes: `ACE.Server/Managers/RecipeManager.cs:1032`; `cook_book.source_W_C_I_D` and
`target_W_C_I_D`, the pair a recipe is looked up by: `ACE.Database/WorldDatabaseWithEntityCache.cs:
295-303, 335-341`) and Treasure tables (`treasure_wielded.weenie_Class_Id`, what is made and wielded:
`ACE.Server/WorldObjects/WorldObject_Equipment.cs:158-160`). This project only; Base ACE is not
searched. Its quest and event files are kept too, so a quest or an event named opens as its tab.

**Where the work happens.** One index for the whole window (`shared()`), kept across tabs and
projects for as long as the program runs, never saved to disk: a read walks the project's folders on a
thread of its own (`RefsIndex.ask`, `gcwindow.install()` first), looks at each `.sql` and `.es` file's
modified time and size, and reads again only the files whose time or size changed (and drops the
files gone); a file over `questuse.MAX_BYTES` is not read, and at most `questuse.MAX_FILES` are looked
at (`complete` False past that). What a read found is put in place on the window's thread
(`Kept.apply`), which also makes the WCID-to-files map once, so a tab's question is a dictionary look-up.
The Plan tab holds the same index (piece 5 of "Home and Plan"): a weenie file's `Facts` carry its
`core.planfacts.WeenieFacts` and a landblock's how many places each weenie has, read with the rest, so the
Plan reads no file of its own. A tab asks when its References heading is shown and when a save is told (`Projects.watch_scans`);
the read stops when the last tab holding it lets go, and as the application quits (stopped and
waited for, as `core.questrows.UseReader` is).
"""
import os
import re
import threading
import time
import weakref

from PySide6.QtCore import QCoreApplication, QObject, Signal

from core import gcwindow, questuse
from core.enums._generated import ENUMS
from core.folderwalk import PLACEHOLDER
from core.weenie import rename as RN

# ---- the kinds, as the drawing heads them --------------------------------------------------------
QUESTS, EVENTS, WEENIES = "Quests", "Events", "Weenies"
SCRIPTS, LANDBLOCKS, RECIPES, TREASURE = "EmoteScript files", "Landblocks", "Recipes", "Treasure tables"
NAMES_KINDS = (QUESTS, EVENTS, WEENIES)                          # "This weenie names", in order
NAMED_BY_KINDS = (WEENIES, SCRIPTS, LANDBLOCKS, RECIPES, TREASURE)  # "Named by", in order
QUEST_FILE, EVENT_FILE = "quest", "event"                        # kept to open a name as its tab

# how a row opens (`Ref.how`)
OPEN_WEENIE, OPEN_BASE, OPEN_ES, OPEN_LANDBLOCK = "weenie", "base", "es", "landblock"
OPEN_QUEST, OPEN_EVENT, OPEN_RECIPE, OPEN_TREASURE = "quest", "event", "recipe", "treasure"
# a row opened as a tab of another panel's middle part: (the panel's id, its part's title or None for its first)
TAB_OF = {OPEN_LANDBLOCK: ("placement", None)}       # a quest row and an event go through the hand-off

_ET = ENUMS["EmoteType"]
_CAT_NAME = {v: k for k, v in ENUMS["EmoteCategory"].items()}
_PS = ENUMS["PropertyString"]
QUEST_STRING, QUEST_RESTRICTION, GENERATOR_EVENT = _PS["Quest"], _PS["QuestRestriction"], _PS["GeneratorEvent"]
GENERATOR_TIME_TYPE = ENUMS["PropertyInt"]["GeneratorTimeType"]          # 142
TIME_EVENT = ENUMS["GeneratorTimeType"]["Event"]                         # 3
_ASKS = ("InqQuest", "InqMyQuest", "InqQuestSolves", "InqMyQuestSolves", "InqQuestBitsOn", "InqQuestBitsOff",
         "InqMyQuestBitsOn", "InqMyQuestBitsOff", "InqFellowQuest")
_STAMPS = ("StampQuest", "StampMyQuest", "StampFellowQuest", "UpdateQuest", "UpdateMyQuest", "UpdateFellowQuest")
_CHANGES = ("EraseQuest", "EraseMyQuest", "IncrementQuest", "IncrementMyQuest", "DecrementQuest", "DecrementMyQuest",
            "SetQuestBitsOn", "SetQuestBitsOff", "SetMyQuestBitsOn", "SetMyQuestBitsOff", "SetQuestCompletions",
            "SetMyQuestCompletions")
# an emote type that names a quest in its message -> the word beside it
QUEST_TYPES = {**{_ET[n]: "emote asks" for n in _ASKS}, **{_ET[n]: "emote stamps" for n in _STAMPS},
               **{_ET[n]: "emote changes" for n in _CHANGES}}
EVENT_TYPES = {_ET["StartEvent"]: "emote starts", _ET["StopEvent"]: "emote stops", _ET["InqEvent"]: "emote asks"}
QUEST_PROPERTY, RESTRICTION_PROPERTY = "its Quest", "QuestRestriction"
GENERATOR_FOLLOWS, GENERATOR_NOT = "generator", "GeneratorEvent, not followed"
# a WCID's words (the drawing's "generator row", "create list", "emote give")
WCID_ACTIONS = {RN.GIVE: "emote give", RN.TAKE_ITEMS: "emote takes", RN.INQ_OWNS_ITEMS: "emote asks"}
SET_WORDS = "{category} set"                      # an emote set's item: "Give set", "Refuse set"
DID_WORDS = {38: "UseCreateItem", 57: "AlternateCurrency"}
PET_WORDS = "PetClass"
GENERATOR_ROW, CREATE_LIST = "generator row", "create list"
# the other files' fields (Named by)
LANDBLOCK_WORDS = "placed"
RECIPE_WORDS = {"success_W_C_I_D": "success makes", "fail_W_C_I_D": "failure makes",
                "source_W_C_I_D": "used", "target_W_C_I_D": "used on"}
TREASURE_WORDS = "wielded"                         # the file is named for its type
_TABLES = {"landblock_instance": LANDBLOCKS, "recipe": RECIPES, "cook_book": RECIPES,
           "treasure_wielded": TREASURE, "quest": QUEST_FILE, "event": EVENT_FILE}
# a DELETE ahead of the rows (a landblock's by its hex number, a quest's or event's by its name): the generic
# reader takes a decimal number only there, and nothing here needs the line
_DELETES = re.compile(r"DELETE\s+FROM\s+`[^`]*`\s+WHERE\s+[^;]*;", re.I)
_TABLE_WORDS = re.compile(r"INSERT\s+INTO\s+`(landblock_instance|recipe|cook_book|treasure_wielded|quest|event)`", re.I)


def quest_name(text):
    """A quest as ACE looks it up: what comes before any "@" (`QuestManager.GetQuestName`)."""
    text = str(text or "")
    return text.split("@", 1)[0].strip()


def _int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    try:
        return int(str(v).strip(), 0)
    except (TypeError, ValueError):
        return None


def joined(words):
    """A row's small words, one string: "emote stamps, asks" where they share their first word."""
    words = list(words)
    if len(words) > 1:
        first = words[0].split(" ", 1)[0]
        if all(w.startswith(first + " ") for w in words):
            return first + " " + ", ".join(w[len(first) + 1:] for w in words)
    return ", ".join(words)


def _add(out, key, why, fold=None):
    """One row a key, its words joined in the order met."""
    k = fold(key) if fold else key
    for row in out:
        if (fold(row[0]) if fold else row[0]) == k:
            if why not in row[1]:
                row[1].append(why)
            return
    out.append([key, [why]])


def sets_wcids(sets, out):
    """The WCIDs an emote list names (an emote set's item, the Give, TakeItems and InqOwnsItems
    actions: `rename.FIELDS`), added to `out` [[wcid, [words]]]."""
    for es in sets or ():
        fields = getattr(es, "fields", None) or {}
        w = _int(fields.get("weenie_Class_Id"))
        if w:
            cat = _CAT_NAME.get(_int(fields.get("category")), "emote")
            _add(out, w, SET_WORDS.format(category=cat))
        for a in getattr(es, "actions", None) or ():
            t = _int(a.get("type"))
            if t in WCID_ACTIONS:
                w = _int(a.get("weenie_Class_Id"))
                if w:
                    _add(out, w, WCID_ACTIONS[t])
    return out


def weenie_wcids(weenie):
    """[[wcid, [words]]] of the WCIDs a weenie names, in the order of the tables."""
    out = []
    for row in weenie.rows("weenie_properties_generator"):
        if (_int(row.get("where_Create")) or 0) & RN.TREASURE:
            continue                                   # a treasure table's number, not a weenie's
        w = _int(row.get("weenie_Class_Id"))
        if w:
            _add(out, w, GENERATOR_ROW)
    for row in weenie.rows("weenie_properties_create_list"):
        w = _int(row.get("weenie_Class_Id"))
        if w:
            _add(out, w, CREATE_LIST)
    sets_wcids(weenie.emotes, out)
    for row in weenie.rows("weenie_properties_d_i_d"):
        t = _int(row.get("type"))
        if t in DID_WORDS and _int(row.get("value")):
            _add(out, _int(row.get("value")), DID_WORDS[t])
    for row in weenie.rows("weenie_properties_int"):
        if _int(row.get("type")) == 266 and _int(row.get("value")):
            _add(out, _int(row.get("value")), PET_WORDS)
    return out


def names_of(weenie):
    """{QUESTS: [[name, [words]]], EVENTS: [...], WEENIES: [[wcid, [words]]]} a weenie names."""
    quests, events = [], []
    if weenie is None:
        return {QUESTS: quests, EVENTS: events, WEENIES: []}
    strings = weenie.props("weenie_properties_string")
    for es in weenie.emotes:
        for a in es.actions or ():
            t = _int(a.get("type"))
            if t in QUEST_TYPES:
                name = quest_name(a.get("message"))
                if name:
                    _add(quests, name, QUEST_TYPES[t])
            elif t in EVENT_TYPES:
                name = quest_name(a.get("message"))
                if name:
                    _add(events, name, EVENT_TYPES[t], str.casefold)
    for prop, words in ((QUEST_STRING, QUEST_PROPERTY), (QUEST_RESTRICTION, RESTRICTION_PROPERTY)):
        name = quest_name(strings.get(prop))
        if name:
            _add(quests, name, words)
    ev = quest_name(strings.get(GENERATOR_EVENT))
    if ev:
        follows = _int(weenie.props("weenie_properties_int").get(GENERATOR_TIME_TYPE)) == TIME_EVENT
        _add(events, ev, GENERATOR_FOLLOWS if follows else GENERATOR_NOT, str.casefold)
    return {QUESTS: quests, EVENTS: events, WEENIES: weenie_wcids(weenie)}


# ---- one file of the project ---------------------------------------------------------------------
class Facts:
    """What one file is and what it names: `kind` (a kind above, QUEST_FILE or EVENT_FILE), the
    weenie's WCID, its words on a row, [(wcid, words)] it names, and a quest's or event's name.
    For a landblock, `counts` {wcid: how many places}; for a weenie that reads, `plan` its
    `core.planfacts.WeenieFacts` (what the Plan works out a weenie has, read here on the same
    thread so no file is read twice). `ids`, for a landblock, recipe or treasure table file, the numbers
    the Plan's "Other things" tab asks for ("Home and Plan", piece 6; `Kept.numbered_file`)."""
    __slots__ = ("kind", "wcid", "label", "names", "key", "counts", "plan", "ids")

    def __init__(self, kind, label, names=(), wcid=None, key=None):
        self.kind, self.label, self.names, self.wcid, self.key = kind, label, list(names), wcid, key
        self.counts, self.plan = {}, None
        self.ids = ()          # a landblock's four hex digits, a recipe's ids, a treasure table's types (lower case text)


def _stem(path):
    return os.path.splitext(os.path.basename(path))[0]


def facts_of(path, text=None):
    """The `Facts` of one `.sql` or `.es` file, or None for a file that is none of the kinds (or does
    not read)."""
    ext = os.path.splitext(path)[1].lower()
    if text is None:
        text = questuse._read(path)
    if not text:
        return None
    if ext == ".es":
        from core.weenie.emotescript import parse
        try:
            sets = parse(text).sets
        except Exception:     # noqa: BLE001 - a script that does not read names nothing
            return None
        return Facts(SCRIPTS, os.path.basename(path), [(w, joined(ws)) for w, ws in sets_wcids(sets, [])])
    m = questuse._WEENIE_ID.search(text)
    if m:
        from core.weenie.sqlread import parse
        try:
            w = parse(text, path)
        except Exception:     # noqa: BLE001 - a weenie that does not read: known by its number alone
            return Facts(WEENIES, _stem(path), (), int(m.group(1)))
        out = Facts(WEENIES, _stem(path), [(x, joined(ws)) for x, ws in weenie_wcids(w)], w.class_id)
        from core import planfacts
        out.plan = planfacts.of_weenie(w, text)
        return out
    if not _TABLE_WORDS.search(text):
        return None
    from core.weenie.sqlread import iter_statements
    kind, names, key, counts, ids = None, [], None, {}, []
    try:
        for st, table, _cols, rows in iter_statements(_DELETES.sub("", text), path):
            if st != "insert" or table not in _TABLES:
                continue
            kind = kind or _TABLES[table]
            for r in rows:
                if table == "landblock_instance":
                    w = _int(r.get("weenie_Class_Id"))
                    if w:
                        names.append((w, LANDBLOCK_WORDS))
                        counts[w] = counts.get(w, 0) + 1
                elif table in ("recipe", "cook_book"):
                    if table == "recipe" and _int(r.get("id")) is not None:
                        ids.append(str(_int(r.get("id"))))
                    for col, words in RECIPE_WORDS.items():
                        w = _int(r.get(col))
                        if w:
                            names.append((w, words))
                elif table == "treasure_wielded":
                    if _int(r.get("treasure_Type")) is not None:
                        ids.append(str(_int(r.get("treasure_Type"))))
                    w = _int(r.get("weenie_Class_Id"))
                    if w:
                        names.append((w, TREASURE_WORDS))
                elif key is None:
                    key = str(r.get("name") or "")
    except Exception:         # noqa: BLE001 - SQL that does not read names nothing
        return None
    if kind is None:
        return None
    label = _stem(path)
    if kind == LANDBLOCKS and len(label) == 4:
        label = _landblock_words(label)
        ids = [_stem(path).lower()]
    seen, uniq = set(), []
    for w, words in names:                          # one row a WCID and words: a landblock places many
        if (w, words) not in seen:
            seen.add((w, words))
            uniq.append((w, words))
    out = Facts(kind, label, uniq, key=key)
    out.counts = counts
    out.ids = tuple(dict.fromkeys(ids))
    return out


_shipped = None


def _landblock_words(hexes):
    """"A9B4 <its name>" from the shipped names (`core.dungeonnames`), else the four digits."""
    global _shipped
    try:
        lb = int(hexes, 16)
    except ValueError:
        return hexes
    if _shipped is None:
        from core import dungeonnames
        _shipped = dungeonnames.load()
    names = _shipped.get(lb) or ()
    return f"{hexes.upper()} {names[0]}" if names else hexes.upper()


def _key(path):
    return os.path.normcase(os.path.normpath(path))


def walk(folders, stamps, should_stop=None):
    """The thread's part of a read: every `.sql`, `.es` and blank placeholder's file under `folders`, each read again only when
    its (modified time, size) is not `stamps`' for it. Returns ({key: (stamp, path, Facts or None)}
    read, {key} seen, complete, files read)."""
    got, seen, complete, count, read = {}, set(), True, 0, 0
    for folder in folders:
        for root, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for f in sorted(files):
                if os.path.splitext(f)[1].lower() not in (".sql", ".es", PLACEHOLDER):
                    continue           # a blank placeholder's file is a weenie of the project too
                path = os.path.join(root, f)
                key = _key(path)
                if key in seen:
                    continue
                if should_stop is not None and should_stop():
                    return got, seen, False, read
                count += 1
                if count > questuse.MAX_FILES:
                    return got, seen, False, read
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                seen.add(key)
                stamp = (st.st_mtime_ns, st.st_size)
                if stamps.get(key) == stamp:
                    continue
                read += 1
                try:
                    facts = facts_of(path)
                except Exception:   # noqa: BLE001 - one file that does not read is not the project's end
                    facts = None
                got[key] = (stamp, path, facts)
    return got, seen, complete, read


class Ref:
    """One row of References: its kind, its words, the small word beside it, the file it opens (or
    None), how it opens (`OPEN_*`, or None: nothing to open) and what it is (a WCID or a name)."""
    __slots__ = ("kind", "text", "why", "path", "how", "target")

    def __init__(self, kind, text, why, path, how, target):
        self.kind, self.text, self.why, self.path, self.how, self.target = kind, text, why, path, how, target

    def __repr__(self):
        return f"Ref({self.kind!r}, {self.text!r}, {self.why!r})"


_OPENS = {WEENIES: OPEN_WEENIE, SCRIPTS: OPEN_ES, LANDBLOCKS: OPEN_LANDBLOCK, RECIPES: OPEN_RECIPE,
          TREASURE: OPEN_TREASURE}


class Kept:
    """The project's files as last read (window's thread only): {key: (stamp, path, Facts or None)},
    and the maps made from them when a read comes in."""

    def __init__(self):
        self.files = {}
        self.read_whole = set()          # folders (normalised) read whole at least once
        self.read_partly = set()         # folders whose last read ended at MAX_FILES
        self._by_target = {}             # wcid -> [key] of the files naming it
        self._weenie_file = {}           # wcid -> [key] of the project's files of that weenie
        self._named = {}                 # (QUEST_FILE|EVENT_FILE, folded name) -> [key]
        self._numbered = {}              # (LANDBLOCKS|RECIPES|TREASURE, id text) -> [key]

    def stamps(self):
        return {k: v[0] for k, v in self.files.items()}

    def apply(self, folders, got, seen, complete):
        """A read's result put in place: files read again replaced, files gone from a folder read
        whole dropped, the maps made again."""
        self.files.update(got)
        roots = [_key(f) for f in folders]
        if complete:
            for k in [k for k in self.files if k not in seen and _under(k, roots)]:
                del self.files[k]
            self.read_whole.update(roots)
            self.read_partly.difference_update(roots)
        else:                                 # past MAX_FILES (a read stopped is never applied)
            self.read_partly.update(roots)
        by, wf, named, numbered = {}, {}, {}, {}
        for k, (_s, _p, facts) in self.files.items():
            if facts is None:
                continue
            for i in facts.ids:
                numbered.setdefault((facts.kind, i), []).append(k)
            for w, _words in facts.names:
                lst = by.setdefault(w, [])
                if not lst or lst[-1] != k:
                    lst.append(k)
            if facts.kind == WEENIES and facts.wcid is not None:
                wf.setdefault(facts.wcid, []).append(k)
            elif facts.kind in (QUEST_FILE, EVENT_FILE) and facts.key:
                named.setdefault((facts.kind, quest_name(facts.key).casefold()), []).append(k)
        self._by_target, self._weenie_file, self._named, self._numbered = by, wf, named, numbered

    def has_read(self, folders):
        """Whether every folder has been read (whole, or as far as MAX_FILES)."""
        return bool(folders) and all(_key(f) in self.read_whole or _key(f) in self.read_partly for f in folders)

    def partly(self, folders):
        """Whether a folder's last read stopped at MAX_FILES."""
        return any(_key(f) in self.read_partly for f in folders)

    def _mine(self, keys, folders):
        roots = [_key(f) for f in folders]
        return sorted((k for k in keys if _under(k, roots)), key=lambda k: self.files[k][1].casefold())

    def weenie_file(self, wcid, folders):
        """The project's file of that weenie (the first by path), or None."""
        keys = self._mine(self._weenie_file.get(wcid, ()), folders)
        return self.files[keys[0]][1] if keys else None

    def weenie_label(self, wcid, folders):
        keys = self._mine(self._weenie_file.get(wcid, ()), folders)
        return self.files[keys[0]][2].label if keys else None

    def facts_at(self, path):
        """The `Facts` of the file at `path` as last read, or None (not read yet, or none of the kinds)."""
        got = self.files.get(_key(path))
        return got[2] if got is not None else None

    def naming(self, wcid, folders):
        """[(path, Facts)] of the files under `folders` naming `wcid`, in path order (every kind)."""
        return [(self.files[k][1], self.files[k][2]) for k in self._mine(self._by_target.get(int(wcid), ()), folders)]

    def named_file(self, kind, name, folders):
        """The project's quest (QUEST_FILE) or event (EVENT_FILE) file of that name, or None."""
        keys = self._mine(self._named.get((kind, quest_name(name).casefold()), ()), folders)
        return self.files[keys[0]][1] if keys else None

    def numbered_file(self, kind, ident, folders):
        """The project's landblock (LANDBLOCKS, by its four hex digits in lower case), recipe (RECIPES, by
        its id) or treasure table (TREASURE, by its treasure type) file of that number, or None."""
        keys = self._mine(self._numbered.get((kind, str(ident)), ()), folders)
        return self.files[keys[0]][1] if keys else None

    def named_by(self, wcid, folders):
        """{kind: [Ref]} of the files under `folders` naming `wcid`, each kind in path order; an `.es`
        that is the copy beside a weenie file listed is left out (that weenie stands for it)."""
        out = {k: [] for k in NAMED_BY_KINDS}
        keys = self._mine(self._by_target.get(int(wcid), ()), folders)
        from core import emotefiles
        copies = set()
        for k in keys:
            facts = self.files[k][2]
            if facts.kind == WEENIES:
                copies.add(_key(emotefiles.script_path(self.files[k][1])))
        for k in keys:
            _s, path, facts = self.files[k]
            if facts.kind not in out or (facts.kind == SCRIPTS and k in copies):
                continue
            words = []
            for w, ws in facts.names:
                if w == wcid and ws not in words:
                    words.append(ws)
            out[facts.kind].append(Ref(facts.kind, facts.label, joined(words), path, _OPENS[facts.kind], wcid))
        return out


def names_refs(names, kept, folders, weenie_names=None):
    """{kind: [Ref]} of "This weenie names" (`names_of`'s), each found in the project where it can be:
    a quest or event its file (opened as its tab; None to open where the project has none), a weenie
    its project file, else one of Base ACE's by its WCID, named from the project or the names given."""
    out = {k: [] for k in NAMES_KINDS}
    for kind, file_kind, how in ((QUESTS, QUEST_FILE, OPEN_QUEST), (EVENTS, EVENT_FILE, OPEN_EVENT)):
        for name, words in names.get(kind, ()):
            path = kept.named_file(file_kind, name, folders) if kept is not None else None
            out[kind].append(Ref(kind, name, joined(words), path, how if path else None, name))
    for wcid, words in names.get(WEENIES, ()):
        path = kept.weenie_file(wcid, folders) if kept is not None else None
        if path:
            label = kept.weenie_label(wcid, folders)
            if label.split(" ", 1)[0] != str(wcid):
                label = f"{wcid} {label}"
        else:
            name = (weenie_names or {}).get(wcid)
            label = f"{wcid} {name}" if name else str(wcid)
        out[WEENIES].append(Ref(WEENIES, label, joined(words), path, OPEN_WEENIE if path else OPEN_BASE, wcid))
    return out


def _under(key, roots):
    return any(key == r or key.startswith(r.rstrip("\\/") + os.sep) for r in roots)


# ---- the window's one index, read on a thread ----------------------------------------------------
class RefsIndex(QObject):
    """The kept index and its reader: `ask(folders)` reads on a thread of its own (a newer ask while
    one is under way is read once it ends), `changed` on the window's thread when a read is in,
    `stop` stops and waits. Tabs `hold` it; the last to `let_go` stops it."""
    changed = Signal()
    _came = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.kept = Kept()
        self._job = 0
        self._thread = None
        self._stop = False
        self._again = None
        self._holders = weakref.WeakSet()
        self.reads = 0                 # reads started, for the suites
        self.last_read = 0             # files read (not only looked at) by the last read
        self.last_ms = None            # the last read's time on its thread, in ms
        self.last_apply_ms = None      # putting it in place on the window's thread, in ms
        self.last_complete = True
        self._came.connect(self._in)

    @property
    def busy(self):
        """A read started and not yet put in place (or stopped)."""
        return self._thread is not None

    def hold(self, who):
        self._holders.add(who)

    def let_go(self, who):
        self._holders.discard(who)
        if not len(self._holders):
            self.stop()

    def ask(self, folders):
        """Read `folders` again (only what changed), on the thread. Whether a read was started."""
        folders = [f for f in (folders or ()) if f]
        if not folders:
            return False
        if self.busy:
            self._again = folders
            return False
        self._stop = False
        self._job += 1
        self.reads += 1
        number, stamps, me = self._job, self.kept.stamps(), self

        def run():
            t0 = time.perf_counter()
            try:
                got = walk(folders, stamps, lambda: me._stop or me._job != number)
            except Exception:   # noqa: BLE001 - a folder gone mid-read: nothing found, not whole
                got = ({}, set(), False, 0)
            if not me._stop:
                me._came.emit(number, (folders, got, (time.perf_counter() - t0) * 1000.0))

        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self._thread = threading.Thread(target=run, name="weenie-references", daemon=True)
        self._thread.start()
        return True

    def _in(self, number, payload):
        if number != self._job or self._stop:
            return
        folders, (got, seen, complete, read), ms = payload
        t0 = time.perf_counter()
        self.kept.apply(folders, got, seen, complete)
        self.last_apply_ms = (time.perf_counter() - t0) * 1000.0
        self.last_read, self.last_ms, self.last_complete = read, ms, complete
        again, self._again = self._again, None
        if self._thread is not None:
            self._thread.join(1)
            self._thread = None
        self.changed.emit()
        if again:
            self.ask(again)

    def stop(self):
        """Stop and wait for the read (the last tab closed, or the application quitting)."""
        self._stop = True
        self._again = None
        t, self._thread = self._thread, None
        if t is not None:
            t.join(5)


_shared = None


def shared():
    """The window's one index, made the first time it is asked for (stopped as the application quits)."""
    global _shared
    if _shared is None:
        _shared = RefsIndex()
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(_shared.stop)
    return _shared
