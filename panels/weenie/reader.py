"""Reading a weenie off the window thread: the file read, parsed, and its Emotes tab
written and checked, on a thread of its own, so that even the largest weenie never
holds the window (handoff, "What is next" 4, his pick Nov 19).

What it costs, and where it went (container, 2 cores, Qt 6.8.1.1 under `xvfb-run`,
Nov 20; ACE-World-16PY-Patches' `24859 Vincadi.sql`, 824 KB, the largest real
weenie): a click on its row held the window 94ms, of which the file's read and
parse were 31ms, writing its emotes as EmoteScript and reading that back for the
Emotes tab's problem list about 55ms, and filling the tabs the rest. The first two
are pure Python on the weenie and its text, so both happen here; only the filling
is the window's.

* `read(req)` - the work itself, no Qt: a file's, a template's or one of ACE's own
  library's text read and parsed, or text typed on the SQL tab parsed, and then the
  Emotes tab's text and checks made by the `prepare` the panel lent (its names as
  they were when asked, never the panel itself). The panel's own steps that open a
  weenie at once (`open_file`, `open_stock`, `open_template`) call it on the window
  thread; a click and another panel's hand-off ask a `ReadJob`. A file that does not
  read is `{"error": exc}`, as the panel always said it.
* `ReadJob` - one read on a thread of its own, which ends when the read does: a
  process ending with a read just finished finds no thread running. The result
  carries its job's number, and the panel takes only the one it is waiting for: a
  second click before the first read is back supersedes it, the first job is told
  (`cancelled`, looked at between the read, the parse and the emotes) and its late
  result is dropped (CLAUDE.md, Traps: results carry who sent them). The panel waits
  for every job it started before letting go of it, and `stop` waits for them all.

Why a thread per read rather than one that lives as long as the panel: an idle
thread with an event loop is still running, and every suite and window that ended
without stopping the panel would end with a thread running (an access violation on
Windows, Nov 17). A read is tens of milliseconds; starting a thread
for it is well under one.

**Python's lock, and the window.** A thread of Python holds Python's one lock while it
works, and gives it up only when another thread has waited `sys.getswitchinterval()`
for it (5ms unless changed). The window's own work is full of short steps in Python
- the file list's `data()`, the panel's event filter, the flowing rows of buttons -
and while Vincadi was read each of them waited those 5ms: the window was held 100ms
after the click just as before, though the click itself returned in 2ms (container,
Nov 20; traced call by call). So while a read runs the interval is `QUICK`, put back
as it was when the last read ends: the longest the window then waited was about 30ms,
its own redraw included, and the read took no longer. Starting the read only after the
window had redrawn did not help (the waits are spread over the whole read).
"""
import sys
import threading

from PySide6.QtCore import QThread, Signal

from core import emotefiles
from core import gcwindow
from core.weenie.sqlread import SqlParseError, parse, read_text

READ_ERRORS = (SqlParseError, OSError, UnicodeDecodeError)
QUICK = 0.0005             # seconds: Python's switch interval while a read runs on its thread
_quick_lock = threading.Lock()
_quick = {"running": 0, "was": None}


def _quicken(on):
    """One more read running (on) or one fewer: the switch interval is `QUICK` while any
    runs, and what it was before the first of them once the last has ended."""
    with _quick_lock:
        if on:
            if _quick["running"] == 0:
                _quick["was"] = sys.getswitchinterval()
                sys.setswitchinterval(min(QUICK, _quick["was"]))
            _quick["running"] += 1
        else:
            _quick["running"] -= 1
            if _quick["running"] == 0:
                sys.setswitchinterval(_quick["was"])


class Cancelled(Exception):
    """A read the panel no longer wants, stopped between its steps."""


def read(req, cancelled=lambda: False):
    """req: {"kind": "file" | "template" (with "path"), "stock" (with "where", a
    library path), or "text" (with "text" and "path"), "prepare": None or a function
    of the weenie}. Returns {"weenie", "newline", "text" (what was read), "script"
    (what `prepare` made, or None)} or {"error": exc}; `cancelled()` true between
    steps ends it as {"error": Cancelled()}. A file's result also has "es": what its
    EmoteScript copy says against it (`emotefiles.look`), None for any other kind. Only the errors a file's reading has
    always been said with are caught here; anything else is the caller's."""
    kind = req["kind"]
    try:
        if kind == "text":
            text, newline = req["text"], None
            weenie = parse(text, req.get("path"))
        else:
            where = req["where"] if kind == "stock" else req["path"]
            text, newline = where.read_text() if kind == "stock" else read_text(where)
            if cancelled():
                raise Cancelled()
            weenie = parse(text, str(where))
            weenie.newline = newline
    except READ_ERRORS as exc:
        return {"error": exc}
    except Cancelled as exc:
        return {"error": exc}
    out = {"weenie": weenie, "newline": newline, "text": text, "script": None, "es": None}
    if kind == "file" and not cancelled():
        # The EmoteScript copy beside the file (core/emotefiles.py), compared here, on
        # the thread, with what the file's own emotes say: the panel acts on the verdict.
        out["es"] = emotefiles.look(req["path"], weenie.emotes, weenie.class_id)
    prepare = req.get("prepare")
    if prepare is not None and not cancelled():
        try:
            out["script"] = prepare(weenie)
        except Exception:              # noqa: BLE001  the Emotes tab writes its own then, and says what is wrong
            out["script"] = None
    return out


class ReadJob(QThread):
    """One `read` on its own thread. `done` carries {"number", "thread", ...the
    result}; the thread ends when the read does."""
    done = Signal(object)
    numbers = 0

    def __init__(self, req):
        super().__init__()
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        ReadJob.numbers += 1
        self.number = ReadJob.numbers
        self.req = req
        self.cancelled = False         # set from the window thread when it is not wanted now
        self.then = None               # the panel's: what to do with it when it comes

    def run(self):
        _quicken(True)
        try:
            out = read(self.req, lambda: self.cancelled)
        except Exception as exc:       # noqa: BLE001  said by the panel, never lost in a thread
            out = {"error": exc}
        finally:
            _quicken(False)
        out.update(number=self.number, thread=threading.get_ident())
        self.done.emit(out)
