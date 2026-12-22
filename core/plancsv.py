"""CSV import and export of the Plan's two tables ("Home and Plan", piece 6): pure, no Qt, Python's own `csv` module.

**Export** (`weenie_text`, `other_text`): one line a row, one column a field, a header line first. The weenie
table's columns are WCID, Name, Kind, Starts from, Note, Group, Where, Level, the nine needs, Tested in game and
Completed; a tick is "yes" or blank; Starts from reads as the table reads it ("1629", "A blank placeholder", blank
for not picked yet). Other things: Kind, Name or number, Group, Note, Completed. Written by `write` as UTF-8
**with a byte order mark** and `\\r\\n` line ends: Excel on Windows takes a CSV without the mark for ANSI and
turns every accented letter and symbol in a name or note into rubbish, while with it, and in Google Sheets
(which ignores the mark), UTF-8 opens right; commas separate, and a cell with a comma, a quote or a line break
is quoted by the csv module.

**Import** (`decode`, `read`, `run`): reads what Excel and Sheets save - UTF-8 with or without the mark,
UTF-16 with its mark ("Unicode Text"), else Windows-1252 (Excel's plain "CSV (Comma delimited)" on a
Western Windows) - with a comma, a semicolon (Excel in a locale that writes decimals with a comma) or a tab
between cells, whichever the header line splits into the most columns the table has. Headers are matched
ignoring case, spaces and underscores; one it does not know is ignored and reported (line 1); one that is missing
leaves that field as it is. Rows are matched by WCID (other things: by Kind and name). A line that cannot be
taken is reported with its line number and why, and is left out; the others go in. It never removes a row
that is not in the file, and never touches a weenie's file. `run` changes the plan it is given: the tab runs it on
a copy first for the preview (how many rows it adds, how many it changes, every line it cannot take), and on the
plan itself once he confirms. For a made row only the plan's own fields are taken: Name and Kind follow the
weenie's file.
"""
import codecs
import copy
import csv
import io
from dataclasses import dataclass, field

from . import planother, safewrite
from .projectmodel import KINDS, MAX_WCID, kind_name, shown
from .projectplan import BLANK, NEEDS, OTHER_KINDS, PlanError, _level, _starts

ENCODING_OUT = "utf-8-sig"
WEENIE_HEADERS = ("WCID", "Name", "Kind", "Starts from", "Note", "Group", "Where", "Level") + NEEDS + (
    "Tested in game", "Completed")
OTHER_HEADERS = ("Kind", "Name or number", "Group", "Note", "Completed")
YES = "yes"
STARTS_BLANK_WORDS, STARTS_NONE_WORDS = "A blank placeholder", "Not picked yet"
_TRUE = ("yes", "y", "true", "1", "x", "✓", "tick", "ticked")
_FALSE = ("", "no", "n", "false", "0")
_ALIASES = {"nameornumber": "Name or number", "name": "Name", "tested": "Tested in game", "testedingame": "Tested in game",
            "startsfrom": "Starts from", "startfrom": "Starts from", "startedfrom": "Starts from"}
NO_HEADER = "The file has no header line this table knows: it needs a column headed {need}. Nothing was changed."
EMPTY_FILE = "The file is empty. Nothing was changed."


def _flat(text):
    return "".join(c for c in str(text).casefold() if c.isalnum())


def _tick(on):
    return YES if on else ""


# ---- export ----------------------------------------------------------------------------
def starts_text(value):
    if value is None:
        return ""
    return STARTS_BLANK_WORDS if value == BLANK else str(value)


def weenie_rows(rows, name_kind=None):
    """[[cells]] of the weenie rows, header first. `name_kind(row)` the (Name, Kind as shown) the table shows
    (a made row's come from its file); the plan's own when none."""
    out = [list(WEENIE_HEADERS)]
    for r in rows:
        name, kind = name_kind(r) if name_kind is not None else (r.name, shown(r.kind) if r.kind else "")
        out.append([str(r.wcid), name, kind, starts_text(r.starts_from), r.note, r.group or "", r.where,
                    "" if r.level is None else str(r.level)]
                   + [_tick(r.needs_tick(n)) for n in NEEDS] + [_tick(r.tested), _tick(r.completed)])
    return out


def other_rows(rows):
    out = [list(OTHER_HEADERS)]
    for r in rows:
        out.append([r.kind, r.name, r.group or "", r.note, _tick(r.completed)])
    return out


def text_of(table):
    """The CSV text of [[cells]] (csv's own quoting, `\\r\\n` between lines)."""
    buf = io.StringIO(newline="")
    csv.writer(buf, lineterminator="\r\n").writerows(table)
    return buf.getvalue()


def write(path, table):
    """Write the CSV, whole or not at all (`core/safewrite.py`): UTF-8 with the byte order mark, no
    translation of line ends."""
    safewrite.write_text(path, text_of(table), ENCODING_OUT)


# ---- reading ---------------------------------------------------------------------------
def decode(data):
    """The file's text from its bytes, trying what Excel and Sheets write: a byte order mark says which of
    UTF-8 or UTF-16; no mark, UTF-8 when it is valid, else Windows-1252 (Latin-1 for the bytes it leaves free)."""
    if data.startswith(codecs.BOM_UTF8):
        return data[len(codecs.BOM_UTF8):].decode("utf-8", "replace")
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return data.decode("cp1252")
        except UnicodeDecodeError:
            return data.decode("latin-1")


def _split(text, delimiter):
    """[(first line number, [cells])] of the text with that delimiter."""
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    out = []
    while True:
        start = reader.line_num + 1
        try:
            cells = next(reader)
        except StopIteration:
            return out
        except csv.Error:
            out.append((start, None))
            continue
        out.append((start, cells))


def _known(header, names):
    return sum(1 for c in header if _canon(c, names) is not None)


def _canon(cell, names):
    flat = _flat(cell)
    for n in names:
        if _flat(n) == flat:
            return n
    alias = _ALIASES.get(flat)
    return alias if alias in names else None


def read(text, names):
    """(lines, header, ignored): the CSV's lines as [(line number, [cells])] under the header's `names`
    (canonical, one per column, None for a column not known), and the headers not known. The delimiter is
    the one whose first line has the most known headers."""
    best = None
    for d in (",", ";", "\t"):
        lines = _split(text, d)
        head = next(((n, c) for n, c in lines if c and any(x.strip() for x in c)), None)
        score = _known(head[1], names) if head else -1
        if best is None or score > best[0]:
            best = (score, lines, head)
    _score, lines, head = best
    if head is None:
        return [], None, []
    seen, header, ignored = set(), [], []
    for cell in head[1]:
        name = _canon(cell, names)
        if name is not None and name in seen:
            ignored.append((head[0], cell, "is a second column of that name"))
            name = None
        elif name is not None:
            seen.add(name)
        elif cell.strip():
            ignored.append((head[0], cell, "is not a column of this table"))
        header.append(name)
    return [(n, c) for n, c in lines if n > head[0]], header, ignored


def _tick_in(text):
    t = text.strip().casefold()
    if t in _TRUE:
        return True
    if t in _FALSE:
        return False
    raise PlanError(f"\"{text.strip()}\" is not yes or blank")


def _starts_in(text):
    t = text.strip()
    if t.casefold() in ("", STARTS_NONE_WORDS.casefold()):
        return None
    if t.casefold() == STARTS_BLANK_WORDS.casefold():
        return BLANK
    return _starts(t.split(" ", 1)[0] if t.split(" ", 1)[0].replace(",", "").isdigit() else t)


# ---- the result -------------------------------------------------------------------------
@dataclass
class Result:
    adds: int = 0
    changes: int = 0
    same: int = 0
    made_changed: int = 0                  # rows changed that are made: only the plan's own fields were taken
    problems: list = field(default_factory=list)       # [(line number, sentence)]
    ignored: list = field(default_factory=list)        # [(line number, header, why)]
    refused: str = ""                      # the file cannot be used at all: the sentence

    def lines(self, noun="row"):
        """The preview's words: what it would do, then every line it cannot take."""
        if self.refused:
            return [self.refused]
        out = [f"It would add {self.adds} {noun}{'' if self.adds == 1 else 's'} and change "
               f"{self.changes}; {self.same} already match."]
        if self.made_changed:
            out.append(f"{self.made_changed} of the changed rows {'is' if self.made_changed == 1 else 'are'} made: "
                       "only the plan's own fields are taken for them. Their Name and Kind follow the weenie's file.")
        out += [f"Line {n}: header \"{h}\" {why}: ignored." for n, h, why in self.ignored]
        out += [f"Line {n}: {why.rstrip('.')}. Not taken." for n, why in self.problems]
        out.append("It never removes a row that is missing from the file, and never touches a weenie's file.")
        return out


def _cells(header, cells):
    out = {}
    for name, cell in zip(header, cells):
        if name is not None:
            out[name] = cell
    return out


# ---- weenies ----------------------------------------------------------------------------
def _weenie_fields(got):
    """{field: value} from the cells present, each checked (PlanError says what is wrong)."""
    out = {}
    if "Name" in got:
        out["name"] = got["Name"].strip()
    if "Kind" in got:
        k = got["Kind"].strip()
        k = kind_name(k) if k else ""
        if k and k not in KINDS:
            raise PlanError(f"\"{got['Kind'].strip()}\" is not a kind of weenie")
        out["kind"] = k
    if "Starts from" in got:
        try:
            out["starts_from"] = _starts_in(got["Starts from"])
        except PlanError:
            raise PlanError(f"Starts from \"{got['Starts from'].strip()}\" is not a WCID, "
                            f"\"{STARTS_BLANK_WORDS}\" or blank") from None
    if "Note" in got:
        out["note"] = got["Note"]
    if "Group" in got:
        out["group"] = got["Group"].strip() or None
    if "Where" in got:
        out["where"] = got["Where"].strip()
    if "Level" in got:
        try:
            out["level"] = _level(got["Level"])
        except PlanError:
            raise PlanError(f"Level \"{got['Level'].strip()}\" is not a whole number") from None
    for n in NEEDS:
        if n in got:
            out.setdefault("needs", {})[n] = _tick_in_named(got[n], n)
    if "Tested in game" in got:
        out["tested"] = _tick_in_named(got["Tested in game"], "Tested in game")
    if "Completed" in got:
        out["completed"] = _tick_in_named(got["Completed"], "Completed")
    return out


def _tick_in_named(text, name):
    try:
        return _tick_in(text)
    except PlanError as e:
        raise PlanError(f"{name}: {e}") from None


def _group_differs(plan, row, value):
    """Whether putting the row in group `value` (None: no group) would change it; a group the plan has not
    got yet always would."""
    if not value:
        return row.group is not None
    have = plan._find_group(value)
    return have is None or row.group != have


def _row_differs(plan, row, fields, made):
    """Whether taking `fields` would change the row (a made row's Name and Kind are not taken)."""
    for key, value in fields.items():
        if made and key in ("name", "kind"):
            continue
        if key == "needs":
            if any(row.needs_tick(n) != on for n, on in value.items()):
                return True
        elif key == "group":
            if _group_differs(plan, row, value):
                return True
        elif getattr(row, key) != value:
            return True
    return False


def _apply_weenie(plan, row, fields, made):
    plain = {k: v for k, v in fields.items() if k != "needs" and not (made and k in ("name", "kind"))}
    plan.set_fields(row, **plain)
    for n, on in fields.get("needs", {}).items():
        plan.tick(row, n, on)


def run_weenies(plan, text, made=(), taken=None):
    """Take the weenie CSV `text` into `plan` (changed in place: give a copy for a preview). `made` the WCIDs
    whose weenie files are in the project; `taken(wcid)` a sentence when a file or another project's plan holds a
    WCID this plan does not (checked for a row it would add), else "". Returns a `Result`."""
    res = Result()
    if not text.strip():
        res.refused = EMPTY_FILE
        return res
    lines, header, res.ignored = read(text, WEENIE_HEADERS)
    if header is None or "WCID" not in header:
        res.refused = NO_HEADER.format(need="\"WCID\"")
        return res
    seen = {}
    made = set(made)
    for n, cells in lines:
        if cells is None:
            res.problems.append((n, "the line is not readable as CSV"))
            continue
        if not any(c.strip() for c in cells):
            continue
        got = _cells(header, cells)
        raw = got.get("WCID", "").strip().replace(",", "")
        if not raw.isdigit() or not 1 <= int(raw) <= MAX_WCID:
            res.problems.append((n, f"the WCID \"{got.get('WCID', '').strip()}\" is not a number from 1 to {MAX_WCID:,}"))
            continue
        wcid = int(raw)
        if wcid in seen:
            res.problems.append((n, f"WCID {wcid} is on line {seen[wcid]} too"))
            continue
        seen[wcid] = n
        try:
            fields = _weenie_fields(got)
        except PlanError as e:
            res.problems.append((n, str(e)))
            continue
        row = plan.row_of(wcid)
        if row is None:
            why = taken(wcid) if taken is not None else ""
            if why:
                res.problems.append((n, why))
                continue
            plain = {k: v for k, v in fields.items() if k != "needs"}
            plain.setdefault("name", "")
            row = plan.add(wcid, **plain)
            for need, on in fields.get("needs", {}).items():
                plan.tick(row, need, on)
            res.adds += 1
        elif _row_differs(plan, row, fields, row.wcid in made):
            _apply_weenie(plan, row, fields, row.wcid in made)
            res.changes += 1
            res.made_changed += 1 if row.wcid in made else 0
        else:
            res.same += 1
    return res


# ---- other things -----------------------------------------------------------------------
def run_others(plan, text):
    """Take the other-things CSV `text` into `plan` (in place), matching rows by Kind and name. A `Result`."""
    res = Result()
    if not text.strip():
        res.refused = EMPTY_FILE
        return res
    lines, header, res.ignored = read(text, OTHER_HEADERS)
    if header is None or "Kind" not in header or "Name or number" not in header:
        res.refused = NO_HEADER.format(need="\"Kind\" and \"Name or number\"")
        return res
    seen = []
    for n, cells in lines:
        if cells is None:
            res.problems.append((n, "the line is not readable as CSV"))
            continue
        if not any(c.strip() for c in cells):
            continue
        got = _cells(header, cells)
        kind = " ".join(got.get("Kind", "").split())
        k = next((o for o in OTHER_KINDS if o.casefold() == kind.casefold()), None)
        if k is None:
            res.problems.append((n, f"the Kind \"{kind}\" is not one of {', '.join(OTHER_KINDS)}"))
            continue
        name = got.get("Name or number", "").strip()
        if not name:
            res.problems.append((n, "the line has no name or number"))
            continue
        why = planother.problem(k, name)
        if why:
            res.problems.append((n, why[0].lower() + why[1:].rstrip(".")))
            continue
        twice = next((at for kk, nm, at in seen if kk == k and planother.same_thing(k, nm, name)), None)
        if twice is not None:
            res.problems.append((n, f"\"{name}\" is on line {twice} too"))
            continue
        seen.append((k, name, n))
        fields = {}
        try:
            if "Group" in got:
                fields["group"] = got["Group"].strip() or None
            if "Note" in got:
                fields["note"] = got["Note"]
            if "Completed" in got:
                fields["completed"] = _tick_in_named(got["Completed"], "Completed")
        except PlanError as e:
            res.problems.append((n, str(e)))
            continue
        row = next((r for r in plan.others if r.kind == k and planother.same_thing(k, r.name, name)), None)
        if row is None:
            plan.add_other(k, name, **fields)
            res.adds += 1
            continue
        differs = any(_group_differs(plan, row, v) if key == "group" else getattr(row, key) != v
                      for key, v in fields.items())
        if differs:
            plan.set_other(row, **fields)
            res.changes += 1
        else:
            res.same += 1
    return res


def preview(plan, run):
    """`run(copy of the plan)`'s Result: what taking the file would do, the plan itself untouched."""
    return run(copy.deepcopy(plan))
