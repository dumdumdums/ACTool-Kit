"""Saving: Save, a changed WCID's question, Save as… and its Kind question, the
file written with its EmoteScript copy, and the Project panel told.

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import copy
import os

from core import emotefiles, projectfolders, templateproject
from core.pathsay import said as path_said
from core.projects import check_wcid, shown as kind_shown, unread_folders
from core.weenie.identity import filename_for, split_class_name, suggest_class_name
from core.weenie.drafts import stamp

from .common import STRING_TABLE, TEMPLATE_TYPE


class Saving:
    def _lent_index(self):
        """(folders, rows) this list holds whole, for the registry (`Projects.lend_index`):
        nothing while it is still reading, so a half-read folder is not taken as read."""
        return ((), ()) if getattr(self, "_indexing", True) else (self.folders, self._rows)

    def wcid_gate(self, target, weenie=None):
        """Ask the registry and the open list about writing a weenie's WCID (the
        open one's, or `weenie`'s) to `target`; True to go ahead. Every real problem
        is put in one question (`self.confirm`: save anyway, or go back) - never a
        refusal, and nothing is changed. A deliberate stock replacement is only
        said, in the status line once the file is written, and so is a clean
        answer given with the folders no scan has read. With no registry there is
        nothing to ask."""
        self._gate_notes = []
        if self.projects is None:
            return True
        w = weenie if weenie is not None else self.weenie
        found = check_wcid(self.projects, w.class_id, w.name or "", target, self._rows, self.folders,
                           class_name=w.class_name or "")
        asked, self._pre_gate = self._pre_gate, None
        if found.problems and asked == (self._key(os.path.dirname(target)), w.class_id, tuple(found.problems)):
            pass                          # asked before the file chooser, and the answer was to go on
        elif found.problems:
            text = "\n\n".join(found.problems) + (f"\n\n{found.caveat}" if found.caveat else "")
            if not self.confirm("Check the WCID", text + "\n\nSave it anyway?"):
                self.status.setText("Not saved: " + found.problems[0])
                return False
        elif found.caveat:
            self._gate_notes.append(found.caveat)
        self._gate_notes = found.notes + self._gate_notes
        return True

    def _ask_before_chooser(self, start, weenie, new_id=None):
        """The WCID question asked before the file chooser, for the folder it would open on:
        a copy outside the project's ranges is said before a place is picked, not after.
        True to go on to the chooser; False, said, to stop. The answer is kept for the gate
        so the same question is not asked twice for the same folder."""
        self._pre_gate = None
        if self.projects is None or weenie is None:
            return True
        w = weenie
        wcid = new_id or w.class_id
        found = check_wcid(self.projects, wcid, w.name or "", start, self._rows, self.folders,
                           class_name=w.class_name or "")
        if not found.problems:
            return True
        text = "\n\n".join(found.problems) + (f"\n\n{found.caveat}" if found.caveat else "")
        if not self.confirm("Check the WCID", text + "\n\nChoose where to save it anyway?"):
            self.status.setText("Not saved: " + found.problems[0])
            return False
        self._pre_gate = (self._key(os.path.dirname(start)), wcid, tuple(found.problems))
        return True

    def _gate_text(self):
        notes, self._gate_notes = self._gate_notes, []
        return "".join(f"  - {n}" for n in notes)

    def save_current(self):
        """Save the open weenie into its own file. A WCID changed since the file
        was opened or last saved is never written over the file under the old
        number by itself: Save asks first (`_save_renumbered`)."""
        if not (self.weenie and self.path):
            return False
        if self._reading_refuses():
            return False
        was = self.dirty or not self._typed
        if not self.commit_header():
            return False
        if not was and not self.dirty:
            return True                       # typed and put back: the file is left as it is
        if self._sql_blocks():
            return False
        if self.weenie.class_id != self._saved_wcid:
            return self._save_renumbered()
        return self._write()

    def _save_renumbered(self):
        """Save a weenie whose WCID was changed: asked once (`self.ask_renumber`) -
        a new weenie in a new file beside the old one, which stays as it is (the
        default), or the old file renumbered: written under its new name and the
        old file removed. Either way the file is named for the WCID inside it."""
        old, new = self._saved_wcid, self.weenie.class_id
        was = self.path
        target = os.path.join(os.path.dirname(was), filename_for(new, self.weenie.name))
        choice = self.ask_renumber(old, new, os.path.basename(was), os.path.basename(target))
        if choice not in ("new", "renumber"):
            self.status.setText("Not saved")
            return False
        same = self._key(target) == self._key(was)
        if not same and os.path.exists(target):
            self.status.setText(f"Not saved: {os.path.basename(target)} is already there - "
                                "File \u25b8 Save weenie as… to choose another name")
            return False
        if choice == "new" and not same:
            return self._save_as(target)
        if not self.wcid_gate(target):
            return False
        # The EmoteScript copy follows the weenie to its new name before it is written
        # there, so one he wrote by hand goes with it (core/emotefiles.py, `carry`).
        try:
            carried = None if same else emotefiles.carry(was, target)
        except OSError:
            carried = None
        self.path = target
        if not self._write(quiet=True):
            self.path = was
            if carried:
                try:
                    os.replace(carried, emotefiles.script_path(was))
                except OSError:
                    pass
            return False
        gone = es_gone = ""
        if not same:
            self._drop_draft(was)
            try:
                os.remove(was)
            except OSError as exc:
                gone = (f"; {os.path.basename(was)} could not be removed ({exc.strerror or exc}): "
                        f"both files now hold {new}")
            else:
                self._told(was)
                es_gone = self._es_left(was)
        self._put_row(target, new, self.weenie.name or "", drop=(was,) if not gone else ())
        if gone:
            self._put_row(was, old, self.weenie.name or "")
        self._sync_header()
        self.status.setText(f"Renumbered {old} → {new}: saved as {os.path.basename(target)}"
                            + (f", {os.path.basename(was)} removed" if not same and not gone else "")
                            + self._es_said + es_gone + gone + self._gate_text())
        return True

    def _es_left(self, sql_path):
        """After a weenie's file is gone from `sql_path`: its EmoteScript copy, if one is
        still there, goes to the bin when it is the toolkit's untouched copy; one edited
        by hand is left where it is, and said."""
        said = ""
        for es_path, edited in emotefiles.for_delete([sql_path]):
            name = os.path.join(emotefiles.FOLDER, os.path.basename(es_path))
            if edited:
                said += f"; {name} was edited by hand and is left where it is"
            elif not self.bin(es_path):
                said += f"; {name} could not be moved to the bin"
        return said

    def _put_file(self, weenie, path):
        """Write `weenie` to `path`, safely, with its EmoteScript copy (`emotefiles.write_pair`,
        through core/safewrite.py): None, or why not."""
        try:
            text = self.writer.write(weenie)
        except Exception as exc:
            # Said in the status line, never a modal. A save is called by tests and
            # could be called by a batch operation; a modal dialog there blocks the
            # whole process forever rather than returning an error.
            self.last_error = exc
            return f"Save failed - {type(exc).__name__}: {exc}"
        # The file's own line ending, not this platform's: a CRLF file saved on
        # Windows stays CRLF, and an LF file stays LF wherever it is saved.
        eol = getattr(weenie, "newline", "\n") or "\n"
        # The weenie's EmoteScript copy goes with it (core/emotefiles.py): written with
        # the file or not at all, and one he edited by hand never written over unasked.
        body = self._es_body(weenie)
        p = emotefiles.plan(path, weenie.emotes, body=body)
        over = p.action == "kept" and self.ask_es_over(
            os.path.join(emotefiles.FOLDER, os.path.basename(p.path)),
            emotefiles.differences(p.es.body, body, os.path.basename(p.path), "the weenie's emotes")
            if p.es is not None else "")
        try:
            p = emotefiles.write_pair(path, text, eol, weenie.emotes, over=over, bin=self.bin, body=body)
        except OSError as exc:
            # A file that is read-only, open in another program (Windows) or whose
            # folder has gone: said, like a writer's failure. Raised from a slot it
            # would only be printed, and Save would seem to have done nothing.
            self.last_error = exc
            return (f"Save failed - {os.path.basename(path)} could not be "
                    f"written: {exc.strerror or exc}")
        self._told(path)
        self._es_said = (f"; {os.path.join(emotefiles.FOLDER, os.path.basename(p.path))} could "
                         f"not be written: {p.error}" if p.error else
                         ("; " + p.said()) if p.said() else "")
        return None

    def _told(self, *paths):
        """Tell the project scans of files just written or removed (`Projects.wrote`,
        the one door every panel's saves go through), so the Project panel, every list
        of a project's weenies and every "next free" number know of them."""
        if self.projects is not None and hasattr(self.projects, "wrote"):
            self.projects.wrote(*paths)

    def _write(self, quiet=False):
        """Write the open weenie to its file; the list's row follows the file."""
        why = self._put_file(self.weenie, self.path)
        if why is not None:
            self.status.setText(why)          # the edits stay unsaved, and the draft is kept
            return False
        before = self._saved_name
        self._drop_draft(self.path)
        self._source = stamp(self.path)
        self._saved_wcid = self.weenie.class_id
        self._saved_name = self.weenie.name or ""
        self.recover.hide()
        self.dirty = False
        self.save.setEnabled(False)
        self._update_file_row()
        if not quiet:
            note = (f"  ({self.writer.unrendered} comment(s) kept as-is)"
                    if self.writer.unrendered else "")
            self.status.setText(f"Saved {os.path.basename(self.path)}{self._es_said}{note}"
                                f"{self._gate_text()}" + self._kept_name_note(before))
        return True

    def _kept_name_note(self, before):
        """After a rename the file keeps the name it had ("31000100 Scratch Mite.sql"
        for "Scratch Mite Chief"): a line saying so, only where the file's name was the
        conventional one for the weenie's name `before` and the Name has changed since."""
        base = os.path.basename(self.path)
        w = self.weenie
        if (w.name or "") == before or base not in (filename_for(w.class_id, before),
                                                    filename_for(w.class_id, before, pad=False)):
            return ""
        return f"  The file keeps its name: {base} (File \u25b8 Save weenie as… to rename it)"

    def suggested_path(self):
        """Where a Save as… should start: this weenie's conventional filename."""
        base = filename_for(self.weenie.class_id, self.weenie.name)
        where = os.path.dirname(self.path) if self.path else (self.folder or "")
        return os.path.join(where, base)

    def save_as(self, path=None, direct=False):
        """Save a copy in another file, defaulting to "<WCID> <Name>.sql". With a
        current project (the Project menu's) the copy goes into its Weenies folder
        of the kind picked and takes the project's next free WCID for that kind,
        shown and editable in the same question; the file it came from and the
        weenie as it was are left untouched until the copy is written.

        `direct` is New weenie's (`make_new_weenie`): with a current
        project the file is written straight into its folder for the kind, named
        "<WCID> <Name>.sql", with no file chooser - asked first only when that file
        is already there - and the status names the whole path. With no current
        project the chooser is asked as for "Save as…", which is unchanged."""
        if self._reading_refuses():
            return False
        if not self.commit_header():
            return False
        if self.weenie is None or self._sql_blocks():
            return False
        made, label, new_id, over, into = [], None, None, False, None
        if path is None:
            start = self.suggested_path()
            into = self._kind_start(self.weenie, renumber=True)
            if into is False:
                return False
            if into:
                start, made, label, new_id = into
                if direct:
                    if not self._may_write_over(start):
                        projectfolders.unmake(made)
                        return False
                    over = os.path.exists(start)
                    path = start
            elif self.stock is not None and self.stock.get("template"):
                # no current project: a template is only ever copied into one
                self.status.setText(templateproject.NO_CURRENT)
                return False
            elif self.stock is not None and not self.ask_keep(self.stock["wcid"], self.stock["name"]):
                # no current project: ACE's WCID is kept, said by the same tick box, shown
                self.status.setText("Not saved")
                return False
            if path is None:
                if not self._ask_before_chooser(start, self.weenie, new_id):
                    projectfolders.unmake(made)
                    return False
                path = self.ask_save(start)
                if not path:
                    projectfolders.unmake(made)
                    self.status.setText("Not saved")
                    return False
            path = os.path.normpath(path)
        if self.stock is not None and os.path.exists(path) and not over:
            # a copy of ACE's own is a new file: one already there is never written over
            projectfolders.unmake(made)
            self.status.setText(f"Not saved: {os.path.basename(path)} is already there - "
                                "File \u25b8 Save weenie as… to choose another name")
            return False
        try:
            return self._save_as(path, label, new_id, full=direct and bool(into))
        finally:
            projectfolders.unmake(made)          # only a folder left empty: one written into stays

    def _may_write_over(self, path):
        """New weenie writes with no file chooser: a file already at `path`
        is written over only once he has said so. True to go on; False, said, to stop."""
        if not os.path.exists(path):
            return True
        if self.confirm("Write over a file?", f"{path_said(path)} is already there.\n\n"
                        "Write the new weenie over it? What the file holds now is lost."):
            return True
        self.status.setText(f"Not saved: {path_said(path)} is already there and was left as it is")
        return False

    def _next_for_kind(self, kind):
        """(WCID, words) the current project offers a new weenie of `kind`: its next
        free number for that kind's band, skipping every WCID in the open list; or
        (None, why not)."""
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            return None, ""
        if not project.ranges:
            return None, f"Project {project.name} has no WCID ranges: the copy keeps this WCID"
        free = self.projects.next_free(project.name, {r[1] for r in self._rows}, kind)
        if free is None:
            return None, f"Project {project.name}'s ranges are full for {kind_shown(kind)}"
        hint = f"Next free {kind_shown(kind)} WCID in {project.name}"
        if unread_folders(self.projects, self.folders):
            hint += " - not every project folder has been read this session"
        return free, hint

    def _kind_start(self, weenie, renumber=False):
        """Where a weenie saved as a new file starts, with a current project (the
        Project menu's) that has a folder: the project's Weenies folder of the kind
        he picks (`ask_kind`: the kinds, the one its properties tell preselected,
        and whether to write the Template label that kind is read from), made for
        the dialog. With `renumber` the same question offers the project's next
        free WCID for the kind (editable). (start path, folders made, label to
        write or None, WCID or None); None with no such project; False when he
        backs out."""
        into_name, root = projectfolders.for_current(self.projects, projectfolders.WEENIES)
        if not root:
            return None
        # the question names the project the file goes into - always the current one, whichever
        # project the list shows
        listed = self._view_project() if self._which() == "project" else None
        elsewhere = listed.name if listed is not None and listed.name != into_name else None
        guess, why = projectfolders.kind_of_sql_why(self.writer.write(weenie), weenie.type)
        now = next((str(r.get("value") or "") for r in weenie.tables.get(STRING_TABLE, ())
                    if r.get("type") == TEMPLATE_TYPE), "")
        if renumber:
            # a copy of ACE's own may keep ACE's WCID, by a tick box off by default
            stock = (self.stock["wcid"], self.stock["name"]) \
                if self.stock is not None and not self.stock.get("template") else None
            got = self.ask_kind(guess, now, wcid_for=lambda k: self._next_for_kind(k),
                                keep=weenie.class_id, stock=stock, project=into_name, listed=elsewhere,
                                why=why)
        else:
            got = self.ask_kind(guess, now, project=into_name, listed=elsewhere, why=why)
        if got is None:
            self.status.setText("Not saved")
            return False
        kind, write_label = got[0], got[1]
        new_id = got[2] if renumber else None
        if renumber and (not isinstance(new_id, int) or new_id <= 0):
            self.status.setText("Not saved: a WCID has to be a positive whole number")
            return False
        _name, folder = projectfolders.for_current(self.projects, projectfolders.WEENIES, kind)
        made = projectfolders.make_for_dialog(folder)
        label = projectfolders.LABEL_OF.get(kind) if write_label else None
        named = new_id if new_id else weenie.class_id
        return os.path.join(folder, filename_for(named, weenie.name)), made, label, new_id

    def _save_as(self, path, label=None, new_id=None, full=False):
        """Write a copy of the open weenie to `path` - under `new_id` when given,
        re-keyed with `retarget` and its class name `<WCID>-<NameInCamelCase>` - and
        open the copy. Nothing about the weenie open, nor its file, changes until
        the copy is written."""
        path = os.path.normpath(path)
        was, before = self.path, self.weenie.class_id
        w = copy.deepcopy(self.weenie)
        w.newline = getattr(self.weenie, "newline", "\n")
        if new_id and new_id != w.class_id:
            w.retarget(new_id)
            w.class_name = suggest_class_name("", new_id, w.name)
        elif (w.class_id != self._saved_wcid and was and self._key(path) != self._key(was)
              and not (split_class_name(w.class_name) or (0, 0))[1] == w.class_id):
            # a copy under a typed new WCID keeps no class name of the old one: ACE's
            # `weenie.class_Name` is unique (WorldBase.sql:749), and `vendorappleseller`
            # holds no WCID to follow the number
            w.class_name = suggest_class_name(w.class_name, w.class_id, w.name)
        if label:
            self._set_property(STRING_TABLE, TEMPLATE_TYPE, label, w)
        # another file is a new place for this number, whatever it was before;
        # the same file is a plain Save
        if was and self._key(path) == self._key(was):
            if w.class_id != self._saved_wcid and not self.wcid_gate(path, w):
                return False
        elif not self.wcid_gate(path, w):
            return False
        why = self._put_file(w, path)
        if why is not None:
            self.status.setText(why)
            return False
        if was and self._key(was) != self._key(path):
            self._drop_draft(was)    # its edits are saved, under the new name
        came = self.stock
        self.weenie, self.path = w, path
        self._leave_stock()
        self._source = stamp(path)
        self._saved_wcid = w.class_id
        self._saved_name = w.name or ""
        self.pick_hint.hide()            # the copy is made: the choice is over
        self.recover.hide()
        self.dirty = False
        self.save.setEnabled(False)
        self._put_row(path, w.class_id, w.name or "")
        self._say_listed()
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset()
        self.sqltab.reset()
        renumbered = f" as WCID {w.class_id} ({w.class_name})" if w.class_id != before else ""
        self.status.setText(f"Saved as {path_said(path) if full else os.path.basename(path)}{renumbered}"
                            + self._es_said
                            + (f"  ({os.path.basename(was)} is left as it was)" if was and self._key(was) != self._key(path) else "")
                            + (f"  (a copy of {'your template' if came.get('template') else 'ACE' + chr(39) + 's own'} "
                               f"{came['wcid']}, which stays {'where it was' if came.get('template') else 'in the library as it was'})"
                               if came else "")
                            + self._gate_text())
        return True
