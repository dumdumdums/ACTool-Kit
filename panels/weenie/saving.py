"""Saving: Save, a changed WCID's question, Save as… and its Kind question, the
file written with its EmoteScript copy, and the Project panel told.

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).

**A blank placeholder's first save**: a file ending `.placeholder` (the
Plan's Make, `core/planmake.py`; `core.folderwalk.PLACEHOLDER`) opens as any weenie, and the first Save
of it edited writes the weenie's `.sql` beside it, "<WCID> <Name>.sql" in the same folder (the
Placeholders folder, where a save over a stub left it before), and moves the placeholder's file to the
bin, as a Save on a changed Name moves a file (`_save_renamed`): the `.sql` is written first, so a write
that fails leaves the placeholder as it was and nothing is binned; a bin that fails deletes it, so the
two never stand side by side holding one WCID. A `.sql` of that name already there
is never written over: not saved, said. Opened and saved with nothing changed, it is left as it is.
"""
import copy
import os

from core.counting import counted
from core import emotefiles, projectfolders, saveasks, templateproject
from core.encounter import stubs
from core.folderwalk import is_placeholder
from core.pathsay import said as path_said
from core.projects import check_wcid, norm, unread_folders
from core.weenie.identity import filename_for, split_class_name, suggest_class_name, wcid_in_filename
from core.weenie import backslash
from core.weenie.drafts import stamp

from . import holding
from .common import STRING_TABLE, TEMPLATE_TYPE


PLACEHOLDER_KEPT = "Nothing changed: {file} is still a placeholder the server does not take in"
PLACEHOLDER_SAVED = ": no longer a placeholder, so the server can take it in"


class Saving:
    def wcid_gate(self, target, weenie=None, leaving=""):
        """Ask the registry about writing a weenie's WCID (the
        open one's, or `weenie`'s) to `target`; True to go ahead. Every real problem
        is put in one question (`self.confirm`: save anyway, or go back) - never a
        refusal, and nothing is changed. A deliberate stock replacement is only
        said, in the status line once the file is written, and so is a clean
        answer given with the folders no scan has read. With no registry there is
        nothing to ask. `leaving` is the file a rename moves it out of (`check_wcid`)."""
        self._gate_notes = []
        if self.projects is None:
            return True
        w = weenie if weenie is not None else self.weenie
        found = check_wcid(self.projects, w.class_id, w.name or "", target, (), (),
                           class_name=w.class_name or "", leaving=leaving)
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
        found = check_wcid(self.projects, wcid, w.name or "", start, (), (),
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

    def save_row(self):
        """What the Save row (File ▸ Save, Ctrl+S) does: Save. A weenie's tab with the Icon Editor shown
        puts the icon on first (`iconheads.py`)."""
        return self.save_current()

    def save_current(self):
        """Save the open weenie into its own file. The file follows the weenie:
        a WCID changed since the file was opened or last saved, or a Name changed while the file
        had the toolkit's own name for the old one, saves under the new name and the old file
        goes to the bin (`_save_renamed`); nothing is asked. Save as… is how a second weenie is
        made beside the first."""
        if not (self.weenie and self.path):
            return False
        if self._reading_refuses():
            return False
        was = self.dirty or not self._typed
        if not self.commit_header():
            return False
        if not was and not self.dirty:
            return True                       # typed and put back: the file is left as it is
        if not self.dirty and is_placeholder(self.path):
            self.status.setText(PLACEHOLDER_KEPT.format(file=os.path.basename(self.path)))
            return True                       # nothing edited: still a placeholder (module docstring)
        if self._sql_blocks():
            return False
        target = self._renamed_to()
        if target is not None:
            return self._save_renamed(target)
        return self._write()

    def _renamed_to(self):
        """The file Save moves this weenie's file to, or None when it stays where it is. A changed
        WCID always moves it: the file is named for the WCID inside it. A changed Name moves any
        file whose name starts with the weenie's WCID ("00263 Fish.sql", the old unpadded
        "263 Fish.sql", and one still named for a Name the weenie had before: his "12105008 Yoroi
        Sleeves.sql" holding Stonemail Sleeves, which a Name typed to make it follow left behind).
        Only a file that does not start with its WCID is one he named his own way, and keeps its
        name."""
        w, was = self.weenie, self.path
        target = os.path.join(os.path.dirname(was), filename_for(w.class_id, w.name))
        if is_placeholder(was):
            return target                 # a blank placeholder's first save writes its .sql (module docstring)
        if w.class_id != self._saved_wcid:
            return target
        if (w.name or "") == self._saved_name or self._key(target) == self._key(was):
            return None
        if wcid_in_filename(was) == self._saved_wcid:
            return target
        return None

    def _save_renamed(self, target):
        """Save a weenie whose WCID or Name was changed under its new file name: written there,
        its EmoteScript copy carried with it, and the old file moved to the bin. Never over
        another file of the new name: a changed WCID is then not saved (two weenies would share
        the file), a changed Name alone is saved where it is and the line says why."""
        old, new = self._saved_wcid, self.weenie.class_id
        renumbered = new != old
        was = self.path
        same = self._key(target) == self._key(was)
        placeholder = is_placeholder(was)
        if not same and os.path.exists(target):
            if renumbered or placeholder:
                self.status.setText(f"Not saved: {os.path.basename(target)} is already there - "
                                    "File \u25b8 Save weenie as… to choose another name")
                return False
            done = self._write()
            if done:
                self.status.setText(self.status.text() + f": {os.path.basename(target)} is already there")
            return done
        if renumbered and not self.wcid_gate(target, leaving=was):
            return False
        if not same and self._overtaken_refuses(was):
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
        binned = False
        if not same:
            holding.moved(self, was, target)       # another holder of the old file follows it
            self._drop_draft(was)
            if self.bin(was) and not os.path.exists(was):
                self._told(was)
                es_gone = self._es_left(was)
                binned = True
            elif placeholder and self._drop_placeholder(was):
                gone = f"; {os.path.basename(was)} could not be moved to the bin, so it was deleted"
            else:
                gone = (f"; the old file {was} could not be moved to the bin and was kept: "
                        f"both files now hold {new}")
        self._sync_header()
        if placeholder and not os.path.exists(was):
            stubs.moved(was, target)               # the toolkit's record of it: filled in, at its .sql
        plan_said = ""
        if renumbered and hasattr(self.projects, "carry_plan"):
            plan_said = self.projects.carry_plan(target, old, new)     # the project's plan row follows its weenie
        self.status.setText((f"Renumbered {old} → {new}: saved as {os.path.basename(target)}" if renumbered
                             else f"Saved as {os.path.basename(target)}")
                            + (f", {os.path.basename(was)} moved to the bin" if binned else "")
                            + (PLACEHOLDER_SAVED if placeholder and not os.path.exists(was) else "")
                            + self._es_said + es_gone + gone + (f"; {plan_said}" if plan_said else "")
                            + self._gate_text())
        return True

    def _drop_placeholder(self, path):
        """Delete a blank placeholder's file whose `.sql` was just written, when the bin would not take it:
        True when it is gone."""
        try:
            os.remove(path)
        except OSError:
            return False
        self._told(path)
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
        held = backslash.of_weenie(weenie)
        if held:                               # a text no file can hold: Problems lists it too
            return "Not saved: " + ". ".join(held)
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
        holding.wrote(self, path)          # the same file open elsewhere follows it, or asks at its Save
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

    def _overtaken_refuses(self, path):
        """The file at `path` was saved from another tab, or the whole panel, since it was opened
        here: one question naming it, and True when he says not to go over it. Asked before a
        save that renames the file too (`_save_renamed`), which would else move the other's
        save to the bin unasked."""
        over = getattr(self, "_overtaken", None)
        if over and path and over[0] == norm(path):
            if not self.confirm(holding.OVERTAKEN_TITLE, holding.OVERTAKEN.format(
                    file=os.path.basename(path), where=over[1])):
                self.status.setText(f"Not saved: {os.path.basename(path)} was left as it was saved there")
                return True
            return False
        # changed by something else: another program, Git, another panel
        ask = getattr(self, "ask_disk_changed", None)
        if ask is None or getattr(self, "npc", None) is not None or not saveasks.changed(path, self._source):
            return False
        got = ask(path)
        if got == saveasks.OVER:
            self._source = stamp(path)         # answered once for this Save
            return False
        if got == saveasks.RELOAD:
            self._read_again()                 # his answer: the changes here go, the file is read again
            words = saveasks.NOT_SAVED_RELOAD
        else:
            words = saveasks.NOT_SAVED_CHANGED
        self.status.setText(words.format(file=os.path.basename(path)))
        return True

    def _write(self, quiet=False):
        """Write the open weenie to its file; the list's row follows the file. A file saved
        from another tab, or the whole panel, since it was opened here is not gone over
        without one question naming it (`holding.py`)."""
        if self._overtaken_refuses(self.path):
            return False
        why = self._put_file(self.weenie, self.path)
        if why is not None:
            self.status.setText(why)          # the edits stay unsaved, and the draft is kept
            return False
        before = self._saved_name
        self._overtaken = None
        self._drop_draft(self.path)
        self._source = stamp(self.path)
        self._saved_wcid = self.weenie.class_id
        self._saved_name = self.weenie.name or ""
        self.recover.hide()
        self.dirty = False
        self.save.setEnabled(False)
        if not quiet:
            note = (f"  ({counted(self.writer.unrendered, 'comment')} kept as-is)"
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
        if (w.name or "") == before or wcid_in_filename(base) != w.class_id:
            return ""
        return f"  The file keeps its name: {base} (File \u25b8 Save weenie as… to rename it)"

    def suggested_path(self):
        """Where a Save as… should start: this weenie's conventional filename."""
        base = filename_for(self.weenie.class_id, self.weenie.name)
        where = os.path.dirname(self.path) if self.path else ""
        return os.path.join(where, base)

    def save_as(self, path=None, direct=False, answer=None):
        """Save a copy in another file, defaulting to "<WCID> <Name>.sql". With a
        current project (the Project menu's) the copy goes into its Weenies folder
        of the kind picked and takes the project's next free WCID for that kind,
        shown and editable in the same question; the file it came from and the
        weenie as it was are left untouched until the copy is written.

        `direct` is New weenie's (`make_new_weenie`): with a current
        project the file is written straight into its folder for the kind, named
        "<WCID> <Name>.sql", with no file chooser - asked first only when that file
        is already there - and the status names the whole path. With no current
        project the chooser is asked as for "Save as…", which is unchanged.

        `answer` is the New weenie window's (piece 4): (kind, write the label, WCID), the
        Kind question's answer given already, so it is not asked."""
        if self._reading_refuses():
            return False
        if not self.commit_header():
            return False
        if self.weenie is None or self._sql_blocks():
            return False
        made, label, new_id, over, into = [], None, None, False, None
        if path is None:
            start = self.suggested_path()
            into = self._kind_start(self.weenie, renumber=True, answer=answer)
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
        free number for that kind's band; or (None, why not)."""
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            return None, ""
        if not project.ranges:
            return None, f"Project {project.name} has no WCID ranges: the copy keeps this WCID"
        # the sentence says which band or range the number came from, and when the
        # kind's band is full or a range broken (a tester's note 14: "Next free Items
        # WCID in augs" read as a label with its number missing)
        free, hint = self.projects.next_free_said(project.name, set(), kind)
        if unread_folders(self.projects, ()):
            hint += " Not every project folder has been read this session, so it may be taken."
        return free, hint

    def _kind_start(self, weenie, renumber=False, answer=None):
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
        # the question names the project the file goes into - always the current one
        guess, why = projectfolders.kind_of_sql_why(self.writer.write(weenie), weenie.type)
        now = next((str(r.get("value") or "") for r in weenie.tables.get(STRING_TABLE, ())
                    if r.get("type") == TEMPLATE_TYPE), "")
        if answer is not None:
            got = answer                     # the New weenie window answered it (piece 4)
        elif renumber:
            # a copy of ACE's own may keep ACE's WCID, by a tick box off by default
            stock = (self.stock["wcid"], self.stock["name"]) \
                if self.stock is not None and not self.stock.get("template") else None
            got = self.ask_kind(guess, now, wcid_for=lambda k: self._next_for_kind(k),
                                keep=weenie.class_id, stock=stock, project=into_name, why=why)
        else:
            got = self.ask_kind(guess, now, project=into_name, why=why)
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
        self.recover.hide()
        self.dirty = False
        self.save.setEnabled(False)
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
