"""The AoE Hot Spots Generators page's weenies: those he picks (One of mine, the graphic) read, and
the pattern's files written into the project after a yes (`Weenies`, a part of
`PatternPage`).

Moved out of `patterns.py` as it was."""
import os

from core.counting import counted
from core import baseace, prompts
from core.encounter import copies as cp
from core.encounter import patterns as PT
from core.encounter import stubs

from . import popups, savewords
from .aoecommon import SPOT_FIT, SPOT_MINE


class Weenies:
    # ---- picking ------------------------------------------------------------------
    def _run_picker(self, kind, title, pos):
        p = self.panel
        p.need_weenies()
        folders = stubs.folders_of(p.projects, self.project_name())
        return popups.run_picker(self, p.enc, kind, title, pos, folders=folders, base=p.weenies,
                                 keep=self._keep_window, counted=False)

    def _keep_window(self, window):
        self.pick_window = window

    def weenies_arrived(self, rows):
        if self.pick_window is not None:
            self.pick_window.set_base(rows)

    def _read(self, wcid):
        """(PT.PickedWeenie, "") for a WCID from a folder read or Base ACE, or (None, why)."""
        p = self.panel
        folders = p.baseace.sources(baseace.WEENIES) if p.baseace is not None else []
        path = cp.source(p.enc, wcid, folders)
        if path is None:
            return None, cp.missing_said(wcid, folders)
        try:
            w, _kind = cp.read_source(path)
        except (OSError, ValueError) as err:
            return None, f"{wcid} cannot be read: {getattr(err, 'said', None) or err}"
        return PT.picked(w), ""

    def _pick(self, kind, title):
        got = self.ask_weenie(kind, title, self.mapToGlobal(self.rect().center()))
        if got is None:
            return None
        if got[0] != "wcid":
            self.say("Pick a weenie that is already made: a pattern does not use a placeholder.")
            return None
        w, why = self._read(int(got[1]))
        if w is None:
            self.say(why)
        return w

    def choose_hot(self):
        w = self._pick("hotspot", "Your weenie that already hurts")
        if w is not None:
            self.set_hot(w)

    def set_hot(self, w):
        """A weenie of his that already hurts, used as it is: Prebuilt Hotspot chosen. Its picture
        is measured again and the spot width follows its own shape (in `refresh`)."""
        was, self._filling = self._filling, True
        self.hot_picked = w
        self.showing = None
        self.set_mode(SPOT_MINE)
        self._filling = was
        self.changed()

    def choose_graphic(self):
        w = self._pick("graphic", "The graphic shown on each spot")
        if w is not None:
            self.set_graphic(w)

    def set_graphic(self, w):
        """Another graphic picked (or none). Everything that follows from it is worked out
        again in `refresh` from this one alone: its picture is measured
        (`_measure_now`), and the fit, the spot width, the reach, both drawings, the 3D view and
        the files follow. A graphic that already hurts (type HotSpot with IsHot) is used as it
        is: Prebuilt Hotspot (fault b of the review)."""
        if PT.is_working_hot_spot(w):
            self.graphic = None
            self.set_hot(w)
            return
        was, self._filling = self._filling, True
        self.graphic = w
        self.showing = None                 # the graphic picked is what the 3D view shows now
        if w is not None:
            self.set_mode(SPOT_FIT)
        self._filling = was
        self.changed()


    # ---- writing ---------------------------------------------------------------------
    def write(self):
        """Write the files, after asking. True when they were written."""
        from .build import WRITE_PROMPT, kind_counts
        p = self.panel
        self.refresh()
        if self.stop:
            self.say("Nothing was written: " + self.stop[0])
            return False
        name = self.project_name()
        if name and p.projects is not None:
            p.reread(name)                  # the numbers as the files on disk have them now
        before = [c.path for c in self.changes]
        self.refresh()
        if not self.changes:
            self.say("Nothing was written: " + (self.said or "there is nothing to write."))
            return False
        moved = before != [c.path for c in self.changes]
        copies = savewords.copies_of(self.changes)
        head = ((self.wcid_outside + "\n\n" if self.wcid_outside else "")
                + ("The project's files changed since this was worked out: the numbers below are the next "
                   "free ones now.\n\n" if moved else "")
                + f"Write {savewords.these(len(self.changes))}: "
                + savewords.counts(kind_counts(self.changes), copies) + "?")
        lines = [f"new: {c.path}" for c in self.changes]
        extra = savewords.copy_row_words(copies) if copies else None
        # more than one file: always asked, however the tick box was set once
        go = savewords.ask(p, head, lines, None if len(self.changes) > 1 else WRITE_PROMPT, extra=extra)
        if not go:
            self.say("Nothing was written.")
            return False
        d, _missing = self.draft()
        spec = self.spec()
        made = self.build_made(d, spec)
        written, skipped = d.write(p.ask_yes)
        p.tell_saved(written, "patterns")
        text = f"Wrote {counted(len(written), 'file')}: " + "; ".join(written) + "."
        if skipped:
            # a part written is not the pattern written: it stays not written, and the
            # line says so before naming what was and was not
            text = (f"Not every file was written, so the pattern is still not written. Wrote {len(written)} of "
                    f"{len(written) + len(skipped)}: " + ("; ".join(written) if written else "none") + ". Not written: "
                    + "; ".join(f"{os.path.basename(x)} ({why})" for x, why in skipped) + ".")
        if spec.start == PT.APPEARS and written:
            text += " " + PT.boss_words(spec, d.label(made.run))[0]
        if written:
            self.written_signals.setdefault(name, set()).update(
                {x for pair in PT.signals_of(spec).values() for x in pair if x} | {PT.stop_signal(spec)})
        self.dirty = bool(skipped)
        self.refresh()
        self.say(text)
        return not skipped

    def unsaved_work(self):
        return [f"a pattern set up and not written ({self.name.text().strip() or 'no name'})"] if self.dirty else []

    def discard(self):
        self.dirty = False
