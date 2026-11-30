"""The list of weenies: which library is shown (the drop-down, a project's files,
Base ACE's, the templates), the line over it, the search, a row picked, a folder
read again elsewhere, "New weenie…" over it, and folders read on the panel's worker
(`_IndexWorker`, `_FoldersWorker`) without freezing the window.

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import json
import os

from PySide6.QtCore import QObject, QThread, Qt, Signal
from PySide6.QtWidgets import QComboBox

from core import baseace, places as places_mod, settings
from core.pathsay import said as path_said
from core.projects import norm, ranges_text
from core.weenie.index import Cache, cache_path_for, index_folder, names_said
from core.search import Haystack
from core.fileact import DISCARD

from .common import (CURRENT_MARK, FOLDER_ALTERNATIVE, K, LIBRARY_LABEL, NEW_WEENIE,
                     NOTHING_NO_FOLDERS, NOTHING_NO_PROJECT, NOTHING_PROJECT, NO_FOLDERS, NO_WEENIES,
                     PCAP_KIND, PCAP_MARK, PICK, PICK_ORDINARY, PROJECT_VIEWS, STOCK, TEMPLATES_VIEW,
                     THIS_LIST, _file_label, _shown_name)


class _IndexWorker(QObject):
    """Indexes a folder off the GUI thread.

    Touches no widgets: it emits plain tuples, which cross to the GUI thread as a
    queued connection. That is the whole reason this is a worker object moved onto a
    QThread rather than a QThread subclass with the work in `run`.
    """
    batch = Signal(list, int, int)
    finished = Signal(list, int, bool)

    def __init__(self, folder, recursive, cache):
        super().__init__()
        self.folder, self.recursive, self.cache = folder, recursive, cache
        self._stop = False
        self.unread = []                  # the files that gave no weenie, read once finished

    def stop(self):
        self._stop = True

    def run(self):
        try:
            rows, total = index_folder(
                self.folder, self.recursive, self.cache,
                on_batch=lambda r, d, t: self.batch.emit(list(r), d, t),
                should_stop=lambda: self._stop, unread=self.unread)
        except Exception:
            rows, total = [], 0
        self.finished.emit(rows, total, self.recursive)


class _FoldersWorker(QObject):
    """Indexes several folders, one after the other, off the GUI thread.

    The same `index_folder` and the same per-folder cache as `_IndexWorker`:
    only the loop is new. A file under two of the folders is listed once.
    Progress counts run on across folders.
    """
    batch = Signal(list, int, int)
    finished = Signal(list, int, bool)

    def __init__(self, folders):
        super().__init__()
        self.folders = folders          # [(folder, Cache)]
        self._stop = False
        self.unread = []                # the files that gave no weenie, read once finished

    def stop(self):
        self._stop = True

    def run(self):
        rows, total = [], 0
        shown, kept = set(), set()      # paths already sent as a batch, already in the result

        def fresh(batch):
            out = []
            for r in batch:
                k = norm(r[0])
                if k not in shown:
                    shown.add(k)
                    out.append(r)
            return out
        try:
            for folder, cache in self.folders:
                if self._stop:
                    break
                base = total
                got, n = index_folder(
                    folder, True, cache,
                    on_batch=lambda r, d, t, base=base: self.batch.emit(fresh(r), base + d, base + t),
                    should_stop=lambda: self._stop, unread=self.unread)
                for r in got:
                    k = norm(r[0])
                    if k not in kept:
                        kept.add(k)
                        rows.append(r)
                total += n
        except Exception:
            rows, total = [], 0
        self.finished.emit(rows, total, True)


class Listing:
    # ---- finding -------------------------------------------------------------
    def _place_changed(self, key):
        """The Folders menu's weenie folder changed: list it, as "Open folder…" did,
        in place of a project's folders or another folder."""
        if key != places_mod.WEENIES:
            return
        folder = self.places.get(places_mod.WEENIES)
        if folder and os.path.isdir(folder):
            self.load_folder_async(folder)
            return
        if self.scope is None and self.folder is not None:
            # the folder listed was the one forgotten: it is no longer listed, so
            # the list and the line over it say so (a weenie open stays open)
            self.stop_indexing()
            self._holding, self._stale = False, None
            self._set_scope(None, [])
            self._rows = [r for r in self._rows if self.path and self._key(r[0]) == self._key(self.path)]
            self._apply_filter(self.filter.text())
        self._say_listed()
        self.status.setText("No weenie folder: " + places_mod.hint(places_mod.WEENIES) + ".")

    def _open_start(self):
        """Where "Open file…" starts: the folder the last file came from, kept for the session and
        in the settings; the weenie folder when that has gone or none was opened yet."""
        for d in (self._open_dir, settings.load_value(K + "open.folder")):
            if isinstance(d, str) and d and os.path.isdir(d):
                return d
        return self.folder or ""

    def choose_file(self):
        p = self.ask_open(self._open_start())
        if p:
            self._open_dir = os.path.dirname(os.path.abspath(p))
            settings.save_value(K + "open.folder", self._open_dir)
            self.read_single(p)

    def _cache(self, folder):
        return Cache(cache_path_for(folder, settings.cache_dir("folder-index")))

    def load_folder(self, folder, recursive=True, use_cache=True):
        """Index a folder, walking subfolders by default. Returns (found, skipped).

        Reads only each file's identity rather than parsing it: parsing 20,773
        weenies to fill a two-column list costs 66 seconds, and indexing them costs
        about one. Opening a weenie still parses it properly.
        """
        self._set_scope(None, [folder])
        cache = self._cache(folder) if use_cache else None
        unread = []
        rows, total = index_folder(folder, recursive, cache, unread=unread)
        self._rows = rows
        self._apply_filter(self.filter.text())
        self.status.setText(self._index_summary(len(rows), total, recursive, unread))
        return len(rows), total - len(rows)

    def _index_summary(self, found, total, recursive, unread=()):
        sub = ", including subfolders" if recursive else ""
        return f"{found} weenie(s){sub}" + self._skipped_said(total - found, unread)

    @staticmethod
    def _skipped_said(skipped, unread):
        """", 2 file(s) skipped: A.sql, B.sql" - which files, not only how many."""
        skipped = len(unread) if unread else skipped        # the names and the count are one list
        return f", {skipped} file(s) skipped{names_said(unread)}" if skipped else ""

    # ---- indexing without freezing the window --------------------------------
    def load_folder_async(self, folder, recursive=True, on_finished=None):
        """Index in a worker thread, filling the list as results arrive.

        The scan is pure Python and touches no widgets; rows cross to the GUI thread
        as a queued signal. Startup uses this, because reopening the last folder in
        the constructor is what made a large folder look like a hung application.
        """
        before = self._reading_state()
        self.stop_indexing()
        self._set_scope(None, [folder])
        self._indexing = True
        self._begin_read(*before)

        worker = _IndexWorker(folder, recursive, self._cache(folder))
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.batch.connect(self._index_batch)
        worker.finished.connect(self._index_done)
        worker.finished.connect(thread.quit)
        # No `deleteLater` on the worker: Python owns it and frees it when
        # `stop_indexing` lets go; a second delete from the worker's thread
        # crashed the process when a folder was opened right after another
        # (a segfault in about 1 run in 8 of the suite that does it).
        self._worker, self._thread = worker, thread
        self._on_indexed = on_finished
        self.status.setText(f"Reading {os.path.basename(folder) or folder}…")
        thread.start()
        return thread

    def _scope_noun(self):
        """What the list is of, in a few words: "folder X", "project P", or None."""
        if self.scope is not None:
            return f"project {self.scope}"
        if self.folder is not None:
            more = f" and {len(self.folders) - 1} more" if len(self.folders) > 1 else ""
            return f"folder {os.path.basename(os.path.normpath(self.folder)) or self.folder}{more}"
        return None

    def _reading_state(self):
        """What the list is of, taken before a read starts: (whether it already holds
        rows kept from before a read that is still going, what they are of, the folders)."""
        return self._holding, self._stale or self._scope_noun(), [norm(f) for f in self.folders]

    def _begin_read(self, held, was, folders):
        """A read starts. What is listed stays listed - searchable, its
        rows opening their files - and the read's rows are swapped in once, when it
        ends (`_index_done`). Only where nothing is listed does the list fill as the
        batches arrive, as it always did. A folder that is not the one listed is said
        so on the line over the list."""
        self._holding = bool(self._rows)
        if not self._holding:
            self._stale = None
            if self._which() != "base":     # the library's rows are not this read's to clear
                self._fill_files([])
        elif held:
            pass                            # a read replaced a read: the rows are still the first's
        else:
            self._stale = was if was and folders != [norm(f) for f in self.folders] else None
        self._say_listed()

    def _set_scope(self, name, folders):
        """Say what the list is made of: one folder (`name` None), or a project's
        folders. The single folder's settings key is the one that always was;
        a project's has its own, and opening a single folder forgets it."""
        self.scope = name
        self.folders = list(folders)
        self.folder = folders[0] if folders else None
        self._scope_note = ""
        if name is None:
            settings.save_value(K + "project", "")
        else:
            settings.save_value(K + "project", json.dumps({"name": name, "folders": list(folders)}))
        self._say_listed()

    def _say_listed(self):
        """The line over the list says what it holds: a project's folders, a
        folder, files opened one at a time, or nothing and how to open something;
        and, with a project picked, whose files are shown."""
        if self.scope is not None:
            count = f"{len(self.folders)} folder{'s' if len(self.folders) != 1 else ''}"
            project = self.projects.registry.find(self.scope) if self.projects is not None else None
            text = (f"Project {self.scope}: {count}"
                    + (f"; WCID ranges {ranges_text(project)}" if project is not None else ""))
            tip = "\n".join(self.folders)
        elif self.folder is not None:
            text = f"Folder {os.path.basename(os.path.normpath(self.folder)) or self.folder}"
            if len(self.folders) > 1:
                text += f" and {len(self.folders) - 1} more"
            tip = "\n".join(self.folders)
        elif self._rows:
            text = "Files opened one at a time; no folder listed"
            tip = "Set Folders ▸ Weenie folder to list a folder"
        else:
            text, tip = self._nothing_open()
        view = self._view_project()
        if self._which() == "project":
            if view is None:
                text += " · no project picked: showing everything"
            elif not view.folders:
                text = tip = NO_FOLDERS.format(view.name)
            elif not self._in_view(list(self._rows)) and not self._indexing:
                text = tip = NO_WEENIES.format(view.name) + (
                    f"; File \u25b8 {NEW_WEENIE} starts the first" if view is self._current_project() else "") \
                    + ". Files put there outside the toolkit show after Reload from disk (F5) in the Project panel"
            else:
                text += f" · showing project {view.name}'s files"
        elif self._which() == "templates":
            text = ("Templates: the weenies in your templates folder. Open one to look, File \u25b8 " + NEW_WEENIE +
                    " copies it into the current project")
            tip = text
        elif self._which() == "base":
            lib = baseace.library()
            if lib is None:
                text = tip = "Base ACE: " + baseace.library_said()
            else:
                rows = self._stock_rows()
                pcap = sum(1 for r in rows if r[2].endswith(PCAP_MARK))
                text = f"Base ACE library: {len(rows):,} weenies"
                tip = (f"{len(rows) - pcap:,} weenies, ACE's own, "
                       + (f"and {pcap:,} from PCAP data alone (marked{PCAP_MARK.rstrip()}: in no stock "
                          "server's database), " if pcap else "")
                       + f"opened read-only - {lib.said()}")
        if self._holding and self._stale and self._indexing and self._which() == "all":
            text = f"Still showing {self._stale}: reading {self._scope_noun()}…"
            tip = tip + "\n" + text
        if self._lost and self._which() == "all":
            text += " · " + self._lost         # said once: until the next change of the pick or the projects
            tip = tip + "\n" + self._lost
        self.shown.setText(text)
        self.shown.setToolTip(tip)
        self._say_library()

    def _current_project(self):
        """The Project menu's project, or None (also with no Project service)."""
        getter = getattr(self.projects, "current_project", None)
        return getter() if getter is not None else None

    def _nothing_open(self):
        """The line over the list when nothing is listed and no folder is set, and
        its tooltip. Names the project where there is a current one; with none, the Project menu first."""
        project = self._current_project()
        if project is None:
            return NOTHING_NO_PROJECT, NOTHING_NO_PROJECT + " " + FOLDER_ALTERNATIVE
        if not project.folders:
            text = NOTHING_NO_FOLDERS.format(project.name)
            return text, text
        text = NOTHING_PROJECT.format(name=project.name, entry=f"Project: {project.name}{CURRENT_MARK}",
                                      label=LIBRARY_LABEL[:-1], new=NEW_WEENIE)
        return text, text

    def _say_library(self):
        """The words beside the drop-down; cut short where the row is short (a long
        project name widens nothing), the whole of it the tooltip."""
        said = self._library_said()
        self.library_now.setText(said)
        self.library_now.setToolTip(said)

    def _library_said(self):
        """Which library the list shows, in a word or two, for beside the drop-down:
        the project's own name where there is one."""
        which, view = self._which(), self._view_project()
        if which == "project":
            return THIS_LIST + (f"project {view.name}" if view is not None else "no project") + self._of_said(which)
        if which == "templates":
            return THIS_LIST + "your templates" + self._of_said(which)
        if which == "base":
            return THIS_LIST + "ACE's own, read only" + self._of_said(which)
        return THIS_LIST + self._all_noun() + self._of_said(which, always=True)

    def _all_noun(self):
        """"the weenie folder" when every row of "Everything open" is a file of the
        Folders menu's Weenie folder, and that folder alone is listed; else "everything
        open"."""
        weenies = self.places.get(places_mod.WEENIES)
        if self.scope is not None or len(self.folders) != 1 or not isinstance(weenies, str) or not weenies \
                or self._key(self.folders[0]) != self._key(weenies):
            return "everything open"
        head = self._key(weenies).rstrip(os.sep) + os.sep
        if all(self._key(r[0]).startswith(head) for r in self._rows):
            return "the weenie folder"
        return "everything open"

    def _of_said(self, which, always=False):
        """", N listed" - or, with a search narrowing the list, ", N of M listed" (M what
        the library lists without it) - for the bold line. Only the list of everything
        open always counts; another library says it when a search is on."""
        searching = bool((self.filter.text() or "").strip())
        if not searching and not always:
            return ""
        if which == "base":
            total = len(self._stock_rows())
        elif which == "all":
            total = len(self._rows)
        else:
            total = len(self._in_view(self._rows))
        n = len(self._shown) if searching else total
        return f", {n:,} of {total:,} listed" if searching and n != total else f", {total:,} listed"

    # ---- a new weenie, from one that exists ----------------------------------------
    def make_new_weenie(self):
        """"Make New Weenie" under the list and "Edit New" beside a read-only banner:
        a new weenie that starts as a copy of the one open - Save as…'s own path, so
        into the current project under its next free WCID. Says what it did."""
        self.pick_hint.hide()            # the flow is done: its hint goes
        self._new_flow = False
        if self.weenie is None:
            self.status.setText("Open the weenie to start from first: pick one in the list")
            return self.status.text()
        self.save_as(direct=True)
        self._show_current_project()
        return self.status.text()

    def _show_current_project(self):
        """The list turns to the current project when a copy was just made into it, so the
        new file is in sight; Base ACE or the templates, where it was picked from, are left."""
        if self.weenie is None or self._which() not in ("base", "templates") or self.stock is not None:
            return
        cur = self.projects.current() if hasattr(self.projects, "current") else None
        want = self.view_pick.findData(PICK + cur) if cur else -1
        if want >= 0 and self.path:
            self.view_pick.setCurrentIndex(want)

    def keyPressEvent(self, event):
        """Escape that nothing inside took (the search box passes it on) leaves New
        weenie…: its hint over the list goes."""
        if event.key() == Qt.Key_Escape and not self.pick_hint.isHidden():
            self.pick_hint.hide()
            self._new_flow = False
            event.accept()
            return
        super().keyPressEvent(event)

    def new_weenie(self):
        """"New weenie…": a new weenie is always a copy of one that exists, so the
        list is turned to somewhere to pick one - the templates where there are any,
        else ACE's own library - and the line says what to do next. The open weenie is
        never the thing copied: a new weenie starts from what is picked. Pressed again
        with a read-only weenie (one picked from there) open, it makes the copy."""
        if self._new_flow and self.stock is not None and self.weenie is not None:
            return self.make_new_weenie()
        has_templates = bool(self.projects is not None and getattr(self.projects, "template_items", None)
                             and self.projects.template_items())
        want = "templates" if has_templates else "base"
        self.view_pick.setCurrentIndex(self.view_pick.findData(want))
        self.filter.setFocus()
        self._new_flow = True
        said = (f"A new weenie starts as a copy: pick one in the list ("
                + ("your templates" if has_templates else "ACE's own library")
                + f"; \"{LIBRARY_LABEL[:-1]}\" changes where from), then File \u25b8 {NEW_WEENIE} again")
        self.status.setText(said)
        self.pick_hint.setText(said)
        self.pick_hint.setToolTip(said)
        self.pick_hint.show()
        return said

    # ---- which rows are shown --------------------------------------------------
    def _which(self):
        """The drop-down's pick as one of "all", "project" (one project's files, any
        project: `self._picked`), "base" or "templates"."""
        data = self.view_pick.currentData()
        return "project" if isinstance(data, str) and data.startswith(PICK) else data

    def _registered(self):
        """The registry's projects, in its own order; [] without the Project panel's service."""
        registry = getattr(self.projects, "registry", None)
        return list(registry.projects) if registry is not None else []

    def _fill_picks(self):
        """Build the drop-down's entries: "Everything open", then every project in the
        registry's order as "Project: <name>" ("Project: <name> (current)" for the
        Project menu's), then "Base ACE (library)" and the templates. The pick is kept
        (a renamed project stays the one picked, as it is the same Project); one
        deleted falls back to "Everything open" and `_lost` says so once. The first
        time, the pick is the remembered one: a name, or the old "project" (the
        current project's entry if there is one, else Everything open); with nothing
        remembered, Base ACE (library); a remembered project that no longer exists,
        Everything open."""
        projects = self._registered()
        if self._seen_names is None:
            self._seen_names = {p.name for p in projects}
            self._seen_current = self.projects.current() if hasattr(self.projects, "current") else None
        current = self.projects.current() if hasattr(self.projects, "current") else None
        cur = next((p for p in projects if p.name == current), None)
        first = self._remember is not None or self.view_pick.count() == 0
        if first:
            got, self._remember = self._remember, None
            if got == "project":
                got = PICK + current if current else "all"
            if isinstance(got, str) and got.startswith(PICK):
                want = next((p for p in projects if p.name == got[len(PICK):]), "all")
            else:
                # his: a fresh install, with nothing remembered, opens on
                # Base ACE (library); a remembered pick is honoured
                want = got if got in ("all", "base", "templates") else "base"
            self._lost = ""
        else:
            want, self._lost = self._which(), ""
            if want not in ("all", "project", "base", "templates"):
                want = "all"
            if want == "project":
                # his: the entry for the current project follows the Project
                # menu. The project picked is the one that was current: it is now the
                # new current project's (with none now, it stays as it was, an
                # ordinary entry); a project picked by hand that is not current stays.
                if cur is not None and self._cur_proj is not None and self._picked is self._cur_proj:
                    want = cur
                else:
                    want = next((p for p in projects if p is self._picked), "all")
                    if want == "all":
                        self._lost = f"project {self._picked.name} was deleted: showing everything open"
        blocked = self.view_pick.blockSignals(True)
        try:
            self.view_pick.clear()
            self.view_pick.addItem("Everything open", "all")
            for p in projects:
                self.view_pick.addItem(f"Project: {p.name}" + (CURRENT_MARK if p.name == current else ""),
                                       PICK + p.name)
            self.view_pick.addItem("Base ACE (library)", "base")
            self.view_pick.addItem(TEMPLATES_VIEW, "templates")
            if isinstance(want, str):
                self._picked = None
                self.view_pick.setCurrentIndex(max(self.view_pick.findData(want), 0))
            else:
                self._picked = want
                self.view_pick.setCurrentIndex(max(self.view_pick.findData(PICK + want.name), 0))
        finally:
            self.view_pick.blockSignals(blocked)
        self._cur_proj = cur
        self._fit_picks()
        if not first:
            settings.save_value(K + "show", self.view_pick.currentData())

    def _fit_picks(self):
        """The drop-down asks for the width of its longest entry, by the font's own measure, and the list that drops
        down is as wide. Its least width is that of an ordinary project's entry
        (`PICK_ORDINARY` letters), whatever the names, so a project named at length never
        widens the panel and the built-in entries are whole at the panel's least width: the row (`Flow`) gives it a line of
        its own and cuts it at the row's edge where the row is shorter, the whole
        entry its tooltip."""
        box = self.view_pick
        box.setMinimumWidth(0)
        for i in range(box.count()):
            box.setItemData(i, box.itemText(i), Qt.ToolTipRole)
        weenies = self.places.get(places_mod.WEENIES) if getattr(self, "places", None) is not None else None
        at = box.findData("all")
        if at >= 0:
            box.setItemData(at, "Everything open: " + (f"the weenie folder ({path_said(weenies)}), " if weenies else "")
                            + "the current project's folders, and any folder or file opened by hand", Qt.ToolTipRole)
        want = box.sizeHint().width()
        # a project named at length is cut at the row's edge; an ordinary one is not, even with
        # the panel at its least width, where the splitter gives the list's side no more than
        # that
        keep = "Project: " + "0" * PICK_ORDINARY + CURRENT_MARK
        # the box's own frame and arrow, from one entry of the ordinary length - on a box
        # of no parent, never shown and gone at once. A child of the drop-down, left to
        # `deleteLater`, lived on through a modal window opened before the event loop came
        # back and was drawn over the drop-down when the panel was shown: "Current library:
        # Project: 000000000000 (current)" behind the New weenie window
        ref = QComboBox()
        ref.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        ref.addItem(keep)
        ref.setFont(box.font())
        box.setMinimumWidth(ref.sizeHint().width())          # the same whatever the names are
        del ref
        box.view().setMinimumWidth(want)

    def _view_project(self):
        """The project whose files the list shows: the one picked in the drop-down (any
        project), or the templates folder with "Templates" picked; None for the rest or
        when it is no longer in the registry."""
        which = self._which()
        if which not in PROJECT_VIEWS or self.projects is None:
            return None
        if which == "project":
            return next((p for p in self._registered() if p is self._picked), None)
        current = getattr(self.projects, "template_project", None)
        return current() if current is not None else None

    def _view_changed(self):
        data = self.view_pick.currentData()
        self._lost = ""
        self._new_flow = False
        self.pick_hint.hide()            # another library: New weenie… is left (it sets its hint after)
        self._picked = None
        if self._which() == "project":
            self._picked = next((p for p in self._registered() if PICK + p.name == data), None)
        settings.save_value(K + "show", data)
        self._say_listed()
        self._apply_filter(self.filter.text())
        self._follow_project()

    def _project_changed(self, _what):
        """The Project menu's project, or the projects or their folders, changed: the
        entries follow the registry (the "(current)" mark moves) and the pick is kept."""
        was = self._which()
        now = self.projects.current() if hasattr(self.projects, "current") else None
        if now != self._seen_current:
            # the current project changed. One that was not in the registry at the last change
            # was just made: the list turns to it, so its files are in sight (a project that was
            # already there, made current by hand, leaves "Everything open" be)
            if now and was == "all" and self._seen_names is not None and now not in self._seen_names:
                was = "project"
                self._remember = PICK + now
            self._seen_current = now
            self._seen_names = {p.name for p in self._registered()}
        self._fill_picks()
        self._say_listed()
        self._sync_header()               # "(not current)" follows the Project menu
        self._show_template_button()
        if was in PROJECT_VIEWS or self._which() == "all":
            self._apply_filter(self.filter.text())
            self._follow_project()

    def _folder_read(self, scan):
        """A folder was read again elsewhere (the Project panel, after a delete, a
        rescan or a file made there): the rows listed here for files under it are
        made to agree - a file gone leaves the list, a new one joins it, a WCID or
        name changed on disk is shown. Only files inside the folders this list was
        read from are touched; nothing while this list is itself still reading (its
        own read is the newer). An open weenie stays open; when its file is gone
        the line says so, and Save writes it again. Says what changed, or None."""
        if self._indexing or not scan.exists or not scan.complete or not self.folders:
            return None
        root = norm(scan.folder).rstrip(os.sep) + os.sep
        heads = tuple(norm(f).rstrip(os.sep) + os.sep for f in self.folders)
        on_disk = {}
        for f in scan.weenies:
            k = self._key(f.path)
            if k.startswith(heads):
                on_disk[k] = (f.path, f.wcid, f.name or "")
        keep, listed, gone, changed = [], set(), 0, 0
        for r in self._rows:
            k = self._key(r[0])
            if not k.startswith(root):
                keep.append(r)
                continue
            now = on_disk.get(k)
            if now is None:
                gone += 1
                continue
            listed.add(k)
            if (now[1], now[2]) != (r[1], r[2]):
                changed += 1
                r = (r[0], now[1], now[2])
            keep.append(r)
        new = [row for k, row in on_disk.items() if k not in listed]
        if not (gone or changed or new):
            return None
        self._rows = sorted(keep + new, key=lambda r: (r[1], r[2]))
        blocked = self.files.blockSignals(True)
        try:
            self._apply_filter(self.filter.text())
        finally:
            self.files.blockSignals(blocked)
        self._say_listed()
        parts = [f"{n} {word}" for n, word in ((gone, "removed"), (len(new), "added"), (changed, "changed")) if n]
        said = f"The list follows {scan.folder}: {', '.join(parts)}"
        if self.path and self._key(self.path).startswith(root) and self._key(self.path) not in on_disk \
                and not os.path.exists(self.path):
            said += f". {os.path.basename(self.path)}, open here, is no longer on disk: Save writes it again"
            self.dirty = True
            self.save.setEnabled(True)
        self.status.setText(said)
        return said

    def _unlisted(self, project):
        """The project's folders that exist and are not listed yet - not one
        of the folders read, nor inside one."""
        heads = tuple(norm(f).rstrip(os.sep) + os.sep for f in self.folders)
        out, seen = [], set()
        for f in project.folders:
            k = norm(f)
            if os.path.isdir(f) and k not in seen and not (k.rstrip(os.sep) + os.sep).startswith(heads):
                seen.add(k)
                out.append(f)
        return out

    def _follow_project(self):
        """With a project picked, read that project's folders that
        are not listed yet, on the panel's worker, beside what is listed.
        Waits while a folder is being read: its end calls this again. Says what it
        did, or None when there was nothing to do."""
        everything = self._which() == "all"
        if (self._which() not in PROJECT_VIEWS and not everything) or self._indexing:
            return None
        # "Everything open" includes the current project's folders, whatever else is open
        project = self._current_project() if everything else self._view_project()
        if everything and project is None:
            return None
        if project is None:
            if self.projects is not None:
                said = "No project picked: pick one in the list's drop-down to list its folders"
                self.status.setText(said)
                return said
            return None
        missing = self._unlisted(project)
        if not missing:
            return None
        self._adding = (list(self._rows), project.name)
        self.folders = list(self.folders) + missing
        if self.folder is None:
            self.folder = self.folders[0]
        self._indexing = True
        worker = _FoldersWorker([(f, self._cache(f)) for f in missing])
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.batch.connect(self._added_batch)
        worker.finished.connect(self._added_done)
        worker.finished.connect(thread.quit)
        # Python owns the worker, as with every list read here (no deleteLater)
        self._worker, self._thread = worker, thread
        self._on_indexed = None
        n = len(missing)
        said = f"Reading project {project.name}'s {n} folder{'s' if n != 1 else ''} not listed yet…"
        self.status.setText(said)
        self._say_listed()
        thread.start()
        return said

    def _added_batch(self, rows, done, total):
        """A batch of a project's folders added to the list: a file already listed
        under any spelling is not listed twice."""
        have = {self._key(r[0]) for r in self._rows}
        fresh = [r for r in rows if self._key(r[0]) not in have]
        self._rows.extend(fresh)
        self._rows_changed()
        self._append_files(fresh)
        self.status.setText(f"Reading… {done} of {total}")

    def _added_done(self, rows, total, _recursive):
        if self._adding is None or self.sender() is not self._worker:
            return                        # stopped, and something else read since
        before, name = self._adding
        self._adding = None
        new = {self._key(r[0]) for r in rows}
        self._rows = [r for r in before if self._key(r[0]) not in new] + list(rows)
        self._rows.sort(key=lambda r: (r[1], r[2]))
        self._indexing = False
        unread = list(getattr(self._worker, "unread", ()))
        self._end_thread(self._thread)
        self._worker = self._thread = None
        self._apply_filter(self.filter.text())
        self._say_listed()
        self.status.setText(f"Project {name}: {len(rows)} weenie(s) added to the list"
                            + self._skipped_said(total - len(rows), unread))
        self._follow_project()            # the current project may have changed meanwhile

    def _stock_rows(self):
        """The library's weenies as list rows, ("stock:<WCID>", WCID, name), read once
        (one query of its entry table, no text) with their search; [] without it."""
        if self._stock_list is None:
            lib = baseace.library()
            rows = [] if lib is None else [(STOCK + str(w), w, n or "") for w, n in lib.list("weenies")]
            if lib is not None and lib.has_kind(PCAP_KIND):
                # the supplement: from packet captures alone, in no stock server's
                # database, listed after ACE's own
                rows += [(STOCK + str(w), w, (n or "") + PCAP_MARK) for w, n in lib.list(PCAP_KIND)]
            self._stock_list = (rows, None)
        return self._stock_list[0]

    def _stock_classes(self):
        """{WCID: class name} of the library's weenies, read once with the rows: the name
        that tells apart the weenies that share one (17 are called "Town Crier")."""
        if self._stock_class_names is None:
            lib = baseace.library()
            got = {}
            if lib is not None:
                for kind in ("weenies", PCAP_KIND):
                    if kind == "weenies" or lib.has_kind(kind):
                        got.update({k: d or "" for k, _n, d, _r in lib.rows(kind)})
            self._stock_class_names = got
        return self._stock_class_names

    def _stock_haystack(self):
        rows = self._stock_rows()
        hay = self._stock_list[1]
        if hay is None:
            hay = Haystack(_file_label(r) for r in rows)
            self._stock_list = (rows, hay)
        return hay

    def _in_view(self, rows):
        """`rows` cut to the picked project's folders when that is what is shown;
        none of the folders' rows while base ACE's library is shown."""
        if self._which() == "base":
            return []
        project = self._view_project()
        if project is None:
            return [] if self._which() == "templates" else rows
        heads = tuple(norm(f).rstrip(os.sep) + os.sep for f in project.folders)
        return [r for r in rows if self._key(r[0]).startswith(heads)]

    def _duplicates(self):
        """{wcid: [paths]} of the WCIDs that more than one file in the list holds:
        a real clash, marked on each of their rows. Kept against the rows' version."""
        cached = getattr(self, "_dups_cache", None)
        if cached is None or cached[0] != self._rows_ver:
            by = {}
            for r in self._rows:
                by.setdefault(r[1], []).append(r[0])
            cached = (self._rows_ver, {w: ps for w, ps in by.items() if len(ps) > 1})
            self._dups_cache = cached
        return cached[1]

    def open_project_folders(self, req):
        """Show exactly these folders, a project's, in the file list and nothing
        else - asked for by the Projects panel through the handoff. Each is read
        by the same indexing as one folder (its cache, off the GUI thread); a
        folder that is gone is skipped and named. Says what it did."""
        name = str(req.get("name") or "").strip() or "(unnamed)"
        wanted = [str(f) for f in req.get("folders") or ()]
        found, seen = [], set()
        for f in wanted:                 # each folder once, however it is spelled
            if os.path.isdir(f) and norm(f) not in seen:
                seen.add(norm(f))
                found.append(f)
        gone = [f for f in wanted if not os.path.isdir(f)]
        gone_text = ("; not found, skipped: " + ", ".join(gone)) if gone else ""
        if not found:
            said = (f"Project {name} has no folders to show" if not wanted else
                    f"None of project {name}'s folders exist: " + ", ".join(gone))
            self.status.setText(said)
            return said
        before = self._reading_state()
        self.stop_indexing()
        self._set_scope(name, found)
        self._scope_note = gone_text
        self._indexing = True
        self._begin_read(*before)
        worker = _FoldersWorker([(f, self._cache(f)) for f in found])
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.batch.connect(self._index_batch)
        worker.finished.connect(self._index_done)
        worker.finished.connect(thread.quit)
        # No `deleteLater` on the worker: Python owns it and frees it when
        # `stop_indexing` lets go; a second delete from the worker's thread
        # crashed the process when a folder was opened right after another
        # (a segfault in about 1 run in 8 of the suite that does it).
        self._worker, self._thread = worker, thread
        self._on_indexed = None
        count = f"{len(found)} folder{'s' if len(found) != 1 else ''}"
        said = f"Opening project {name}: {count}{gone_text}"
        self.status.setText(said)
        thread.start()
        return said

    @staticmethod
    def _end_thread(thread):
        """Let go of a finished read's thread only once it has ended. Its own `quit` is
        queued behind the result that brought us here, so the thread was still running
        when it was dropped: a window or a suite that ended just then died with "QThread:
        Destroyed while thread is still running"."""
        if thread is not None:
            thread.quit()
            thread.wait(5000)

    def stop_indexing(self):
        """Abandon an index in progress. Safe to call when none is running."""
        worker = getattr(self, "_worker", None)
        thread = getattr(self, "_thread", None)
        if worker is not None:
            worker.stop()
        if thread is not None and thread.isRunning():
            thread.quit()
            thread.wait(5000)
        if worker is not None:
            # its result may still be queued: the worker is kept (a few) so that
            # `sender()` still names it when that arrives, and it is dropped as not
            # the current read's (`_from_current_read`)
            self._retired = (getattr(self, "_retired", []) + [worker])[-8:]
        self._worker = self._thread = None
        self._indexing = False
        self._adding = None
        # Whoever asked to be told when this finished is told that it did, with
        # what there is. Silently dropping the callback leaves them waiting forever.
        cb, self._on_indexed = getattr(self, "_on_indexed", None), None
        if cb is not None:
            cb(len(self._rows), len(self._rows))

    def _from_current_read(self):
        """False for a result that belongs to a read that was stopped or replaced
        (a stopped worker is kept in `_retired`, so `sender()` still names it when its
        result comes; None only for a direct call): it is dropped."""
        who = self.sender()
        return who is None or who is self._worker

    def _index_batch(self, rows, done, total):
        if not self._from_current_read():
            return
        if self._holding:
            # the rows listed are those from before: they stay until the read ends
            self.status.setText(f"Reading… {done} of {total}")
            return
        self._rows.extend(rows)
        self._rows_ver += 1
        if self._file_hay is not None:
            self._file_hay.extend(_file_label(r) for r in rows)
        # Append the new rows rather than refilling the table.
        #
        # Refilling cost more than the work it was reporting on: rebuilding a
        # 20,000-row table is ~0.2s, and doing that a few times a second kept the
        # GUI thread holding the GIL, which starved the worker that needs it to
        # scan. A 1.1-second index took 60 seconds. Appending is proportional to
        # the batch, so it stays flat however large the folder gets.
        self._append_files(rows)
        self.status.setText(f"Reading… {done} of {total}")

    def _index_done(self, rows, total, recursive):
        if not self._from_current_read():
            return
        # the open weenie's file stays listed and counted, inside the folder read or
        # not: "N listed" counted it before a read and not after
        if self.path and not any(self._key(r[0]) == self._key(self.path) for r in rows):
            kept = [r for r in self._rows if self._key(r[0]) == self._key(self.path)]
            if kept:
                rows = sorted(list(rows) + kept[:1], key=lambda r: (r[1], r[2]))
        self._rows = rows
        self._indexing = False
        self._holding, self._stale = False, None
        unread = list(getattr(self._worker, "unread", ()))
        self._end_thread(self._thread)
        self._worker = self._thread = None
        self._apply_filter(self.filter.text())
        self._say_listed()
        self.status.setText(self._index_summary(len(rows), total, recursive, unread))
        if self.scope is not None:
            self.status.setText(f"Project {self.scope}: {self.status.text()}{self._scope_note}")
        cb, self._on_indexed = getattr(self, "_on_indexed", None), None
        if cb is not None:
            cb(len(rows), total)
        self._follow_project()            # a project picked while this was read

    def open_single(self, path):
        """Open one file without disturbing the folder listing."""
        if not self.open_file(path):
            return False
        return self._listed(path)

    def read_single(self, path, then=None):
        """`open_single` with the file read on its own thread (`read_file`): it is
        listed when it has been read and shown. Returns what it says meanwhile."""
        def shown(ok):
            if ok:
                self._listed(path)
            if then is not None:
                then(ok)
        return self.read_file(path, then=shown)

    def _listed(self, path):
        """The weenie just opened from `path` is in the list, put there if it was not."""
        if not any(self._key(r[0]) == self._key(path) for r in self._rows):
            self._put_row(path, self.weenie.class_id, self.weenie.name or "")
            self._say_listed()
        return True

    def _open_key(self):
        """The open weenie's row key: its file's, or "stock:<WCID>" for ACE's own -
        or, while one is being read, the key of the one on its way."""
        if self._open_job is not None:
            return self._open_job.key
        if self.stock is not None:
            if self.stock.get("template"):
                return self._key(self.stock["template"])
            return STOCK + str(self.stock["wcid"])
        return self._key(self.path) if self.path else None

    def _row_key(self, path):
        return path if path.startswith(STOCK) else self._key(path)

    def _fill_files(self, rows):
        self.files.rows.dups = {} if self._which() == "base" else self._duplicates()
        self._shown = rows
        self._say_library()     # "N listed" follows the rows
        # Restore the previous blocking state rather than forcing it off: this runs
        # inside callers that have already blocked, and unblocking there would fire a
        # selection change that reopens the file and discards unsaved edits.
        keep = self.files.blockSignals(True)
        try:
            self.files.show_rows(rows, self._stock_classes() if self._which() == "base" else None)
            # Keep the open weenie highlighted, and nothing else: a search that
            # hides it once left whichever row now sat where it was selected, and
            # a click on that row then changed no selection and opened nothing.
            # Showing new rows forgets the old selection, so only the first half
            # is left to do.
            here = self._open_key()
            at = next((i for i, r in enumerate(rows) if self._row_key(r[0]) == here), None) if here else None
            if at is not None:
                self.files.selectRow(at)
        finally:
            self.files.blockSignals(keep)

    def _append_files(self, rows):
        """Add rows to the end of the list, honouring the filter that is showing.

        `rows` are the last of `_rows`, just added: only they are searched.
        """
        t = (self.filter.text() or "").strip()
        if t:
            start = len(self._rows) - len(rows)
            hit = self._file_haystack().matching(t, start)
            add = [r for i, r in enumerate(rows, start) if i in hit]
        else:
            add = list(rows)
        add = self._in_view(add)
        if not add:
            return
        self.files.add_rows(add)
        self._shown.extend(add)
        if t:
            self._say_library()      # "N of M listed" follows the rows that arrive

    def _apply_filter(self, text):
        """Same matching as the property search, so "siraluun magic" finds it too.
        Over the library's names while "Base ACE (library)" is shown."""
        t = (text or "").strip()
        if self._which() == "base":
            rows = self._stock_rows()
            if t:
                hit = self._stock_haystack().matching(t)
                rows = [r for i, r in enumerate(rows) if i in hit]
            self._fill_files(rows)
            return
        if not t:
            self._fill_files(self._in_view(list(self._rows)))
            return
        hit = self._file_haystack().matching(t)
        self._fill_files(self._in_view([r for i, r in enumerate(self._rows) if i in hit]))

    def _pick(self):
        sel = self.files.selectedItems()
        if not sel:
            return
        row = sel[0].row()
        if row >= len(self._shown):
            return
        path = self._shown[row][0]
        if self._row_key(path) == self._open_key():
            return
        if path.startswith(STOCK):
            pass                          # ACE's own, from the library: no file to look for
        elif not os.path.exists(path):
            # deleted or moved by something else (Projects' Delete, Explorer): the
            # row goes, and says why, rather than an error on opening it
            self._put_row(None, 0, "", drop=(path,))
            self.status.setText(f"{os.path.basename(path)} is no longer there (deleted or moved): "
                                "taken off the list")
            return
        if self.dirty and self._open_job is None:
            # (While a read is on its way the open weenie is already going: its
            # edits were given up by the click that asked for it.)
            # Switching away would throw the edits out silently, so it never does:
            # the click is refused and the selection snapped back. A second click
            # does not discard either; Edit > Discard
            # changes... is the one way. No modal: it blocks forever headless.
            keep = self.files.blockSignals(True)
            try:
                at = next((i for i, r in enumerate(self._shown)
                           if self._row_key(r[0]) == self._open_key()), None)
                if at is not None:
                    self.files.selectRow(at)
                else:
                    # The open weenie is not in the list (a search hides it):
                    # nothing to snap back to, so the clicked row is let go.
                    self.files.clearSelection()
            finally:
                self.files.blockSignals(keep)
            self.status.setText("Unsaved changes - File \u25b8 Save weenie first, or "
                                f"Edit \u25b8 {DISCARD} to throw them away; "
                                f"{_shown_name(path)} was not opened")
            return
        if self.dirty:
            self._drop_draft(self.path)
        if path.startswith(STOCK):
            self.read_stock(int(path[len(STOCK):]))
        else:
            self.read_file(path)
