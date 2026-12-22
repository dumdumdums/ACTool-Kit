"""The one walk over a folder of .sql files.

Every reader of a weenie, recipe or landblock folder wants the same list: every
.sql file under it, folders and names in sorted order, dot-folders skipped, a
folder that cannot be listed giving nothing. It was written out in four modules;
it is here once so the order and the skipping can only change in one place.
`recursive=False` stops after the folder itself (the weenie index's option).

A second shape of reader wants more than a bare path list: a row per file
(`(folders, "", name, path)`, folders the path parts relative to the walked
folder) and a stamp per folder read (`{folder: modified time}`), filtered and
named by its own rule rather than always ".sql". `listing` is that walk, done
once the same way for `core/questrows.py`, `core/esfiles.py`,
`core/landblock/landblockfolder.py` and `core/server/serverfolders.py`, each of
which keeps only its own `keep` rule.

**A blank placeholder's own ending** (`PLACEHOLDER`, ".placeholder", note 44: "can you
create one that the toolkit reads but the ace server does not?", and "a"): the Plan's Make writes a
blank placeholder as `<WCID> <Name>.placeholder`, the stub's text unchanged, and the weenie tab's first
save of it writes the `.sql` (`panels/weenie/saving.py`). ACE's import commands take only
`<prefix>*.sql` (ACEmulator/ACE @ 7aab12b, `Source/ACE.Server/Command/Handlers/
DeveloperContentCommands.cs` 221-228 and 296-301, `di.GetFiles($"{prefix}*.sql", options)`, and the
same at 330, 358, 386, 414, 442, 470), so the server does not take one in by accident. The ending
does not end in, or begin with, "sql". Only the readers of a project's weenies
ask for it (`sql_files(..., placeholders=True)`: the project scan, `core/projects.py`); every other
reader of a folder of `.sql` files is left as it was.
"""
import os

PLACEHOLDER = ".placeholder"


def is_placeholder(path):
    """Whether `path` is a blank placeholder's file: its name ends ".placeholder", in any case."""
    return str(path).lower().endswith(PLACEHOLDER)


def is_weenie_file(path):
    """Whether `path` may hold a project's weenie: a `.sql`, or a blank placeholder's file."""
    low = str(path).lower()
    return low.endswith(".sql") or low.endswith(PLACEHOLDER)


def sql_files(folder, recursive=True, placeholders=False):
    """Every .sql file under a folder, in a stable order, skipping dot-folders; with
    `placeholders`, every blank placeholder's file too (`PLACEHOLDER`)."""
    keep = is_weenie_file if placeholders else (lambda name: name.lower().endswith(".sql"))
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
        for name in sorted(names):
            if keep(name):
                yield os.path.join(dirpath, name)
        if not recursive:
            break


def listing(folder, keep, sort_names=True):
    """([(folders, "", name, path)], {folder: modified time}) for every file under
    `folder` that `keep(name, path)` accepts, dot-folders skipped, a folder that
    cannot be stat-ed left out of the stamps.

    `keep(name, path)` is called for every file in a visited folder; it returns the
    row's name to keep the file (its own rule for what to filter and how much of
    the name to keep, e.g. the suffix stripped off), or `None` to skip it.
    `sort_names=False` keeps `os.walk`'s own order of files within a folder, for a
    caller that never sorted them."""
    rows, stamps = [], {}
    for at, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        try:
            stamps[at] = os.stat(at).st_mtime_ns
        except OSError:
            continue
        rel = os.path.relpath(at, folder)
        parts = tuple(p for p in rel.replace("\\", "/").split("/") if p and p != ".")
        for f in (sorted(files) if sort_names else files):
            path = os.path.normpath(os.path.join(at, f))
            name = keep(f, path)
            if name is not None:
                rows.append((parts, "", name, path))
    return rows, stamps
