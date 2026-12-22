"""EmoteScript files: Explorer ▸ EmoteScript files (`es_folder`), a file a tab (`open_es`), and
+ New ▸ EmoteScript file… (`new_es_file`, `_light_new_es`); with them Outdoor spawns and Spells
(`open_server`) and an Explorer row's right-click rows (`explorer_rows`).

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
import os

from core import fileact
from core import esfiles as ES

from .framewords import (NEW_ES_TIP, NEW_ES_NO_PROJECT, NEW_ES_NO_FOLDER, ES_NOT_MADE, ES_MADE,
                         ES_MADE_FOLDER, ES_NOT_WRITTEN)


def _rows_of(source):
    """An Explorer part's rows as listed now, or None (reading, or a part that will not answer)."""
    try:
        return source.rows()
    except Exception:          # noqa: BLE001
        return None


class FrameEs:
    """EmoteScript files: the frame's part."""

    # ---- EmoteScript files: the Explorer's, a tab each, + New's row (piece 6) ----------------
    def _light_new_es(self):
        """+ New ▸ EmoteScript file… lit with a current project that has a folder, else greyed
        saying why."""
        act = getattr(self, "_new_es_row", None)
        if act is None:
            return
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None else None
        why = NEW_ES_NO_PROJECT if p is None else ("" if p.folders else NEW_ES_NO_FOLDER)
        act.setEnabled(not why)
        act.setToolTip(why or NEW_ES_TIP)

    def _new_es_heard(self, _what):
        self._light_new_es()

    def open_es(self, path):
        """An EmoteScript file's tab shown, opened first when it is not open (`core/estab.py`).
        Its id, or None with the line saying why."""
        path = os.path.normpath(path)
        tid = self.find_item_tab(ES.OWNER, path)
        if tid is not None:
            self.show_tab(tid)
            return tid
        return self._open_es(path)

    def _open_es(self, path, library=None):
        """A new EmoteScript file's tab; `library` (whose, item) holds it read-only (the Library's)."""
        from core.estab import EsTab
        self._part_count += 1
        tid = f"{ES.OWNER}:{self._part_count}"
        unsaved = self.services.get("unsaved")
        start = unsaved.mark() if unsaved is not None else 0
        folder = self.es_folder
        actions = {"new": lambda _p: self.open_new_tab(),
                   "duplicate": lambda p: folder.duplicate(p, self),
                   "rename": lambda p: folder.rename(p, self),
                   "delete": lambda p: folder.delete(p, self),
                   "wrote": lambda _p: folder.touched()}
        w = EsTab(self.services, path, tid, lambda p: self.open_item(ES.OWNER, p), actions, library)
        if w.refused:
            self._drop_part_widget(w)
            self.say(w.refused)
            return None
        if unsaved is not None:
            self._unsaved_marks[tid] = range(start, unsaved.mark())
        self.part_tabs[tid] = (ES.OWNER, w)
        self._pages[tid] = self.stack.addWidget(w)
        self.show_tab(tid)
        return tid

    def open_server(self, owner, path, base=None):
        """An outdoor spawns or spell file's read-only tab (`core/server/servertabs.py`, step 13), a project's
        file or Base ACE's by `base`, shown, opened first when it is not open. Its id, or None with the
        line saying why."""
        path = os.path.normpath(path) if path else ""
        tid = self.find_item_tab(owner, path) if path else self.find_base_tab(owner, base)
        if tid is not None:
            self.show_tab(tid)
            return tid
        from core.server import servertabs
        self._part_count += 1
        tid = f"{owner}:{self._part_count}"
        w = servertabs.build(owner, self.services, path, tid, lambda p, o=owner: self.open_item(o, p), base)
        if w.refused:
            self._drop_part_widget(w)
            self.say(w.refused)
            return None
        w.weenie_opener, w.item_opener = self._open_weenie_tab, self.open_item
        self.part_tabs[tid] = (owner, w)
        self._pages[tid] = self.stack.addWidget(w)
        self.show_tab(tid)
        return tid

    def _ask_new_es(self, folder):
        return ES.ask_name(self, folder)

    def new_es_file(self):
        """+ New ▸ EmoteScript file…: a name asked in the small window, an empty file written
        into the current project's ES folder (made when missing), opened as a tab. Its tab id,
        or None with the line saying why."""
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None else None
        if p is None or not p.folders:
            self.say(NEW_ES_NO_PROJECT if p is None else NEW_ES_NO_FOLDER)
            return None
        from core import projectfolders as PF
        folder = PF.folder_for(p, PF.ES)
        if not folder:
            self.say(NEW_ES_NO_FOLDER)
            return None
        ask = getattr(self, "ask_new_es", None) or self._ask_new_es    # a suite answers for him
        typed = ask(folder)
        if not typed:
            self.say(ES_NOT_MADE)
            return None
        name, why = ES.check_name(typed, folder)
        if why:
            self.say(ES_NOT_WRITTEN.format(file=name or typed, why=why))
            return None
        made = not os.path.isdir(folder)
        path = os.path.join(folder, name)
        try:
            PF.make_folder(folder)
            from core.estab import write_text
            write_text(path, "", exclusive=True)
        except OSError as exc:
            self.say(ES_NOT_WRITTEN.format(file=name, why=getattr(exc, "strerror", None) or exc))
            return None
        self.es_folder.touched()
        tid = self.open_es(path)
        self.say(ES_MADE.format(file=name, folder=folder, made=ES_MADE_FOLDER if made else ""))
        return tid

    def explorer_note(self, owner, title):
        """The line under an empty Explorer folder double-clicked: what its part offers there (`note_double(host)`;
        Landblocks asks which landblock to open, 5c). What it did: its tab's id, or None."""
        source = next((src for o, t, src in self.explorer.parts if o == owner and t == title), None)
        fn = getattr(source, "note_double", None)
        return fn(self) if fn is not None else None

    def explorer_rows(self, owner, path, wcid=None):
        """A right click on a weenie in the Explorer: what the author's part offers
        (`menu_rows(path, host)`: for the weenies, Open, Duplicate, Rename\u2026, Delete and
        History on GitHub\u2026, his "C", Dec 1), else History on GitHub\u2026 alone. On a line
        under a row (`wcid`, a generator's spawn), what the part offers for it (`line_rows`), else nothing."""
        mine = [src for o, _t, src in self.explorer.parts if o == owner]
        if wcid is not None:          # a line under a row: the folder that offers `line_rows` (Scripted fights)
            source = next((src for src in mine if hasattr(src, "line_rows")), None)
            return source.line_rows(wcid, self) if source is not None else []
        # a panel with two folders (Encounters): the one listing that path
        source = next((src for src in mine if any(r[3] == path for r in (_rows_of(src) or ()))), None) \
            or (mine[0] if mine else None)
        more = getattr(source, "menu_rows", None)
        if more is not None:
            rows = list(more(path, self))
        else:
            act = self.history_row(path)
            rows = [act] if act is not None else []
        # after the part's own rows, the project's: Mark as
        # reference or Unmark, Show in folder, History on GitHub\u2026 - each only where it applies
        mine = fileact.project_rows(self.services, path, self.say, rows)
        return rows + ([None] + mine if mine and rows else mine)
