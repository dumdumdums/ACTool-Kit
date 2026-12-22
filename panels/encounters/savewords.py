"""The words of a Save question, and how it is put. A write of 33 files made the plain question 1,122 px tall with Yes and No off the
screen, and the `EmoteScript/*.es` copies written beside weenies with emotes were named
nowhere. So the question's text gives the counts by kind ("33 files: 28 new weenies, 2 changed,
2 event files, 1 fight file, and 24 EmoteScript copies") and the list of files is behind Qt's
"Show Details..." (`core.prompts.confirm`, `prompts.ask(details=)`): the window stays short
however many files there are. The copies are counted before the write (`core.emotefiles.would_write`),
not listed one by one in the question; the list names them as one line.

A test (or anything else) that answers the panel's `ask_yes` for the window is given the old
whole question, the files after it, as before (`prompts.swapped`)."""
from core import emotefiles, prompts

COPIES = "EmoteScript copies"
COPY_ROW = "and {n} EmoteScript {copies}"           # the row in Files to write
SAVED = "Saved {name}: {n} {files} written under {folder}."
SHOW, HIDE = prompts.DETAILS


def plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def these(n):
    """"this file" or "these 33 files": what a Save question writes."""
    return "this file" if n == 1 else f"these {n} files"


def counts(kinds, copies):
    """"28 new weenies, 2 changed, 2 event files, 1 fight file, and 24 EmoteScript copies":
    `kinds` is [(n, one, many)] in the order to say them, only those present say anything."""
    parts = [plural(n, one, many) for n, one, many in kinds if n]
    if copies:
        parts.append(plural(copies, "EmoteScript copy", COPIES))
    if len(parts) > 1:
        parts[-1] = "and " + parts[-1]
    return (", " if len(parts) > 2 else " ").join(parts)


def copies_of(changes):
    """How many `.es` copies writing these draft changes (`.path`, `.sql`) would make."""
    return emotefiles.would_write([(c.path, c.sql) for c in changes])


def copy_row_words(n):
    return COPY_ROW.format(n=n, copies="copy" if n == 1 else "copies")


def saved_words(name, n, folder):
    words = SAVED.format(name=name, n=n, files="file" if n == 1 else "files", folder=folder)
    return words if folder else words.replace(" under .", ".")


def ask(panel, head, lines, prompt=None, title="Write the files", extra=None):
    """True to go ahead. `head` is the question's words (the counts in them), `lines` the
    files, one a line, behind "Show Details...". `prompt` is the key of a question that can be
    turned off (asked as `prompts.ask`), else it is always asked. `extra` is the lines said
    in the details after the files (the copies' line)."""
    shown = list(lines) + ([extra] if extra else [])
    swap = prompts.swapped(panel, "ask_yes")
    whole = head + "\n\n" + "\n".join(shown)
    if prompt is not None:
        return prompts.ask(prompt, panel, title, head, instead=None if swap is None else (lambda: swap(whole)),
                           details=(SHOW, HIDE, "\n".join(shown)))
    if swap is not None:
        return bool(swap(whole))
    return prompts.confirm(panel, title, head, shown)
