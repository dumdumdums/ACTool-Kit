"""Parse an ACE weenie .sql file into a Weenie.

Strict on purpose. Anything this does not understand raises, so that running it over
the corpora surfaces gaps instead of silently dropping rows - a parser that quietly
skips an unrecognised table would round-trip "cleanly" while losing data.

Comments are kept, not discarded. ACE generates them from lookup tables this program
does not all have - spell names, packet opcodes, wielded-treasure breakdowns - so each
row carries its own (`_labels` for the ones inside it, `_comment` for the one after
it) and the writer puts back any it cannot regenerate. The round-trip test is what
says whether that works.

The work is done in stages, each a piece of its own:

    read_text       the file: size limit, encoding, line endings
    tokenize        characters -> words, strings, punctuation and comments
    _Reader         tokens -> statements: DELETE, SET @var, INSERT and its rows
    _plain_rows     the rows ACE's own writer makes, each taken whole by one pattern
    _value          one field of a row -> a Python value
    schema_problems an INSERT's table and columns against ACE's schema
    parse           statements -> a Weenie

Only the reader decides what is an error. The schema check never does: a table or
column ACE does not have becomes a warning on the Weenie, and the file still opens.

A file over MAX_FILE_BYTES is refused before it is read. Token by token, the parser
runs on the UI thread at about half a megabyte a second and peaks near eight times the
file's size in memory (a 9 MB file: 19s and 83 MB, measured Nov 4 2026). Real weenies
are nowhere near the limit: across 39,593 of the author's ACE-World files the median was
2.4 KB and the largest 824 KB. So the limit only ever meets a file that is not a weenie
- a database dump saved as .sql, say - and turns a minute of frozen window into a
message.

Rows ACE's own writer makes are not read token by token. An INSERT's header
(`plain_header`) and each row of one word or simple string a field (`plain_row`) is
matched whole by one regular expression, and only its fields are turned into values;
from the first row that is anything else, that row is read by the tokens, and the
rows after it are tried whole again. So the patterns decide nothing: a row either is
exactly the plain form, whose reading cannot differ, or goes the way every row went
before. `tools/check parser.py` reads a folder both ways (`FAST_ROWS` off for the
second) and compares every statement and every refusal: no file of ACE-World-16PY or
its patches differs. The largest real weenie (804 KB) parses in 0.03s this way against
0.12s by token, and the patches' 20,773 weenies in about 7s against 23s (container,
Nov 14 2026).
"""
import os
import re

from ..counting import counted
from .. import readfile
from .model import EmoteSet, Weenie
from .schema import WEENIE_TABLES

MAX_FILE_BYTES = 8_000_000
# Off only in `tools/check parser.py`, which reads every file both ways and compares.
FAST_ROWS = True


def say_place(path, line, col):
    """Where a fault is, in words: "A.sql, line 4, column 8: " (the one place the form
    is built; a part that is not known is left out). Not "A.sql:4:8:", which is a
    programmer's notation."""
    parts = []
    if path:
        parts.append(str(path))
    if line:
        parts.append(f"line {line}")
        if col:
            parts.append(f"column {col}")
    if not parts:
        return ""
    return ", ".join(parts) + ": "


class SqlParseError(Exception):
    """A file the parser will not read: what is wrong, and where.

    `line` and `col` (1-based) point at the probable cause, which is not always where
    reading stopped. An unclosed row is only noticed at the end of the file, and a lost
    quote makes every later quote pair with the wrong partner, so those point back at
    where the row opened or where the stray string began. `context` is the text of that
    line, `table` the table being read when known, and `detail` the message on its own.
    `said` is the message with its line and column and without the file, for a place
    that names the file already: a status line's "A.sql (line 4, column 8: ...)", or a
    message about a file that is open. Shown alone, `detail` lost where the fault is.
    """

    def __init__(self, msg, path=None, pos=None, line=None, col=None, context=None,
                 table=None):
        self.path, self.pos, self.line, self.col = path, pos, line, col
        self.context, self.table, self.detail = context, table, msg
        super().__init__(f"{say_place(path, line, col)}{msg}")

    @property
    def said(self):
        return f"{say_place(None, self.line, self.col)}{self.detail}"


class SqlWarning:
    """Something ACE's schema does not allow, in a file that was still read.

    Laid out like SqlParseError - `detail`, `line`, `col`, `context`, `table` - plus the
    `column` concerned, if it is one column. str() reads "file, line N, column N: detail".
    """

    __slots__ = ("detail", "path", "pos", "line", "col", "context", "table", "column")

    def __init__(self, detail, path, pos, line, col, context, table, column=None):
        self.detail, self.path, self.pos = detail, path, pos
        self.line, self.col, self.context = line, col, context
        self.table, self.column = table, column

    def __str__(self):
        return f"{say_place(self.path, self.line, self.col)}{self.detail}"

    def __repr__(self):
        return f"SqlWarning({str(self)!r})"


UNCLOSED_COMMENT = "a /* comment is never closed with */"


# ---- stage 1: the file -------------------------------------------------------------

def detect_newline(text):
    """What this file's lines end with: "\r\n" if any of them do, else "\n".

    Any rather than most on purpose. A file with one CRLF line among LF ones was
    written by something on Windows, and writing it back as all-LF would change
    every line of it.
    """
    return "\r\n" if "\r\n" in text else "\n"


def read_text(path):
    """The file's text with CRLF made LF, and the line ending it was written with."""
    # Checked before opening: reading the file is where the time and memory go.
    size = os.path.getsize(path)
    if size > MAX_FILE_BYTES:
        raise SqlParseError(f"file is {size / 1e6:.1f} MB ({size:,} bytes); the limit "
                            f"is {MAX_FILE_BYTES / 1e6:g} MB", path)
    # newline="" keeps the line endings as they are on disk so they can be
    # detected; the parser is given the text with them normalised.
    raw = readfile.read_text(path)       # the file is shut before it is decoded or parsed (core/readfile.py)
    return raw.replace("\r\n", "\n"), detect_newline(raw)


# ---- stage 2: tokens ---------------------------------------------------------------
#
# A token is (kind, start, end): its kind and where it sits in the text, which is all
# the reader needs - the text itself is sliced out only when it is looked at. A token
# that cannot be finished is (BAD, start, end, message) and ends the stream.

WORD, STRING, PUNCT, COMMENT, LINE, BAD = range(6)

_SPACE = re.compile(r"\s*")
# A word runs to the next space, quote or punctuation, and stops before a /* comment.
# Outside parentheses it also stops before -- and #, which begin line comments there.
# Inside a row they are ordinary characters, as they have always been in this parser:
# a field holding "--" is reported as an unreadable value, not silently cut short.
_WORD_OUT = re.compile(r"(?:[^\s'(),;=/#-]|/(?!\*)|-(?!-))+")
_WORD_IN = re.compile(r"(?:[^\s'(),;=/]|/(?!\*))+")
_PLAIN = re.compile(r"[^'\\]*")
# SQL structure found inside a string literal: a row, a statement. ACE writes a line break
# in a string as \n, so a real string never holds one of these after a line break - a
# string that does has been paired with the wrong quote. Used only to explain an error.
_SWALLOWED = re.compile(r"\n\s*(?:,\s*\(|INSERT\s+INTO|VALUES\b|DELETE\s+FROM|SET\s+@)",
                        re.I)


def _string_end(s, i):
    """Where the string literal opening at s[i] ends (just past its quote), or -1.

    '' is an escaped quote, and a backslash escapes whatever follows it, as MySQL reads
    them.
    """
    n = len(s)
    j = i + 1
    while True:
        j = _PLAIN.match(s, j).end()
        if j >= n:
            return -1
        if s[j] == "'":
            if j + 1 < n and s[j + 1] == "'":
                j += 2
                continue
            return j + 1
        j += 2                                  # a backslash and the character it escapes
        if j > n:
            return -1


def tokenize(s, stray=None, start=0):
    """Yield the tokens of s from `start` (outside any parenthesis), skipping whitespace.

    A string or /* comment that never closes is yielded as BAD and ends the stream, so
    the reader reports it only if it reads that far: the first problem in the file is
    the one reported. `stray`, a one-item list, receives where the first string that
    swallowed SQL began (see _SWALLOWED).
    """
    n, i, depth = len(s), start, 0
    space, word_out, word_in = _SPACE.match, _WORD_OUT.match, _WORD_IN.match
    while True:
        if i >= n:
            return
        c = s[i]
        if c.isspace():                         # about half of all tokens have none before them
            i = space(s, i).end()
            if i >= n:
                return
            c = s[i]
        if c in "(),;=":
            if c == "(":
                depth += 1
            elif c == ")" and depth:
                depth -= 1
            yield (PUNCT, i, i + 1)
            i += 1
        elif c == "'":
            j = _string_end(s, i)
            if j < 0:
                yield (BAD, i, n, "text in quotes is never closed")
                return
            if stray is not None and stray[0] is None and s.find("\n", i, j) >= 0 \
                    and _SWALLOWED.search(s, i, j):
                stray[0] = i
            yield (STRING, i, j)
            i = j
        elif c == "/" and s.startswith("/*", i):
            j = s.find("*/", i + 2)
            if j < 0:
                yield (BAD, i, n, UNCLOSED_COMMENT)
                return
            yield (COMMENT, i, j + 2)
            i = j + 2
        elif depth == 0 and (c == "#" or s.startswith("--", i)):
            j = s.find("\n", i)
            j = n if j < 0 else j + 1
            yield (LINE, i, j)
            i = j
        else:
            j = (word_out if depth == 0 else word_in)(s, i).end()
            yield (WORD, i, j)
            i = j


def _uncomment(body):
    """Recover a label from the raw text between /* and */.

    ACE writes f" /* {label} */", so exactly one space pads each side. Stripping all
    whitespace would eat a label's own trailing space - weenie 5635 really is named
    "Fried Rabbit " - and the comment would come back subtly different on save.
    """
    if body.startswith(" "):
        body = body[1:]
    if body.endswith(" "):
        body = body[:-1]
    return body


# ---- stage 3: statements -----------------------------------------------------------

_NAME = re.compile(r"`(\w+)`")
_VAR = re.compile(r"@(\w+)")
_DIGITS = re.compile(r"\d+")


class _Reader:
    """Tokens -> statements, holding one token of lookahead in `tok`."""

    def __init__(self, text, path=None):
        self.s, self.path = text, path
        self.stray = [None]               # where a string that swallowed SQL began
        self.gen = tokenize(text, self.stray)
        self.tok = next(self.gen, None)
        self.row_at = None                # where the row last read opened
        self.field_at = []                # where each of that row's fields began
        self.end = 0                      # just past the statement last read

    def advance(self):
        self.tok = next(self.gen, None)

    def text(self, t):
        return self.s[t[1]:t[2]]

    # -- where, and errors --

    def where(self, at):
        """(line, column, text of that line) for a position, line and column 1-based."""
        start = self.s.rfind("\n", 0, at) + 1
        end = self.s.find("\n", at)
        text = self.s[start:len(self.s) if end < 0 else end].rstrip("\r")
        return self.s.count("\n", 0, at) + 1, at - start + 1, text

    def err(self, msg, at=None, table=None):
        if at is None:
            at = len(self.s) if self.tok is None else self.tok[1]
        # A quote lost or added earlier pairs every later quote with the wrong partner,
        # and the damage surfaces far from where it is - 86 lines on in the test. Point
        # at the string that swallowed SQL, and say where reading actually stopped.
        if self.stray[0] is not None and self.stray[0] < at:
            stop = self.where(at)
            msg = (f"{msg} (reading stopped on line {stop[0]}, column {stop[1]}); probably a "
                   f"missing or extra quote in the string that starts here")
            at = self.stray[0]
        line, col, text = self.where(at)
        raise SqlParseError(msg, self.path, at, line, col, text, table)

    def skip_comments(self):
        """Past comments of both kinds: SQL allows them between statements and rows."""
        t = self.tok
        while t is not None and (t[0] == COMMENT or t[0] == LINE):
            self.advance()
            t = self.tok
        if t is not None and t[0] == BAD and t[3] == UNCLOSED_COMMENT:
            self.err(t[3], t[1])
        return t

    # -- statement headers --
    #
    # Each header is a fixed run of tokens: keywords, `names`, punctuation. Comments may
    # not interrupt one, and the reader steps through them token by token, so anything
    # out of place - a comment, a misspelling, a missing name - stops the match and the
    # statement is reported as unreadable from its first word.

    def _take(self, test, tight=False):
        """The current token if `test` accepts it (and, if tight, it touches the last)."""
        t = self.tok
        if t is None or t[0] == BAD or not test(t):
            return None
        if tight and t[1] != self._last:
            return None
        self._last = t[2]
        self.advance()
        return t

    def _kw(self, word):
        return lambda t: t[0] == WORD and self.text(t).upper() == word

    def _punct(self, ch):
        return lambda t: t[0] == PUNCT and self.s[t[1]] == ch

    def _match(self, pattern):
        return lambda t: t[0] == WORD and pattern.fullmatch(self.s, t[1], t[2]) is not None

    def statements(self):
        """Yield (kind, table, cols, rows, start, end) for every statement in the file.

        kind is "delete" (table, the key column, its value), "setvar" (the variable's
        name) or "insert" (table, column names, rows).
        """
        while self.skip_comments() is not None:
            start = self.tok[1]
            first = self.text(self.tok).upper() if self.tok[0] == WORD else ""
            self._last = self.tok[2]
            got = None
            if first == "DELETE":
                got = self._delete()
            elif first == "SET":
                got = self._setvar()
            elif first == "INSERT":
                got = self._insert()
            if got is None:
                if self.s[start] == "," and self.end and self.s[self.end - 1] == ";":
                    semi = self.where(self.end - 1)
                    self.err(f"the ';' on line {semi[0]}, column {semi[1]} ends the rows "
                             f"above too early, so the rows after it, from this ',', are "
                             f"not read (and would not be imported)", start)
                self.err(f"cannot tell what this is: a statement starts with INSERT, "
                         f"DELETE or SET, found {self.s[start:start+60]!r}", start)
            yield got + (start, self.end)

    def _delete(self):
        """DELETE FROM `table` WHERE `column` = number;"""
        self.advance()
        if not self._take(self._kw("FROM")):
            return None
        table = self._take(self._match(_NAME))
        if not table or not self._take(self._kw("WHERE")):
            return None
        col = self._take(self._match(_NAME))
        if not col or not self._take(self._punct("=")):
            return None
        value = self._take(self._match(_DIGITS))
        end = value and self._take(self._punct(";"))
        if not end:
            return None
        self.end = end[2]
        return ("delete", self.text(table)[1:-1], self.text(col)[1:-1],
                int(self.text(value)))

    def _setvar(self):
        """SET @name = LAST_INSERT_ID();  - the call written with no space inside it."""
        self.advance()
        var = self._take(self._match(_VAR))
        if not var or not self._take(self._punct("=")) \
                or not self._take(self._kw("LAST_INSERT_ID")) \
                or not self._take(self._punct("("), tight=True) \
                or not self._take(self._punct(")"), tight=True):
            return None
        end = self._take(self._punct(";"))
        if not end:
            return None
        self.end = end[2]
        return ("setvar", self.text(var)[1:], None, None)

    def _insert(self):
        """INSERT INTO `table` (`col`, ...) VALUES (row), (row) ... ;"""
        if FAST_ROWS:
            # the header as ACE writes it, taken whole; any other is stepped through
            m = plain_header(self.s, self.tok[1])
            if m is not None:
                name = m.group(1)
                cols = _NAME.findall(m.group(2))
                return ("insert", name, cols, self._rows(name, cols, m.end()))
        self.advance()
        if not self._take(self._kw("INTO")):
            return None
        table = self._take(self._match(_NAME))
        opened = table and self._take(self._punct("("))
        if not opened:
            return None
        # The column list is everything up to the first ')'.
        while True:
            t = self.tok
            if t is None or t[0] == BAD:
                return None
            self.advance()
            if t[0] == PUNCT and self.s[t[1]] == ")":
                break
        cols = [c.strip().strip("`") for c in self.s[opened[2]:t[1]].split(",")]
        if not self._take(self._kw("VALUES")):
            return None
        name = self.text(table)[1:-1]
        return ("insert", name, cols, self._rows(name, cols))

    # -- rows --

    def _seek(self, pos):
        """Carry on reading tokens from `pos`, which is outside any parenthesis."""
        self.gen = tokenize(self.s, self.stray, pos)
        self.tok = next(self.gen, None)

    def _plain_rows(self, cols, rows, pos):
        """Rows written the plain way, read a row at a time by one pattern.

        From `pos` (a row's opening parenthesis, or the space before it), each row
        that `plain_row` takes whole is added to `rows`. Returns (where it
        stopped, whether that was just past the INSERT's ';'). It stops, having
        read nothing of it, at the first row that is anything else, and that row is
        then read token by token: so what is an error, and what it says, is decided
        in one place only.
        """
        s, n = self.s, len(cols)
        match, value = plain_row(n), _PLAIN_VALUES.__getitem__
        n2 = n + n
        while True:
            m = match(s, pos)
            if m is None:
                return pos, False
            g = m.groups()
            try:
                row = dict(zip(cols, map(value, g[0:n2:2])))
            except SqlParseError:
                return pos, False
            labels = g[1:n2:2]
            if labels.count(None) != n:
                row["_labels"] = {c: _uncomment(t) for c, t in zip(cols, labels) if t is not None}
            if g[n2] is not None:
                row["_comment"] = _uncomment(g[n2])
            rows.append(row)
            pos = m.end()
            if g[n2 + 1] == ";":
                return pos, True

    def _rows(self, table, cols, at=None):
        """The rows of one INSERT, up to and including its ';'. `at` is where the
        first row opens when the header was taken whole, and no token is held."""
        rows = []
        while True:
            t = self.tok
            if at is not None or (FAST_ROWS and t is not None and t[0] == PUNCT
                                  and self.s[t[1]] == "("):
                start = t[1] if at is None else at
                pos, done = self._plain_rows(cols, rows, start)
                if done:
                    self.end = pos
                    self._seek(pos)
                    return rows
                if pos != start or at is not None:
                    self._seek(pos)
                at = None
            fields, inline, cmt, row_end = self._row()
            if len(fields) != len(cols):
                self.err(f"{table}: a row has {counted(len(fields), 'value')} but the column list names {len(cols)}",
                         self.row_at, table)
            row = {c: _value(v, self, at) for c, v, at in zip(cols, fields, self.field_at)}
            if inline:
                row["_labels"] = {cols[i]: t for i, t in inline.items() if i < len(cols)}
            if cmt:
                row["_comment"] = cmt[0]
                if len(cmt) > 1:
                    row["_comments"] = cmt
            rows.append(row)
            t = self.skip_comments()
            if t is None:
                # A file that just stops after its last row. MySQL accepts a final
                # statement without a terminator and real content does this; the writer
                # always emits one, so such a file is normalised on save.
                self.end = len(self.s)
                return rows
            if t[0] == PUNCT:
                c = self.s[t[1]]
                if c == ",":
                    self.advance()
                    continue
                if c == ";":
                    self.advance()
                    self.end = t[2]
                    return rows
                # A separator is missing. ACE writes the comma at the start of the next
                # row's line and the semicolon at the end of the last row's, so point
                # at that place.
                if c == "(":
                    self.err(f"{table}: a ',' is missing between this row and the one before", t[1], table)
            eol = self.s.find("\n", row_end)
            self.err(f"{table}: the rows should end with ';' but this follows the last row: {self.s[t[1]:t[1]+40]!r}",
                     len(self.s) if eol < 0 else eol, table)

    def _row(self):
        """One (a, b, c) tuple: (fields, inline labels by field, trailing comments, end).

        A field is the text between its delimiters with any /* */ comments taken out and
        the ends stripped - spacing inside it is kept, for _value to judge.
        """
        t = self.skip_comments()
        s = self.s
        if t is None or t[0] != PUNCT or s[t[1]] != "(":
            at = len(s) if t is None else t[1]
            self.err(f"a row should start with '(' but this is found: {s[at:at+20]!r}", at)
        self.row_at = t[1]
        gen = self.gen                    # the hot loop: tokens pulled directly
        fields, starts, inline = [], [], {}
        opened, first, cuts, depth = t[2], None, [], 0
        while True:
            t = next(gen, None)
            if t is None:
                self.tok = None
                # Reported where the row opened: the end of the file is only where it
                # was noticed.
                self.err("a row is never closed with ')'", self.row_at)
            kind = t[0]
            if kind == PUNCT:
                c = s[t[1]]
                if depth == 0 and (c == "," or c == ")"):
                    fields.append(_cut(s, opened, t[1], cuts))
                    starts.append(t[1] if first is None else first)
                    if c == ")":
                        self.field_at = starts
                        self.tok = next(gen, None)
                        return fields, inline, self._trailing(), t[2]
                    opened, first, cuts = t[2], None, []
                    continue
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
            elif kind == COMMENT:
                # Kept, keyed by the field it annotates. These are the per-column labels
                # ACE renders from its lookup tables - a spell name, a weenie name - and
                # we cannot regenerate the ones whose table we lack.
                cuts.append((t[1], t[2]))
                inline[len(fields)] = _uncomment(s[t[1] + 2:t[2] - 2])
                continue
            elif kind == BAD:
                self.tok = t
                self.err(t[3], t[1])
            if first is None:
                first = t[1]

    def _trailing(self):
        """The /* ... */ text sitting after a row, before its ',' or ';'.

        ACE generates these from lookup tables we may not have in full (spell names,
        packet opcodes, wielded-treasure breakdowns). Keeping the original means
        editing a weenie never destroys a comment we cannot regenerate. A -- comment
        ends the run: what follows it is not this row's.
        """
        parts = []
        t = self.tok
        while t is not None and t[0] == COMMENT:
            parts.append(_uncomment(self.s[t[1] + 2:t[2] - 2]))
            self.advance()
            t = self.tok
        return parts or None


def _cut(s, a, b, cuts):
    """s[a:b] with the comment spans in `cuts` taken out, stripped."""
    if not cuts:
        return s[a:b].strip()
    parts, k = [], a
    for x, y in cuts:
        parts.append(s[k:x])
        k = y
    parts.append(s[k:b])
    return "".join(parts).strip()


# A row as ACE writes one, whole: each field a single word or a string with no
# backslash and no line break in it, at most one /* label */ after a field and one
# after the row, then the ',' or ';'. A word here is narrower than the tokenizer's
# (no '/'), and nothing nests. Whatever this does not match is read token by token.
_PLAIN_FIELD = (r"\s*('[^'\\\n]*(?:''[^'\\\n]*)*'|[^\s'(),;=/]+)\s*"
                r"(?:/\*([^*]*(?:\*(?!/)[^*]*)*)\*/\s*)?")
_ROW_PATTERNS = {}
# An INSERT's header as ACE writes it, up to the first row's parenthesis.
plain_header = re.compile(r"INSERT\s+INTO\s+`(\w+)`\s*\(\s*((?:`\w+`\s*,\s*)*`\w+`)\s*\)"
                           r"\s*VALUES\s*(?=\()", re.I).match


def plain_row(n):
    """The matcher for a plain row of n fields. Groups: each field's text and its
    label (or None), then the row's comment (or None), then ',' or ';'."""
    got = _ROW_PATTERNS.get(n)
    if got is None:
        got = _ROW_PATTERNS[n] = re.compile(
            r"\s*\(" + ",".join([_PLAIN_FIELD] * n) + r"\)\s*"
            r"(?:/\*([^*]*(?:\*(?!/)[^*]*)*)\*/\s*)?([,;])").match
    return got


# ---- stage 4: values ---------------------------------------------------------------

_INT = re.compile(r"[+-]?\d+")
_FLOAT = re.compile(r"[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?")

def _value(raw, reader=None, at=None):
    """A raw SQL field -> a Python value. `at` is where the field begins, for errors."""
    t = raw.strip()
    if t == "" or t.upper() == "NULL":
        return None
    if t.startswith("'"):
        body = t[1:-1] if t.endswith("'") else t[1:]
        return body.replace("''", "'").replace("\\'", "'").replace('\\"', '"') \
                   .replace("\\\\", "\\").replace("\\n", "\n").replace("\\r", "\r")
    if t.isdecimal():
        return int(t)                           # most fields: the same answer, sooner
    # Hand-edited files put whitespace between a sign and its digits ("- 0.17364818"),
    # which MySQL accepts. Collapse it before matching, but only for non-string tokens.
    t = "".join(t.split())
    low = t.lower()
    if low in ("true", "false"):
        return low == "true"
    if low.startswith("0x"):
        # "0xZZ" or a bare "0x" is not a number. int() says so with a ValueError, which
        # nothing upstream catches: the file would fail to open without a word.
        try:
            return int(t[2:], 16)
        except ValueError:
            pass                                # reported as unreadable, below
    if _INT.fullmatch(t):
        return int(t)
    if _FLOAT.fullmatch(t):
        return float(t)
    if t.startswith("@"):
        return t                                # @parent_id and friends, kept verbatim
    if reader:
        reader.err(f"cannot read value {t!r}", at)
    raise SqlParseError(f"cannot read value {t!r}")


def _plain_value(t):
    """`_value` for a field `plain_row` took, the two commonest answers first."""
    if t.isdecimal():
        return int(t)
    if t == "NULL":
        return None
    if t[0] == "'":
        # no backslash in it (`plain_row`), so a doubled quote is its only escape
        return t[1:-1].replace("''", "'")
    return _value(t)


class _Memo(dict):
    """`_plain_value` of each short field text met, worked out once: a file's fields
    are mostly NULL and the same few small numbers, and a value is never changed
    in place, so one may stand for every field written the same. Looked up without
    a Python call; a text not kept here is worked out each time."""

    def __missing__(self, t):
        v = _plain_value(t)
        if len(t) <= 12 and len(self) < 100_000:
            self[t] = v
        return v


_PLAIN_VALUES = _Memo()


# ---- stage 5: the schema -----------------------------------------------------------

def schema_problems(table, cols):
    """What ACE's schema says is wrong with an INSERT: [(message, column or None)].

    ACE's released binaries read only the tables and columns in core/weenie/schema.py
    (generated from the fork's WorldBase.sql), so anything else is at best ignored by
    the server. Reported, never refused: what to do about it is the user's call.
    """
    known = WEENIE_TABLES.get(table)
    if known is None:
        return [(f"ACE has no table `{table}`", None)]
    return [(f"`{table}` has no column `{c}`", c) for c in cols if c not in known]


# ---- stage 6: assembling -----------------------------------------------------------

def iter_statements(text, path=None):
    """Yield ('insert', table, cols, rows) / ('delete', table, col, value) / ('setvar', name).

    The generic reader. The weenie parser is one consumer; the corpus indexer uses it
    for the spell and treasure tables, which are not weenie files at all - so this one
    does not check anything against the weenie schema.
    """
    for st in _Reader(text, path).statements():
        yield st[:4]


def parse(text, path=None):
    """Parse one weenie .sql. Returns a Weenie, with schema warnings in .warnings."""
    rd = _Reader(text, path)
    w = Weenie()
    seen_weenie = False
    pending_emote = None          # the EmoteSet that @parent_id currently refers to

    for kind, table, cols, rows, start, end in rd.statements():
        if kind != "insert":
            continue
        for msg, col in schema_problems(table, cols):
            # Point at the column's name in the header if it is one column, else at the
            # INSERT itself.
            at = start
            if col is not None:
                found = text.find(f"`{col}`", start, end)
                at = start if found < 0 else found + 1
            line, colno, context = rd.where(at)
            w.warnings.append(SqlWarning(msg, path, at, line, colno, context, table, col))

        if table == "weenie":
            if seen_weenie:
                rd.err("a second INSERT INTO `weenie` in one file", end)
            seen_weenie = True
            r = rows[0]
            w.class_id = r.get("class_Id")
            w.class_name = r.get("class_Name")
            w.type = r.get("type")
            w.last_modified = r.get("last_Modified")
        elif table == "weenie_properties_emote":
            if len(rows) != 1:
                rd.err(f"emote INSERT carries {len(rows)} rows; each set needs its own", end)
            pending_emote = EmoteSet(fields=rows[0])
            w.emotes.append(pending_emote)
        elif table == "weenie_properties_emote_action":
            if pending_emote is None:
                rd.err("emote_action with no preceding emote set", end)
            for r in rows:
                if r.get("emote_Id") != "@parent_id":
                    rd.err(f"emote_action emote_Id is {r.get('emote_Id')!r}, "
                           f"expected @parent_id", end)
                r.pop("emote_Id", None)
                pending_emote.actions.append(r)
        else:
            w.tables.setdefault(table, []).extend(rows)

    if not seen_weenie:
        raise SqlParseError("no INSERT INTO `weenie`", path)
    return w


def parse_file(path):
    text, newline = read_text(path)
    weenie = parse(text, path)
    weenie.newline = newline
    return weenie
