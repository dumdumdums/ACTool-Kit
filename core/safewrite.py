"""Write a file the safe way: to a temporary file beside it, then swapped in.

Why: a save that wrote the target in place and failed part-way (disk full, a
locked file, a crash) left it cut off. Here the new content goes to a temporary
file in the SAME folder as the target (same volume, so the swap is one rename), is
flushed and fsynced, and only then `os.replace`d onto the target. The user presses
Save or Save as and nothing more: the swap is not a second step.

- The temporary file is made new for each save, `<name>.<16 random hex>.actk-tmp`,
  the random part from `secrets` (the operating system's random source, as
  `tempfile` uses), opened with `O_CREAT | O_EXCL`: the open fails rather than use
  anything already at that name, a link included (POSIX: `O_EXCL` never follows a
  symbolic link; Windows: CREATE_NEW fails on any file or link there). A name taken
  is tried again with another, `TRIES` times. So two saves of one file at once never
  share a temporary file: each swaps in its own whole, and the last swap wins.
  `tempfile.mkstemp` is not used because it makes the file mode 0600: here the new
  file keeps the mode a plain write gives it (0666 less the umask).
- On any failure the target is untouched and this save's temporary file is removed,
  and the error is raised to the caller (an `OSError`), which says "not written".
- A temporary file of the old fixed name (`<name>.actk-tmp`), left by a crash before
  the names were made unique, is not this save's: it is left where it is, never
  written through.
- Newline bytes are the caller's: the text is encoded here with no newline
  translation (`write_text` takes the line ending, as `open(newline=...)` did); the
  file is opened `O_BINARY` so Windows adds none either.
- On Windows `os.replace` fails while another handle has the target open: the
  Explorer's own readers of the project (Quests, Scripted fights) straight after a save,
  a virus scanner, an editor. So the swap, and only the swap,
  is tried again when it is refused because the target is in use: `REPLACE_TRIES` tries in all,
  the gap before try n+1 being `REPLACE_STEP` * n (20, 40 ... 180 ms: 0.9 s in all),
  the same temporary file each time. "In use" is a `PermissionError` whose `winerror`
  is 5 (ERROR_ACCESS_DENIED) or 32 (ERROR_SHARING_VIOLATION), onto a target that is a
  file and not read-only. That is what `os.replace` raises there: CPython's
  `Modules/posixmodule.c`, `internal_rename`, calls `MoveFileExW` and raises through
  `path_error2`, whose `winerror` is the Windows code and whose errno comes from
  `PC/errmap.h`, `winerror_to_errno` (5 and 32 both EACCES, so PermissionError,
  `Objects/exceptions.c`, `ADD_ERRNO(PermissionError, EACCES)`); read on 3.14's source,
  Dec 5. Nothing else is tried again: a missing folder, a read-only file (5 too, told
  apart by its mode), a full disk, anything off Windows (no `winerror`) fails at once.
  The wait is on the caller's thread - for a Save, the window's - one second at most a
  file, and only while something holds that file; a loop saving many files (the Batch
  maker's copies, Save all) waits that long for each file held, never for one that is
  not. If the last try is refused too, the error raised is of the same class, errno
  and `winerror`, made new with its words (`strerror`) `HELD` and the target's own name
  as its only file (never the temporary's, and no "-> None"), the refusal its cause, so every panel's "not written" line names the file and says to press
  Save again; the temporary file is removed as on any failure. There is still no
  writing in place, ever.
- `to_bin(binner, path)` puts a file in the bin the same patient way: on
  Windows a file another handle holds - the Explorer's Used by reader, which reads the project's folder on a
  thread - cannot be moved to the bin, and `QFile.moveToTrash` answers only False. So while `binner(path)`
  answers False, or raises a `PermissionError` whose `winerror` is in `IN_USE`, and the file is still
  there, it is tried again with the same tries and gaps as the swap (`REPLACE_TRIES`, `REPLACE_STEP`).
  It answers whether the file is gone; another `OSError` is raised at once, a file already gone is not
  tried again. `trash(path)` is `to_bin` over `QFile.moveToTrash` and is what every place that bins a file
  uses as its `bin`.
- After the swap the folder is fsynced too, so the new name survives a power cut -
  not on Windows, which cannot open a folder to sync it (NTFS keeps its own journal
  of the rename); a file system that refuses to sync a folder is let be.
- Nothing else is carried over: the new file has the mode a plain write gives it,
  not the old file's.
- `exclusive=True` makes a file that must not exist yet (`open(..., "x")`): the
  temp file is linked to the target, which fails with `FileExistsError` if it is
  there, so an existing file is never replaced, and a second save cannot slip in
  between a check and the write - the link is the check.

The save of a look into the mod's folder (`core/dat/tailor.py`) writes through here too: the
temporary name ends `.actk-tmp`, which the mod's watcher (`Filter = "*.json"`) passes by.
Caches whose own temp-and-rename is already safe keep it; they are not user content.
`core/githubsync.py` (`Place`) takes only `SUFFIX` from here, for names of its own;
`core/emotefiles.py` stages the `.es` in a file of `make_temp`'s, the same new, unshared
file that is never opened through a link, and swaps it in through `replace`.
The kept reads go through here as every save does - the weenie index, the Appearance
editor's and Property search's scans, the dat's model index, texture facts, touch shapes,
Dereth Surface and the graphic sizes table - where each once had a fixed `.tmp` or
`.part` of its own that two writers of one cache shared; the Base ACE library, which
SQLite writes itself, is built in a file of `make_temp`'s and swapped in through
`replace` (`core/baselibbuild.py`). `tests/test_safewrite.py` fails a module in `core`,
`panels` or `shell` that adds a fixed temporary ending to a name.
"""
import errno
import os
import secrets
import stat
import time

SUFFIX = ".actk-tmp"
TRIES = 100
REPLACE_TRIES = 10                   # the swap's tries when the target is in use
REPLACE_STEP = 0.02                  # seconds; the gap before try n+1 is this times n
IN_USE = (5, 32)                     # ERROR_ACCESS_DENIED, ERROR_SHARING_VIOLATION
HELD = "another program has it open. Nothing was changed: press Save again"
_sleep = time.sleep                  # a suite stands in for it: a sleep that records and does not wait
_FLAGS = (os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
          | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOINHERIT", 0))


def why(err, path):
    """The sentence for a save that failed with `err` (an OSError), for a status line: the
    file's own name, the cause in plain words, and that nothing changed. A file another program holds open (Excel) is
    refused by Windows as access denied (winerror 5), a sharing violation (32, 33) or a
    permission error; it is said as that."""
    name = os.path.basename(str(path))
    held = isinstance(err, PermissionError) or getattr(err, "winerror", None) in (5, 32, 33) \
        or getattr(err, "errno", None) in (errno.EACCES, errno.EPERM, errno.EBUSY, errno.ETXTBSY)
    if held:
        return (f"Could not save {name}: another program has it open, or it is read-only. "
                "Nothing was changed: press Save again, after closing it there if it is still refused.")
    return f"Could not save {name}: {getattr(err, 'strerror', None) or err}. Nothing was changed."


def make_temp(path):
    """A new temporary file beside `path`: (its path, an open file number)."""
    folder, name = os.path.split(path)
    for _ in range(TRIES):
        tmp = os.path.join(folder, name + "." + secrets.token_hex(8) + SUFFIX)
        try:
            return tmp, os.open(tmp, _FLAGS, 0o666)
        except FileExistsError:
            continue
    raise FileExistsError(errno.EEXIST, "no free temporary name beside it", path)


def _in_use(err, path):
    """True when the swap onto `path` was refused because another handle holds it."""
    if not isinstance(err, PermissionError) or getattr(err, "winerror", None) not in IN_USE:
        return False
    try:
        st = os.stat(path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and bool(st.st_mode & stat.S_IWRITE)


def replace(src, dst):
    """`os.replace(src, dst)`, tried again while `dst` is in use (the module's docstring);
    `os.replace` is looked up at each try, so a suite that stands in for it is used."""
    n = 1
    while True:
        try:
            os.replace(src, dst)
            return
        except OSError as err:
            if not _in_use(err, dst):
                raise
            if n >= REPLACE_TRIES:
                said = type(err)(err.errno, HELD, str(dst))   # one filename: str() ends at the target's name
                said.winerror = err.winerror
                raise said from err
        _sleep(REPLACE_STEP * n)
        n += 1


def to_bin(binner, path):
    """`binner(path)` (a function that moves a file to the bin and answers whether it did), tried again while
    the file is in use (the module's docstring). Whether the file is gone."""
    n = 1
    while True:
        try:
            ok = bool(binner(path))
        except OSError as err:
            if not isinstance(err, PermissionError) and getattr(err, "winerror", None) not in IN_USE:
                raise
            ok = False
        if ok or not os.path.exists(path):
            return not os.path.exists(path)
        if n >= REPLACE_TRIES:
            return False
        _sleep(REPLACE_STEP * n)
        n += 1


def _trash_one(path):
    """One try at the bin: `QFile.moveToTrash`, answering whether it was moved. A suite stands in for it."""
    from PySide6.QtCore import QFile
    return QFile.moveToTrash(path)


def trash(path):
    """The toolkit's way to the bin, for every place that bins a file: `to_bin` over `_trash_one`, so a file held for a moment goes in after all. A place
    that bins takes this as its `bin`, in place of `QFile.moveToTrash`. Whether the file is gone."""
    return to_bin(_trash_one, path)


def _sync_folder(path):
    if os.name == "nt":
        return
    try:
        fd = os.open(os.path.dirname(path) or ".", os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def write_bytes(path, data, exclusive=False):
    tmp, fd = make_temp(path)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        if exclusive:
            os.link(tmp, path)
            os.remove(tmp)
        else:
            replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    _sync_folder(path)


def write_text(path, text, encoding="utf-8", newline="", exclusive=False):
    """`newline` is the line ending the text is written with: "" keeps the text as
    given, "\\n" or "\\r\\n" turns each "\\n" in it into that (as `open` did)."""
    if newline not in ("", "\n"):
        text = text.replace("\n", newline)
    write_bytes(path, text.encode(encoding), exclusive)


def copy_file(src, dst, exclusive=False):
    """Copy `src` to `dst` the same safe way: into a new temporary file beside `dst`,
    synced, then swapped in (or, `exclusive`, linked, so an existing `dst` is never
    replaced). A copy killed part-way leaves only a `.actk-tmp`, never a `dst` that
    looks whole. The modified time is carried over, as `shutil.copy2` did."""
    import shutil
    tmp, fd = make_temp(dst)
    try:
        with os.fdopen(fd, "wb") as out, open(src, "rb") as inp:
            shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        try:
            shutil.copystat(src, tmp)
        except OSError:
            pass
        if exclusive:
            os.link(tmp, dst)
            os.remove(tmp)
        else:
            replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    _sync_folder(dst)
