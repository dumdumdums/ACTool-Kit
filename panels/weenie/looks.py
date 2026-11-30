"""What the Appearance editor hands over: a look applied to the weenie open, or a
new weenie made from a look, and the next free WCID it is offered.

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import copy
import os

from core import baseace, emotefiles, projectfolders
from core.pathsay import said as path_said
from core.projects import shown as kind_shown, unread_folders
from core.weenie.identity import filename_for, suggest_class_name, trim_name
from core.weenie.sqlread import SqlParseError, parse, parse_file

from .common import PCAP_KIND, STRING_TABLE, TEMPLATE_TYPE, _name


class Looks:
    def new_from_look(self, look):
        """Make a new weenie with a clothing template's look: a copy of the
        weenie the template came from, if the folder open here has it, else of
        the weenie open now - under a WCID and name he gives, with the
        template's properties set, and opened. With a current project the file is
        written straight into its folder for the kind he picks, "<WCID> <Name>.sql",
        with no file chooser, asked first only when that file is already
        there, and the status names the whole path; with none, saved where he chooses -
        offered beside the file it was copied from. Says what it did."""
        def no(why):
            self.status.setText(why)
            return why
        what = f'"{look.get("name") or "the template"}"'
        wcid = look.get("wcid") or 0
        source = next((p for p, w, _n in self._rows if w == wcid), None) if wcid else None
        if source is not None:
            try:
                base = parse_file(source)
            except (SqlParseError, OSError, UnicodeDecodeError) as exc:
                return no(f"{os.path.basename(source)}: {exc}")
        elif wcid and self._library_weenie(wcid) is not None:
            base = self._library_weenie(wcid)       # the built-in Base ACE library has it
        elif self.weenie is not None:
            base = copy.deepcopy(self.weenie)
        elif wcid:
            return no(f"{what} came from weenie {wcid}, and neither a folder open here nor the "
                      f"built-in Base ACE library has weenie {wcid}: open the folder it is in, "
                      "or the weenie to base the new one on")
        else:
            return no("Open the weenie to base the new one on first")
        based = f"{base.class_id} {base.name}".strip()
        copied = source or self.path
        where = os.path.dirname(copied) if copied else (self.folder or "")
        about = f"A new weenie with the look of {what}, copied from {based}"
        free, hint = self._new_wcid_offer(base, where)
        if free is not None:
            got = self.ask_new(about, base.name or "", wcid=free, hint=hint)
        elif hint:
            got = self.ask_new(about, base.name or "", hint=hint)
        else:
            got = self.ask_new(about, base.name or "")
        if got is None:
            return no("No weenie made")
        new_id, name = got
        name = trim_name(name)
        if not isinstance(new_id, int) or new_id <= 0:
            return no("A WCID has to be a positive whole number")
        if not name:
            return no("The new weenie needs a name")
        taken = next((n for _p, w, n in self._rows if w == new_id), None)
        if taken is not None or new_id == base.class_id:
            return no(f"WCID {new_id} is already {taken or base.name} in this folder")
        base.retarget(new_id)
        base.set_name(name)
        base.class_name = suggest_class_name("", new_id, name)
        for table, ty, value in look.get("rows") or ():
            self._set_property(table, ty, value, base)
        # beside the file it was copied from, not at the top of the folder open - or,
        # with a current project, in its Weenies folder of the kind he picks
        start = os.path.join(where, filename_for(new_id, name))
        into = self._kind_start(base)
        if into is False:
            return no("No weenie made")
        made, label = [], None
        if into:
            start, made, label, _n = into
            if not self._may_write_over(start):
                projectfolders.unmake(made)
                return no("No weenie made: " + self.status.text().removeprefix("Not saved: "))
            path = start
        else:
            path = self.ask_save(start)
        if not path:
            projectfolders.unmake(made)
            return no("No weenie made")
        path = os.path.normpath(path)
        if label:
            self._set_property(STRING_TABLE, TEMPLATE_TYPE, label, base)
        # what is asked about is the new weenie, not the one open
        if not self.wcid_gate(path, base):
            return no("No weenie made: " + self.status.text().removeprefix("Not saved: "))
        try:
            text = self.writer.write(base)
            emotefiles.write_pair(path, text, getattr(base, "newline", "\n") or "\n", base.emotes,
                                  bin=self.bin, body=self._es_body(base))
        except Exception as exc:          # as save_current: said, never a modal
            projectfolders.unmake(made)
            return no(f"The new weenie was not written - {type(exc).__name__}: {exc}")
        projectfolders.unmake(made)          # only a folder left empty: one written into stays
        self._put_row(path, new_id, name)
        self._told(path)
        if not self.open_file(path):
            return self.status.text()
        said = (f"Made {new_id} {name} ({base.class_name}) from {based} with the look of {what}: "
                f"{path_said(path) if into else os.path.basename(path)}{self._gate_text()}")
        self.status.setText(said)
        return said

    def _library_weenie(self, wcid):
        """ACE's own weenie `wcid` read from the built-in Base ACE library, parsed, or None
        when the library is not there or has no such weenie or cannot read it. The text comes
        the way `open_stock` gets it."""
        lib = baseace.library()
        if lib is None:
            return None
        kind = "weenies" if lib.has("weenies", wcid) else PCAP_KIND
        where = baseace.lib_path(lib, kind, wcid)
        if where is None:
            return None
        try:
            text, newline = where.read_text()
            weenie = parse(text, str(where))
        except (SqlParseError, OSError, UnicodeDecodeError):
            return None
        weenie.newline = newline
        return weenie

    def _new_wcid_offer(self, base, where):
        """(WCID or None, words) for the question of a new weenie made from `base`: with a
        current project, its next free WCID for the new weenie's kind, wherever the base came
        from; with none, the next free of the project the folder `where` belongs to, if it
        belongs to one, else no number and why."""
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            free, hint = self.next_free_for(where)
            if free is not None:
                return free, hint
            return None, ("No number is offered because no project is current: pick one in the "
                          "Project menu to be offered its next free WCID.")
        kind = projectfolders.kind_of_sql(self.writer.write(base), base.type)
        free, hint = self._next_for_kind(kind)
        if free is None:
            if not project.ranges:
                return None, f"No number is offered: project {project.name} has no WCID ranges."
            return None, f"No number is offered: project {project.name}'s ranges are full for {kind_shown(kind)}."
        return free, f"{free} is the next free {kind_shown(kind)} WCID in {project.name}" + hint.removeprefix(
            f"Next free {kind_shown(kind)} WCID in {project.name}")

    def next_free_for(self, folder):
        """(WCID, "next free in <project>") for a new weenie going into `folder`,
        when that folder belongs to a project with ranges and one has room; else
        (None, ""). Skips what the registry has scanned and also every WCID in the
        open list, which no scan may have read; says so when a project's folder is still unread."""
        if self.projects is None or not folder:
            return None, ""
        project, _f = self.projects.project_of(folder)
        if project is None or not project.ranges:
            return None, ""
        free = self.projects.next_free(project.name, {r[1] for r in self._rows})
        if free is None:
            return None, ""
        hint = f"next free in {project.name}"
        if unread_folders(self.projects, self.folders):
            hint += " - not every project folder has been read this session"
        return free, hint

    def apply_look(self, look):
        """Put a clothing template's look on the open weenie: the properties
        it names, each set to its value, and no other touched. Says what it
        did. Not saved - the same as any other edit here."""
        if self._open_job is not None:
            return self._reading_said()
        if self.weenie is None:
            self.status.setText("Open a weenie first")
            return "Open a weenie first"
        if self.stock is not None:
            return self._read_only_said()
        done = [_name(table, ty) for table, ty, value in look.get("rows") or ()
                if self._set_property(table, ty, value)]
        who = f"{self.weenie.class_id} {self.weenie.name}".strip()
        source = look.get("source")      # a panel's own name (not a look's): said unquoted, as where it came from
        what = f'"{look.get("name") or "the template"}"' if not source else source
        said = (f"{who} already has the look of {what}" if not source
                else f"{who} already has the look shown in {source}")
        tip = ""
        written = look.get("written") or {}
        if written.get("cloth") is not None and not done:
            # a ClothingBase file was rewritten for this weenie, which already points
            # at it: say what was written and where, not that nothing happened
            folder = str(written.get("folder") or "")
            shown = os.path.basename(folder.rstrip("/\\")) or folder
            said = (f"ClothingBase 0x{int(written['cloth']):08X} updated in {shown}; "
                    f"{who} already points at it")
            tip = said.replace(f" in {shown};", f" in {folder};")
        if done:
            said = f"Set {', '.join(done)} on {who} from {what} - not saved"
            self._fill_tabs()
            self._touch()
        # what the Appearance editor learned by asking about the server before it sent
        # the look; the returned text stays the plain account, the line says this too
        server = self._server_said(look.get("on_server"))
        self.status.setText(said + server)
        self.status.setToolTip(tip + server if tip else "")
        return said

    @staticmethod
    def _server_said(on_server):
        """Where the look's ClothingBase stands on the server, in a few words
        (the Appearance editor's `_server_fact`): nothing when it is not known."""
        return {True: "; its ClothingBase is on the server",
                False: "; its ClothingBase is not on the server yet",
                "differs": "; the server has an older copy of its ClothingBase"}.get(on_server, "")

    def _read_only_said(self):
        said = (f"{self._whose()} {self.stock['name']} is open read-only: "
                "nothing was set. File \u25b8 Save weenie as…, on the Weenie panel, makes a copy to change")
        self.status.setText(said)
        return said
