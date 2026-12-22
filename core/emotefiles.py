"""EmoteScript files beside weenies: every weenie with emotes has a `.es` copy of them.

The weenie's `.sql` is the
truth and the `.es` a copy of its emotes, kept in a folder `EmoteScript` inside the
folder the `.sql` is in and named as the weenie's file
(`EmoteScript\\30000000 Mite Warrior.es`). A server ignores `.es` files. No Qt
here: a panel asks, this module decides and writes.

**The stamp.** The first line of a `.es` the toolkit writes is

    ACToolkitStamp: v1 sql=<16 hex> es=<16 hex>

`sql` is a hash of the emotes it was made from, `es` a hash of the rest of the file
as written. EmoteScript has no comment line; ACEmulator's own compiler skips a line
whose first word is neither an emote nor a category (EmoteScript `aa22635`,
Line.cs:34-46, Parser.cs:46-49), and the toolkit's reader skips this one
(`emotescript.STAMP_WORD`). The line has no comma and no other `:` so upstream's
tokenizer reads it without a word (Line.cs:63-88, 160-306).

**Telling them apart on open** (`look`), by what the file says before its stamp:

* `none` - no `.es`.
* `agree` - the `.es` says what the `.sql` says (compared as ACE would run them,
  `canon`): nothing is done, whatever its stamp.
* `stale` - it differs, and it is the toolkit's own copy, untouched since (its
  stamp's `es` matches its text): the `.sql` changed since, so it is written again
  from the `.sql` (or, the weenie having no emotes now, moved to the bin).
* `custom` - it differs, and it was edited (or has no stamp, or a damaged one): the
  panel shows the differences and asks before taking it into the weenie.
* `loose` - the same, but the weenie has no emotes: there is nothing to write over,
  so it is taken in without asking and said in one line.
* `broken` - edited and does not read: the weenie opens from its `.sql`, said, and
  the file is left as it is.

**Writing on save** (`plan`): missing or stale is written; one that agrees is left
(so a weenie whose emotes were not touched gets no changed `.es`); an edited one
that differs is never written over without the caller's `over=True`, and what it
held goes to the bin first. A weenie with no emotes gets no `.es`; the toolkit's
own untouched copy of emotes since removed goes to the bin. `Plan.stage` writes the
new text beside its target before the `.sql` is written and `Plan.commit` swaps it
in after, so a failure to write either leaves both as they were (`write_pair`).

**Carrying it.** `carry` moves a weenie's `.es` with it when its file is renamed or
renumbered, unless one is there already. A copy (Save as, the Batch maker) gets its
own from its own emotes through `plan`. `for_delete` lists the `.es` that go to the
bin with a deleted weenie, the edited ones named so the caller's question names them.

the stamp's words; nothing is written on open
for a weenie that has no `.es` yet (save, or the baseline tool, writes it); a stale
copy is written again on open, said; an edited `.es` refused for writing over stays
as it is and the save says so.
"""
import hashlib
import json
import os
import re

from . import readfile, safewrite
from .weenie.emotescript import STAMP_WORD, _absent, ace_actions, ace_order, parse, render

FOLDER = "EmoteScript"
SUFFIX = ".es"
VERSION = "v1"
_STAMP = re.compile(r"^﻿?" + STAMP_WORD
                    + r":\s*v1\s+sql=([0-9a-f]{16})\s+es=([0-9a-f]{16})\s*$")


# ---- where ---------------------------------------------------------------------------
def script_path(sql_path):
    """The `.es` beside a weenie file: `<its folder>/EmoteScript/<its name>.es`."""
    folder, base = os.path.split(os.path.normpath(sql_path))
    stem = base[:-4] if base.lower().endswith(".sql") else base
    return os.path.join(folder, FOLDER, stem + SUFFIX)


# ---- what the emotes say ---------------------------------------------------------------
def _value(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    return v


def canon(sets):
    """The emotes as ACE would run them, as text: two lists that say the same give
    the same text. A set's order among those that do not compete, an action's
    number and a value that does what an empty column does are not part of it
    (`emotescript.ace_order`, `ace_actions`, `same_action` say why)."""
    out = []
    for es in ace_order(sets or []):
        fields = sorted((k, _value(v)) for k, v in es.fields.items()
                        if v is not None and not k.startswith("_") and k not in ("object_Id", "id"))
        acts = [sorted((k, _value(v)) for k, v in a.items()
                       if not k.startswith("_") and k not in ("object_Id", "emote_Id", "order", "id")
                       and not _absent(k, v))
                for a in ace_actions(es)]
        out.append([fields, acts])
    return json.dumps(out, default=repr)


def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _body_key(body):
    """What the `es` hash covers: the text after the stamp, its line endings and the
    blank space at its end not counted (an editor that saves CRLF or adds a last
    newline has not changed it)."""
    return body.replace("\r\n", "\n").replace("\r", "\n").rstrip()


def stamp_line(sets, body):
    return f"{STAMP_WORD}: {VERSION} sql={_hash(canon(sets))} es={_hash(_body_key(body))}"


_lookups = []


def _labels(names, spells):
    """The names a script is written with: the caller's, else the shipped index's
    (weenie and spell names are labels only; the reader ignores them)."""
    if names is None or spells is None:
        if not _lookups:
            from .weenie.comments import Lookups
            _lookups.append(Lookups())
        lk = _lookups[0]
        names = lk.weenie_names if names is None else names
        spells = lk.spell_names if spells is None else spells
    return names, spells


def make_text(sets, names=None, spells=None, body=None):
    """The whole `.es` for these emotes: the stamp, then the script (`body`, when the
    caller has already written it with `emotescript.render`), weenies and spells
    named from `names` and `spells`, else from the shipped index."""
    if body is None:
        names, spells = _labels(names, spells)
        body = render(sets, names=names, spells=spells)
    return stamp_line(sets, body) + "\n" + body


def split(text):
    """(the stamp's (sql, es) hashes or None, the text after it)."""
    text = text[1:] if text.startswith("﻿") else text
    first, nl, rest = text.partition("\n")
    m = _STAMP.match(first.rstrip("\r"))
    if m:
        return (m.group(1), m.group(2)), rest
    if first.strip().split(":", 1)[0].strip() == STAMP_WORD:
        return None, rest            # a damaged stamp: no stamp, its line not the script's
    return None, text


# ---- reading -----------------------------------------------------------------------------
class EsFile:
    """A `.es` as found: its text, whether it is the toolkit's own untouched copy, and
    what it reads as."""

    def __init__(self, path, text):
        self.path = path
        self.text = text
        self.stamp, self.body = split(text)
        self.untouched = self.stamp is not None and self.stamp[1] == _hash(_body_key(self.body))
        self._script = None

    def script(self, object_id=None):
        if self._script is None:
            self._script = parse(self.body, object_id=object_id)
        return self._script


def read(path):
    """The `.es` at `path`, or None when there is none. Raises OSError or
    UnicodeDecodeError for one that is there and cannot be read."""
    if not os.path.isfile(path):
        return None
    return EsFile(path, readfile.read_text(path))


class Look:
    """What `look` found. `kind`: none, agree, stale, custom, loose, broken or
    unreadable. `sets`: the `.es`'s emotes (custom and loose); `error`: the first
    problem (broken, unreadable)."""

    def __init__(self, kind, path, es=None, sets=None, error=None):
        self.kind, self.path, self.es, self.sets, self.error = kind, path, es, sets, error

    def said(self):
        """One line for the panel's status, or ""."""
        name = os.path.join(FOLDER, os.path.basename(self.path))
        if self.kind == "loose":
            return (f"Emotes taken from {name}: the weenie had none, and they are not in "
                    "its .sql until it is saved")
        if self.kind == "broken":
            return (f"{name} does not read ({self.error}): opened from the .sql, and "
                    f"{name} is left as it is")
        if self.kind == "unreadable":
            return f"{name} could not be read ({self.error}): opened from the .sql"
        return ""


def look(sql_path, sets, object_id=None):
    """Compare the weenie's emotes (`sets`, from its `.sql`) with its `.es`."""
    path = script_path(sql_path)
    try:
        es = read(path)
    except (OSError, UnicodeDecodeError) as exc:
        return Look("unreadable", path, error=getattr(exc, "strerror", None) or exc)
    if es is None:
        return Look("none", path)
    script = es.script(object_id)
    if not script.errors and canon(script.sets) == canon(sets):
        return Look("agree", path, es)
    if es.untouched:
        return Look("stale", path, es)
    if script.errors:
        return Look("broken", path, es, error=script.errors[0])
    return Look("custom" if sets else "loose", path, es, sets=script.sets)


def differences(old_text, new_text, old_name, new_name):
    """A unified diff of two scripts, for the panel to show before it asks."""
    import difflib
    return "".join(difflib.unified_diff(
        old_text.replace("\r\n", "\n").splitlines(True), new_text.replace("\r\n", "\n").splitlines(True),
        old_name, new_name, n=2))


# ---- writing -----------------------------------------------------------------------------
class Plan:
    """What saving a weenie does to its `.es`. `action`: write, remove (the toolkit's
    own copy of emotes the weenie no longer has: to the bin), nothing, or kept (an
    edited `.es` that differs, left as it is: `over=True` was not given)."""

    def __init__(self, action, path, text=None, es=None):
        self.action, self.path, self.text, self.es = action, path, text, es
        self.staged = None
        self.binned = False

    def stage(self, newline="\n"):
        """Write the new text in a new temporary file of its own beside its target
        (`safewrite.make_temp`: `<name>.es.<random>.actk-tmp`, never opened through a link,
        never shared with another save), its folder made if need be. Raises OSError;
        nothing is left behind when it does."""
        if self.action != "write":
            return
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        text = self.text if newline in ("", "\n") else self.text.replace("\n", newline)
        tmp, fd = safewrite.make_temp(self.path)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(text.encode("utf-8"))
                fh.flush()
                os.fsync(fh.fileno())
        except BaseException:
            self.abort_tmp(tmp)
            raise
        self.staged = tmp

    @staticmethod
    def abort_tmp(tmp):
        try:
            os.remove(tmp)
        except OSError:
            pass

    def abort(self):
        if self.staged:
            self.abort_tmp(self.staged)
            self.staged = None

    def commit(self, bin=None):
        """Swap the staged text in, or put the old copy in the bin. Raises OSError;
        an edited `.es` written over goes to the bin first (`bin`, a function of a
        path that is true when it moved it), and is never written over when it did
        not go."""
        if self.action == "write":
            if self.es is not None and not self.es.untouched and os.path.exists(self.path):
                if bin is None or not bin(self.path) or os.path.exists(self.path):
                    self.abort()
                    raise OSError(f"{os.path.basename(self.path)} was edited by hand and "
                                  "could not be moved to the bin first")
                self.binned = True
            try:
                safewrite.replace(self.staged, self.path)
            except BaseException:
                self.abort()
                raise
            self.staged = None
        elif self.action == "remove":
            if bin is None or not bin(self.path) or os.path.exists(self.path):
                raise OSError(f"{os.path.basename(self.path)} could not be moved to the bin")
            self.binned = True

    def said(self):
        name = os.path.join(FOLDER, os.path.basename(self.path))
        return {"write": f"{name} written",
                "remove": f"{name} moved to the bin (the weenie has no emotes now)",
                "kept": f"{name} kept as you wrote it: it differs from the weenie's emotes",
                "nothing": ""}[self.action]


def plan(sql_path, sets, names=None, spells=None, over=False, body=None):
    """What saving a weenie with these emotes into `sql_path` does to its `.es`.
    `over`: an edited `.es` that differs may be written over (its text to the bin
    first); without it, it is `kept`. `body`: the script already written for these
    sets (`emotescript.render`), else written here."""
    path = script_path(sql_path)
    try:
        es = read(path)
    except (OSError, UnicodeDecodeError):
        es = False                       # there, and not readable: never written over unasked
    if es is None:
        if not sets:
            return Plan("nothing", path)
        return Plan("write", path, make_text(sets, names, spells, body))
    if es is not False:
        script = es.script()
        if not script.errors and canon(script.sets) == canon(sets):
            return Plan("nothing", path, es=es)
        if es.untouched:
            if not sets:
                return Plan("remove", path, es=es)
            return Plan("write", path, make_text(sets, names, spells, body), es)
    if not over:
        return Plan("kept", path, es=es or None)
    if not sets:
        return Plan("remove", path, es=es or None)
    return Plan("write", path, make_text(sets, names, spells, body), es or None)


def write_pair(sql_path, sql_text, newline, sets, names=None, spells=None, over=False,
               bin=None, body=None, exclusive=False):
    """Write a weenie's `.sql` and its `.es` together: the `.es` is staged first, the
    `.sql` written (`safewrite`), then the `.es` swapped in. Returns the Plan, its
    `said()` the words for the panel. Raises OSError when the `.sql` was not written
    (the `.es` then untouched too); an `.es` that fails after the `.sql` went in is
    `plan.error`, said, the `.sql` kept."""
    p = plan(sql_path, sets, names, spells, over, body)
    p.error = None
    p.stage(newline)
    try:
        safewrite.write_text(sql_path, sql_text, "utf-8", newline, exclusive=exclusive)
    except BaseException:
        p.abort()
        raise
    try:
        p.commit(bin)
    except OSError as exc:
        p.error = getattr(exc, "strerror", None) or str(exc)
    return p


def sync(sql_path, sets, names=None, spells=None, bin=None, newline="\n", body=None):
    """Bring a weenie's `.es` in line with emotes just written by a caller that wrote
    the `.sql` itself: the Plan, `error` set when it could not be written. An edited
    `.es` that differs is kept, never written over."""
    p = plan(sql_path, sets, names, spells, False, body)
    p.error = None
    try:
        p.stage(newline)
        p.commit(bin)
    except OSError as exc:
        p.abort()
        p.error = getattr(exc, "strerror", None) or str(exc)
    return p


def sync_files(sql_paths, bin=None):
    """After a panel has written weenie files itself (all of a batch, once the batch
    stands): each one's `.es` brought in line with what it now holds (`sync`). A file
    that is not a weenie is passed by. [(path, Plan)] for those whose `.es` was
    written, removed, kept as he wrote it, or failed (`plan.error`)."""
    from .weenie.sqlread import parse_file
    out = []
    for path in sql_paths:
        try:
            w = parse_file(path)
        except Exception:                # noqa: BLE001  not there, not a weenie (a quest, a landblock), no .es
            continue
        p = sync(path, w.emotes, bin=bin, newline=getattr(w, "newline", "\n") or "\n")
        if p.action != "nothing" or p.error:
            out.append((path, p))
    return out


def would_write(pairs):
    """How many `.es` copies saving these files would write: `pairs` is [(path, the SQL text)];
    a file that is not a weenie, or has no emotes and no copy, counts none. Worked out before
    anything is written, the number `sync_files` then makes true."""
    from .weenie import sqlread
    n = 0
    for path, text in pairs:
        try:
            w = sqlread.parse(text.replace("\r\n", "\n"), path)
        except Exception:                # noqa: BLE001  a quest, an event, a fight file: no .es
            continue
        if plan(path, w.emotes).action == "write":
            n += 1
    return n


def passed_by(done):
    """[(the .es path, why)] for what `sync_files` did not write: for a panel's list of
    files passed by."""
    out = []
    for path, p in done:
        if p.error:
            out.append((script_path(path), f"its EmoteScript copy could not be written: {p.error}"))
        elif p.action == "kept":
            out.append((script_path(path), "edited by hand and kept as it is: it differs from the weenie"))
    return out


def said(done):
    """One line for what `sync_files` did, or ""."""
    if not done:
        return ""
    counts = {}
    for _path, p in done:
        key = "failed" if p.error else p.action
        counts[key] = counts.get(key, 0) + 1
    words = {"write": "written", "remove": "moved to the bin (no emotes now)",
             "kept": "kept as you wrote it (it differs from the weenie)", "failed": "could not be written"}
    parts = [f"{n} {'EmoteScript file' if n == 1 else 'EmoteScript files'} {words[k]}"
             for k, n in counts.items()]
    first_failed = next((p for _path, p in done if p.error), None)
    return "; ".join(parts) + (f" ({first_failed.error})" if first_failed else "")


# ---- carrying it with the weenie ----------------------------------------------------------
def carry(old_sql, new_sql):
    """Move a weenie's `.es` with its file (a rename or renumber), before the new
    `.sql`'s own `.es` is planned: what he wrote by hand follows the weenie. Returns
    the new path when moved, None when there was nothing to move or one is already
    there (the old then stays where it is). Raises OSError."""
    old, new = script_path(old_sql), script_path(new_sql)
    if os.path.normcase(os.path.realpath(old)) == os.path.normcase(os.path.realpath(new)):
        return None
    if not os.path.isfile(old) or os.path.exists(new):
        return None
    os.makedirs(os.path.dirname(new), exist_ok=True)
    os.replace(old, new)
    return new


def for_delete(sql_paths):
    """The `.es` beside each weenie file to delete: [(path, edited)] - `edited` when
    it is not the toolkit's untouched copy, for the question to name."""
    out = []
    for sql in sql_paths:
        path = script_path(sql)
        if not os.path.isfile(path):
            continue
        try:
            es = read(path)
            edited = es is None or not es.untouched
        except (OSError, UnicodeDecodeError):
            edited = True
        out.append((path, edited))
    return out


def is_script_of(path):
    """True for a `.es` in an `EmoteScript` folder: a copy, not a weenie."""
    folder, base = os.path.split(path)
    return base.lower().endswith(SUFFIX) and os.path.basename(folder) == FOLDER
