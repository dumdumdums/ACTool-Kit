"""Who uses a quest: the weenies and EmoteScript files of a project that name it. No Qt.

A quest is a row looked up by name, so renaming one leaves every emote that stamps or
checks the old name pointing at a quest that no longer exists. This finds them, to be named in the question before the
rename is saved. It reads text, not the weenie's tables: a weenie file that has emotes
and holds the name as a whole word (a quest name in an emote may carry "@" and a number
after it, the kill-task form, which is no part of the word) is a user, and so is an
EmoteScript (`.es`) file that does.

Files are read from the folders given (a project's assigned folders), each at most
`MAX_BYTES`, and at most `MAX_FILES` files are looked at: a project larger than that is
said to be only partly read (`Uses.complete`). The Quests/Events SQL Editor's panel does it
once, when a rename is about to be saved, on the window thread: reading a few thousand small files
is a second or two. A Quest row tab's "Used by" does it on a thread of its own (`core/questrows.py`).
"""
import os
import re

MAX_BYTES = 1 << 20
MAX_FILES = 20000
_WEENIE_ID = re.compile(r"INSERT\s+INTO\s+`weenie`\s*\([^)]*\)\s*VALUES\s*\(\s*(\d+)", re.I)


class Use:
    """One weenie that names the quest: its WCID (or None), its `.sql` path (or None for an
    `.es` with no weenie file read) and the `.es` beside it (or None)."""
    __slots__ = ("wcid", "sql", "es")

    def __init__(self, wcid, sql, es):
        self.wcid, self.sql, self.es = wcid, sql, es

    @property
    def path(self):
        return self.sql or self.es

    def label(self):
        return os.path.basename(self.sql or self.es) + (" and its .es" if self.sql and self.es else "")


class Uses(list):
    complete = True          # False: the project had more files than were read


def pattern(name):
    """The name as a whole word: not part of a longer letters-digits-underscore run."""
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", re.I)


def _read(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return ""
        with open(path, "rb") as fh:
            return fh.read().decode("utf-8-sig", "replace")
    except OSError:
        return ""


def script_of(sql_path):
    """The `.es` copy beside a weenie file (`core.emotefiles.script_path`), or None."""
    from . import emotefiles
    try:
        es = emotefiles.script_path(sql_path)
    except Exception:   # noqa: BLE001 - a path it cannot place has no copy
        return None
    return es if es and os.path.isfile(es) else None


def find(folders, name, emotes=True, should_stop=None):
    """`Uses` of every weenie under `folders` that names the quest `name` (nothing for a
    blank name). A weenie's `.es` is listed with it; an `.es` whose weenie file does not
    name the quest (edited since) or is not there stands for itself. `emotes` False for an
    event, which a generator names as well as an emote: any weenie file counts. `should_stop`: asked
    before each file (a read on a thread, `core/questrows.py`): True ends it, what was found kept."""
    out = Uses()
    if not name or not name.strip():
        return out
    want = pattern(name.strip())
    seen, by_sql, es_found, count = set(), {}, [], 0
    for folder in folders:
        for root, _dirs, files in os.walk(folder):
            for f in sorted(files):
                ext = os.path.splitext(f)[1].lower()
                if ext not in (".sql", ".es"):
                    continue
                path = os.path.join(root, f)
                key = os.path.normcase(os.path.normpath(path))
                if key in seen:
                    continue
                seen.add(key)
                if should_stop is not None and should_stop():
                    out.complete = False
                    break
                count += 1
                if count > MAX_FILES:
                    out.complete = False
                    break
                text = _read(path)
                if not text or not want.search(text):
                    continue
                if ext == ".sql":
                    if ("weenie_properties_emote" if emotes else "INTO `weenie`") not in text:
                        continue                 # a quest file (or any other) holding the name is no user
                    m = _WEENIE_ID.search(text)
                    by_sql[key] = Use(int(m.group(1)) if m else None, path, None)
                else:
                    es_found.append(path)
            if not out.complete:
                break
    for es in es_found:
        mine = [u for u in by_sql.values() if script_of(u.sql) and
                os.path.normcase(os.path.normpath(script_of(u.sql))) == os.path.normcase(os.path.normpath(es))]
        if mine:
            mine[0].es = es
        else:
            out.append(Use(None, None, es))
    # a weenie whose copy exists but does not name the quest still has it beside it
    for u in by_sql.values():
        if u.es is None:
            u.es = script_of(u.sql)
    out[:0] = sorted(by_sql.values(), key=lambda u: (u.wcid is None, u.wcid or 0, u.sql))
    return out
