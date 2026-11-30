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
- On Windows `os.replace` fails when another handle has the target open; that
  error is raised as it is. There is no fallback to writing in place.
- After the swap the folder is fsynced too, so the new name survives a power cut -
  not on Windows, which cannot open a folder to sync it (NTFS keeps its own journal
  of the rename); a file system that refuses to sync a folder is let be.
- Nothing else is carried over: the new file has the mode a plain write gives it,
  not the old file's.
- `exclusive=True` makes a file that must not exist yet (`open(..., "x")`): the
  temp file is linked to the target, which fails with `FileExistsError` if it is
  there, so an existing file is never replaced, and a second save cannot slip in
  between a check and the write - the link is the check.

"Put on server" and the staging save (`core/dat/tailor.py`) write through here too: the
temporary name ends `.actk-tmp`, which the mod's watcher (`Filter = "*.json"`) passes by.
Caches whose own temp-and-rename is already safe keep it; they are not user content.
`core/githubsync.py` (`Place`) takes only `SUFFIX` from here, for names of its own;
`core/emotefiles.py` stages the `.es` in a file of `make_temp`'s, the same new, unshared
file that is never opened through a link.
"""
import errno
import os
import secrets

SUFFIX = ".actk-tmp"
TRIES = 100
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
                "Close it and save again. Nothing was changed.")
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
            os.replace(tmp, path)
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
            os.replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    _sync_folder(dst)
