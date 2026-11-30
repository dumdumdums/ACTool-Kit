"""A weenie opened: by WCID, by path, a file, on the reader's thread (`reader.py`)
or here; Reload and Discard changes; the SQL tab's text read; the EmoteScript copy
beside the file.

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os

from PySide6.QtWidgets import QMessageBox

from core import baseace, emotefiles, rightclick
from core.weenie.identity import filename_matches, wcid_in_filename
from core.weenie.drafts import stamp
from core.weenie.sqlread import say_place
from core.fileact import DISCARD, may_reload

from . import reader
from .common import NO_WEENIE, PCAP_KIND, STOCK, first_row_line


class Opening:
    # ---- the weenie ----------------------------------------------------------
    def open_by_wcid(self, wcid):
        """Open the weenie with this WCID from the folder open here - asked for
        by another panel through the handoff (a recipe's cook book). Unsaved
        edits to another weenie are not thrown away for it. Says what it did."""
        hits = [r for r in self._rows if r[1] == wcid]
        if self.weenie is not None and self.weenie.class_id == wcid and (self.stock is None or not hits):
            said = f"{wcid} {self.weenie.name or ''}".strip() + " is the weenie open"
        elif self.dirty:
            said = (f"Unsaved changes to {os.path.basename(self.path or '') or 'the open weenie'}: "
                    f"save it or Edit \u25b8 {DISCARD}, then ask for {wcid} again")
        elif not hits:
            # no file of his: ACE's own, read-only from the library, when it has it
            lib = baseace.library()
            if lib is not None and (lib.has("weenies", wcid) or lib.has(PCAP_KIND, wcid)):
                return self.read_stock(wcid)
            stock = self.lookups.weenie_names.get(wcid) if self.lookups is not None else None
            said = (f"No weenie {wcid} in the {'folders' if len(self.folders) > 1 else 'folder'} open here"
                    + (f" (stock: {stock}, not in the built-in library)" if stock else "")
                    + ": open the folder that has it")
        else:
            # read on its own thread: "Reading …" now, and this once it is shown
            said = f"Opened {wcid} {hits[0][2]}".strip()
            if len(hits) > 1:
                said += f" - the first of {len(hits)} files here with that WCID"
            return self.read_file(hits[0][0], then=lambda ok: ok and self.status.setText(said))
        self.status.setText(said)
        return said

    def open_path(self):
        """The file the open weenie was read from, or None - for another panel
        that wants to start from it (the batch maker)."""
        return self.path or None

    def open_by_path(self, path):
        """Open this file, whatever folder is listed here and without changing
        the list beyond adding the file to it - asked for by another panel
        through the handoff (the batch maker's first copy). Unsaved edits to
        another weenie are not thrown away for it. Says what it did."""
        if str(path).startswith(STOCK):
            # Property search's row for one of ACE's own: read-only from the library
            try:
                return self.open_by_wcid(int(str(path)[len(STOCK):]))
            except ValueError:
                pass
        name = os.path.basename(path)
        if self.dirty and self.path != path:
            said = (f"Unsaved changes to {os.path.basename(self.path or '') or 'the open weenie'}: "
                    f"save it or Edit \u25b8 {DISCARD}, then ask for {name} again")
        elif self.dirty:
            said = f"{name} is open here with unsaved changes"
        else:
            # read on its own thread: "Reading …" now, and "Opened …" once it is shown
            def opened(ok):
                if ok:
                    self.status.setText(f"Opened {name}")
            return self.read_single(path, then=opened)
        self.status.setText(said)
        return said

    # ---- reading a weenie on its own thread (reader.py) ------------------------
    def read_file(self, path, then=None):
        """Open a weenie file with its reading on a thread of its own (`reader.py`): a
        click on its row, "Open file…" and another panel's hand-off come here, so even
        the largest weenie never holds the window. The weenie open stays shown, with
        nothing that edits or saves it lit, until the new one arrives; "Reading <file>…"
        says so meanwhile. `then(ok)` is called once it is shown (or could not be).
        Returns what it says meanwhile."""
        path = os.path.normpath(path)       # one spelling: the list's rows and saves agree on it
        kind, unlocked = self._file_kind(path)
        return self._ask(kind, path, os.path.basename(path), {"unlocked": unlocked}, then,
                         {"kind": "file", "path": path})

    def read_stock(self, wcid, then=None):
        """`open_stock` with its reading on a thread of its own, as `read_file`."""
        found = self._stock_place(wcid)
        if isinstance(found, str):
            self.status.setText(found)
            return found
        return self._ask("stock", STOCK + str(wcid), os.path.basename(found["where"].rel), found, then,
                         {"kind": "stock", "where": found["where"]})

    def _ask(self, kind, target, label, ctx, then, req):
        """Start reading a weenie for `_show_read`, superseding any read not yet shown."""
        self._cancel_open()
        # An edit made a moment ago may still be waiting on its timer; it is
        # written now, for the weenie it was made on, before that one goes.
        self.flush_draft()
        req["prepare"] = self.scripttab.preparer()
        job = self._start_job(req)
        job.kind, job.target, job.ctx, job.then, job.label = kind, target, ctx, then, label
        job.key = target if kind == "stock" else self._key(target)
        self._open_job = job
        self._hold_for_reading(True)
        said = f"Reading {label}…"
        self.status.setText(said)
        return said

    def _start_job(self, req):
        job = reader.ReadJob(req)
        job.done.connect(self._read_arrived)
        self._jobs.append(job)
        job.start()
        return job

    def _read_arrived(self, out):
        """A read is back. Shown only if it is the one the panel waits for: one a later
        click superseded, or a stop gave up, is dropped (`reads_dropped`) - its job told
        it was not wanted, and its thread waited for, like every other."""
        job = next((j for j in self._jobs if j.number == out.get("number")), None)
        if job is not None:
            self._end_job(job)
        if job is not None and job is self._open_job:
            self._open_job = None
            self._hold_for_reading(False)
            ok = self._show_read(job.kind, job.target, out, job.ctx)
            if job.then is not None:
                job.then(ok)
            return
        if job is not None and job is self._sql_job:
            self._sql_job = None
            self._prepared = (out.get("weenie"), out.get("script"))
            try:
                job.then(out["error"] if "error" in out else out["weenie"])
            finally:
                self._prepared = None
            return
        self.reads_dropped += 1

    def _end_job(self, job):
        """Let go of a job's thread once it has ended: it sent its result as its last act."""
        job.wait()
        if job in self._jobs:
            self._jobs.remove(job)

    def _cancel_open(self):
        """No read on its way is wanted any more: another weenie is being opened here and
        now, or closed. Its result, when it comes, is dropped."""
        job, self._open_job = self._open_job, None
        if job is not None:
            job.cancelled = True
            self._hold_for_reading(False)

    def stop_reading(self):
        """Give up every read on its way and wait for each reading thread to end: the
        panel's part of the window closing (`aboutToQuit`). Safe with none."""
        self._cancel_open()
        for job in list(self._jobs):
            job.cancelled = True
            job.wait()
        self._jobs.clear()

    def reading(self):
        """What is being read for the panel to show - its file, or "stock:<WCID>" - or None."""
        return None if self._open_job is None else self._open_job.target

    def file_rows(self):
        """File's rows for this panel (core/filemenu.py): New weenie… (Ctrl+N) and Make
        New Weenie; Open a file… (Ctrl+O) and Reload from disk (F5); Save weenie
        (Ctrl+S), Save weenie as… (Ctrl+Shift+S) and Save as template…, then, on the
        Emotes tab, its Save .es…. A greyed row's tip says why."""
        self._reload_said()
        if not self.save.isEnabled():
            self.save.setToolTip(NO_WEENIE if self.weenie is None else
                                 "Nothing to save: nothing has changed since it was opened or saved")
        else:
            self.save.setToolTip("Write the open weenie into its file")
        self.saveas.setToolTip("Write a copy of the open weenie into a file you choose" if self.saveas.isEnabled()
                               else NO_WEENIE)
        rows = [(self.new_b, "new"), (self.open_row, "open"), (self.reload_row, "reload"),
                (self.save, "save"), (self.saveas, "save_as"), self.as_template]
        if self.tabs.currentWidget() is self.scripttab:
            rows += [None, self.scripttab.save_es]
        return rows

    def _list_rows(self, hit):
        """The weenie list's right click (core/rightclick.py): Reload from disk, Discard
        changes…, Save weenie as…, Save as template…, Edit appearance and Edit Icon, each
        as its row of File or Edit or its button does it, for the weenie the click opened.
        Nothing on empty space, nor on a row that did not open (its edits not saved: the
        first click is refused, as a left click's is)."""
        if hit is None or not 0 <= hit.row() < len(self._shown):
            return []
        if self._row_key(self._shown[hit.row()][0]) != self._open_key():
            return []
        return (rightclick.from_rows(self.file_rows, self.reload_row)
                + rightclick.from_rows(self.edit_rows, self.discard_row) + [None]
                + rightclick.from_rows(self.file_rows, self.saveas, self.as_template)
                + [None, self.on_body, self.edit_icon])

    def edit_rows(self):
        """Edit's rows for this panel: Discard changes…."""
        self._reload_said()
        return [self.discard_row]

    def _reload_said(self):
        """Light or grey Reload from disk and Discard changes…, each tip saying why. Held
        while a weenie is on its way, as every row that acts on the one shown is."""
        if self._held is not None:
            return
        has_file = self.weenie is not None and bool(self.path) and self.stock is None
        self.reload_row.setEnabled(has_file)
        self.reload_row.setToolTip("Read the open weenie again from its file" if has_file else
                                   NO_WEENIE if self.weenie is None else "ACE's own weenie has no file of yours")
        self.discard_row.setEnabled(self.weenie is not None and self.dirty)
        self.discard_row.setToolTip("Throw away the changes not saved: the weenie goes back to its file as saved"
                                    if self.discard_row.isEnabled() else
                                    NO_WEENIE if self.weenie is None else "No changes to throw away")

    def reload(self):
        """File ▸ Reload from disk: the open weenie read again from its file, asking first
        when it has changes not saved (they and their draft go). Says what it did."""
        if self.weenie is None or not self.path or self.stock is not None:
            self.status.setText("No weenie file open to read again")
            return self.status.text()
        if self._open_job is not None:
            return self._reading_said()
        if self.dirty and not may_reload(self, f"The weenie {os.path.basename(self.path)}"):
            return "Not read again"
        return self._read_again()

    def _read_again(self):
        path = self.path
        if self.dirty:
            self._drop_draft(path)
        self.dirty = False
        self._discard_armed = None
        name = os.path.basename(path)
        return self.read_file(path, then=lambda ok: ok and self.status.setText(f"Read again from {name}"))

    def discard_changes(self):
        """Edit ▸ Discard changes…: the changes not saved thrown away, after a question
        (`ask_discard`, which a test replaces). A weenie with a file goes back to it as
        saved; one with none is closed. Says what it did."""
        if self.weenie is None or not self.dirty:
            self.status.setText("No changes to throw away")
            return self.status.text()
        if self._open_job is not None:
            return self._reading_said()
        what = os.path.basename(self.path) if self.path else f"{self.weenie.class_id} {self.weenie.name or ''}".strip()
        if not self.ask_discard(f"Throw away the changes not saved to {what}? The file is not touched."):
            return "Kept"
        if self.path and self.stock is None:
            return self._read_again()
        return self.close_weenie()

    def _ask_discard(self, text):
        return QMessageBox.question(self, "Discard changes", text) == QMessageBox.Yes

    def _hold_for_reading(self, on):
        """While a weenie is on its way, nothing acts on the one still shown: Save, Save
        as, Close and every button that starts from the open weenie are off, and so are
        its tabs and its identity fields. Off again, each button is as it was, and the
        weenie shown (if one arrived) lights what it lights."""
        buttons = (self.new_b, self.save, self.saveas, self.as_template, self.on_body, self.edit_icon,
                   self.reload_row, self.discard_row, self.edit_tpl, self.restore, self.forget)
        if on:
            if self._held is None:
                self._held = {b: b.isEnabled() for b in buttons}
            for b in buttons:
                b.setEnabled(False)
        elif self._held is not None:
            for b, was in self._held.items():
                b.setEnabled(was)
            self._held = None
        self.tabs.setEnabled(not on)
        self.ident.setEnabled(not on)

    def _reading_refuses(self):
        """True, and said, while a weenie is on its way: Save and Save as… would write
        the one going out (their buttons are off; this is for any other way in)."""
        if self._open_job is None:
            return False
        self.status.setText(f"Not saved: {self._open_job.label} is being read. "
                            "File \u25b8 Save weenie once it is open")
        return True

    def _reading_said(self):
        said = (f"The Weenie panel is reading {self._open_job.label}: nothing was set. "
                "Try again once it is open")
        self.status.setText(said)
        return said

    def read_sql(self, text, path, done):
        """The SQL tab's typing, read on a thread of its own (`core.sqledit`'s
        `read_elsewhere`): `done(weenie, or the reason it does not read)` once it is back.
        Read on the window thread, Vincadi's text held it 96ms at every pause in typing
        (container, Nov 20)."""
        job = self._start_job({"kind": "text", "text": text, "path": path, "prepare": self.scripttab.preparer()})
        job.then = done
        self._sql_job = job
        return job

    def _file_kind(self, path):
        """How a file opens: ("template", False) for one of the templates that
        is not unlocked here (read-only, `open_template`), else ("file", unlocked)."""
        unlocked = False
        if self.projects is not None and getattr(self.projects, "is_template_file", lambda _p: False)(path):
            if self._key(path) not in self._template_edits:
                return "template", False
            unlocked = True
        return "file", unlocked

    def _show_read(self, kind, target, got, ctx):
        """Show what a read brought: True where a weenie was shown."""
        if kind == "stock":
            self._show_stock(ctx, got)          # says what it did, in words
            return "error" not in got
        if kind == "template":
            return self._show_template(target, got)
        return self._show_file(target, got, ctx.get("unlocked"))

    def _read_here(self, req):
        """`reader.read` on the window thread, for an open asked for here and now: no read
        on its way is wanted after it."""
        self._cancel_open()
        req["prepare"] = self.scripttab.preparer()
        return reader.read(req)

    def open_file(self, path):
        """Read a weenie file and show it, here and now: the panel's own steps (a template
        unlocked, a draft restored, a new weenie made) and the suites. A click, "Open
        file…" and another panel's hand-off read on a thread instead (`read_file`)."""
        # An edit made a moment ago may still be waiting on its timer; it is
        # written now, for the weenie it was made on, before that one goes.
        self.flush_draft()
        path = os.path.normpath(path)       # one spelling: the list's rows and saves agree on it
        kind, unlocked = self._file_kind(path)
        if kind == "template":
            return self.open_template(path)
        return self._show_file(path, self._read_here({"kind": "file", "path": path}), unlocked)

    def _show_file(self, path, got, unlocked):
        """Show a weenie file read (`reader.read`); False, and said, where it did not read."""
        if "error" in got:
            self.status.setText(f"{os.path.basename(path)}: {got['error']}")
            return False
        self.pick_hint.hide()            # a weenie opened: New weenie…'s hint has done its work
        self.weenie = got["weenie"]
        self.path = path
        self.dirty = False
        self._leave_stock()
        self._saved_wcid = self.weenie.class_id
        self._saved_name = self.weenie.name or ""
        self._source = stamp(path)
        self.save.setEnabled(False)
        self.saveas.setEnabled(True)
        if unlocked:
            self._say_template_unlocked()
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        # A different weenie means the script in the editor is no longer about
        # what is open, so it is replaced rather than left to be applied by mistake.
        self.scripttab.reset(got["script"])
        self.sqltab.reset()
        note = ""
        if not filename_matches(path, self.weenie.class_id):
            found = wcid_in_filename(path)
            note = (f"   [filename says {found}, the weenie says "
                    f"{self.weenie.class_id}]" if found is not None else "")
        for other in dict.fromkeys(w for w, _t, _n in self.weenie.foreign_rows()):
            n = sum(c for w, _t, c in self.weenie.foreign_rows() if w == other)
            first = first_row_line(got.get("text") or "", other)
            note += (f"   [{n:,} row(s) in this file are for weenie {other}: on import they are "
                     f"added to {other}, not to this one"
                     + (f" (first at line {first})" if first else "") + "]")
        # Tables or columns ACE's schema does not have. The file is open and editable;
        # the server would ignore them, so say so rather than refuse.
        warnings = self.weenie.warnings
        if warnings:
            more = f", and {len(warnings) - 1} more" if len(warnings) > 1 else ""
            note += (f"   [schema warning, {say_place(None, warnings[0].line, warnings[0].col)}"
                     f"{warnings[0].detail}{more}]")
        self.status.setText(path + note)
        es_note = self._es_opened(path, got.get("es"), got.get("script"))
        if es_note:
            self.status.setText(path + note + "   [" + es_note + "]")
        self._offer_one(path)
        if not self.leftover.isHidden():
            self.offer_drafts()          # the open weenie's own edits are offered over its tables
        return True

    # ---- the EmoteScript copy beside the file (core/emotefiles.py) ---------------------
    def _es_body(self, weenie):
        """The script for these emotes, written as the Emotes tab writes it."""
        return self.scripttab.writer()(weenie) if weenie.emotes else ""

    def _es_opened(self, path, found, prepared=None):
        """Act on what the weenie's `.es` says against its file (`emotefiles.look`, made on
        the reader's thread): a stale copy written again, an edited one asked about, one
        beside a weenie with no emotes taken in. The words for the status line, or ""."""
        if found is None or found.kind in ("none", "agree"):
            return ""
        w = self.weenie
        name = os.path.join(emotefiles.FOLDER, os.path.basename(found.path))
        if found.kind == "stale":
            body = prepared[0] if prepared and w.emotes else None
            p = emotefiles.sync(path, w.emotes, body=body if body is not None else self._es_body(w),
                                bin=self.bin, newline=getattr(w, "newline", "\n") or "\n")
            if p.error:
                return f"{name} is out of date and could not be written again: {p.error}"
            return (f"{name} was out of date: moved to the bin, the weenie having no emotes now"
                    if p.action == "remove" else f"{name} was out of date: written again from the weenie")
        if found.kind in ("broken", "unreadable"):
            return found.said()
        if found.kind == "custom":
            mine = self._es_body(w)
            diff = emotefiles.differences(mine, found.es.body, "the weenie's emotes", name)
            if not self.ask_es_take(name, diff):
                return (f"{name} was edited and differs from the weenie: opened with the weenie's own "
                        f"emotes, and {name} is left as it is")
        w.emotes = found.sets
        self.scripttab.reset()
        self._touch()
        if found.kind == "loose":
            return found.said()
        return f"Emotes taken from {name}: not in the weenie's file until it is saved"
