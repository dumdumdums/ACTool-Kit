"""Read a file's bytes and let go of it.

On Windows a file another handle has open cannot be replaced: `os.replace` is refused
(`core/safewrite.py`). The toolkit's own readers - the Explorer's Quests and Scripted
fights, the quest rows, the recipes' facts - read a project again after every save, and
the file they read first is the one just saved, so a second quick save met the reader's
handle. The reader must not be what makes a save wait. So a reader takes the bytes and
closes the file at once, and decodes, parses and classifies from the bytes: nothing is
done with a project's file open but reading it.

`read_bytes(path)` the file's bytes. `read_text(path, errors="strict")` the same decoded as
UTF-8 with or without a BOM, line endings kept (what `open(path, encoding="utf-8-sig",
newline="").read()` gave, and as strict unless `errors` says otherwise), decoded after the
file is shut. A text-mode `open` decodes while it holds the file; this does not.

What it cannot do: a save landing in the instant the file is open for the read, or a
file some other program holds (a scanner, an editor). That is what the swap's retry in
`core/safewrite.py` stays for.
"""


def read_bytes(path, limit=None):
    """The file's bytes (the first `limit` of them when given); the file is shut before they are used."""
    with open(path, "rb") as fh:
        return fh.read() if limit is None else fh.read(limit)


def read_text(path, errors="strict"):
    """The file's text, line endings as they are on disk, a leading BOM dropped; decoded after the file is shut.
    Raises OSError, or UnicodeDecodeError when `errors` is "strict" and the bytes are not UTF-8."""
    return read_bytes(path).decode("utf-8-sig", errors)
