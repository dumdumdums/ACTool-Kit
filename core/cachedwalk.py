"""One cached walk of a folder's files, shared by every reader that keeps "what this
file gave last time" in a `core.filecache` blob and reads only what changed: the
recipe folders (`core/recipe/library.py`, `read_folders`) and the landblock GUIDs
(`core/placeguids.py`, `_each_file`). Each kept its own copy of the same loop - list
the folder, stat each file, compare its size and mtime (nanoseconds) against the
cached row, call its own `read(path)` only when they differ, build up the new `{file:
row}`, and save it back when the folder is done. What differs between them is what
`read(path)` gives and how a caller turns that into its own answer (a `Library`, a
`ServerGuids`, a `BaseIndex`); the loop itself is here once.

**The one bug this exists to close for good** (seen first in `core/weenie/index.py`,
PR #823, before `walk_folder` existed - a caller may well have the same shape of fix
built in already, as `core.recipe.library.read_folders` did, its `for...else` already
skipping the save on a `break`). `should_stop` lets a caller cut a folder's walk short
and use what was found so far, which is what makes switching projects or folders feel
instant. But a save made after a `break` must not run: what was reached by then is
only a partial subset of the folder, not the whole of it, and saving it as the
folder's cache would prune out the cached row of every file not yet reached, forcing a
full re-read of the rest next time the folder is walked - worse than no caching at
all. `walk_folder` saves only once the walk reaches the end of `files_of(folder)`
with nothing cut short.
"""
import os

from . import filecache
from .folderwalk import sql_files as _sql_files


def walk_folder(folder, cache_root, should_stop, read, load, save, on_progress=None,
                 files_of=_sql_files):
    """Every file `files_of(folder)` gives, each read once and then kept. Returns
    `(results, interrupted)`: `results` a list of `(path, err, value)` - `err` is
    None and `value` is what `read(path)` gave, or - when the file's size and mtime
    still match a row `load(cache_file)` kept - the cached value, `read` never
    called; or `err` names why the file's `os.stat` failed and `value` is None.
    `interrupted` is true once `should_stop()` has, the moment the walk stopped
    reading - a caller looping over several folders this way checks it itself to
    stop too (`core.weenie.index.index_folder` keeps its own, older shape of the
    same loop, with its own `should_stop` and `interrupted`; this does not read it).

    `cache_root` is where `filecache.path_for(folder, cache_root)` keeps this
    folder's one cache file; None (or nothing to load) reads and keeps nothing.
    `load(cache_file)` gives `{file: row}` or `{}`; `save(cache_file, files)` keeps
    `files` - each caller's own shape over `core.filecache`'s `load`/`save` (a plain
    version and key, or a second kind sharing one file under its own key, as
    `core.placeguids`' base index does). `read(path)` is the per-file read: what it
    gives must go into JSON, since that is what a kept row ends up in.

    The walk saves the folder's updated cache only once it finished every file
    (`interrupted` false) and something about it changed - a stale row's value read
    again, or the file count itself not what was kept (a file gone, or added)."""
    cache_file = filecache.path_for(folder, cache_root) if cache_root else None
    old = load(cache_file) if cache_file else {}
    new, changed = {}, False
    results = []
    paths = list(files_of(folder))
    interrupted = False
    for i, path in enumerate(paths, 1):
        if should_stop is not None and should_stop():
            interrupted = True
            break
        try:
            st = os.stat(path)
        except OSError as err:
            results.append((path, f"could not be opened - {err.strerror or err}", None))
            continue
        kept = old.get(path)
        if kept is not None and len(kept) == 4 and kept[0] == st.st_size \
                and kept[1] == st.st_mtime_ns:
            value = tuple(kept[2:])
        else:
            value = read(path)
            changed = True
        new[path] = [st.st_size, st.st_mtime_ns, *value]
        results.append((path, None, value))
        if on_progress is not None and i % 200 == 0:
            on_progress(i, len(paths))
    if cache_file and not interrupted and (changed or len(new) != len(old)):
        save(cache_file, new)
    return results, interrupted
