"""One scripted fight's signals and events: what its form fields offer to pick, and the
signals it leaves broken. No Qt here.

The Scripted fight builder's fields that ask a signal or an event were a plain line
completed from every name in the project folder. S of Dec 17 (piece 1 of the
scripted fight rebuild):

* **Picked, not typed** (`picks`): a field offers this fight's own names first, each with
  who sends it (a signal) or starts it (an event) in a few words, then, under a divider,
  the rest of the project's. Typing stays allowed, and what is stored is the bare name,
  as before: nothing the builder writes changes.
* **Broken signals said** (`broken`): a signal something in this fight hears that nothing
  in the project sends, and one something in this fight sends that nothing in the project
  hears. Looked for across the whole project (a lever or another fight may send or hear
  it), and only warnings: a signal problem does not stop the write.

"This fight" is every weenie the tree's top box makes, row by row down (`fight_wcids`); the
project is the encounter given, the folders' reading with any draft laid over it
(`draft.Draft.applied`). A stand-in name a block was made with while a field was left
empty ("Needs3DoneSignal", `needs.py`) is the box's own flag to say, not a broken signal.

**A new row's name, and the event files rows need**.
A new "a signal sent" or "an event started/stopped" row of a when or of a by-chance outcome comes with a new
name of the fight's own that nothing uses (`fresh_name`: "<Fight>Signal1", "<Fight>Event1", the first number
that no signal or event of the project or the draft has, nor, for an event, Base ACE): never the fight's first
own name, which once came as the signal a wave's coordinator counts deaths by. A row that starts or stops an
event neither the project nor Base ACE has writes that event's file with the fight (`write_events`, in the
draft, so Files to write lists it; Off when the server starts, as "A new event" writes it, so StartEvent can turn
it on): ACE does nothing with an event its table lacks (`Managers/EventManager.cs:42-69, 71-83` at 7aab12b). The
file is marked as the rows' (`draft.EventFile.by_row`) and goes from the draft again once no weenie of the
draft or the folders starts, stops, asks or follows the event (`drop_events`); a file another step wrote is
never taken away here. `event_where` gives the words said beside the row.

The words after a name are the model's own: the sender's name and `model.occasion`'s
words for when its emote set runs, ACE's category name in brackets left to the tooltip.
"""
import re

from .. import baseace
from . import model as M
from . import needs as NE

DIVIDER = "Elsewhere in the project"          # the tooltip of the line between the two groups
MOST_SENDERS = 2                              # senders named after a name; the rest "and N more"
_CATEGORY = re.compile(r"\s*\([A-Za-z]+\)$")  # "on death (Death)": the bracket is ACE's name for it


def fight_wcids(enc, root):
    """The WCIDs of the tree under `root`: it, and every weenie its generator rows make, row
    by row down (treasure rows aside). Empty with no root or no encounter."""
    if enc is None or root is None:
        return set()
    out, stack = set(), [root]
    while stack:
        w = stack.pop()
        if w in out:
            continue
        out.add(w)
        p = enc.part(w)
        for s in (p.spawns if p is not None else ()):
            if not s.treasure and s.wcid is not None:
                stack.append(s.wcid)
    return out


def _who(enc, uses, when=True):
    """"Scratch Mite, on death; Mite Queen, when used": each weenie once, its first occasion (left
    out with `when` False: a hearer's occasion only says the name again)."""
    seen, said = set(), []
    for u in uses:
        if u.wcid in seen:
            continue
        seen.add(u.wcid)
        p = enc.part(u.wcid)
        name = (p.name if p is not None and p.name else str(u.wcid))
        words = _CATEGORY.sub("", u.occasion or "") if when else ""
        said.append(f"{name}, {words}" if words else name)
    if len(said) > MOST_SENDERS:
        said = said[:MOST_SENDERS] + [f"and {len(said) - MOST_SENDERS} more"]
    return "; ".join(said)


def sent_words(enc, sig):
    """Who sends a signal, in a few words: "sent by Scratch Mite, on death", or "sent by nothing
    in the project"."""
    who = _who(enc, sig.senders) if sig is not None else ""
    return f"sent by {who}" if who else "sent by nothing in the project"


def started_words(enc, ev):
    """Who starts an event: "started by Pit Lever, when used", or "" when nothing here does."""
    who = _who(enc, ev.starts) if ev is not None else ""
    return f"started by {who}" if who else ""


def picks(enc, root, kind):
    """(own, rest) for a field asking a `kind` ("signal" or "event"): own is [(name, words)] of
    this fight's own names, in key order, each with who sends (or starts) it; rest is
    [name] of the project's others. Both as first written."""
    if enc is None:
        return [], []
    tree = fight_wcids(enc, root)
    if kind == "signal":
        own = [(s.name, sent_words(enc, s)) for _k, s in sorted(enc.signals.items())
               if any(u.wcid in tree for u in s.senders + s.hearers)]
        every = [s.name for _k, s in sorted(enc.signals.items())]
    else:
        own = [(e.name, started_words(enc, e)) for _k, e in sorted(enc.events.items())
               if tree.intersection(e.bound) or any(u.wcid in tree for u in e.starts + e.stops + e.asks)]
        every = [e.name for _k, e in sorted(enc.events.items())]
    mine = {n for n, _w in own}
    return own, [n for n in every if n not in mine]


def broken(enc, root):
    """[(name, sent, wcid, words)] of this fight's broken signals, in key order: `sent` False for
    one something in the fight hears and nothing in the project sends, True for one something
    in the fight sends and nothing in the project hears; `wcid` the first such weenie of the
    fight (its box), `words` the sentence Problems shows."""
    if enc is None:
        return []
    tree = fight_wcids(enc, root)
    out = []
    for _k, s in sorted(enc.signals.items()):
        if NE.TOKEN.fullmatch(s.name or ""):
            continue                    # a block's stand-in: its flag says what it needs
        heard = [u for u in s.hearers if u.wcid in tree]
        sent = [u for u in s.senders if u.wcid in tree]
        if heard and not s.senders:
            out.append((s.name, False, heard[0].wcid,
                        f"\"{s.name}\" is heard by {_who(enc, heard, False)}, but nothing in the project sends it"))
        if sent and not s.hearers:
            out.append((s.name, True, sent[0].wcid,
                        f"\"{s.name}\" is sent by {_who(enc, sent)}, but nothing in the project hears it"))
    return out


def save_line(found):
    """The one line Save's question adds while there are broken signals (`broken`'s rows), or ""."""
    if not found:
        return ""
    names = list(dict.fromkeys(f"\"{n}\"" for n, *_ in found))
    shown = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
    return (f"Signals: {shown} {'is' if len(names) == 1 else 'are'} heard or sent with nothing at the other end "
            f"(Problems lists {'it' if len(names) == 1 else 'them'}). Writing does not wait for "
            f"{'it' if len(names) == 1 else 'them'}.")


def occasion_tip(enc, sig):
    """A signal's senders with the whole of `model.occasion`'s words, ACE's category name kept:
    the tooltip of its row in the pick list."""
    if sig is None or not sig.senders:
        return "Nothing in the project sends it."
    return "Sent by:\n" + "\n".join(
        f"{(enc.part(u.wcid).name if enc.part(u.wcid) is not None else '') or u.wcid}: {u.occasion}"
        for u in sig.senders)


def signal_of(enc, name):
    return enc.signals.get(M.signal_key(name)) if enc is not None else None


# ---- a new row's name, and the event files rows need (module docstring) ----------------------
EVENT_NEW = "new: its file is written with the fight"
EVENT_PROJECT = "its file is in the project already"
EVENT_BASE = "Base ACE has it: no file is written"
EVENT_NONE = "no event file in the project or Base ACE: ACE does nothing with it"
WHERE_WORDS = {"draft": EVENT_NEW, "project": EVENT_PROJECT, "base": EVENT_BASE, None: EVENT_NONE}
OFF = M.EVENT_STATES["Off"]                   # StartEvent can start it (templates.py, "A new event")


def base_events(d=None):
    """{event key} of Base ACE: the Base ACE folder's events as the Project panel read them, else the built-in
    library's (`core.projectbase`: a folder that holds events wins)."""
    lists = getattr(getattr(d, "projects", None), "base_lists", None)
    rows = (getattr(lists, "rows", None) or {}).get("event")
    if rows:
        return {M.event_key(r[0]) for r, _path in rows}
    lib = baseace.library()
    if lib is None:
        return set()
    try:
        return {M.event_key(k) for k, _n in lib.list("events")}
    except Exception:                       # an unreadable library holds nothing to compare with
        return set()


def event_where(d, name, enc=None):
    """Where the event a row names is: "draft" (a new file written with the fight), "project" (a file the folders
    read), "base" (Base ACE has it) or None (nowhere: ACE does nothing with it). With no draft, `enc`'s files."""
    key = M.event_key(name)
    if not key:
        return None
    if d is not None and key in d.events:
        return "draft"
    read = d.base.events_read if d is not None else (enc.events_read if enc is not None else ())
    if any(M.event_key(e.name) == key for e in read):
        return "project"
    return "base" if key in base_events(d) else None


def write_events(d, names):
    """Each event of `names` that neither the project nor Base ACE has: its file written with the draft, marked as
    the rows'. Inside a step of the draft. [words]."""
    said = []
    for name in dict.fromkeys(M.event_name(n) for n in names if str(n or "").strip()):
        if event_where(d, name) is not None:
            continue
        f = d.add_event(name, OFF)
        f.by_row = True
        said.append(f"A new event file {f.path}: \"{f.name}\", Off when the server starts, so StartEvent can turn "
                    f"it on: ACE does nothing with an event it has no file for.")
    return said


def drop_events(d):
    """Every event file the rows wrote (`write_events`) that nothing in the draft or the folders starts, stops,
    asks or follows any more: taken from the draft. Inside a step of the draft. [words]."""
    said = []
    marked = [k for k, f in d.events.items() if getattr(f, "by_row", False)]
    if not marked:
        return said
    d._applied = None
    events = d.applied().events
    for key in marked:
        ev = events.get(key)
        if ev is not None and (ev.starts or ev.stops or ev.asks or ev.named):
            continue
        f = d.events.pop(key)
        d._applied = None
        said.append(f"The event file {f.path} (\"{f.name}\") is no longer written: nothing starts or stops it now.")
    return said


def fresh_name(stem, kind, used=(), d=None):
    """A name of the fight's own nothing uses: "<Stem>Signal1" or "<Stem>Event1", the first number no name of
    `used` (the project's and the draft's signals or events) has, nor, for an event, Base ACE."""
    word = "Signal" if kind == "signal" else "Event"
    fold = M.signal_key if kind == "signal" else M.event_key
    taken = {fold(n) for n in used if str(n or "").strip()}
    if kind != "signal":
        taken |= base_events(d)
        if d is not None:
            taken |= set(d.events)
    n = 1
    while fold(f"{stem}{word}{n}") in taken:
        n += 1
    return f"{stem}{word}{n}"
