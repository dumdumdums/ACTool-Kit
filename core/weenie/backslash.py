"""Texts no file can hold: a backslash right before a quote, or at the very end.

ACE's own writer, and so the toolkit's (`csfmt.sql_string`), doubles a quote and leaves a backslash
as it is. In the file a backslash takes the character after it, so one at a text's end takes the
closing quote and the rest of the file is read as text: the save looked done and the file did not
read again (the review of Dec 21, S4)., asked whether to hold Save or write it doubled:
hold Save, with an Error in Problems. A backslash anywhere else is left alone ("\\n" typed in a
line is read as a new line, as it always was), and so is a doubled one.
"""
import dataclasses

HELD = ("A text has a backslash (\\) at its end or right before a quote ('), and no file can hold that: "
        "take the backslash out of \"{text}\"")
_SHOWN = 60


def breaks(text):
    """Whether the text, written in quotes, would not end where it should."""
    i, n = 0, len(text)
    while i < n:
        if text[i] == "\\":
            if i + 1 == n or text[i + 1] == "'":
                return True
            i += 2
        else:
            i += 1
    return False


def _texts(thing):
    if isinstance(thing, str):
        yield thing
    elif isinstance(thing, dict):
        for k, v in thing.items():
            if not (isinstance(k, str) and k.startswith("_")):      # a kept comment is not a value
                yield from _texts(v)
    elif isinstance(thing, (list, tuple)):
        for v in thing:
            yield from _texts(v)
    elif dataclasses.is_dataclass(thing):
        for f in dataclasses.fields(thing):
            if not f.name.startswith("_"):
                yield from _texts(getattr(thing, f.name))


def troubles(*things):
    """A sentence for each such text in `things` (a weenie's tables and emotes, a recipe), once each."""
    out = []
    for text in _texts(things):
        if breaks(text):
            said = HELD.format(text=text if len(text) <= _SHOWN else "\u2026" + text[-_SHOWN:])
            if said not in out:
                out.append(said)
    return out


def of_weenie(w):
    return troubles(w.tables, w.emotes) if w is not None else []
