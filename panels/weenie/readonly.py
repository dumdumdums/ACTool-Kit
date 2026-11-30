"""ACE's own weenies and templates, opened read-only: the banner, the controls made
inert, an edit refused or offered a copy, Save as template, and Close.

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os

from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtWidgets import QAbstractItemView

from core import baseace, prompts, templateproject
from core.projects import shown as kind_shown
from core.weenie.sqlread import parse

from .common import (AS_TEMPLATE, EDIT_TEMPLATE, LOCK_TEMPLATE, PCAP_KIND, TEMPLATE_PROMPT,
                     WHOSE_PCAP, WHOSE_STOCK)


class ReadOnly:
    def open_stock(self, wcid):
        """Open ACE's own weenie `wcid` from the built-in library, read-only:
        every tab shows it, nothing edits it, Save is not offered and "Save as…"
        makes the copy. Its callers keep unsaved edits to another weenie: a request
        by WCID refuses while there are some (`open_by_wcid`), and the list asks
        for a second click (`_pick`). Says what it did. Read here and now; a click and
        a request by WCID read on a thread (`read_stock`)."""
        found = self._stock_place(wcid)
        if isinstance(found, str):
            self.status.setText(found)
            return found
        self.flush_draft()
        return self._show_stock(found, self._read_here({"kind": "stock", "where": found["where"]}))

    def _stock_place(self, wcid):
        """{"wcid", "lib", "kind", "where"} of ACE's own weenie `wcid` in the built-in
        library, or why it cannot be shown."""
        lib = baseace.library()
        if lib is None:
            return "ACE's own weenies cannot be shown: " + baseace.library_said()
        kind = "weenies" if lib.has("weenies", wcid) else PCAP_KIND
        where = baseace.lib_path(lib, kind, wcid)
        if where is None:
            return f"No weenie {wcid} in the built-in library"
        return {"wcid": wcid, "lib": lib, "kind": kind, "where": where}

    def _show_stock(self, found, got):
        """Show ACE's own weenie read (`reader.read`). Says what it did."""
        wcid, lib, kind, where = found["wcid"], found["lib"], found["kind"], found["where"]
        pcap = kind == PCAP_KIND
        if "error" in got:
            said = f"ACE's own {wcid} could not be read from the library: {got['error']}"
            self.status.setText(said)
            return said
        weenie, text, newline = got["weenie"], got["text"], got["newline"]
        self.pick_hint.hide()            # a weenie opened: New weenie…'s hint has done its work
        src = lib.source(kind, wcid) or {}
        origin = f"{src.get('repo', '?')} {str(src.get('commit', ''))[:7]}".strip()
        self.weenie, self.path, self.dirty = weenie, None, False
        self.stock = {"wcid": wcid, "name": weenie.name or "", "text": text,
                      "newline": newline, "origin": origin, "where": str(where)}
        if pcap:
            self.stock.update(pcap=True, label=WHOSE_PCAP)
        self._saved_wcid = weenie.class_id
        self._saved_name = weenie.name or ""
        self._source = None
        self._discard_armed = None
        self.edit_tpl.hide()
        self.readonly.setText(f"{wcid} {weenie.name or ''}".rstrip() + (" - PCAP, read only" if pcap else " - read only"))
        self.readonly.setToolTip(
            (f"PCAP weenie, from packet-capture data ({origin}): it is in no stock server's database, so a "
             "server has it only if you import it." if pcap else
             f"ACE's own, from the built-in library ({origin}).")
            + f" File \u25b8 Save weenie as… makes a copy you can edit.\n{where.rel}\n{src.get('url', '')}")
        self.readonly.show()
        self._set_editable(False)
        self.save.setEnabled(False)
        self.saveas.setEnabled(True)
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset(got["script"])
        self.sqltab.reset()
        keep = self.files.blockSignals(True)
        try:
            self._fill_files(self._shown)            # its row picked when it is listed
        finally:
            self.files.blockSignals(keep)
        whose = "the PCAP weenie" if pcap else "ACE's own"
        said = f"Opened {whose} {wcid} {weenie.name or ''}".rstrip() + " from the library, read-only"
        self.status.setText(said)
        return said

    def open_template(self, path):
        """Open one of the templates: read-only, as ACE's own are, under a banner that
        says so - "Save as…" copies it into the current project under that
        project's next free WCID, and the template's file is never written from
        here (`Projects.is_template_file`). True when it opened. Read
        here and now; a click reads on a thread (`read_file`)."""
        return self._show_template(path, self._read_here({"kind": "template", "path": path}))

    def _show_template(self, path, got):
        """Show a template's weenie read (`reader.read`), read-only. True when it did."""
        if "error" in got:
            self.status.setText(f"{os.path.basename(path)}: {got['error']}")
            return False
        weenie, text, newline = got["weenie"], got["text"], got["newline"]
        self.pick_hint.hide()            # a weenie opened: New weenie…'s hint has done its work
        tpl = self.projects.template()
        self.weenie, self.dirty, self.path = weenie, False, None      # no path: Save has nothing to write
        self.stock = {"wcid": weenie.class_id, "name": weenie.name or "", "text": text, "newline": newline,
                      "origin": tpl, "where": path, "template": path, "label": "The template"}
        self._saved_wcid = weenie.class_id
        self._saved_name = weenie.name or ""
        self._source = None
        self._discard_armed = None
        self.readonly.setText(f"Template {weenie.class_id} {weenie.name or ''}".rstrip() + " - read only")
        self.readonly.setToolTip(f"From your templates folder. File \u25b8 Save weenie as… copies it into the "
                                 f"current project; \"{EDIT_TEMPLATE}\" lets you change the template itself.\n{path}")
        self._set_editable(False)
        self.readonly.setVisible(True)
        self.edit_tpl.setText(EDIT_TEMPLATE)
        self.edit_tpl.setToolTip("Unlock this template: its own file is then edited and saved like any weenie "
                                 "of yours. Nothing is written until File \u25b8 Save weenie.")
        self.edit_tpl.show()
        self.save.setEnabled(False)
        self.saveas.setEnabled(True)
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset(got["script"])
        self.sqltab.reset()
        keep = self.files.blockSignals(True)
        try:
            self._fill_files(self._shown)            # its row picked when it is listed
        finally:
            self.files.blockSignals(keep)
        self._show_template_button()
        self.status.setText(f"Opened the template {weenie.class_id} {weenie.name or ''}".rstrip() + ", read-only")
        return True

    def _whose(self):
        """What the read-only weenie open is called: "ACE's own 123" or "The template 123"."""
        return f"{self.stock.get('label', WHOSE_STOCK)} {self.stock['wcid']}"

    # ---- saving the open weenie as a template ------------------------------------
    def _show_template_button(self):
        """ "Save as template" is lit for a weenie of his own that is open, while
        it is a weenie of his own; its tooltip says why not otherwise."""
        mine = self.weenie is not None and self.stock is None
        self.as_template.setEnabled(mine)
        self.as_template.setToolTip(
            "Save a copy of the open weenie into your templates folder, in its folder for the "
            "weenie's kind and under its own WCID. The open weenie and its file are not changed."
            if mine else "Open one of your own weenies first")

    def _confirm_template(self, text):
        """The question before a copy is saved as a template: one that can be turned
        off (`core/prompts.py`), since the copy is a new file and never replaces one."""
        swap = prompts.swapped(self, "confirm", self._confirm_own)
        return prompts.ask(TEMPLATE_PROMPT, self, AS_TEMPLATE, text,
                           instead=None if swap is None else (lambda: swap(AS_TEMPLATE, text)))

    def save_as_template(self):
        """Save a copy of the open weenie, as it is now (unsaved edits too), into the
        templates folder (`core.templateproject.save_weenie`), after a question that
        names the project. The open weenie, its file and its unsaved state stay as
        they are. Says what it did."""
        if self.weenie is None or self.stock is not None:
            said = "Open one of your own weenies first"
            self.status.setText(said)
            return said
        if self._sql_blocks():
            return self.status.text()
        who = f"{self.weenie.class_id} {self.weenie.name or ''}".strip()
        if not self._confirm_template(f"Save a copy of {who} into your templates folder?\n\n"
                            "The copy keeps its WCID (it is renumbered when a template is used); what it "
                            "spawns, wields or drops keeps naming the same weenies. This weenie and its "
                            "file are not changed."):
            self.status.setText("Not saved as a template")
            return "Not saved as a template"
        try:
            path, wcid, kind, name = templateproject.save_weenie(self.projects, self.weenie, self.lookups)
        except templateproject.TemplateError as err:
            self.status.setText(str(err))
            return str(err)
        said = (f"Saved as template {wcid} in {name} ({kind_shown(kind)}): {os.path.basename(path)} in "
                f"{os.path.dirname(path)}. {who} is unchanged")
        self.status.setText(said)
        return said

    def _set_editable(self, on):
        """Everything that edits the open weenie on (a file of his) or inert (ACE's
        own): tables take no edits, the add and remove controls and the pickers are
        off, the identity fields read-only - but every tab still scrolls, selects
        and shows its tips, which disabling them would stop. Save is hidden while
        there is nothing it may write."""
        trig = self._triggers if on else QAbstractItemView.NoEditTriggers
        for t in self.tables.values():
            t.setEditTriggers(trig)
        for w in (*self._edit_controls, self.e_type):
            w.setEnabled(bool(on))
        for f in (self.e_wcid, self.e_name, self.e_class):
            f.setReadOnly(not on)
        self.gentab.set_editable(on)
        for tab in self.rowtabs.values():
            tab.set_editable(on)
        self.scripttab.set_editable(on)
        self.sqltab.set_editable(on)
        self.save.setVisible(bool(on))

    def _say_template_unlocked(self):
        """The banner over a template he has unlocked: it edits, and says whose
        file Save writes, with the button to lock it again."""
        self.readonly.setText(f"Editing the template {self.weenie.class_id} {self.weenie.name or ''} itself "
                              f"(in your templates folder): File \u25b8 Save weenie writes the template's own file.")
        self.readonly.setToolTip(self.path or "")
        self.readonly.setHidden(False)
        self.edit_tpl.setText(LOCK_TEMPLATE)
        self.edit_tpl.setToolTip("Make this template read-only again. Unsaved changes to it are asked about first.")
        self.edit_tpl.show()

    def toggle_template_edit(self):
        """ "Edit this template" on a read-only template opens its own file to be
        edited; "Lock (read-only)" on an unlocked one puts it back. Says what it did."""
        if self.stock is not None and self.stock.get("template"):
            path = self.stock["template"]
            self._template_edits.add(self._key(path))
            if not self.open_file(path):
                self._template_edits.discard(self._key(path))
                return self.status.text()
            said = (f"The template {self.weenie.class_id} {self.weenie.name or ''}".rstrip()
                    + " can be edited now: File \u25b8 Save weenie writes the template's own file")
            self.status.setText(said)
            return said
        path = self.path
        if path is None or self._key(path) not in self._template_edits:
            return ""
        if self.dirty:
            said = "Save or close the template's unsaved changes first, then lock it"
            self.status.setText(said)
            return said
        self._template_edits.discard(self._key(path))
        self.open_file(path)
        return self.status.text()

    def _leave_stock(self):
        """ACE's own weenie is no longer what is open: everything edits again."""
        self.edit_tpl.hide()
        self.readonly.hide()
        if self.stock is not None:
            self.stock = None
            self._set_editable(True)

    def _refused(self):
        """An edit reached ACE's own weenie anyway (another panel's Apply, a picker):
        the library's text is put back, and said in one line. True when refused."""
        if self.stock is None:
            return False
        weenie = parse(self.stock["text"], self.stock["where"])
        weenie.newline = self.stock["newline"]
        self.weenie, self.dirty = weenie, False
        self._draft_timer.stop()
        said = (f"{self._whose()} is read-only: nothing was changed. "
                "File \u25b8 Save weenie as… makes a copy you can edit")
        self.status.setText(said)
        # the tables are refilled once whatever made the edit has finished with them
        # (it may be in the middle of their own signal), and the line said again
        QTimer.singleShot(0, lambda: self._after_refusal(said))
        return True

    def _after_refusal(self, said):
        if self.stock is None:
            return
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset()
        self.sqltab.reset()
        self.status.setText(said)
        self.edit_attempted()

    # ---- an edit tried on ACE's own: offered a copy in the project, once ---------
    def _watch_edits(self):
        """Every control that edits is watched (`eventFilter`), so that trying it on
        ACE's own weenie - a click on an inert button or drop-down, a cell
        double-clicked, a key typed into a table, a field or the script - asks once
        whether to save a copy (`edit_attempted`). The controls stay inert-looking;
        an event filter still hears a disabled widget's mouse presses."""
        self._watched = {}
        for w in (*self._edit_controls, self.e_type, self.gentab.pick,
                  *self.gentab._editing, self.scripttab._load,
                  *(b for tab in self.rowtabs.values() for g in tab.grids for b in g._editing)):
            self._watched[w] = "press"
        for f in (self.e_wcid, self.e_name, self.e_class, self.scripttab.editor, self.sqltab.editor):
            self._watched[f] = "key"
        tables = [*self.tables.values(), self.gentab.table,
                  *(g.table for tab in self.rowtabs.values() for g in tab.grids)]
        for t in tables:
            self._watched[t] = "key"
            self._watched[t.viewport()] = "double"
        for w in self._watched:
            w.installEventFilter(self)

    def eventFilter(self, obj, event):
        how = self._watched.get(obj) if self.stock is not None else None
        if how is None:
            return False
        kind = event.type()
        if how == "press" and kind == QEvent.MouseButtonPress:
            pass
        elif how == "double" and kind == QEvent.MouseButtonDblClick:
            pass
        elif how == "key" and kind == QEvent.KeyPress and (
                event.key() in (Qt.Key_Backspace, Qt.Key_Delete)
                or (event.text() and event.text().isprintable())):
            pass
        else:
            return False
        QTimer.singleShot(0, self.edit_attempted)      # asked once the press is over
        return True

    def edit_attempted(self):
        """An edit was tried on ACE's own weenie.
        The first time for this weenie, asked (`self.ask_copy`): save a copy into the
        current project - Save as…'s path, the next free WCID for its kind, number
        and folder shown - after which the copy is open and editable, the edit tried
        not applied by itself; or keep looking, and this weenie is not asked about
        again until it is opened again. With no current project the question says to
        pick one, or Save as… to choose a folder. Says what came of it."""
        if self.stock is None:
            return None
        refusal = (f"{self._whose()} is read-only: nothing was changed. "
                   "File \u25b8 Save weenie as… makes a copy you can edit")
        if self.stock.get("asked"):
            self.status.setText(refusal)
            return refusal
        self.stock["asked"] = True
        who = f"{self._whose()} {self.stock['name']}".rstrip()
        project = self.projects.current_project() if self.projects is not None else None
        if project is not None:
            go = self.ask_copy(f"{who} is read-only. Save a copy into {project.name} to edit it?",
                               "Save a copy…")
        else:
            go = self.ask_copy(f"{who} is read-only. Pick a project in the Project menu, or "
                               "File \u25b8 Save weenie as… to choose a folder.", "Save as…")
        if go and self.save_as():
            said = f"Copy saved as {self.weenie.class_id} - edit away"
        elif go:
            said = self.status.text()
        else:
            said = refusal
        self.status.setText(said)
        return said

    def close_weenie(self):
        """Close the open weenie without saving: its unsaved edits, and the
        draft kept of them against a crash, are thrown away. The file is not
        touched. Says what it did."""
        self._cancel_open()                   # a weenie on its way is not wanted after a close
        if self.weenie is None:
            return "No weenie open"
        path, threw = self.path, self.dirty
        self._drop_draft(path) if threw else self._draft_timer.stop()
        self.weenie, self.path, self.dirty = None, None, False
        self._discard_armed = None
        self._leave_stock()
        self.save.setEnabled(False)
        self.saveas.setEnabled(False)
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset()
        self.sqltab.reset()
        keep = self.files.blockSignals(True)
        self.files.clearSelection()
        self.files.blockSignals(keep)
        said = f"Closed {os.path.basename(path) if path else 'the weenie'}" + (
            " - its unsaved changes thrown away; the file was not touched" if threw else "")
        self.status.setText(said)
        return said
