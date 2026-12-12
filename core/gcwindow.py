"""Python's cycle collector run on the window's thread only.

Why: on Windows (Python 3.14.4, PySide6 6.12, Dec 2) the NPC Builder's suite died with an
access violation while a worker thread was "Garbage-collecting" inside a plain `Counter` it was
filling, and the window's thread was drawing the plating's icons. Python runs a collection on
whichever thread happens to allocate when the counts pass their threshold, and a collection
finalises every unreachable cycle in the process, whichever thread made it. A cycle holding a Qt
object made on the window's thread (a QImage, a QPixmap, a widget reached from a lambda) is then
destroyed on the worker, while the window's thread is using Qt: undefined, and on Windows a crash.
(Shown on Linux too, in `tests/test_gcwindow.py`: a cycle holding a QImage made on the window's
thread is finalised on a worker that allocates.)

No worker can be kept from allocating, and the cycles cannot all be found and broken, so the
automatic collection is turned off and done here instead: a timer on the window's thread looks at
the collector's counts (`collect_due`): the young generation freed once it passes its threshold,
and a full collection once the young ones have kept a quarter of what the last full one kept, or
FULL_EVERY_S after it. Not the interpreter's own rule: on Python 3.14 that left garbage waiting
(see `collect_due`). Workers then never collect; their own garbage waits for the window's thread,
which is where Qt wants it freed.

Measured in the container (offscreen; the Explorer rebuilt 10 times from 50,000 weenies, 0.3 s of
events after each), Python 3.13.18 / 3.14.4: peak resident 137 / 145 MB, the longest pause
144 / 138 ms (a full collection freeing one tree, 100,644 objects), none of the ten trees left
unreachable at the end. With the interpreter's rule before: 190 / 212 MB, 392 / 119 ms, and
503,220 / 603,864 objects still unreachable after a further 61 s of events.

    from core import gcwindow; gcwindow.install()     # on the window's thread, once a QApplication exists

`install` is called by app.py, the main window, and wherever `panels`, `core` or `shell` make a
worker: in the same function before a `threading.Thread`, `QThread` or `QThreadPool` is made, or in
a QThread's `__init__`. The window alone was not enough: a suite builds a panel without it, and on
Windows `test_pattern_tab` died with the Encounters touch-shape reader collecting.
`tests/test_isolation.py` (rule 5) fails code that makes a worker without the call, and
`tests/threadwatch.py` fails a suite whose program started one with collection still on.

It is safe to call again, and harmless where it cannot install: with no QApplication (a core module
used without Qt keeps the automatic collection, as it has no window's objects to protect) or off the
window's thread (a timer must live there); it then returns False and changes nothing, and the next
call from the window's thread installs. While the window's thread is busy and its events wait,
garbage waits with them.
"""
import gc
import sys
import time

from PySide6.QtCore import QCoreApplication, QThread, QTimer

EVERY_MS = 100          # how often the counts are looked at: a look is a few integer reads
FULL_EVERY_S = 60       # the oldest generation at most this often: a full collection of a large heap is slow

INCREMENTAL = sys.version_info >= (3, 14)   # the incremental collector: see collect_due

_timer = None
_last_full = 0.0
_since_full = False      # a collection since the last full one
_kept_since = 0          # objects the young collections kept since the last full one (about)
_kept_full = 0           # objects the last full collection kept


def installed():
    return _timer is not None


def install():
    """Turn the automatic collection off and collect on a timer of the window's thread. Whether it
    is installed: not without a QApplication, nor from another thread."""
    global _timer
    if _timer is not None:
        return True
    app = QCoreApplication.instance()
    if app is None or QThread.currentThread() is not app.thread():
        return False
    gc.disable()
    _timer = QTimer(app)
    _timer.timeout.connect(collect_due)
    _timer.start(EVERY_MS)
    return True


def collect_due():
    """Collect what is due, on the window's thread. The young generation once its count passes its
    threshold: freed at once. A full collection when what the young collections kept since the last
    full one passes a quarter of what that one kept (the rule Python 3.13's own collector uses, so
    a full collection's pause grows with the heap, not with how much garbage waited), or once
    FULL_EVERY_S has passed and anything was made since, whatever the counts: garbage that got old
    is reached within FULL_EVERY_S on either Python. How many objects were found unreachable.

    Why not as the interpreter's counts say. Python 3.14 has an incremental collector:
    its increment (`collect(1)`) is not a young collection, and its first call in a cycle only marks,
    so young cyclic garbage survived it (28,000 objects: found 0) and waited for the next increment,
    which on a quiet window never came (`tests/test_gcwindow.py` failed on his run of Dec 3). With a
    live heap of 300,000 objects, sixty increments freed neither 50,000 old garbage objects nor the
    young garbage made between them. Its oldest threshold is 0 and the oldest count stays 0, so a
    rule on `c2 > t2` never ran a full collection there. `collect(0)` frees young garbage at once on
    both Pythons and reaches nothing old, so the full collection is ruled here by what it kept."""
    global _last_full, _since_full, _kept_since, _kept_full
    t0, t1, _t2 = gc.get_threshold()
    c0, c1, _c2 = gc.get_count()
    now = time.monotonic()
    if (_kept_since > _kept_full // 4) or (now - _last_full >= FULL_EVERY_S and (_since_full or c0 > 0)):
        found = gc.collect(2)
        _last_full, _since_full, _kept_since = now, False, 0
        _kept_full = len(gc.get_objects())
        return found
    if not t0 or c0 <= t0:
        return 0
    found = gc.collect(1 if (c1 > t1 and not INCREMENTAL) else 0)
    _since_full = True
    _kept_since += max(0, c0 - found)
    return found
