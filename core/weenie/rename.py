"""Rename… a weenie (step 2 of the window's rebuild, piece 4; his "c", Dec 2): a new name
and a new WCID for a weenie's file, and the references to its old WCID in the current
project's weenies. No Qt here: the window is `core/weenie/newweenie.py`'s, the frame runs it.

**The file** (`rename_file`). Read, given the new name (string property 1), renumbered
(`Weenie.retarget`, every row re-keyed) and its class name made again from the WCID and
the name (`identity.suggest_class_name`, in the style of the one it replaces, as a WCID
or name changed in the header does), written by Save's own writer under its conventional
name "<WCID> <Name>.sql" in the same folder, its EmoteScript copy carried with it and
written again from the weenie (`core/emotefiles.py`, `carry` and `write_pair`: one he
edited by hand is never written over); the old file then goes to the bin. A file of the
new name already there is never written over. The file is edited, so it is written in the
canonical format, as Save writes it.

**The references**. Only the fields ACE's own code
reads as a weenie's WCID, each confirmed in his fork's source (ACEmulator/ACE @ aadedb3 at
`7aab12b`, paths under `Source/`):

* a generator row's `weenie_Class_Id` (`weenie_properties_generator`), what it spawns:
  `ACE.Server/Entity/GeneratorProfile.cs:252` creates `Biota.WeenieClassId` - but not on
  a row whose `where_Create` has the Treasure bit (0x40, `ACE.Entity/Enum/
  RegenLocationType.cs:15`): there it is a treasure table's DID (`GeneratorProfile.cs:
  240-242, 466-469`), so such a row is left out;
* a create-list row's `weenie_Class_Id` (`weenie_properties_create_list`), what it wields
  or holds: `ACE.Server/Factories/WorldObjectFactory.cs:396-401`, `ACE.Server/
  WorldObjects/Container.cs:902-904`;
* an emote set's `weenie_Class_Id` (`weenie_properties_emote`), the item a Give or
  Refuse set answers: `ACE.Server/WorldObjects/Managers/EmoteManager.cs:1530-1531`, asked
  with the item's WCID at `ACE.Server/WorldObjects/WorldObject.cs:269, 277`;
* an emote action's `weenie_Class_Id` (`weenie_properties_emote_action`) in the three
  actions that read it: Give (3, `EmoteManager.cs:376-391`), TakeItems (74, `:1298-1302`)
  and InqOwnsItems (76, `:581-588`);
* PropertyDataId UseCreateItem (38): `ACE.Server/WorldObjects/Gem.cs:213`,
  `AdvocateFane.cs:124`; PropertyDataId AlternateCurrency (57), a vendor's coin:
  `ACE.Server/WorldObjects/Player_Commerce.cs:65, 386`; PropertyInt PetClass (266), what a
  pet device summons: `ACE.Server/WorldObjects/PetDevice.cs:83-85, 149-151`.

A line is changed in place, the number in the style it was written (a DID written `0x…`
stays so), and the `/* … */` comment ACE's label puts on it: the comment straight after the number (an emote action's
`52970 /* Viridian Essence */`) or, where there is none, the one after the row's closing
bracket (`) /* Create Old Sword (1500000) for Wield */`), on that line only. In it every
whole number equal to the old WCID (not part of a longer number: 15000001 is not 1500000)
becomes the new one in the style it is written there, and the old weenie's name, where it
appears exactly (not inside a longer word), becomes the new name. Every other byte of the
file stays as it was, as his rule on files not edited asks. A file whose emotes changed has its EmoteScript copy written again from it
(`emotefiles.sync_files`). The weenie's own file is not searched: it is the one renamed.

**The project's other files**. What `core/references.py` already finds as naming a WCID in the
current project, with ACE's lines cited there and read again at `7aab12b`, is listed and changed the same
way (`OTHER_FIELDS`, `other_files`):

* a landblock row's `landblock_instance.weenie_Class_Id`, what ACE creates there
  (`ACE.Server/Factories/WorldObjectFactory.cs:283`);
* a recipe's `recipe.success_W_C_I_D` and `fail_W_C_I_D`, what a success or a failure makes
  (`ACE.Server/Managers/RecipeManager.cs:1032`), and `cook_book.source_W_C_I_D` and `target_W_C_I_D`, the
  pair a recipe is looked up by (`ACE.Database/WorldDatabaseWithEntityCache.cs:295-303`);
* a treasure table's `treasure_wielded.weenie_Class_Id`, what is made and wielded
  (`ACE.Server/WorldObjects/WorldObject_Equipment.cs:158-160`);
* a loose `.es` file anywhere in the project's folders (not a weenie's copy in an `EmoteScript` folder, which
  follows its weenie): a set's item and the Give, TakeItems and InqOwnsItems actions, the same emote fields as
  above, each line read as `core.weenie.emotescript.parse` reads it (`es_refs_in`). The number is changed in
  place and, where it is written `Name (N)`, the old name too; a new name ACE's `.es` reader could not take
  back there (a comma or a bracket) leaves the number alone in place of the label.

Each is changed in place as a weenie's line is: the number and its own comment, every other byte kept, written
through `safewrite`, and only files with a ticked line are written. A treasure table's summary comment block
under its rows is not that line's comment, so it is changed on its own and in place too (`summary_edit`, his,
Dec 8, K109b: "yes"): each `Old name (old number)` in it, written exactly so, becomes the new name and number,
every other byte kept (the table is not written whole in its canonical form). Where the block names the
number as anything but the old name the file's rows are changed and the block is left as it is, the file
listed as left with that reason. Base ACE and other projects are never searched.

Where each renamed file went is kept for this run (`moved_to`), so a caller that started a Rename through the
hand-off (the NPC Builder's WCID box) can follow its file.
"""
import os
import re
from dataclasses import dataclass, field

from core import emotefiles, readfile, safewrite
from core.folderwalk import PLACEHOLDER, is_placeholder
from core import projects as pj
from core.weenie.identity import filename_for, suggest_class_name, trim_name
from core.weenie.sqlread import COMMENT, LINE, PUNCT, STRING, WORD, parse_file, tokenize

TREASURE = 0x40                       # RegenLocationType.Treasure: the row names a treasure table
GIVE, TAKE_ITEMS, INQ_OWNS_ITEMS = 3, 74, 76
# (table, column holding the WCID, the condition column and the test it must pass)
FIELDS = {
    "weenie_properties_generator": ("weenie_Class_Id", "where_Create", lambda v: not (v & TREASURE)),
    "weenie_properties_create_list": ("weenie_Class_Id", None, None),
    "weenie_properties_emote": ("weenie_Class_Id", None, None),
    "weenie_properties_emote_action": ("weenie_Class_Id", "type", lambda v: v in (GIVE, TAKE_ITEMS, INQ_OWNS_ITEMS)),
    "weenie_properties_d_i_d": ("value", "type", lambda v: v in (38, 57)),
    "weenie_properties_int": ("value", "type", lambda v: v == 266),
}
WHAT = {
    "weenie_properties_generator": "generator row",
    "weenie_properties_create_list": "create list",
    "weenie_properties_emote": "emote set",
    "weenie_properties_emote_action": "emote action",
    "weenie_properties_d_i_d": "DID",
    "weenie_properties_int": "PetClass",
}
EMOTE_TABLES = ("weenie_properties_emote", "weenie_properties_emote_action")
# the project's other files (see the docstring): (table, column) -> the words for it
OTHER_FIELDS = {
    "landblock_instance": ("weenie_Class_Id",),
    "recipe": ("success_W_C_I_D", "fail_W_C_I_D"),
    "cook_book": ("source_W_C_I_D", "target_W_C_I_D"),
    "treasure_wielded": ("weenie_Class_Id",),
}
OTHER_WHAT = {
    ("landblock_instance", "weenie_Class_Id"): "landblock row",
    ("recipe", "success_W_C_I_D"): "recipe, success makes",
    ("recipe", "fail_W_C_I_D"): "recipe, failure makes",
    ("cook_book", "source_W_C_I_D"): "recipe, used",
    ("cook_book", "target_W_C_I_D"): "recipe, used on",
    ("treasure_wielded", "weenie_Class_Id"): "treasure table, wielded",
}
ES = "es"                                     # a Ref's table for a line of a loose .es file
ES_WHAT = {"set": "EmoteScript, set's item", "action": "EmoteScript, emote action"}
_LABEL_BAD = re.compile(r"[,()]")             # what an .es label cannot hold and be read back
_moved = {}                                   # norm(old path) -> new path, this run
BOM = "﻿"


@dataclass
class Ref:
    """One reference to a WCID: a field in a line of a file."""
    path: str
    line: int                         # counted from 1
    start: int                        # where the number sits in the file's text
    end: int
    old: str                          # the number as written
    table: str
    text: str = ""                    # the whole line as it is now
    tick: bool = True
    comment: str = ""                 # the text inside the row's /* … */ label, "" when it has none
    cstart: int = -1                  # where that text sits in the file (-1: no comment)
    cend: int = -1
    old_name: str = ""                # the old weenie's name, set by the caller that knows it
    column: str = ""                  # the column, for the project's other files (`OTHER_WHAT`)
    label_start: int = -1             # an .es `Name (N)`: where the label starts, and ends after ")"
    label_end: int = -1

    def what(self):
        if self.table == ES:
            return ES_WHAT.get(self.column, "EmoteScript")
        return OTHER_WHAT.get((self.table, self.column)) or WHAT.get(self.table, self.table)

    def written(self, new, like=None):
        """The new number in the style `like` (by default the old number) was written."""
        like = self.old if like is None else like
        if like.lower().startswith("0x"):
            return f"0x{int(new):0{max(len(like) - 2, 1)}X}"
        return str(int(new))

    def new_comment(self, new, name=""):
        """The comment with the old WCID and old name made the new ones."""
        return reword(self.comment, self.old, new, self.old_name, trim_name(name or ""))

    def edits(self, new, name=""):
        """[(start, end, text)] in the file's own offsets: the number, then the comment's
        text when it changes."""
        if self.label_start >= 0 and _LABEL_BAD.search(trim_name(name or "")):
            return [(self.label_start, self.label_end, str(int(new)))]     # the number alone, readable
        out = [(self.start, self.end, self.written(new))]
        if self.cstart >= 0:
            c = self.new_comment(new, name)
            if c != self.comment:
                out.append((self.cstart, self.cend, c))
        return out

    def after(self, new, name=""):
        """The line as it would be with the new number and, in its comment, the new number
        and name."""
        at = self._line_start
        line = self.text
        for a, b, t in sorted(self.edits(new, name), reverse=True):
            line = line[:a - at] + t + line[b - at:]
        return line

    _line_start: int = field(default=0, repr=False)


_NUMBER = re.compile(r"(?<![0-9A-Za-z_])(0[xX][0-9A-Fa-f]+|[0-9]+)(?![0-9A-Za-z_])")


def reword(comment, old, new, old_name="", new_name=""):
    """`comment` with each whole number equal to `old` made `new`, in the style it is
    written, and `old_name` (where it stands apart from letters and digits) made
    `new_name`."""
    def numbers(piece):
        def one(m):
            if _number(m.group(1)) != int(old):
                return m.group(0)
            return Ref.written(None, new, m.group(1))
        return _NUMBER.sub(one, piece)

    if not old_name or not new_name:
        return numbers(comment)
    pat = re.compile(r"(?<![0-9A-Za-z_])" + re.escape(old_name) + r"(?![0-9A-Za-z_])")
    out, at = [], 0
    for m in pat.finditer(comment):
        out.append(numbers(comment[at:m.start()]))
        out.append(new_name)
        at = m.end()
    out.append(numbers(comment[at:]))
    return "".join(out)


def _comment_of(text, after_number, row_end):
    """(start, end) of the text inside the `/* … */` that labels a row: the one straight
    after the number on its line, else the one straight after the row's closing bracket;
    None when there is neither or it runs onto another line."""
    for p in (after_number, row_end):
        while p < len(text) and text[p] in " \t":
            p += 1
        if text.startswith("/*", p):
            q = text.find("*/", p + 2)
            if q >= 0 and "\n" not in text[p:q]:
                return p + 2, q
    return None


def _number(text):
    try:
        return int(text, 0)
    except (TypeError, ValueError):
        return None


def _read(path):
    """(text, had a BOM) as on disk: line endings kept, so offsets are the file's own."""
    raw = readfile.read_bytes(path)
    return raw.decode("utf-8-sig"), raw[:3] == b"\xef\xbb\xbf"


def _statements(text):
    """Yield (table, [column], [[field tokens]] a row, [where each row's closing bracket
    ends]) for each INSERT in the text; a field is its tokens, comments left out."""
    toks = [t for t in tokenize(text) if t[0] not in (COMMENT, LINE)]
    n, i = len(toks), 0

    def word(k):
        return text[toks[k][1]:toks[k][2]] if k < n and toks[k][0] == WORD else ""

    def punct(k, ch):
        return k < n and toks[k][0] == PUNCT and text[toks[k][1]] == ch

    while i < n:
        if word(i).upper() != "INSERT" or word(i + 1).upper() != "INTO":
            i += 1
            continue
        table = word(i + 2).strip("`")
        i += 3
        if not punct(i, "("):
            continue
        i += 1
        cols = []
        while i < n and not punct(i, ")"):
            if toks[i][0] == WORD:
                cols.append(word(i).strip("`"))
            i += 1
        i += 1
        if word(i).upper() != "VALUES":
            continue
        i += 1
        rows, ends = [], []
        while punct(i, "("):
            i += 1
            fields, cur, depth = [], [], 0
            while i < n:
                if punct(i, "(") :
                    depth += 1
                elif punct(i, ")"):
                    if depth == 0:
                        break
                    depth -= 1
                elif punct(i, ",") and depth == 0:
                    fields.append(cur)
                    cur = []
                    i += 1
                    continue
                cur.append(toks[i])
                i += 1
            fields.append(cur)
            rows.append(fields)
            ends.append(toks[i][2] if i < n else len(text))
            i += 1
            if punct(i, ","):
                i += 1
        yield table, cols, rows, ends


def _specs(table, other):
    """[(column, condition column, test)] for a table: a weenie's `FIELDS`, or with `other` the
    project's other files' `OTHER_FIELDS`."""
    if other:
        return [(c, None, None) for c in OTHER_FIELDS.get(table, ())]
    spec = FIELDS.get(table)
    return [spec] if spec else []


def refs_in(path, wcid, text=None, other=False):
    """[Ref] to `wcid` in one weenie file, in the fields above (with `other`, a landblock, recipe
    or treasure table file, in `OTHER_FIELDS`); [] when it has none or cannot be read."""
    if text is None:
        try:
            text, _bom = _read(path)
        except (OSError, UnicodeDecodeError):
            return []
    wcid = int(wcid)
    if str(wcid) not in text and f"{wcid:x}" not in text.lower():
        return []                                  # quick: most files never name it
    out = []
    for table, cols, rows, ends in _statements(text):
        for col, cond, test in _specs(table, other):
            if col not in cols:
                continue
            at = cols.index(col)
            ct = cols.index(cond) if cond and cond in cols else None
            for fields, row_end in zip(rows, ends):
                if at >= len(fields) or len(fields[at]) != 1 or fields[at][0][0] != WORD:
                    continue
                _k, a, b = fields[at][0]
                raw = text[a:b]
                if _number(raw) != wcid:
                    continue
                if ct is not None:
                    f = fields[ct] if ct < len(fields) else []
                    v = _number(text[f[0][1]:f[0][2]]) if len(f) == 1 and f[0][0] == WORD else None
                    if v is None or not test(v):
                        continue
                out.append(_ref_at(path, text, a, b, raw, table, row_end, col if other else ""))
    out.sort(key=lambda r: r.start)
    return out


def _ref_at(path, text, a, b, raw, table, row_end, column=""):
    ls = text.rfind("\n", 0, a) + 1
    le = text.find("\n", b)
    le = len(text) if le < 0 else le
    r = Ref(path, text.count("\n", 0, a) + 1, a, b, raw, table, text[ls:le].rstrip("\r"), column=column)
    r._line_start = ls
    c = _comment_of(text, b, row_end)
    if c is not None:
        r.cstart, r.cend = c
        r.comment = text[c[0]:c[1]]
    return r


def es_refs_in(path, wcid, text=None):
    """[Ref] to `wcid` in a loose `.es` file: a set's item and the Give, TakeItems and InqOwnsItems
    actions, each line read as `emotescript.parse` reads one; [] when it names none or cannot be
    read. The number is the first written on the line's arguments with that value; written
    `Name (N)`, the name is the Ref's comment, so the old name becomes the new one."""
    from core.weenie import emotescript as E
    if text is None:
        try:
            text, _bom = _read(path)
        except (OSError, UnicodeDecodeError):
            return []
    wcid = int(wcid)
    if str(wcid) not in text:
        return []
    out, at = [], 0
    for raw in text.splitlines(keepends=True):
        ls, at = at, at + len(raw)
        line = raw.rstrip("\r\n")
        body = line.strip()
        dashed = body.startswith("-")
        if dashed:
            body = body[1:].strip()
        if not body or str(wcid) not in body or body.split(":", 1)[0].strip() == E.STAMP_WORD:
            continue
        body, _lead = E._strip_delay_extent(body)
        head, args = E._directive(body)
        type_name, type_value = E._emote_type(head)
        cat_name, _cat_value = E._category(head)
        as_action = (type_name is not None and type_name != "Give") or (dashed and type_name is not None)
        errs = []
        if not as_action and cat_name is not None:
            row = {}
            E._set_args(cat_name, args, row, 0, errs)
            kind = "set"
        elif type_name is not None and type_value in (GIVE, TAKE_ITEMS, INQ_OWNS_ITEMS):
            row = E._parse_action(type_name, type_value, args, 0, errs)
            kind = "action"
        else:
            continue
        if _number(str(row.get("weenie_Class_Id"))) != wcid:
            continue
        start = line.find(args) if args else -1
        if start < 0:
            continue
        m = next((m for m in _NUMBER.finditer(line, start) if _number(m.group(1)) == wcid), None)
        if m is None:
            continue
        a, b = ls + m.start(1), ls + m.end(1)
        r = Ref(path, text.count("\n", 0, a) + 1, a, b, m.group(1), ES, line, column=kind)
        r._line_start = ls
        if line[m.start(1) - 1:m.start(1)] == "(" and line[m.end(1):m.end(1) + 1] == ")":
            p = m.start(1) - 1
            cut = max(line.rfind(":", start, p), line.rfind(",", start, p))
            q = cut + 1 if cut >= 0 else start
            while q < p and line[q] in " \t":
                q += 1
            e = p
            while e > q and line[e - 1] in " \t":
                e -= 1
            if e > q:
                r.cstart, r.cend, r.comment = ls + q, ls + e, line[q:e]
                r.label_start, r.label_end = ls + q, ls + m.end(1) + 1
        out.append(r)
    return out


def project_files(projects, name=None):
    """The weenie files of a project (the current one by default) from the scans in hand,
    each once."""
    if projects is None:
        return []
    name = name or projects.current()
    project = projects.registry.find(name) if name else None
    if project is None:
        return []
    seen, out = set(), []
    for folder in project.folders:
        scan = projects.scans.get(pj.norm(folder))
        if scan is None:
            scan = projects.scan(folder) if hasattr(projects, "scan") else None
        for f in getattr(scan, "weenies", ()) or ():
            k = pj.norm(f.path)
            if k not in seen:
                seen.add(k)
                out.append(os.path.normpath(f.path))
    return sorted(out)


def other_files(projects, weenies=None):
    """The current project's other `.sql` files and its loose `.es` files (not a weenie's copy in an
    `EmoteScript` folder), each once, walked from its folders: every `.sql` that is not one of
    `weenies` (its weenie files, `project_files`), every `.es` that is not a copy."""
    name = projects.current() if projects is not None else None
    project = projects.registry.find(name) if name else None
    if project is None:
        return []
    if weenies is None:
        weenies = project_files(projects)
    skip = {pj.norm(p) for p in weenies}
    seen, out = set(), []
    for folder in project.folders:
        for root, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for f in sorted(files):
                ext = os.path.splitext(f)[1].lower()
                if ext not in (".sql", ".es") or f.startswith("."):
                    continue
                path = os.path.normpath(os.path.join(root, f))
                k = pj.norm(path)
                if k in seen or k in skip:
                    continue
                seen.add(k)
                if ext == ".es" and emotefiles.is_script_of(path):
                    continue               # a weenie's copy: it follows its weenie
                out.append(path)
    return sorted(out)


def find_refs(projects, wcid, skip=()):
    """[Ref] to `wcid` in the current project's weenies, then in its landblocks, recipes,
    treasure tables and loose `.es` files (`other_files`), `skip` (the weenie's own file)
    left out."""
    left = {pj.norm(p) for p in skip if p}
    out = []
    weenies = project_files(projects)
    for path in weenies:
        if pj.norm(path) in left:
            continue
        out += refs_in(path, wcid)
    for path in other_files(projects, weenies):
        if pj.norm(path) in left:
            continue
        out += es_refs_in(path, wcid) if path.lower().endswith(".es") else refs_in(path, wcid, other=True)
    return out


def moved_to(path):
    """Where a file renamed this run went (the last rename of it), or None."""
    return _moved.get(pj.norm(path)) if path else None


def apply_refs(refs, new, name=""):
    """Change each ticked Ref's number to `new` and its comment's old number and name to
    `new` and `name`, file by file, every other byte kept. A file changed since it was
    searched (the number or the comment no longer as it was) is left as it is. Returns (files changed, [(path, why)] left)."""
    by = {}
    for r in refs:
        if r.tick:
            by.setdefault(r.path, []).append(r)
    done, left = [], []
    for path, these in by.items():
        try:
            text, bom = _read(path)
        except (OSError, UnicodeDecodeError) as exc:
            left.append((path, str(getattr(exc, "strerror", None) or exc)))
            continue
        if any(text[r.start:r.end] != r.old
               or (r.cstart >= 0 and text[r.cstart:r.cend] != r.comment) for r in these):
            left.append((path, "it changed since it was searched"))
            continue
        edits = [e for r in these for e in r.edits(new, name)]
        wielded = [r for r in these if r.table == "treasure_wielded"]
        why_left = None
        if wielded:
            more, why_left = summary_edit(text, wielded[0], new, name)
            edits += more
        for a, b, t in sorted(edits, reverse=True):
            text = text[:a] + t + text[b:]
        try:
            safewrite.write_text(path, (BOM if bom else "") + text)
        except OSError as exc:
            left.append((path, safewrite.why(exc, path) if hasattr(safewrite, "why") else str(exc)))
            continue
        done.append(path)
        if why_left:
            left.append((path, why_left))
    return done, left


def summary_edit(text, ref, new, name=""):
    """([(start, end, text)], why) for the summary comment block under a treasure table's rows (the
    `/* # Set: 1 ... */` text `treasuretables.wielded_text` writes last): each `Old name (old number)` in
    it made `New name (new number)`, nothing else touched. `ref` is any of the file's refs (it carries the
    old number and name). ([], None) when the block does not name the number; ([], reason) when it does but
    not as `Old name (old number)` exactly, or the old name is not known: the block is then left as it is."""
    m = re.search(r"\n/\*( .*?)\n\*/\s*\Z", text, re.S)
    if m is None:
        return [], None
    old = _number(ref.old)
    block = m.group(1)
    named = len(re.findall(r"\(0*%d\)" % old, block))
    if not named:
        return [], None
    old_name = ref.old_name
    new_name = trim_name(name or "") or old_name
    pat = re.compile(r"(?<![0-9A-Za-z_])" + re.escape(f"{old_name} ({old})")) if old_name else None
    found = list(pat.finditer(block)) if pat else []
    if len(found) != named:
        return [], (f"its rows were changed; its summary comment names {old} as something other than "
                    f"\"{old_name or '(the old name is not known)'} ({old})\" and was left as it is")
    at = m.start(1)
    return [(at + x.start(), at + x.end(), f"{new_name} ({int(new)})") for x in found], None


def emote_files(refs):
    """The files among ticked refs whose emotes change: their EmoteScript copies follow."""
    return sorted({r.path for r in refs if r.tick and r.table in EMOTE_TABLES})


# ---- the weenie's own file --------------------------------------------------------------
def target_of(path, wcid, name):
    """Where the renamed weenie goes: the same folder, "<WCID> <Name>.sql"; a blank placeholder's file
    keeps its own ending, "<WCID> <Name>.placeholder" (note 44: it stays one the server does not take
    until he edits and saves it in its weenie tab, that a rename is not that save)."""
    ext = PLACEHOLDER if is_placeholder(path) else ".sql"
    return os.path.join(os.path.dirname(os.path.normpath(path)), filename_for(int(wcid), trim_name(name), ext))


def rename_file(path, name, wcid, writer, bin):
    """Write the weenie at `path` with the new name and WCID under its new file name and
    send the old one to the bin (see the docstring). Returns (new path, words for the
    status line); raises ValueError with the reason when it is refused, OSError when a
    write fails (nothing is binned then)."""
    path = os.path.normpath(path)
    name = trim_name(name)
    wcid = int(wcid)
    if not name:
        raise ValueError("a weenie needs a name")
    if wcid <= 0:
        raise ValueError("a WCID has to be a positive whole number")
    w = parse_file(path)
    if (w.name or "") == name and w.class_id == wcid:
        return path, "Nothing to change"
    old_id = w.class_id
    w.set_name(name)
    if wcid != old_id:
        w.retarget(wcid)
    w.class_name = suggest_class_name(w.class_name, wcid, name)
    target = os.path.normpath(target_of(path, wcid, name))
    same = os.path.normcase(target) == os.path.normcase(path)
    if not same and os.path.exists(target):
        raise ValueError(f"{os.path.basename(target)} is already there")
    text = writer.write(w)
    eol = getattr(w, "newline", "\n") or "\n"
    carried = None if same else emotefiles.carry(path, target)
    try:
        p = emotefiles.write_pair(target, text, eol, w.emotes, bin=bin)
    except OSError:
        if carried:
            try:
                os.replace(carried, emotefiles.script_path(path))
            except OSError:
                pass
        raise
    said = f"Renamed {os.path.basename(path)}"
    if not same:
        said += f" to {os.path.basename(target)}"
        gone = False
        try:
            gone = bool(bin(path)) and not os.path.exists(path)
        except OSError:
            gone = False
        if not gone:
            said += f"; {os.path.basename(path)} could not be moved to the bin and was kept"
    if wcid != old_id:
        said += f", WCID {old_id} → {wcid}"
    said += f" ({w.class_name})"
    if p.said():
        said += "; " + p.said()
    _moved[pj.norm(path)] = target
    return target, said
