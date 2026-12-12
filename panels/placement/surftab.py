"""Dereth Surface as a tab of its own (step 5 of the window's rebuild, piece 4; his "go", Dec 2, his
choices of Nov 30, and "let's pull dereth surface out from under landblocks").

The Landblock editor offers it as a `core.panes.TOOL` part (`meta.py`): "Dereth Surface" is a row of
the Explorer at the level of Landblocks, straight after it, and a row of Tools; either opens its one
tab, or shows it when it is open (the shell's `open_tool`). This module is imported the first time.

**Today's page, not a new one.** The tab is the editor's Dereth Surface page (`surface.py`,
`DerethSurface`) with the map filling the middle; this module is only the page's host - what the page
reads of the editor (`places`, `projects`, `base`, `server_folders`, `open_landblock`); the whole
Landblock editor's own Dereth Surface page went in step 14. It has no right
pane (`middle_alone`: the window hides it while this tab is shown, and folds the bottom dock); it
offers no problems and no SQL; Source reads "The client's dats" (`SOURCE`); it has nothing to save,
so Save is greyed, its tip "Nothing to save" (`save_words`); File and Edit are the window's own.

**Opening a landblock** (a double click, the button "Open in its own tab", or the map's right click):
- the current project has a file for it (`core.landblock.landblockfiles.project_version`, the file the editor
  takes as the project's version: `XXXX.sql`, else the first `XXXX*.sql` placing anything there) -
  that file opens as a landblock tab of its own (`lbtab.py`, through the shell's `open_item`), or is
  shown when it is open; this tab stays open behind it;
- it has none, or there is no current project - the landblock opens as a landblock tab with no file
  (K40, his "yes", Dec 3; `lbtab.py`, through the shell's `open_item` with `new={"landblock": lb}`),
  or the tab already on it is shown: nothing placed by the project (Base ACE's rows, where Base ACE
  has the landblock), editable, not Modified until he changes something, Source the picked project's
  line. Its first Save writes `XXXX.sql` into the current project's landblocks folder
  (`landblockfiles.target`) without asking, with no current project asks which, and with a project
  that has no folder says so; once written, Explorer ▸ Landblocks lists the file. The stand-in
  Landblock editor stays in the Panels list; this tab no longer sends it anything. No Library is
  made for it (step 14).
The button's tip says which of these it will do for the landblock selected (`open_tip`), and the
window's line says what was done.

**Where the work happens.** The surface is read as the page reads it, on its own thread, kept on disk.
Base ACE's landblocks (its marks) are read on a thread of this tab's by the editor's own worker
(`Worker.read_base`, kept on disk in the same cache folder as the editor's), once when the tab is
first shown and again when the base ACE folder changes; the project's and the server's marks are file
names, read on screen, as the page reads them.
"""
import os

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from core import baseace, settings
from core.landblock import landblockfiles
from core import gcwindow
from core import places as places_mod

from .surface import TITLE, DerethSurface
from .worker import Worker

OPEN_WORDS = "Open in its own tab"
SOURCE = "The client's dats"
NOTHING_TO_SAVE = "Nothing to save"
TIP_NONE = "Click a landblock to select it first; a double click opens it"
TIP_FILE = "Open {file}, {project}'s file for 0x{lb:04X}, as a tab of its own (a double click does the same)"
TIP_NO_FILE = ("{project} has no file for 0x{lb:04X}: it opens as a tab of its own with nothing placed by the "
               "project (Base ACE's rows, if it has any), where Save writes {file} into {project}'s landblocks folder")
TIP_NO_FOLDER = ("{project} has no landblocks folder: 0x{lb:04X} opens as a tab of its own, where Save says "
                 "so and Save landblock as… asks where")
TIP_NO_PROJECT = ("No project is current: 0x{lb:04X} opens as a tab of its own, where Save asks which "
                  "project to save into")
SAID_TAB = "0x{lb:04X} opened as a tab of its own: {why}"
WHY_NO_FILE = "{project} has no file for it, so its Save writes {file} into {project}'s landblocks folder"
WHY_NO_FOLDER = "{project} has no landblocks folder, so its Save says so; Save landblock as… asks where"
WHY_NO_PROJECT = "there is no current project, so its Save asks which project to save into"
NOT_A_TAB = "{file} did not open as a tab"


class SurfaceTab(QWidget):
    """The Dereth Surface tab: the page, and the host it reads."""
    want_base = Signal(object)

    middle_alone = True                   # the window hides the right pane and folds the dock for it
    save_words = NOTHING_TO_SAVE
    path = ""                             # it holds no file

    def __init__(self, services, tab_id, opener=None):
        super().__init__()
        self.services = services or {}
        self.tab_id = tab_id
        self.opener = opener               # (path): the shell opens that landblock file's tab, or shows it
        self.baseace = self.services.get("baseace")
        self.projects = self.services.get("projects")
        self.places = self.services.get("places") or places_mod.Places(self.baseace)
        self.base = None                  # placeguids.BaseIndex of Base ACE's landblocks, once read
        self.base_asked = None
        self.landblock = self.plan = None  # no landblock is open here
        self.version_cache = {}
        self.said = ""
        self.closed = False
        self.thread = self.worker = None
        self.surface = DerethSurface(self, open_words=OPEN_WORDS)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.surface, 1)
        self.places.listen(self._place_changed)
        if self.projects is not None and hasattr(self.projects, "listen"):
            self.projects.listen(self._project_changed)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source(tab_id, SOURCE)

    # ---- what the frame asks of a tab ------------------------------------------------------
    @staticmethod
    def tab_title():
        return TITLE

    @staticmethod
    def holds(_path):
        return False

    @staticmethod
    def holds_base(_wcid):
        return False

    def let_go(self):
        """The tab closed: the page's thread and this tab's stopped."""
        self.closed = True
        self.surface.shutdown()
        self.shutdown()

    def shutdown(self):
        if self.thread is not None and self.thread.isRunning():
            self.worker.cancel = True
            self.thread.quit()
            self.thread.wait(5000)

    # ---- what the page reads of its host ----------------------------------------------------
    @property
    def server_folders(self):
        return self.places.all(places_mod.SERVERLB)

    def showEvent(self, event):
        super().showEvent(event)
        if self.base is None and self.base_asked is None:
            self._read_base()

    def base_sources(self):
        return self.baseace.sources(baseace.LANDBLOCKS) if self.baseace is not None else []

    def _read_base(self):
        sources = self.base_sources()
        self.base_asked = list(sources)
        if not sources:
            return
        if self.thread is None:
            gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
            self.thread = QThread(self)
            self.worker = Worker(base_cache_root=settings.cache_dir("placement-base"))
            self.worker.moveToThread(self.thread)
            self.want_base.connect(self.worker.read_base)
            self.worker.base_ready.connect(self._base_ready)
            self.thread.start()
        self.want_base.emit(list(sources))

    def _base_ready(self, got):
        if self.closed or list(got.folders) != list(self.base_sources()):
            return                         # read for folders since changed; another comes
        self.base = got
        self.surface._project_changed()   # the marks again, Base ACE's with them

    def _place_changed(self, key):
        if key == places_mod.BASEACE:
            self.base = None
            self._read_base()
            self.surface._project_changed()
        elif key == places_mod.SERVERLB:
            self.surface._project_changed()
        elif key in (places_mod.DAT, places_mod.CELLDAT) and self.surface.isVisible():
            self.surface.refresh()

    def _project_changed(self, *_a):
        self.surface._update_open()       # the button's tip names the project

    # ---- opening a landblock ----------------------------------------------------------------
    def where(self, lb):
        """(project, its file for `lb` or None, where its Save would write or None)."""
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            return None, None, None
        got = landblockfiles.project_version(project, lb, self.version_cache)
        if got is not None:
            return project, got.path, got.path
        return project, None, landblockfiles.target(project, lb, self.version_cache)

    def open_tip(self, lb):
        """The button's tip: what opening the landblock selected will do."""
        if lb is None:
            return TIP_NONE
        project, path, target = self.where(lb)
        if project is None:
            return TIP_NO_PROJECT.format(lb=lb)
        if path:
            return TIP_FILE.format(file=os.path.basename(path), project=project.name, lb=lb)
        if not target:
            return TIP_NO_FOLDER.format(project=project.name, lb=lb)
        return TIP_NO_FILE.format(project=project.name, lb=lb, file=os.path.basename(target))

    def open_landblock(self, lb):
        """The project's file for it as a tab of its own; with none, a landblock tab with no file
        (K40), shown when it is open. What was done, in words (also on the window's line)."""
        project, path, target = self.where(lb)
        if path:
            tid = self.opener(path) if self.opener is not None else None
            if tid is None:
                return self.say(NOT_A_TAB.format(file=os.path.basename(path)))
            return ""                      # its tab is shown, its own words on the line
        tid = self.opener("", new={"landblock": lb}) if self.opener is not None else None
        if tid is None:
            return self.say(NOT_A_TAB.format(file=f"0x{lb:04X}"))
        if project is None:
            why = WHY_NO_PROJECT
        elif not target:
            why = WHY_NO_FOLDER.format(project=project.name)
        else:
            why = WHY_NO_FILE.format(project=project.name, file=os.path.basename(target))
        return self.say(SAID_TAB.format(lb=lb, why=why))

    def say(self, text):
        self.said = text
        self.surface.said.setText(text)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.say(self.tab_id, text)
        return text


def build(services, tab_id, opener=None):
    tab = SurfaceTab(services, tab_id, opener)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(tab.surface.shutdown)
        app.aboutToQuit.connect(tab.shutdown)
    return tab
