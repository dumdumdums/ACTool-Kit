"""A landblock's file in a project: the name ACE gives it, and the project's own version
of a landblock, which the Landblock editor shows by default. No Qt.


**The name.** ACE names a landblock's instance file by the landblock alone, four
upper-case hex digits: `LandblockInstanceWriter.GetDefaultFileName` -
`(ObjCellId >> 16).ToString("X4") + ".sql"` (Source/ACE.Database/SQLFormatters/World/
LandblockInstanceWriter.cs:15-22, ACEmulator/ACE @ aadedb3 212e05e), and `/export-landblock`
writes `<content folder>/sql/landblocks/XXXX.sql` (Source/ACE.Server/Command/Handlers/
DeveloperContentCommands.cs:2401). `/import-sql landblock XXXX` reads every
`sql/landblocks/XXXX*.sql` (:341-368), so a file named "0155 Mite Maze.sql" is that
landblock's too, and two such files are both imported, the second replacing the first
(a landblock file deletes the whole landblock first, LandblockInstanceWriter.cs:23-26).

**The project's version** of a landblock is the first file in the project's
`landblocks` folder (`core.projectfolders.folder_for`, never made here) whose name
starts with the landblock's four digits and that places instances on it: the exact
`XXXX.sql` first, then the others in name order. A file holding only the DELETE
line for the landblock is its version too, with nothing placed. Only file names are listed and only
candidates read - a landblock file is a few kilobytes (the largest base ACE one, 704
instances, about 120KB), read on the window thread at the click. A file read is kept
by its path, modification time and size (`cache`), so opening the landblock again
reads nothing unless the file changed.

**Where Save writes** (`target`): the project's version when it has one - its file
keeps its name - else `XXXX.sql` in the project's landblocks folder.
"""
import os
import re
import time

from core import placement, projectfolders

SQL = ".sql"


def file_name(landblock):
    """The file ACE writes a landblock's instances to: '0155.sql'."""
    return f"{landblock:04X}{SQL}"


def landblock_of_row(row):
    cell = row.value("obj_Cell_Id", 0)
    return (cell >> 16) & 0xFFFF if isinstance(cell, int) else None


def landblocks_of(reading):
    """The landblocks a Reading's instances stand on, in order."""
    return sorted({lb for lb in map(landblock_of_row, reading.instances) if lb is not None})


_EMPTIED = re.compile(r"DELETE\s+FROM\s+`?landblock_instance`?\s+WHERE\s+`?landblock`?\s*=\s*"
                      r"(0[xX][0-9A-Fa-f]+|\d+)\s*;", re.I)


def emptied_landblocks(path):
    """The landblocks a file empties without placing anything: `DELETE FROM
    `landblock_instance` WHERE `landblock` = 0x0134;` is what the editor writes for a
    landblock with every instance deleted, and ACE imports it as an empty landblock
    (LandblockInstanceWriter.cs:23-26). In order, none for a file that cannot be read."""
    try:
        text = placement.read_text(path)[0]
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    out = []
    for m in _EMPTIED.finditer(text):
        lb = int(m.group(1), 0)
        if 0 <= lb <= 0xFFFF and lb not in out:
            out.append(lb)
    return out


_INSTANCE_STATEMENT = re.compile(r"(?:INSERT\s+INTO|DELETE\s+FROM)\s+`?landblock_instance`?", re.I)


def is_landblock_text(text):
    """Whether a file's statements are for `landblock_instance`: a landblock file, which
    the Landblock editor reads and a weenie reader has nothing to say about."""
    return _INSTANCE_STATEMENT.search(text) is not None


def rows_on(reading, landblock):
    """(instances, links) of a Reading on one landblock."""
    rows = [r for r in reading.instances if landblock_of_row(r) == landblock]
    guids = {r.value("guid") for r in rows}
    return rows, [ln for ln in reading.links if ln.value("parent_GUID") in guids]


def folder_of(project):
    """The project's landblocks folder (not made), or None."""
    if project is None:
        return None
    return projectfolders.folder_for(project, projectfolders.LANDBLOCKS)


def landblocks_with_files(folder):
    """The landblocks a folder holds a file for, by name as ACE imports them (XXXX*.sql):
    names only, nothing read."""
    out = set()
    try:
        names = os.listdir(folder) if folder else []
    except OSError:
        return out
    for n in names:
        if n.casefold().endswith(SQL) and len(n) >= 8 and all(c in "0123456789abcdefABCDEF" for c in n[:4]):
            out.add(int(n[:4], 16))
    return out


def candidates(folder, landblock):
    """The files in `folder` ACE would import as the landblock's: XXXX*.sql, any case,
    the exact XXXX.sql first."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    head, exact = f"{landblock:04X}".casefold(), file_name(landblock).casefold()
    got = [n for n in names if n.casefold().startswith(head) and n.casefold().endswith(SQL)
           and os.path.isfile(os.path.join(folder, n))]
    got.sort(key=lambda n: (n.casefold() != exact, n.casefold()))
    return [os.path.join(folder, n) for n in got]


class Version:
    """A project's file for a landblock: its path, when it was saved, and its rows."""

    def __init__(self, project, landblock, path, stamp, reading):
        self.project, self.landblock, self.path = project, landblock, path
        self.stamp = stamp                     # (mtime, size) when read
        self.reading = reading

    def saved(self):
        """When the file was last written, as words: 'Nov 15, 2026 14:02'."""
        return time.strftime("%b %d, %Y %H:%M", time.localtime(self.stamp[0]))

    def count(self):
        return len(rows_on(self.reading, self.landblock)[0])


def _stamp(path):
    st = os.stat(path)
    return (st.st_mtime, st.st_size)


def read_version(project_name, landblock, path, cache=None):
    """The Version a file holds for a landblock, or None when it places nothing there
    (or cannot be read). A file that places nothing anywhere and empties the landblock
    (its DELETE line alone, `emptied_landblocks`) is the project's version too, with
    nothing placed: ACE imports it as an empty landblock. `cache` {path: (stamp,
    Reading)} spares reading it again."""
    try:
        stamp = _stamp(path)
    except OSError:
        return None
    kept = cache.get(path) if cache is not None else None
    if kept is not None and kept[0] == stamp:
        reading = kept[1]
    else:
        reading = placement.read_files([path])
        if cache is not None:
            cache[path] = (stamp, reading)
    if not rows_on(reading, landblock)[0] and (
            reading.instances or landblock not in emptied_landblocks(path)):
        return None
    return Version(project_name, landblock, path, stamp, reading)


def project_version(project, landblock, cache=None):
    """The project's version of a landblock (a Version), or None."""
    folder = folder_of(project)
    if not folder:
        return None
    for path in candidates(folder, landblock):
        got = read_version(project.name, landblock, path, cache)
        if got is not None:
            return got
    return None


def target(project, landblock, cache=None):
    """Where Save writes a landblock for a project: its version's file, else XXXX.sql in
    its landblocks folder; None when the project has no folder at all."""
    got = project_version(project, landblock, cache)
    if got is not None:
        return got.path
    folder = folder_of(project)
    return os.path.join(folder, file_name(landblock)) if folder else None


def unchanged_since(version):
    """Whether a version's file is still as it was read."""
    try:
        return _stamp(version.path) == version.stamp
    except OSError:
        return False
