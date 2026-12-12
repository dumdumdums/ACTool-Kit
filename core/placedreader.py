"""Reads what stands in a project's landblock files (`core.toplace.read_placed`), and a
project's quests for the "To place" tab's Load, on a thread of their own: for the
Landblock editor's "To place" tab and the Encounters pages' counts, so no panel reads
files while it draws.

`Runner` runs one call at a time on a Python thread that lives only while there is a
job; asked again while busy, only the latest job is done. The answer crosses back as a
signal with the token it was asked with, and a receiver drops an answer whose token is
not the latest (`latest`). `PlacedReader` keeps the landblock files read by their stamp
(`landblockfiles.read_version`'s cache, touched only on its own thread), so a read
after a save reads only the file the save wrote. `finish` waits for the thread, for a
panel being closed.
"""
import threading

from PySide6.QtCore import QObject, Signal

from . import toplace
from . import gcwindow


class Runner(QObject):
    done = Signal(object, object)        # token, what the call gave (an exception: what it raised)

    def __init__(self):
        super().__init__()
        self.job = None
        self._busy = False
        self._thread = None
        self._lock = threading.Lock()
        self._token = 0

    def ask(self, call):
        """Run `call()` on the thread; returns the token its answer will carry."""
        with self._lock:
            self._token += 1
            token = self._token
            self.job = (token, call)
            if self._busy:
                return token
            self._busy = True
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return token

    def latest(self):
        return self._token

    def idle(self):
        """Whether the thread has ended its work (the last job asked for is done): a file it read is closed."""
        with self._lock:
            return not self._busy

    def finish(self, seconds=5):
        """Drop any job not begun and wait for the thread, if there is one."""
        with self._lock:
            self.job = None
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(seconds)

    def _run(self):
        last = None
        while True:
            with self._lock:
                job = self.job
                if job is None or job[0] == last:
                    self._busy = False
                    return
            token, call = job
            last = token
            try:
                got = call()
            except Exception as err:            # a folder that vanished mid-read, say
                got = err
            self.done.emit(token, got)


class PlacedReader(Runner):
    """A Runner for one project's landblocks folder: `read(folder, name)`."""

    def __init__(self):
        super().__init__()
        self._cache = {}

    def read(self, folder, project_name=""):
        cache = self._cache
        return self.ask(lambda: toplace.read_placed(folder, cache, project_name))
