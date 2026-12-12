"""What the Appearance editor hands over: a look applied to the weenie open (a template's
New weenie… is the window's New weenie window since step 14: `core.handoff.send_new_weenie`).

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os

from .common import _name


class Looks:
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
            # the file the Appearance editor wrote goes with this step: Undo puts the old one back
            # (`Undoing._record` takes it, the first step made after)
            self._file_effect = written.get("file")
            self._fill_tabs()
            self._touch()
        if written.get("cloth") is not None:
            self._looks_read_again()
        # what the Appearance editor learned by asking about the server before it sent
        # the look; the returned text stays the plain account, the line says this too
        server = self._server_said(look.get("on_server"))
        self.status.setText(said + server)
        self.status.setToolTip(tip + server if tip else "")
        return said

    def _looks_read_again(self):
        """A ClothingBase file was written for this weenie: its 3D views (the Look tab's, a tab's
        Inspector) draw it again, also when its id is the one they show already (`LookView.read_again`)."""
        for view in (getattr(self, "look", None), getattr(self, "preview", None)):
            if view is not None and hasattr(view, "read_again"):
                view.read_again()

    @staticmethod
    def _server_said(on_server):
        """Where the look's ClothingBase stands on the server, in a few words
        (the Appearance editor's `on_server`): nothing when it is not known."""
        return {True: "; its ClothingBase is on the server",
                False: "; its ClothingBase is not on the server yet",
                "differs": "; the server has an older copy of its ClothingBase"}.get(on_server, "")

    def _read_only_said(self):
        said = (f"{self._whose()} {self.stock['name']} is open read-only: "
                "nothing was set. File \u25b8 Save weenie as…, on the Weenie panel, makes a copy to change")
        self.status.setText(said)
        return said
