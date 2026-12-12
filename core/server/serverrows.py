"""Reading an outdoor spawns file (ACE's `encounter` table) and a spell file (its `spell` table) for
the read-only Outdoor spawns and Spell tabs (step 13 of the window's rebuild, of the
drawings: "mock ups for outdoor spawns and spell tab looks good"). No Qt here: the tabs are
`core/server/servertabs.py`, the Explorer's folders `core/server/serverfolders.py`.

**Tolerant.** A file of his may be anything: half written, hand edited, another table's. Nothing here
raises on what a file holds. `read_inserts` reads every `INSERT INTO` of the table asked for with the
weenie parser's own tokenizer (`core.weenie.sqlread.tokenize`, so a string or comment is never read as
SQL), keeps each value as it is written with the comment written straight after it (`/* Strength */`),
and the comment after a row's closing bracket (`/* Extreme Direlands Desert Generator */`); what it
cannot read becomes a `core.problems.Problem` (an error; a row outside the grid a note), and reading goes on with the next statement or row.
`read_spawns` and `read_spell` turn those rows into what the tabs show, each with its own problems.

**What an outdoor spawn row is**, read in ACE's source (ACEmulator/ACE @ 7aab12b, paths under
`Source/`): `ACE.Server/Entity/Landblock.cs:270-330`, `SpawnEncounters`, makes the row's weenie and puts
it at x = cell_X * 24, y = cell_Y * 24 metres inside the landblock, each clamped to 0.5 - 191.5
(`:283-284`), on the ground (`:290`); a spawn whose cell holds a building is destroyed (`:294-299`).
A landblock's local x is its global x less the landblock's own (`ACE.Server/Entity/PositionExtensions.cs:
34-35`, `LandblockX * BlockLength + PositionX`), and a larger global x reads "E", a larger y "N"
(`:205-238`, `GetMapCoords`, `GetMapCoordStr`); the landblock to the east is LandblockX + 1, to the north
LandblockY + 1 (`ACE.Entity/LandblockId.cs:20-24`). So Cell X runs west to east and Cell Y south to
north, and the spot is the cell's south-west corner. `/createencounter` writes cell_X = (int)x / 24 and
cell_Y = (int)y / 24 (`ACE.Server/Command/Handlers/DeveloperContentCommands.cs:1690-1691`).
"""
import re

from core.problems import ERROR, NOTE, WARNING, Problem
from core.weenie import sqlread as S

ENCOUNTER, SPELL = "encounter", "spell"
CELL_METRES = 24.0
GRID = 8                                   # a landblock's cells a side
EDGE_LOW, EDGE_HIGH = 0.5, 191.5           # Landblock.cs:283-284

# problems, in words
NO_ROWS = "No `{table}` row could be read from the file."
UNCLOSED = "Not read from here on: {why}."
NOT_INSERT = "The INSERT INTO `{table}` could not be read: {why}."
ROW_SIZE = "A row has {got} value{s} for {want} column{ws}; it is left out."
OTHER_TABLE = "Rows for `{other}` are not shown here."
NOT_NUMBER = "{column} is {value}, not a whole number; the row is left out."
NO_COLUMN = "The file's rows have no {column} column; the rows are left out."
MANY_LANDBLOCKS = "The file has rows for {n} landblocks ({which}): the tab is named for the first."
OFF_GRID = ("Cell ({x}, {y}) is outside the landblock's 8 by 8 cells: the server puts it at "
            "the landblock's edge, x {mx:g} and y {my:g} metres (Landblock.cs:283-284).")
MANY_SPELLS = "The file has {n} `spell` rows: the first is shown."
LINE, FILE = "Line {line}", "The file"


def _line(text, at):
    return text.count("\n", 0, at) + 1


def _p(level, words, at, text):
    """A `core.problems.Problem` at the line of `at`; its `where` the line, for the tab's SQL."""
    line = _line(text, at)
    return Problem(level, words, LINE.format(line=line), line)


def unquote(text):
    """A value as written, its quotes taken off a string ('' and backslash escapes as MySQL reads them)."""
    t = text.strip()
    if len(t) >= 2 and t[0] == "'" and t[-1] == "'":
        esc = {"n": "\n", "t": "\t", "r": "\r", "0": "\0"}
        return re.sub(r"''|\\(.)", lambda m: esc.get(m.group(1), m.group(1)) if m.group(1) else "'", t[1:-1],
                      flags=re.S)
    return t


def comment_words(text):
    """`/* Strength */` -> "Strength"; `-- x` -> "x"."""
    t = text.strip()
    if t.startswith("/*"):
        t = t[2:-2] if t.endswith("*/") else t[2:]
    elif t.startswith("--") or t.startswith("#"):
        t = t.lstrip("-#")
    return t.strip()


class Row:
    """One row of a table: `values` [(column, as written, its comment or "")], `comment` the one after its
    closing bracket, `line` the line it starts on."""
    __slots__ = ("values", "comment", "line")

    def __init__(self, values, comment, line):
        self.values, self.comment, self.line = values, comment, line

    def get(self, column):
        """The value written for a column (its name, case ignored), or None."""
        want = column.lower()
        return next((v for c, v, _n in self.values if c.lower() == want), None)


def read_inserts(text, table):
    """([column names of the first INSERT read], [Row], [problems in words]) for every `INSERT INTO`
    (or REPLACE INTO) of `table` in the text. Never raises."""
    text = text or ""
    columns, rows, problems = [], [], []
    try:
        toks = list(S.tokenize(text))
    except Exception as exc:               # noqa: BLE001 - the tokenizer's own fault, said
        return columns, rows, [Problem(ERROR, NOT_INSERT.format(table=table, why=exc), LINE.format(line=1))]
    n = len(toks)

    def word(i):
        return text[toks[i][1]:toks[i][2]] if i < n and toks[i][0] == S.WORD else None

    def punct(i, c):
        return i < n and toks[i][0] == S.PUNCT and text[toks[i][1]] == c

    if toks and toks[-1][0] == S.BAD:
        problems.append(_p(ERROR, UNCLOSED.format(why=toks[-1][3]), toks[-1][1], text))
    others = set()
    i = 0
    while i < n:
        w = word(i)
        if w is None or w.upper() not in ("INSERT", "REPLACE"):
            i += 1
            continue
        start = toks[i][1]
        j = i + 1
        if (word(j) or "").upper() == "INTO":
            j += 1
        name = (word(j) or "").strip("`").lower()
        if name != table.lower():
            if name and name not in others:
                others.add(name)
                problems.append(_p(NOTE, OTHER_TABLE.format(other=name), start, text))
            i = j + 1
            continue
        j += 1
        cols = []
        if punct(j, "("):
            j += 1
            while j < n and not punct(j, ")"):
                if toks[j][0] == S.WORD:
                    cols.append(text[toks[j][1]:toks[j][2]].strip("`"))
                j += 1
            j += 1
        if (word(j) or "").upper() not in ("VALUES", "VALUE") or not cols:
            problems.append(_p(ERROR, NOT_INSERT.format(table=table,
                                                       why="no column list" if not cols else "no VALUES"),
                               start, text))
            i = j + 1
            continue
        if not columns:
            columns = cols
        j += 1
        while j < n:                      # the rows, to the statement's ';'
            if punct(j, ";"):
                j += 1
                break
            if punct(j, ","):
                j += 1
                continue
            if toks[j][0] in (S.COMMENT, S.LINE):
                j += 1
                continue
            if toks[j][0] == S.BAD:
                break                         # said once, above
            if not punct(j, "("):
                problems.append(_p(ERROR, NOT_INSERT.format(
                    table=table,
                    why=f"{text[toks[j][1]:toks[j][2]][:20]!r} where a row was expected"), toks[j][1], text))
                while j < n and not punct(j, ";"):
                    j += 1
                break
            at = toks[j][1]
            j += 1
            values, piece, note, depth, cut = [], [], "", 0, False
            while j < n:
                kind = toks[j][0]
                if kind == S.BAD:
                    cut = True
                    break
                if punct(j, "("):
                    depth += 1
                elif punct(j, ")") and depth:
                    depth -= 1
                elif (punct(j, ",") or punct(j, ")")) and not depth:
                    values.append((" ".join(piece), note))
                    piece, note = [], ""
                    if punct(j, ")"):
                        j += 1
                        break
                    j += 1
                    continue
                if kind == S.COMMENT:
                    note = comment_words(text[toks[j][1]:toks[j][2]])
                elif kind != S.LINE:
                    piece.append(text[toks[j][1]:toks[j][2]])
                j += 1
            if cut:
                break                         # an unclosed string or comment inside the row: said once, above
            after = ""
            while j < n and toks[j][0] in (S.COMMENT, S.LINE):
                if toks[j][0] == S.COMMENT and not after:
                    after = comment_words(text[toks[j][1]:toks[j][2]])
                j += 1
            if len(values) != len(cols):
                problems.append(_p(ERROR, ROW_SIZE.format(got=len(values),
                                                          s="" if len(values) == 1 else "s", want=len(cols),
                                                          ws="" if len(cols) == 1 else "s"), at, text))
                continue
            rows.append(Row([(c, v, nt) for c, (v, nt) in zip(cols, values)], after, _line(text, at)))
        i = j
    if not rows:
        problems.insert(0, Problem(ERROR, NO_ROWS.format(table=table), FILE))
    return columns, rows, problems


def whole(text):
    """A whole number as written (decimal or 0x hex), or None."""
    t = (text or "").strip()
    try:
        return int(t, 16) if t.lower().startswith(("0x", "-0x")) else int(t)
    except ValueError:
        return None


class Spawn:
    """One outdoor spawn row: the landblock, the weenie's WCID and the name its comment gives ("" with
    none), the cell, and the line it is on."""
    __slots__ = ("landblock", "wcid", "name", "x", "y", "line")

    def __init__(self, landblock, wcid, name, x, y, line):
        self.landblock, self.wcid, self.name, self.x, self.y, self.line = landblock, wcid, name, x, y, line

    def spot(self):
        """Where the server puts it, (x, y) metres inside the landblock (Landblock.cs:283-284)."""
        return (min(max(self.x * CELL_METRES, EDGE_LOW), EDGE_HIGH),
                min(max(self.y * CELL_METRES, EDGE_LOW), EDGE_HIGH))

    def cell(self):
        """The cell of the 8 by 8 grid the spot falls in, (x, y), 0 to 7 each."""
        mx, my = self.spot()
        return int(mx // CELL_METRES), int(my // CELL_METRES)

    def on_grid(self):
        return 0 <= self.x < GRID and 0 <= self.y < GRID

    def noted(self):
        """Whether Problems says this row's cell is off the grid: a cell below 0 or above GRID. A cell at
        GRID is the landblock's edge cell (the server's clamp, Landblock.cs:283-284), drawn there, no note."""
        return self.x < 0 or self.y < 0 or self.x > GRID or self.y > GRID


class Spawns:
    """An outdoor spawns file read: `landblock` (an int, or None when no row says), `spawns` [Spawn] in
    the file's order, `problems` [words]."""

    def __init__(self, landblock, spawns, problems):
        self.landblock, self.spawns, self.problems = landblock, spawns, problems

    def landblock_words(self):
        return f"{self.landblock:04X}" if self.landblock is not None else "?"


def landblock_of_name(name):
    """The landblock a file's name gives (ACE-World names them XXXX.sql), or None."""
    head = (name or "")[:4]
    return int(head, 16) if len(head) == 4 and all(c in "0123456789abcdefABCDEF" for c in head) else None


def read_spawns(text, name=""):
    """An outdoor spawns file's text read (`name`, the file's name, gives the landblock when no row does)."""
    _cols, rows, problems = read_inserts(text, ENCOUNTER)
    spawns = []
    need = ("landblock", "weenie_Class_Id", "cell_X", "cell_Y")
    missing = [c for c in need if rows and rows[0].get(c) is None]
    if missing:
        problems.append(Problem(ERROR, NO_COLUMN.format(column=", ".join(missing)), FILE))
        rows = []
    for r in rows:
        got = {}
        for c in need:
            got[c] = whole(r.get(c))
            if got[c] is None:
                problems.append(Problem(ERROR, NOT_NUMBER.format(column=c, value=r.get(c)),
                                        LINE.format(line=r.line), r.line))
                break
        else:
            s = Spawn(got["landblock"] & 0xFFFF, got["weenie_Class_Id"], r.comment, got["cell_X"], got["cell_Y"],
                      r.line)
            if s.noted():
                mx, my = s.spot()
                problems.append(Problem(NOTE, OFF_GRID.format(x=s.x, y=s.y, mx=mx, my=my),
                                        LINE.format(line=r.line), r.line))
            spawns.append(s)
    blocks = list(dict.fromkeys(s.landblock for s in spawns))
    if len(blocks) > 1:
        problems.append(Problem(WARNING, MANY_LANDBLOCKS.format(n=len(blocks),
                                                              which=", ".join(f"{b:04X}" for b in blocks)), FILE))
    lb = blocks[0] if blocks else landblock_of_name(name)
    return Spawns(lb, spawns, problems)


class Spell:
    """A spell file read: `columns` [(column, value as written, quotes off; its comment)] of its first row,
    in the file's order; `id` and `name` (None and "" when it has none), `problems` [words]."""

    def __init__(self, columns, problems):
        self.columns, self.problems = columns, problems
        got = {c.lower(): v for c, v, _n in columns}
        self.id = whole(got.get("id"))
        self.name = got.get("name", "")

    def title_words(self):
        return " ".join(w for w in (str(self.id) if self.id is not None else "", self.name) if w) or "?"


def read_spell(text):
    """A spell file's text read: its first `spell` row, every column it sets in the file's order."""
    _cols, rows, problems = read_inserts(text, SPELL)
    if len(rows) > 1:
        problems.append(Problem(WARNING, MANY_SPELLS.format(n=len(rows)), FILE))
    cols = [(c, unquote(v), note) for c, v, note in rows[0].values] if rows else []
    return Spell(cols, problems)
