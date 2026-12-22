"""The `.sql` files in a project's folders that are not weenies: what each one is.

A project folder holds more than weenies. A server's content folders carry event
files, quest files, recipes, treasure tables and landblock instances beside them,
and a file with no weenie in it is not a fault. This module says what such a file
is, by the statements in it and never by its folder's name, and reads the four
kinds the Projects panel lists.

What ACE says, and where it was read (ACEmulator/ACE @ 212e05e; paths
under `Source/` unless they begin `Database/`):

* **An event file** is `DELETE FROM \\`event\\` WHERE \\`name\\` = '…';` and one
  `INSERT INTO \\`event\\`` row of name, start_Time, end_Time, state, last_Modified
  (`ACE.Database/SQLFormatters/World/EventSQLWriter.cs:24-44`). The table's unique
  key is the name (`Database/Base/WorldBase.sql:76-85`, `UNIQUE KEY name_UNIQUE`),
  and the server keeps events in a dictionary that ignores case
  (`ACE.Server/Managers/EventManager.cs:16-23`, `StringComparer.OrdinalIgnoreCase`):
  two event files whose names differ only in case are one event.
* **start_Time and end_Time** are seconds since 1970 in UTC, or -1 for none: the
  server compares them with `Time.GetUnixTime()`, which is `DateTime.UtcNow`
  (`EventManager.cs:112-125`, `ACE.Common/Time.cs:9-19`), and the writer's own
  comment prints them as a UTC date (`EventSQLWriter.cs:35-36`). They are looked
  at only when something asks whether the event is started.
* **state** is a `GameEventState` (`ACE.Entity/Enum/GameEventState.cs`), named here
  from the toolkit's generated enum, never a typed table.
* **A quest file** is `DELETE FROM \\`quest\\` WHERE \\`name\\` = '…';` and one
  `INSERT INTO \\`quest\\`` row of name, min_Delta, max_Solves, message,
  last_Modified (`QuestSQLWriter.cs:21-35`). The name is the table's unique key
  (`WorldBase.sql:181-190`). The schema names no collation, so whether that key
  ignores case is the database's own setting, not ACE's; the server's quest cache is
  an ordinary dictionary (`ACE.Database/WorldDatabaseWithEntityCache.cs:710-729`).
  Two quest files whose names differ only in case are reported as one name, the
  cautious reading.
* **min_Delta** is the seconds that must pass after a solve before the next: the
  next solve time is the last, a unix time, plus min_Delta
  (`ACE.Server/Managers/QuestManager.cs:346-355`). **max_Solves** of -1 is no
  limit: the limit applies only when `MaxSolves > -1` (`QuestManager.cs:290, 346`).
* **A recipe file** begins `DELETE FROM \\`recipe\\` WHERE \\`id\\` = N;`
  (`RecipeSQLWriter.cs:63`) and its cook book `DELETE FROM \\`cook_book\\` WHERE
  \\`recipe_Id\\` = N;` (`CookBookSQLWriter.cs:25`); `id` is the recipe table's
  primary key (`WorldBase.sql:200-227`) and cook_book rows go with their recipe
  (`WorldBase.sql:35-46`, `ON DELETE CASCADE`). So the same recipe id in two files
  is the same fault as a WCID in two: the file run later replaces the earlier.
* **A treasure file** begins `DELETE FROM \\`treasure_wielded\\` WHERE
  \\`treasure_Type\\` = N;` (`TreasureWieldedSQLWriter.cs:27`) or the same of
  `treasure_death` (`TreasureDeathSQLWriter.cs:24`). `treasure_Type` is an ordinary
  index in both tables, not a unique key (`WorldBase.sql:591-612, 694-717`): it is
  the file's DELETE that makes a second file of the same type replace the first.
  Wielded and death types are separate tables, so 5 wielded and 5 death do not
  clash.

**One reader a table.** Events are read by `core.encounter.model.read_events`,
recipes by `core.recipe.sqlread.parse`, treasure by `core.weenie.treasuretables.read`
- the readers the Encounters, Recipes and Treasure panels use. Quests are read here
with the toolkit's SQL reader (`core.weenie.sqlread.iter_statements`), so a value
inside a comment or a string is never taken for a value. That reader's grammar has
no DELETE on a text column, so DELETE statements are blanked first, found by
`statements`: a statement written as ACE writes one by a pattern that takes each
string and comment whole, any other by the tokenizer - never by a bare search of
the text, which a `;` or a keyword inside a string would fool.

**Where the work happens.** `classify_file` reads one file and touches no widget:
`core.projects.scan_folder` classifies, on the scan's worker thread, each `.sql`
the weenie index found no weenie in, and keeps the answer in `OtherCache`, a JSON
file beside the folder's index cache, keyed by path, size and mtime with a version
field. A folder read before costs a `stat` for each such file. A file the index has
just read is classified from the bytes it read (`classify_bytes`, the same answer as
`classify_file`), not opened a second time.
"""
import io
import os
import re
import time
from dataclasses import dataclass, field

from . import filecache

from .propmeta import ENUMS
from .weenie import sqlread

EVENT, QUEST, RECIPE, TREASURE = "event", "quest", "recipe", "treasure"
EMPTY, UNREADABLE, TOO_LARGE = "empty", "unreadable", "too large"
LISTED = (EVENT, QUEST, RECIPE, TREASURE)          # the kinds with a page of their own
BROKEN = (EMPTY, UNREADABLE, TOO_LARGE)            # the kinds that are a problem as they are

# the table of a file's first INSERT (or, with none, its first DELETE) -> its kind
KIND_OF = {"event": EVENT, "quest": QUEST, "recipe": RECIPE, "cook_book": RECIPE,
            "treasure_wielded": TREASURE, "treasure_death": TREASURE,
            "landblock_instance": "landblock instances",
            "landblock_instance_link": "landblock instances",
            "spell": "spell", "encounter": "encounter", "house_portal": "house portal"}
UNKNOWN = "unknown"
CACHE_VERSION = 4      # 2: a treasure file that only deletes its table is read as one,
                       # 3: a file's time kept to the nanosecond, not the whole second,
                       # 4: a treasure table's row says what it rolls (`treasure_said`)


@dataclass
class Other:
    """One `.sql` with no weenie in it. `rows` are plain lists, by kind:

        event     [name, start_Time, end_Time, state]
        quest     [name, min_Delta, max_Solves, message]
        recipe    [recipe id, success WCID, cook book rows, True when it only deletes]
        treasure  ["wielded" or "death", treasure_Type, rows, False, what it rolls] and,
                  for a file that only deletes the table, ["wielded" or "death",
                  treasure_Type, 0, True] (it defines nothing but takes the type). What it
                  rolls (`treasure_said`) is {"tier", "rolls"} for a death row, {"wcids"}
                  (each WCID once, in the table's order) for a wielded table: the
                  window of choices (`core/choicewindow.py`) lists a project's own
                  tables from it, never reading the files again

    each tagged with its kind first, so a file holding an event and a quest gives
    both. `why` is set when the file could not be read as what it is."""
    path: str
    kind: str
    rows: list = field(default_factory=list)
    why: str = ""
    table: str = ""                     # the table that decided the kind

    @property
    def broken(self):
        return self.kind in BROKEN or bool(self.why)

    def of(self, kind):
        return [r[1:] for r in self.rows if r[0] == kind]


_VERBS = {("INSERT", "INTO"): "insert", ("DELETE", "FROM"): "delete", ("REPLACE", "INTO"): "replace"}


# Statements as ACE's writers make them, each taken whole. Between statements:
# space, /* */ comments, and the -- and # comments that count there.
_GAP = re.compile(r"(?:\s+|/\*[^*]*(?:\*(?!/)[^*]*)*\*/|--[^\n]*|#[^\n]*)*").match
# A DELETE with nothing in it but words, numbers, `=` and strings with no
# backslash: no comment, parenthesis or minus sign for a `;` to hide behind.
_PLAIN_DELETE = re.compile(r"DELETE\s+FROM\s+`(\w+)`(?=[\s;])[^;'/#()\-]*"
                           r"(?:'[^'\\\n]*(?:''[^'\\\n]*)*'[^;'/#()\-]*)*;", re.I).match
_PLAIN_SET = re.compile(r"SET(?=\s)\s+@\w+\s*=\s*LAST_INSERT_ID\s*\(\s*\)\s*;", re.I).match
# Off only in `tools/check parser.py`, which finds every file's statements both ways.
FAST = True


def statements(text):
    """[(verb, table, start, end)] for each INSERT, DELETE and REPLACE of the text,
    in order; comments and strings are never read as statements. `end` is just
    past the statement's `;` (the end of the text without one). Anything else
    that is not a comment (an UPDATE, a SET) comes as ("other", "", start, end):
    the file is not empty, and that is all it says.

    A statement written the way ACE writes one is found whole by a pattern that
    takes each string and comment as one piece (an INSERT by the weenie parser's
    own, `sqlread.plain_header` and `plain_row`); from the first that is anything
    else, the rest of the text is read token by token."""
    out, at, n = [], 0, len(text)
    while FAST:
        at = _GAP(text, at).end()
        if at >= n:
            return out
        m = sqlread.plain_header(text, at)
        if m is not None:
            row = sqlread.plain_row(len(m.group(2).split(",")))
            pos = m.end()
            while True:
                r = row(text, pos)
                if r is None:
                    break
                pos = r.end()
                if text[pos - 1] == ";":
                    break
            if r is None:
                break
            out.append(("insert", m.group(1).lower(), at, pos))
            at = pos
            continue
        m = _PLAIN_DELETE(text, at)
        if m is not None:
            out.append(("delete", m.group(1).lower(), at, m.end()))
            at = m.end()
            continue
        m = _PLAIN_SET(text, at)
        if m is None:
            break
        if not out or out[-1][0] != "other":
            out.append(("other", "", at, at + 3))
        at = m.end()
    return _by_token(text, at, out)


def _by_token(text, start=0, out=None):
    """`statements` from `start` (between statements) on, from the tokenizer."""
    out = [] if out is None else out
    toks = list(sqlread.tokenize(text, None, start))
    i, n = 0, len(toks)
    while i < n:
        kind, a, b = toks[i][:3]
        if kind == sqlread.WORD:
            verb = None
            if i + 2 < n and toks[i + 2][0] == sqlread.WORD:
                nxt = toks[i + 1]
                verb = _VERBS.get((text[a:b].upper(), text[nxt[1]:nxt[2]].upper()))
            if verb:
                # the statement runs to its `;`: one inside a string is part of
                # the string's own token, so the next `;` token ends it
                t = toks[i + 2]
                end, j = len(text), i + 3
                while j < n:
                    if toks[j][0] == sqlread.PUNCT and text[toks[j][1]] == ";":
                        end = toks[j][2]
                        break
                    j += 1
                out.append((verb, text[t[1]:t[2]].strip("`").lower(), a, end))
                i = j
            elif not out or out[-1][0] != "other":
                out.append(("other", "", a, b))
        i += 1
    return out


def _without_deletes(text, found):
    """The text with every DELETE statement turned to spaces, its length kept, so
    the reader's line numbers still fit."""
    for verb, _table, a, b in found:
        if verb == "delete":
            text = text[:a] + "".join(c if c == "\n" else " " for c in text[a:b]) + text[b:]
    return text


def read_quests(text, path=None):
    """[[name, min_Delta, max_Solves, message]] for each `quest` row of a text whose
    DELETE statements have been blanked (`classify_text` does)."""
    out = []
    for st in sqlread.iter_statements(text, path):
        if st[0] == "insert" and st[1] == "quest":
            for r in st[3]:
                out.append([str(r.get("name")), int(r.get("min_Delta") or 0),
                            int(-1 if r.get("max_Solves") is None else r["max_Solves"]),
                            "" if r.get("message") is None else str(r["message"])])
    return out


_TREASURE_GONE = re.compile(r"\bWHERE\s+`?treasure_Type`?\s*=\s*(\d+)\s*;?\s*$", re.I)


def _treasure_deleted(text, found):
    """[["wielded" or "death", treasure_Type, 0, True]] for each DELETE of a whole
    treasure table in a file with no INSERT: the row of a file that only deletes."""
    out = []
    for verb, table, a, b in found:
        if verb == "delete" and table in ("treasure_wielded", "treasure_death"):
            m = _TREASURE_GONE.search(text[a:b])
            if m:
                out.append(["wielded" if table == "treasure_wielded" else "death", int(m.group(1)), 0, True])
    return out


def classify_text(text, path):
    """What a file's text is, as an `Other`."""
    try:
        found = statements(text)
    except Exception as err:                       # a tokenizer that gave up
        return Other(path, UNREADABLE, why=str(err))
    if not found:
        return Other(path, EMPTY, why="no SQL statement in it")
    inserts = [t for v, t, _a, _b in found if v == "insert"]
    named = [t for v, t, _a, _b in found if v != "other"]
    if not inserts:
        # only DELETEs (ACE-World's deleted recipes), or statements this does not
        # read (REPLACE, UPDATE): named for its first table, nothing read from it
        deletes = [t for v, t, _a, _b in found if v == "delete"]
        table = deletes[0] if deletes else named[0] if named else ""
        gone = _treasure_deleted(text, found) if table in ("treasure_wielded", "treasure_death") else []
        if gone:
            # his: a file that only deletes a treasure table still takes its type
            # (a new table under that number could be removed by this file on the server)
            return Other(path, TREASURE, table=table, rows=[[TREASURE] + g for g in gone])
        if not (deletes and table in ("recipe", "cook_book")):
            kind = KIND_OF.get(table, UNKNOWN)
            return Other(path, UNKNOWN if kind in LISTED else kind, table=table)
    table = inserts[0] if inserts else table
    tables = set(inserts) if inserts else {table}
    other = Other(path, KIND_OF.get(table, UNKNOWN), table=table)
    why = []
    if tables & {"event", "quest"}:
        body = _without_deletes(text, found)
        try:
            if "event" in tables:
                from .encounter.model import read_events
                other.rows += [[EVENT, e.name, e.start, e.end, e.state]
                               for e in read_events(body, path)]
            if "quest" in tables:
                other.rows += [[QUEST] + q for q in read_quests(body, path)]
        except (sqlread.SqlParseError, ValueError, TypeError) as err:
            why.append(str(err))
    if tables & {"recipe", "cook_book"}:
        from .recipe.sqlread import RecipeError, parse
        try:
            rf = parse(text, path)
            other.rows.append([RECIPE, rf.recipe_id,
                               rf.recipe.success_wcid if rf.recipe is not None else 0,
                               len(rf.cook), rf.recipe is None])
        except (RecipeError, sqlread.SqlParseError, ValueError, TypeError, KeyError,
                AttributeError) as err:
            why.append(str(err))
    if tables & {"treasure_wielded", "treasure_death"}:
        from .weenie.treasuretables import TreasureError, read
        try:
            for t in read(text, path):
                other.rows.append([TREASURE, t.kind, t.treasure_type,
                                   len(t.rows) if t.kind == "wielded" else 1, False, treasure_said(t)])
        except (TreasureError, sqlread.SqlParseError, ValueError, TypeError, KeyError) as err:
            why.append(str(err))
    other.why = "; ".join(why)
    return other


def treasure_said(t):
    """What a read treasure table rolls, kept in its scan row: a death row's tier and
    sentence (`core.weenie.deathwords.words`), or a wielded table's WCIDs, each once."""
    if t.kind == "death":
        from .weenie import deathwords
        r = t.row
        return {"tier": r.tier, "rolls": deathwords.words(
            r.tier, r.loot_quality_mod, (r.item_chance, r.item_min, r.item_max),
            (r.magic_chance, r.magic_min, r.magic_max), (r.mundane_chance, r.mundane_min, r.mundane_max))}
    seen = []
    for row in t.rows:
        if row.wcid not in seen:
            seen.append(row.wcid)
    return {"wcids": seen}


def classify_file(path):
    """What the file at `path` is. Never raises: a file that cannot be opened or
    decoded, or is over the reader's size limit, comes back saying so."""
    try:
        if os.path.getsize(path) > sqlread.MAX_FILE_BYTES:
            return Other(path, TOO_LARGE, why=f"over {sqlread.MAX_FILE_BYTES / 1e6:g} MB")
        text, _newline = sqlread.read_text(path)
    except (OSError, UnicodeDecodeError, sqlread.SqlParseError) as err:
        return Other(path, UNREADABLE, why=str(getattr(err, "strerror", None) or err))
    return classify_text(text, path)


def classify_bytes(path, raw):
    """What the file at `path` is, from its bytes already read: `classify_file`'s
    answer, word for word, without opening it. The bytes are decoded as
    `sqlread.read_text` decodes a file (UTF-8 with or without a BOM, strict, line
    endings kept and then CRLF made LF), so a file that cannot be decoded says the same."""
    if len(raw) > sqlread.MAX_FILE_BYTES:
        return Other(path, TOO_LARGE, why=f"over {sqlread.MAX_FILE_BYTES / 1e6:g} MB")
    try:
        text = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", errors="strict", newline="").read()
    except UnicodeDecodeError as err:
        return Other(path, UNREADABLE, why=str(err))
    return classify_text(text.replace("\r\n", "\n"), path)


class OtherCache:
    """What each non-weenie file was, from last time, keyed by path, size and mtime.
    Written only when something changed; never raises."""

    def __init__(self, path):
        self.path = path
        self.data = {}
        self.changed = True
        self.hits = self.misses = 0
        got = filecache.read(path, CACHE_VERSION)
        if got is not None:
            self.data = got
            self.changed = False

    def get(self, path, st):
        row = self.data.get(path)
        if not row or len(row) != 6 or row[0] != st.st_size or row[1] != st.st_mtime_ns:
            return None
        self.hits += 1
        return Other(path, row[2], [list(r) for r in row[3]], row[4], row[5])

    def put(self, other, st):
        self.misses += 1
        self.changed = True
        self.data[other.path] = [st.st_size, st.st_mtime_ns, other.kind, other.rows,
                                 other.why, other.table]

    def save(self, keep):
        kept = {k: v for k, v in self.data.items() if k in keep}
        if len(kept) != len(self.data):
            self.changed = True
        self.data = kept
        if not self.changed:
            return
        if filecache.save(self.path, CACHE_VERSION, self.data):
            self.changed = False


def classify_one(path, cache=None, st=None, raw=None):
    """An Other for one path, asking the cache first. `st`, its `os.stat` when the
    caller has it (taken here when None); `raw`, its bytes when the caller has read
    them (`classify_bytes`, the file not opened again). A file that cannot be stat-ed
    (gone since it was listed) is unreadable."""
    if st is None:
        try:
            st = os.stat(path)
        except OSError as err:
            return Other(path, UNREADABLE, why=str(err.strerror or err))
    got = cache.get(path, st) if cache is not None else None
    if got is None:
        got = classify_file(path) if raw is None else classify_bytes(path, raw)
        if cache is not None:
            cache.put(got, st)
    return got


def classify_all(paths, cache=None, should_stop=None):
    """[Other] for the paths, in order, asking the cache first (`classify_one`)."""
    out = []
    for path in paths:
        if should_stop is not None and should_stop():
            break
        out.append(classify_one(path, cache))
    if cache is not None and not (should_stop is not None and should_stop()):
        cache.save(set(paths))
    return out


# ---- saying what a value means ------------------------------------------------

_STATES = None


def state_name(number):
    """ACE's GameEventState name for a number, from the generated enum."""
    global _STATES
    if _STATES is None:
        _STATES = {}
        for name, value in (ENUMS.get("GameEventState") or {}).items():
            _STATES.setdefault(value, name)
    return _STATES.get(number) or f"State {number}"


def utc_text(seconds):
    """A start or end time as a UTC date, "none" for -1 (`EventManager.cs:112-125`)."""
    if seconds is None or seconds < 0:
        return "none"
    try:
        return time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(seconds))
    except (OverflowError, OSError, ValueError):
        return "not a date"


def span_text(seconds):
    """Seconds as days, hours, minutes and seconds: 93,784 is "1d 2h 3m 4s"."""
    if seconds <= 0:
        return "none"
    parts = []
    for size, word in ((86400, "d"), (3600, "h"), (60, "m"), (1, "s")):
        n, seconds = divmod(seconds, size)
        if n:
            parts.append(f"{n}{word}")
    return " ".join(parts)


def solves_text(max_solves):
    """What max_Solves means: -1 is no limit (`QuestManager.cs:290, 346`)."""
    if max_solves < 0:
        return "no limit"
    return "once" if max_solves == 1 else f"{max_solves:,} times"


ACCOUNT = "ACCOUNT_"


def account_note(name):
    """A quest name that starts with the prefix in another case ("Account_",
    "account_"): what to say, or "". Nothing else is guessed at - "ACCOUNTFoo",
    with no underscore, is an ordinary name."""
    head = name[:len(ACCOUNT)]
    if head.upper() == ACCOUNT and head != ACCOUNT:
        return f"starts with {head} - the account-wide prefix is ACCOUNT_, all caps"
    return ""


def camel_note(name):
    """Why a server string is not CamelCase by the toolkit's own rule, or "" when it
    is: only a space is counted. His convention, not ACE's. A quest's or an event's name
    may hold an underscore, and nothing else is asked of one here: ACE takes a quest name as a plain
    string, only "@" being special (ACEmulator/ACE @ 7aab12b,
    `Source/ACE.Server/Managers/QuestManager.cs:494-503`), looks the row up by the
    exact name (`ACE.Database/WorldDatabaseWithEntityCache.cs:717-729`) and names
    its own file for the quest (`SQLFormatters/World/QuestSQLWriter.cs:12-19`). An
    event's name is a plain string too, only "@" special, everything from it a comment
    (`Managers/EventManager.cs:171-179`), kept in a dictionary compared without case
    (`:18, 22-25`), its file named for it by `SQLFormatters/World/EventSQLWriter.cs:15-22`.
    That the release a server runs has the same lines is not confirmed
    (`docs/Project state.md`). Every caller passes a quest's or an event's name, so
    the underscore the rule once counted for other strings is gone."""
    return "a space" if " " in name else ""
