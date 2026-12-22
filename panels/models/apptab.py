"""The Appearance editor as a tab of its own (step 10 of the window's rebuild, piece 1and his drawing of Dec 4, "mock up for appearance looks good").

The panel offers it as a `core.panes.TOOL` part of its own title (`meta.py`): Tools ▸ Appearance
editor opens its one tab, "Appearance editor", or shows it when it is open (the shell's `open_tool`;
the shell's `_own_tool` puts it in the panel's own row of Tools). The panel is out of the Panels list
and its whole-panel code is gone (step 14). This module is imported the first time the tab is opened.

**Today's panel, not a new one.** The tab is a `ModelsPanel` made with a `tab_id` (`view.py`): the same
worker, views, libraries, swaps, colours, templates, saves and hand-offs' code. It offers File and
Edit and registers its unsaved work under its own tab id, so its × asks the frame's one-tab question
about it alone; the shell hands it a weenie's look (`wear_sent`).

**A weenie's look, and Save** (piece 3). A weenie tab's "Edit appearance" goes to the
shell (`core.handoff.accept_wear_tab`, the frame's `wear_sent`), which opens this tab, or shows it (a
popped-out one to the front), and hands it the look (`wear_item`, as the whole panel took it): "Editing
the look of <weenie>" over the view. Open with a look not saved, the tab's own close question is asked
first, and Cancel leaves both as they were. Then Save - the top bar's, Ctrl+S, File's row - saves the
look and puts it on the weenie he started on (`save_to_weenie`). What it writes is the
panel's (`save_template`, `weenielook.py`): a changed look as a ClothingBase for that weenie in the
mod's folder, live, asking only over a file that is not the look open; a look that only picks another
colouring or Shade writes no file. Then (`_put_on_started`) the look's properties go on that weenie's
tab (`send_look_to`), unsaved, one Undo step there, and this tab stays shown; another Setup than the
weenie's is taken as meant: in the same step the weenie's Setup (DID 1) is set,
and its MotionTable (DID 2), SoundTable (DID 3) and PhysicsEffectTable (DID 22) become the new Setup's
own defaults (`Scene.default_tables`, read from the Setup file; `_with_tables`), each one the Setup has -
a default of 0 leaves the weenie's own, said in the line. The box "Translucency:" over the view (his
note 13), changed from the weenie's own Translucency (float 76, unset read as 0), goes in the same step
as typed (`translucency_edit`, `TRANS_ROW`); unchanged, nothing is written for it. Nothing else: the
look's rows are its own (`tailor.Note.properties`), which carry another template's rows only for a
template opened, and opening one forgets the weenie. The weenie's tab closed since, it warns and
asks (`ask_reopen`): Yes opens it again and puts the look on it there (`send_look_reopen`), No puts it
on nothing. Then the weenie is saved too, through its tab's own Save (`core.handoff.send_save_weenie`): at once when the look's edit
is its only one; when its tab had other edits not saved, asked first: "Save the
weenie" with all its edits, or "Leave it unsaved" with the look on it. A save refused or failed (a
problem that stops it, a WCID question answered "Go back") leaves the look saved and on the weenie
unsaved, the line saying why. A weenie opened again still being read saves itself once the look is on
it (`save_after`). A look the weenie already wears saves nothing. The status bar and Activity say what
happened in one line. A tab not opened from a weenie
saves as before (`quick_save`). "Back to my view" goes back to the weenie tab the look came from while
it is open. Its Textures and Colours are the
cleaner ones (`cleaner.py`, through `texture_class` and `wear_class`). Here the panel's parts are
taken out of its own layout and placed in the frame's panes:

- **The panes while it is shown** (`own_panes`, the frame's `_lend_panes`): the left pane shows the
  Model library under the heading MODEL LIBRARY in place of the Explorer, the right pane is open on its
  four headings and the bottom dock is folded; another tab, or "← Back to my view", puts each back
  as it was, his folds and closes kept. Over the left pane are two tabs, "Explorer" and "Model library"
  (`left_tab`), either picked at any time (the frame's `left_tabs`). "Back to my view" shows the tab shown before this one, or with
  none the Project tab (`back_opener`, the frame's `back_from`).
- **The left pane, "Model library"** (`left()`): two headings, Base and Donor, one showing. Base is
  the panel's Library column (its library drop-down, effects tools, search, favourites, list, and
  "Body:" and "Skin shade:" while wearables are listed); Donor is the donor's list as it stood in the
  Donor model tab.
- **The middle**: a row with "← Back to my view", "Clothing mod" and "Make base weenie" (item 25 of his
  Dec 7 walkthrough: a copy of the first Base ACE weenie with the Setup shown, written into the current
  project at once under its next free WCID and opened as a weenie tab, `make_base_weenie`,
  `core/weenie/baseweenie.py`; nothing of the look built here goes on it), on a look sent from a weenie
  "Put this model on <weenie>": the Setup shown and its own
  MotionTable, SoundTable and PhysicsEffectTable, as Save takes them for a switched model (`_with_tables`),
  set on that weenie's tab as an edit, one Undo step there, no file written and the weenie not saved;
  greyed for a body wearing an item; its tab closed since, asked as Save asks; the look's name and ClothingBase
  id at the right (the Templates heading's Name and ClothingBase); then the panel's centre - the base in 3D
  with its row of tools under it, the parts, the picked part's surfaces, "Put this part back",
  "Textures" and the swaps - and the panel's status line. The line of what is loaded goes to the
  window's status bar while the tab is shown (`filemenu.say`).
- **The right pane** (`side()`): Donor model (the donor in 3D, its parts, where a part goes, "Put it
  on the base", and the two ticks), Textures, Colours and Templates, as underlined words that wrap.
- **The parts**: the body diagram's tiles fitted to its room, the whole body always in view
  (`core/partmap.py`, `fit_parts`; the donor's too), and the bar between it and the picked part's detail
  drawn plain to see in the theme's colours (`_parts_bar`), its place kept with the tab's other bars.
- **Popped out** (▢): the Model library and the four headings go with the tab to its window, beside it,
  and come back with Put back (the frame's `_panes_out`, `shell/popout.py`).
- **Undo and Redo**, Edit's and Ctrl+Z and Ctrl+Y anywhere in the tab and its panes
  (`core.history`, at most `LIMIT` steps): a step is the look's model swaps, texture swaps and colours,
  recorded each time the worker is asked for the look (`_ask`); a pose, the high-res tick or
  anything else that leaves them as they were is no step. Another base - another model, item or
  body, a template opened, a weenie's look read again, a look saved - begins it again: Undo goes back
  to when that base was shown.

**Where the work happens**: as on the panel, on its worker's thread; this tab's worker is its own.
Thumbnails are asked for only while the tab is shown (the timer stops when it is hidden), and every
thread stops when the tab closes (`let_go`) or the window quits.
"""
import copy
import os

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from PySide6.QtWidgets import QMessageBox

from core import history as steps, prompts, theme
from core.dat import tailor
from core.fileact import FileRow, changed
from core.roomy import Elided, Flow, WrapPages
from core.weenie import appearance as looks, baseweenie as BW
from core.weenie.newweenie import ask_anyway

from .cleaner import CleanTemplates, CleanTextures, CleanWear, empty
from .common import BASE_KEY, K
from .view import ModelsPanel

TITLE = "Appearance editor"
# the tab's title in the top bar's tabs when it was opened on a weenie: the weenie's own tab title, "<wcid> <Name>"
TITLE_ON = "Appearance: {who}"
LEFT_HEADING = "MODEL LIBRARY"
LEFT_TAB = "Model library"       # the tab beside the Explorer's over the left pane
BASE_HEAD, DONOR_HEAD = "Base", "Donor"
HEADINGS = ("Donor model", "Textures", "Colours", "Templates")
BACK = "← Back to my view"
BACK_TIP = "The tab you came from, with your panes as you left them"
# Save on a look sent from a weenie: saved, then put on that weenie
SAVE_ON = "Save, and put on {who}"
SAVE_ON_TIP = ("Save the look into the mod's folder (live on the server at once), put it on {who}, the "
               "weenie you pressed \"Edit appearance\" on, and save {who} too - asked first when its tab has "
               "other edits not saved")
PUT_SAVED = "Saved 0x{cid:08X} and put on {who} - the weenie is not saved."
PUT_PLAIN = "Put on {who}: the look needed no ClothingBase of its own, so no file was written - the weenie is not saved."
PUT_HAD = "Saved 0x{cid:08X}; {who} already wears it - nothing changed on the weenie."
PUT_HAD_PLAIN = "{who} already has this look: nothing was written and nothing changed on the weenie."
NOT_SAVED = " - the weenie is not saved."
PUT_SETUP = ": its {names} now the new model's (Setup 0x{setup:08X})"
PUT_KEPT = "; {names} kept (the model has none of its own)"
# a Setup switched: the weenie's tables become the new Setup's defaults. PropertyDataId
# numbers (core.enums ENUMS["PropertyDataId"]): MotionTable 2, SoundTable 3, PhysicsEffectTable 22; the Setup's
# own defaults in the order `core.dat.scenes.Scene.default_tables` keeps them
SETUP_TABLES = (("MotionTable", 2), ("SoundTable", 3), ("PhysicsEffectTable", 22))
TRANS_ROW = ("weenie_properties_float", 76)     # Translucency, the box over the view
PUT_REFUSED = "{saved}; not put on {who}: {why}"
# the weenie saved too, after the look is put on it: what ends the line
WEENIE_SAVED = " - the weenie is saved too."
WEENIE_KEPT = " - the weenie is not saved: it had other edits not saved, and you left it unsaved."
WEENIE_NOT_SAVED = " - the weenie is not saved: {why}."
WEENIE_WHY = "its Save did not go ahead"     # its Save stopped with nothing said on its line
ASK_SAVE_TITLE = "Save {who} too?"
ASK_SAVE = ("{line}\n\n{who} already had other edits not saved before the look went on it.\n\nSave {who} now, "
            "with all its edits? Or leave it unsaved, the look on it as an edit?")
ASK_SAVE_YES, ASK_SAVE_NO = "Save the weenie", "Leave it unsaved"
REOPEN_TITLE = "Put the look on {who}?"
REOPEN_ASK = ("{saved}\n\nThe tab of {who}, the weenie you started on, was closed since you pressed "
              "\"Edit appearance\".\n\nOpen {who} again and put the look on it? It is set there as an edit, "
              "not saved.")
REOPEN_NO = "{saved}; not put on {who}: its tab was closed."
REOPEN_NO_FILE = "{saved}; not put on {who}: its tab was closed, and it has no file to open again."
REOPENED = "{saved}; {who} opened again and the look put on it - the weenie is not saved."
REOPEN_READING = ("{saved}; {who} opened again: the look goes on it once it is read{words}, and the weenie is "
                  "saved then.")
WORDS_SAVED = "Saved 0x{cid:08X}"
WORDS_PLAIN = "No file was needed"
READ_ONLY = ("Not saved: {who} is open read-only, so it cannot take the look. Save it as a template on the "
             "Templates heading, or make a copy of the weenie of your own first")
UNDO_WORDS, REDO_WORDS = "Undo", "Redo"
NO_UNDO = "Nothing to undo: the look is as this base was shown"
NO_REDO = "Nothing to redo"
STEP_MODEL, STEP_TEXTURE, STEP_COLOURS = "a part swapped", "a texture swapped", "colours changed"
LOOK_NONE = "No look named yet"
# a base weenie from the model shown (item 25 of walkthrough):
# a copy of the first Base ACE weenie with the shown Setup, written into the project at once
# (`core.weenie.baseweenie`), then opened as a weenie tab
BASE_WEENIE = "Make base weenie"
# the model shown put on the weenie it came from: its Setup and the Setup's own MotionTable, SoundTable and PhysicsEffectTable (`_with_tables`), as an
# edit on that weenie's tab, one Undo step there; nothing of the look, no file written
PUT_MODEL = "Put this model on {who}"
PUT_MODEL_TIP = ("Set Setup 0x{setup:08X} on {who}, with the model's own MotionTable, SoundTable and "
                 "PhysicsEffectTable, as an edit on its tab (one Undo step there). Nothing of the look goes "
                 "on it and nothing is saved: Save saves it")
PUT_MODEL_WEAR = ("A body wearing an item is shown: pick a Setup in the Base library to put on {who} "
                  "(\"All Setups (by id)\")")
PUT_MODEL_WAIT = "The model is still being read"
PUT_MODEL_DONE = "Put Setup 0x{setup:08X} on {who}{words} - the weenie is not saved."
PUT_MODEL_HAD = "{who} already has Setup 0x{setup:08X}: nothing changed on the weenie."
PUT_MODEL_NOT = "Not put on {who}: {why}"
MODEL_REOPEN_TITLE = "Put the model on {who}?"
MODEL_REOPEN_ASK = ("The tab of {who}, the weenie you started on, was closed since you pressed \"Edit "
                    "appearance\".\n\nOpen {who} again and put Setup 0x{setup:08X} on it? It is set there as "
                    "an edit, not saved.")
MODEL_REOPEN_NO = "Not put on {who}: its tab was closed."
MODEL_REOPENED = "{who} opened again and Setup 0x{setup:08X} put on it{words} - the weenie is not saved."
BASE_MADE = "{made}. {opened}"
TAB_K = K + "tab."                    # its own splitters: the panel's are laid out otherwise
PARTS_BAR = "partsBar"                # the splitter between the body diagram and the picked part's detail
PARTS_BAR_SHEET = ("QSplitter#partsBar::handle {{ background: {bar}; margin: 0 2px; border-radius: 1px; }} "
                   "QSplitter#partsBar::handle:hover {{ background: {lit}; }}")


def words_pages():
    """Headings as underlined words that wrap, in the theme's colours."""
    pages = WrapPages()
    pages.heading_row().setStyleSheet(theme.words_sheet())
    theme.listen(lambda p=pages: p.heading_row().setStyleSheet(theme.words_sheet()))
    return pages


class AppearanceTab(ModelsPanel):
    """The Appearance editor's tab: the panel, its parts placed in the frame's panes."""
    own_panes = True                  # the frame lends it the left pane, opens the right, folds the dock
    left_heading = LEFT_HEADING
    left_tab = LEFT_TAB
    row_title = TITLE                 # its row in Tools and the Explorer, whatever the tab's own title says
    texture_class, wear_class = CleanTextures, CleanWear
    templates_class = CleanTemplates
    fit_parts = True                  # the whole body in view at any size of its room
    pending_file = None               # a look file asked for before the dat was read (`show_file`)
    path = ""                         # it holds no file
    back_opener = None                # lent by the frame: the tab shown before this one
    history = None                    # its Undo and Redo, once made
    closed = False
    _restoring = False
    _said_loaded = ""
    _base_key = None
    _saving = None                    # a Save under way for the weenie it came from: {"src"}
    _base_firsts = None               # {Setup: the lowest-WCID Base ACE row with it}, once the rows are read
    _base_said = ""                   # why Base ACE's rows are none, when the library cannot be read

    def __init__(self, services, tab_id, opener=None):
        super().__init__(services, tab_id)
        self.history = steps.History(copy.deepcopy, lambda a, b: a == b)
        self.opener = opener
        self.closed = False
        self.ask_reopen = lambda title, text: ask_warned(self, title, text)    # a test answers for him
        self.ask_base_check = lambda title, text: ask_anyway(self, title, text)  # a test answers for him
        self.ask_save_weenie = lambda title, text: ask_save(self, title, text)   # a test answers for him
        self._base_kinds = {}         # a Base ACE WCID -> its kind, or (None, why it cannot be read)
        self.save_on = FileRow(SAVE_ON.format(who="the weenie"), self, lambda: self.save_to_weenie())
        self._lay_out()
        self.undo_row = FileRow(UNDO_WORDS, self, lambda: self.undo(), enabled=False, layout=True)
        self.redo_row = FileRow(REDO_WORDS, self, lambda: self.redo(), enabled=False, layout=True)
        for root in (self, self._left, self._side):
            steps.claim_keys(root)
        self._history_lights()
        self._base_lights()

    # ---- what the frame asks of a tab --------------------------------------------------------
    def tab_title(self):
        """"Appearance editor", or - opened on a weenie (`source`) - "Appearance: <wcid> <Name>", the name the
        weenie's own tab shows now while that tab is open (a rename follows, through the hand-off's
        `fetch_weenie_tabs`, as the frame's tab bar is made again), else the name it was sent with."""
        src = self.source
        if src is None or not src.get("wcid"):
            return TITLE
        there = self._started()
        return TITLE_ON.format(who=(there["name"] if there is not None else src.get("name")) or src["wcid"])

    @staticmethod
    def holds(_path):
        return False

    @staticmethod
    def holds_base(_wcid):
        return False

    def left(self):
        return self._left

    def side(self):
        return self._side

    def let_go(self):
        """The tab closed: its Undo ended, its keys let go, its timers and threads stopped."""
        if self.closed:
            return
        self.closed = True
        # its filters off before its widgets go: one asked of a child already deleted raises on every
        # event as the tab is destroyed (seen with Python 3.14 and Qt 6.12)
        for watched in (self.lib_note_box.viewport(), self.fx_table.lineEdit()):
            watched.removeEventFilter(self)
        for root in (self, self._left, self._side):
            steps.let_go(root)
        self.history.end()
        app = QCoreApplication.instance()
        try:
            app.aboutToQuit.disconnect(self._shutdown)
        except (RuntimeError, TypeError, AttributeError):
            pass
        self.thumb_timer.stop()
        self.stop_playing()
        self.stop_picked()
        self.stop_effects()
        self.thumbnailer.close()
        self.view.release_gl()
        self.donor_view.release_gl()
        self._shutdown()

    # ---- the panel's parts, placed in the panes ----------------------------------------------
    def _lay_out(self):
        v = self.layout()
        empty(v)                      # the status line, the three columns and the row over them
        self.loaded.hide()
        self.split.hide()
        library, centre = self.split.widget(0), self.centre_split
        # the Base list's own heading is the pane's
        lv = library.layout()
        first = lv.itemAt(0).widget() if lv.count() else None
        if isinstance(first, QLabel):
            first.hide()
        # the donor's list leaves its tab for the left pane; its two ticks stay with the donor
        donor_list = self.donor_split.widget(0)
        rv = donor_list.layout()
        for k in range(rv.count()):
            item = rv.itemAt(k)
            inner = item.layout()
            if inner is not None and inner.indexOf(self.donor_3d) >= 0:
                empty(inner)
                rv.removeItem(inner)
                inner.setParent(None)
                inner.deleteLater()
                break
        pages = []
        for page in (self.donor_split, self.texpane, self.wear, self.templates):
            self.tabs.remove_page(page)
            pages.append(page)
        self.tabs.hide()
        # the left pane: Base and Donor
        self.left_pages = words_pages()
        self.left_pages.addTab(library, BASE_HEAD)
        self.left_pages.addTab(donor_list, DONOR_HEAD)
        self._left = QWidget()
        lw = QVBoxLayout(self._left)
        lw.setContentsMargins(4, 2, 4, 4)
        lw.addWidget(self.left_pages, 1)
        # the right pane: Donor model, Textures, Colours, Templates
        donor = QWidget()
        dv = QVBoxLayout(donor)
        dv.setContentsMargins(0, 0, 0, 0)
        dv.addWidget(self.donor_split, 1)
        ticks = Flow()
        ticks.addWidget(self.donor_3d)
        ticks.addWidget(self.auto_take)
        dv.addLayout(ticks)
        self.donor_page = donor
        self.tabs = words_pages()
        for page, words in zip((donor,) + tuple(pages[1:]), HEADINGS):
            self.tabs.addTab(page, words)
        self.tabs.currentChanged.connect(lambda _i: changed(self.services, self.pid))
        self._side = QWidget()
        sv = QVBoxLayout(self._side)
        sv.setContentsMargins(4, 2, 4, 4)
        sv.addWidget(self.tabs, 1)
        # the middle: its row, the centre, the status line
        self.back_b = QPushButton(BACK)
        self.back_b.setToolTip(BACK_TIP)
        self.back_b.clicked.connect(self.back_to_my_view)
        self.look_line = Elided()
        self.look_line.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.look_line.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        self.base_b = QPushButton(BASE_WEENIE)
        self.base_b.clicked.connect(lambda _c=False: self.make_base_weenie())
        self.put_model_b = QPushButton(PUT_MODEL.format(who="the weenie"))
        self.put_model_b.clicked.connect(lambda _c=False: self.put_model())
        self.put_model_b.hide()       # only for a look sent from a weenie (`_put_model_lights`)
        for w in (self.back_b, self.use_mod, self.one_body, self.base_b, self.put_model_b):
            head.addWidget(w)
        head.addWidget(self.look_line, 1)
        v.addLayout(head)
        v.addWidget(centre, 1)
        v.addWidget(self.status_box)
        # the view's row of tools under it
        upper = centre.widget(0)
        uv = upper.layout()
        uv.removeItem(self.tools)
        self.tools.setParent(None)
        uv.addLayout(self.tools)
        self.templates.name.textChanged.connect(lambda _t: self._look_words())
        self.templates.cid.textChanged.connect(lambda _t: self._look_words())
        self._look_words()
        # the splitters are its own: the panel's are laid out otherwise
        for sp, key in ((self.donor_split, "donor"), (centre, "centre"), (self.part_side, "parts")):
            try:
                sp.splitterMoved.disconnect()
            except (RuntimeError, TypeError):
                pass
            from core import settings
            settings.restore_splitter(sp, TAB_K + key)
            sp.splitterMoved.connect(lambda *_a, sp=sp, key=key: settings.keep_splitter(sp, TAB_K + key))
        # the bar between the body diagram and the picked part's detail: plain to see and to drag; 7 pixels wide as the panel's bars are, its place kept with the splitters above
        self.part_side.setObjectName(PARTS_BAR)
        self._parts_bar()
        theme.listen(self._parts_bar)
        if len(self.donor_split.sizes()) == 2 and self.donor_split.sizes()[0] == 0:
            self.donor_split.setSizes([300, 300])
        # what is loaded goes to the window's status bar
        say = self.loaded.say

        def loaded(text, tip=None, say=say):
            say(text, tip)
            self._loaded_said(text)
        self.loaded.say = loaded
        self._loaded_said(self.loaded.whole)

    def _parts_bar(self):
        """The parts' bar in the theme's colours: a greyed button's words' colour, the tab line's
        under the mouse."""
        c = theme.frame_colours()
        self.part_side.setStyleSheet(PARTS_BAR_SHEET.format(bar=c["faint"], lit=c["tab_line"]))

    def _loaded_said(self, text):
        if not text or text == self._said_loaded or not self.isVisible():
            return
        self._said_loaded = text
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.say(self.pid, text)

    def _look_words(self):
        name = self.templates.name.text().strip()
        cid = self.templates.cid.text().strip()
        words = " · ".join(x for x in (name, f"ClothingBase {cid}" if cid else "") if x)
        self.look_line.setText(words or LOOK_NONE)

    def _apply_text(self):
        super()._apply_text()
        row = getattr(self, "save_on", None)
        if row is not None and self.source is not None:
            row.setText(SAVE_ON.format(who=self.source["name"]))
            self._save_rows()

    def back_to_my_view(self):
        """The weenie tab the look came from while it is open, else the tab shown before this one."""
        if self.back_opener is not None:
            came = self.source.get("tab") if self.source is not None else None
            return self.back_opener(came) if came else self.back_opener()
        return None

    # ---- Save on a look sent from a weenie: saved, then put on the weenie he started on ----
    def file_rows(self):
        """File's rows: on a look sent from a weenie, Save is "Save, and put on <weenie>" whichever heading
        is shown (Ctrl+S and the top bar's Save run it); otherwise as the panel's."""
        rows = super().file_rows()
        if self.source is not None:
            rows = [(self.save_on, "save")] + rows[1:]
        return rows

    def _save_rows(self):
        super()._save_rows()
        row = getattr(self, "save_on", None)
        if row is not None:
            row.setEnabled(self.save_b.isEnabled())
            who = self.source["name"] if self.source is not None else "the weenie"
            row.setToolTip(SAVE_ON_TIP.format(who=who) if row.isEnabled() else self.save_b.toolTip())

    def _started(self):
        """The open weenie tab the look came from - {"tab", "name", "wcid", "read_only", "setup"} - or None
        when it was closed since."""
        handoff = self.services.get("handoff")
        tabs = handoff.fetch_weenie_tabs() if handoff is not None else None
        came = self.source.get("tab") if self.source is not None else None
        return next((t for t in tabs or () if came and t["tab"] == came), None)

    def save_to_weenie(self):
        """Save, on a look sent from a weenie: the look written as a save writes it - a changed look as
        a ClothingBase for that weenie in the mod's folder, live, asking only over a file that is not the
        look open (`save_template`); one that only picks another colouring or Shade writes no file - and
        then put on the weenie he started on (`_put_on_started`). With no weenie it came from, the
        panel's Save as template…. Says what it did when it did not start a save."""
        src = self.source
        if src is None:
            return self.quick_save()

        def no(why):
            return self._say_line(why)
        self._saving = None
        if not self.mod_folder:
            return no("Not saved: set the mod's folder first: Folders \u25b8 Clothing mod folder")
        if self.target is None or self.scene is None or self.target[0] == "gfx":
            return no("Nothing is shown to save: pick a wearable or a Setup first")
        if self.target[0] == "wear" and not self.target[1].get("cloth"):
            return no("The body wears nothing to save: pick a wearable")
        there = self._started()
        if there is not None and there["read_only"]:
            return no(READ_ONLY.format(who=there["name"]))
        self._saving = {"src": dict(src), "tables": self._setup_tables(),
                        "translucency": self.translucency_edit()}
        if self._edits() != self.asis:
            # a changed look: a ClothingBase for this weenie alone, the one made for it before or a new id
            self._fill_templates()
            cid = self._own_cid() or self.free_id
            self.applying = True
            said = self.save_template(src["name"], f"0x{cid:08X}" if cid else "")
            if said:
                self.applying, self._saving = False, None
            return said
        return self._put_on_started(self._plain_note(src).properties(), None)

    def _setup_tables(self):
        """(Setup, its default MotionTable, SoundTable, PhysicsScriptTable) for the Setup shown, as the dat
        has them (`Scene.default_tables`), or None for a body wearing something or a scene not yet of it."""
        t, scene = self.target, self.scene
        if t is None or t[0] != "setup" or scene is None or scene.request.get("setup") != t[1]:
            return None
        return (t[1],) + tuple(scene.default_tables)

    def _with_tables(self, rows, tables, setup, had):
        """The look's rows, and for a Setup other than the weenie's (`had`) its default tables (`SETUP_TABLES`),
        each one the Setup has; with the words saying what became the new model's and what was kept."""
        if not setup or setup == had:
            return rows, ""
        if tables is None or tables[0] != setup:
            tables = (setup, 0, 0, 0)
        took = [(name, ty, v) for (name, ty), v in zip(SETUP_TABLES, tables[1:]) if v]
        kept = [name for (name, _ty), v in zip(SETUP_TABLES, tables[1:]) if not v]
        rows = [r for r in rows if (r[0], r[1]) not in {("weenie_properties_d_i_d", ty) for _n, ty, _v in took}]
        rows += [("weenie_properties_d_i_d", ty, v) for _n, ty, v in took]
        return rows, (PUT_SETUP.format(names=_listed(["Setup"] + [n for n, _t, _v in took]), setup=setup)
                      + (PUT_KEPT.format(names=_listed(kept)) if kept else ""))

    def _give(self, t, path):
        """A look saved for Save (`_template_saved`, `applying`): put on the weenie it came from."""
        if self.source is not None:
            self.source["made"] = t.note.cloth
        return self._put_on_started(t.note.properties(), t.note.cloth)

    def _template_saved(self, got):
        if self._saving is not None and not got.get("problem") and not got.get("left"):
            # what the file held before and after this save, for the weenie's Undo
            self._saving["file"] = {"path": got["path"], "before": got.get("before"), "after": got.get("after")}
        super()._template_saved(got)
        if got.get("problem"):
            self._saving = None

    def _put_on_started(self, rows, cid):
        """The look's properties on the weenie tab he started on, unsaved, one Undo step there; this tab
        stays shown. Its tab closed since: warned and asked whether to open it again for it. Says what
        happened in one line, on the status bar and in Activity too."""
        saving, self._saving = self._saving, None
        src = saving["src"] if saving else self.source
        tables = saving.get("tables") if saving else None
        file = saving.get("file") if saving else None
        who = src["name"]
        handoff = self.services.get("handoff")
        saved = WORDS_SAVED.format(cid=cid) if cid else WORDS_PLAIN
        setup = next((v for table, ty, v in rows if (table, ty) == ("weenie_properties_d_i_d", 1)), 0)
        there = self._started()
        rows, setup_words = self._with_tables(rows, tables, setup,
                                              src.get("setup") if there is None else there.get("setup"))
        trans = saving.get("translucency") if saving else None
        if trans is not None:
            # the box changed from the weenie's own: Translucency (float 76) goes in the same step, as
            # typed - 0 too, which ACE sends as it sends none (WorldObject_Networking.cs:504)
            rows = [r for r in rows if (r[0], r[1]) != TRANS_ROW] + [TRANS_ROW + (trans,)]
        look = {"name": who, "source": "the Appearance editor", "rows": rows}
        if cid:
            look.update(written={"cloth": cid, "folder": self.templates_dir()}, on_server=True)
            if file and file.get("after") is not None:
                look["written"]["file"] = file        # Undo on the weenie puts the old file back
        if there is None:
            if not self.ask_reopen(REOPEN_TITLE.format(who=who), REOPEN_ASK.format(saved=saved + ".", who=who)):
                return self._say_line(REOPEN_NO.format(saved=saved, who=who))
            path = src.get("file")
            # still being read, the tab saves itself once the look is on it (`save_after`)
            got = handoff.send_look_reopen(path, dict(look, save_after=True)) if path and handoff is not None else None
            if not got or got.get("tab") is None:
                return self._say_line(REOPEN_NO_FILE.format(saved=saved, who=who) if not path else
                                      PUT_REFUSED.format(saved=saved, who=who, why=(got or {}).get("said", "")))
            if self.source is not None and self.source.get("wcid") == src.get("wcid"):
                self.source["tab"] = got["tab"]       # Back to my view, and the next Save, go to it now
            self._trans_put(src, trans)
            if got.get("waiting"):
                return self._say_line(REOPEN_READING.format(saved=saved, who=who, words=setup_words))
            line = _with_words(REOPENED.format(saved=saved, who=who), setup_words)
            if str(got.get("said", "")).startswith("Set "):
                line = self._then_save(got["tab"], who, line, got.get("unsaved"))
            return self._say_line(line)
        said = handoff.send_look_to(there["tab"], look)
        if said.startswith("Set "):
            self._trans_put(src, trans)
            line = _with_words(PUT_SAVED.format(cid=cid, who=who) if cid else PUT_PLAIN.format(who=who),
                               setup_words)
            line = self._then_save(there["tab"], who, line, there.get("unsaved"))
        elif "already" in said:
            line = PUT_HAD.format(cid=cid, who=who) if cid else PUT_HAD_PLAIN.format(who=who)
        else:
            line = PUT_REFUSED.format(saved=saved, who=who, why=said)
        return self._say_line(line)

    def _trans_put(self, src, trans):
        """The Translucency put on the weenie: what it has now, so the box no longer counts as a change."""
        if trans is not None and self.source is not None and self.source.get("wcid") == src.get("wcid"):
            self.source["translucency"] = trans

    def _then_save(self, tab, who, line, unsaved):
        """The look on the weenie's tab: the weenie saved too, through that tab's own Save
        (`core.handoff.send_save_weenie`). When the
        tab had other edits not saved (`unsaved`) he is asked first: save it with all its edits, or leave
        it unsaved with the look on it. A save refused or failed leaves the look on it unsaved,
        the line saying why. `line` ends " - the weenie is not saved."; the line as it ends now."""
        lead = line[:-len(NOT_SAVED)] if line.endswith(NOT_SAVED) else line.rstrip(".")
        if unsaved and not self.ask_save_weenie(ASK_SAVE_TITLE.format(who=who),
                                                ASK_SAVE.format(line=lead + ".", who=who)):
            return lead + WEENIE_KEPT
        handoff = self.services.get("handoff")
        got = handoff.send_save_weenie(tab) if handoff is not None else {"saved": False, "said": ""}
        if got["saved"]:
            return lead + WEENIE_SAVED
        why = (got.get("said") or "").strip()
        why = why[len("Not saved: "):] if why.startswith("Not saved: ") else why
        return lead + WEENIE_NOT_SAVED.format(why=why.rstrip(".") or WEENIE_WHY)

    # ---- the model shown put on the weenie it came from ------------
    def _model_offer(self):
        """(the Setup shown and its default tables, the button's tip) or (None, why it is greyed)."""
        who = self.source["name"] if self.source is not None else "the weenie"
        t = self.target
        if t is not None and t[0] == "wear":
            return None, PUT_MODEL_WEAR.format(who=who)
        if t is None or t[0] != "setup":
            return None, "Nothing is shown to put on it: pick a Setup in the Base library first"
        tables = self._setup_tables()
        if tables is None:
            return None, PUT_MODEL_WAIT
        return tables, PUT_MODEL_TIP.format(setup=t[1], who=who)

    def _put_model_lights(self):
        """"Put this model on <weenie>": shown only on a look sent from a weenie, lit with
        what it would set, or greyed with why not."""
        b = getattr(self, "put_model_b", None)
        if b is None or self.closed:
            return
        src = self.source
        if src is None or not src.get("wcid"):
            b.hide()
            return
        tables, words = self._model_offer()
        b.setText(PUT_MODEL.format(who=src["name"]))
        b.setEnabled(tables is not None)
        b.setToolTip(words)
        b.show()

    def put_model(self):
        """"Put this model on <weenie>": the Setup shown, with its own MotionTable, SoundTable
        and PhysicsEffectTable as Save takes them for a switched model (`_with_tables`), set on the weenie he
        pressed "Edit appearance" on, as an edit on its tab, one Undo step there. Nothing of the look, no
        file written, the weenie not saved. Its tab closed since: asked whether to open it again, as Save
        asks. Says what it did in one line."""
        src = self.source
        if src is None or not src.get("wcid"):
            return self._say_line("No weenie to put the model on: press \"Edit appearance\" on a weenie's tab")
        who = src["name"]
        tables, why = self._model_offer()
        if tables is None:
            self._put_model_lights()
            return self._say_line(PUT_MODEL_NOT.format(who=who, why=why))
        setup = tables[0]
        handoff = self.services.get("handoff")
        there = self._started()
        had = src.get("setup") if there is None else there.get("setup")
        rows, words = self._with_tables([("weenie_properties_d_i_d", 1, setup)], tables, setup, had)
        look = {"name": who, "source": "the Appearance editor", "rows": rows}
        if there is None:
            title = MODEL_REOPEN_TITLE.format(who=who)
            if not self.ask_reopen(title, MODEL_REOPEN_ASK.format(who=who, setup=setup)):
                return self._say_line(MODEL_REOPEN_NO.format(who=who))
            path = src.get("file")
            got = handoff.send_look_reopen(path, look) if path and handoff is not None else None
            if not got or got.get("tab") is None:
                return self._say_line(PUT_MODEL_NOT.format(who=who, why=(got or {}).get("said") or
                                                           "its tab was closed, and it has no file to open again"))
            if self.source is not None and self.source.get("wcid") == src.get("wcid"):
                self.source.update(tab=got["tab"])      # its next press and Save go to it
            return self._say_line(MODEL_REOPENED.format(who=who, setup=setup, words=words))
        said = handoff.send_look_to(there["tab"], look)
        if said.startswith("Set "):
            return self._say_line(PUT_MODEL_DONE.format(who=who, setup=setup, words=words))
        if "already" in said:
            return self._say_line(PUT_MODEL_HAD.format(who=who, setup=setup))
        return self._say_line(PUT_MODEL_NOT.format(who=who, why=said))

    def _say_line(self, text):
        """One line: the tab's status line, the Templates heading's, and the window's status bar (and so
        Activity). A scene still to come for what was asked before it (the tab shown again) does not write
        over it (`quiet_number`, as after a save into the mod's folder)."""
        self.quiet_number = self.number
        self.status.setText(text)
        self.templates.said.setText(text)
        menu = self.services.get("filemenu")
        if menu is not None:
            menu.say(self.pid, text)          # the status bar's line, kept in Activity
        return text

    def wear_item(self, req):
        """A weenie's look, as the panel shows it, remembering the weenie tab's file (Save opens it again
        when its tab was closed since); read again from disk, the weenie tab and file it came from kept."""
        before = self.source
        said = super().wear_item(req)
        src = self.source
        if src is not None and src is not before:
            if req.get("path") and req.get("tab"):
                src["file"] = req["path"]
            elif before is not None and not req.get("tab") and before.get("wcid") == src.get("wcid"):
                for key in ("tab", "file"):
                    if before.get(key) and not src.get(key):
                        src[key] = before[key]
        return said

    # ---- a look file asked for ------------------------------------------------------------------
    def show_file(self, path):
        """Show the look in a file - Explorer ▸ Clothing mods' double click: opened as a template is
        (`open_template`), saying so when the file is not a look the toolkit made. Before the dat is
        read it waits for it."""
        if self.index is None:
            self.pending_file = path
            return self._say_template("The Appearance editor shows it once its dat is read")
        t = tailor.read_template(path, tailor.IN_PROJECT)
        name = os.path.basename(path)
        if t is None:
            said = f"Not shown: {name} carries no ACToolkit note, so it is not a look saved here"
        elif t.problem:
            said = f"Not shown: {name} cannot be read: {t.problem}"
        else:
            self.templates.pick(t.path)
            return self.open_template(t)
        self.status.setText(said)
        return self._say_template(said)

    # ---- a base weenie from the model shown (item 25 of walkthrough) -----------------------
    def _view_words(self):
        super()._view_words()         # every scene shown and every look sent comes through here
        self._base_lights()
        self._put_model_lights()

    def _shelf_ready(self, got):
        if got.get("library") != "project":
            self._base_firsts = BW.firsts(got.get("rows") or ())
            self._base_said = got.get("said") or ""
        super()._shelf_ready(got)
        self._base_lights()

    def _projects_changed(self, what):
        super()._projects_changed(what)
        self._base_lights()

    def _base_offer(self):
        """(the Base ACE row to copy, what pressing would make) or (None, why the button is greyed): the
        first Base ACE weenie with the Setup shown (the library's rows), its kind, and the current
        project's next free WCID for that kind."""
        setup = self.shown_setup()
        if not setup:
            return None, BW.NO_MODEL
        if self._base_firsts is None:
            if self.index is not None and BASE_KEY not in self.shelf_asked:
                self.shelf_asked[BASE_KEY] = True     # a by-id list shown: Base ACE's rows not yet asked for
                self.want_shelf.emit({"library": "base"})
            return None, BW.READING
        row = self._base_firsts.get(setup)
        if row is None:
            return None, (self._base_said if not self._base_firsts and self._base_said
                          else BW.NO_BASE.format(setup=setup))
        wcid = row[looks.WCID]
        if wcid not in self._base_kinds:
            try:
                self._base_kinds[wcid] = BW.read_base(wcid)[2]
            except BW.BaseWeenieError as exc:
                self._base_kinds[wcid] = (None, BW.NOT_READ.format(wcid=wcid, name=row[looks.NAME], why=exc))
        kind = self._base_kinds[wcid]
        if isinstance(kind, tuple):
            return None, kind[1]
        got, why = BW.offer(self.projects, row, kind)
        if got is None:
            return None, why
        return row, BW.OFFER.format(wcid=wcid, name=row[looks.NAME], setup=setup, project=got["project"],
                                    new=got["wcid"], cls=got["class_name"], said=got["said"])

    def _base_lights(self):
        """The button lit with what it would make, or greyed with why not."""
        b = getattr(self, "base_b", None)
        if b is None or self.closed:
            return
        row, words = self._base_offer()
        b.setEnabled(row is not None)
        b.setToolTip(words)

    def make_base_weenie(self):
        """A copy of the first Base ACE weenie with the Setup shown, under the current project's next
        free WCID for its kind, written into the project's folder at once (`core.weenie.baseweenie.make`),
        then opened as a weenie tab through the hand-off. Nothing of the look built here goes on it.
        Says what it did in one line, as Save does."""
        row, words = self._base_offer()
        if row is None:
            self._base_lights()
            return self._say_line("No base weenie made: " + words)
        try:
            path, _wcid, made = BW.make(self.projects, row, self.services.get("lookups"),
                                        confirm=self.ask_base_check)
        except BW.BaseWeenieError as exc:
            self._base_lights()
            return self._say_line(f"No base weenie made: {exc}")
        handoff = self.services.get("handoff")
        opened = handoff.send_open_file(path) if handoff is not None else "No weenie tab could open it."
        self._base_lights()
        return self._say_line(BASE_MADE.format(made=made, opened=opened))

    # ---- shown and hidden -----------------------------------------------------------------------
    def hideEvent(self, event):
        self.thumb_timer.stop()       # nothing asked of the worker while another tab is shown
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.closed:
            self.thumb_timer.start()
            self._loaded_said(self.loaded.whole)
            self._base_lights()       # another panel may have used the number it offered

    # ---- the cleaner Textures heading's lines ---------------------------------------------------
    def _fill_textures(self, *a):
        super()._fill_textures(*a)
        self.texpane.grid.setToolTip(self.texpane.what.text())
        self._texture_lines()

    def _thumb_ready(self, oid, got):
        super()._thumb_ready(oid, got)
        if oid in (self.shown_texture(), self._picked_tid()):
            self._texture_lines()

    def _facts(self, facts):
        super()._facts(facts)
        self._texture_lines()

    def _picked_tid(self):
        index = self.texpane.grid.currentIndex()
        return index.data(Qt.UserRole) if index.isValid() else self.shown_texture()

    def _texture_lines(self):
        """The picked surface's line over the search, and the picked texture's under the grid."""
        pane = self.texpane
        shown = self.shown_texture()
        if self.part is None or self.surface is None or shown is None:
            pane.show_surface(None, "No part picked" if self.part is None else "No texture on this part",
                              "")
        else:
            from core.dat import slots
            part = slots.slot_name(self.part, self.scene.body if self.scene else None)
            icon = self.worn_icons.get((self.part, shown)) or self.icons.get(shown)
            _p, w, h = self.textures.get(shown, (0, 0, 0))
            pane.show_surface(icon.pixmap(96, 96) if icon is not None else None,
                              f"{part} · surface 0x{self.surface[0]:08X}",
                              f"0x{shown:08X} · {w}x{h}")
        tid = self._picked_tid()
        if tid is None:
            pane.show_picked_texture("", [])
            return
        _p, w, h = self.textures.get(tid, (0, 0, 0))
        words = f"0x{tid:08X} · {w}x{h}"
        users = []
        if self.facts is not None:
            uses = self.facts.get("uses") or {}
            ids = list(uses.get("setups", {}).get(tid, [])) + list(uses.get("wearables", {}).get(tid, []))
            users = [self.label_of(u) for u in ids]
            names = [u.split("  ", 1)[-1] for u in users[:2]]
            words += f" · used by {len(users):,}" + (": " + ", ".join(names) if names else "")
        elif self.isVisible():
            self.facts_ready(True, False)     # who uses it: read once per dat on the worker
        pane.show_picked_texture(words, users)

    # ---- Undo and Redo ----------------------------------------------------------------------------
    def _look_state(self):
        t = self.target
        if t is None:
            return None
        if t[0] == "wear":
            base = ("wear", t[1].get("body"), t[1].get("cloth"))
            colours = t[1]
        else:
            base = (t[0], t[1])
            colours = self.colours
        key = (base, repr(self.opened), repr(self.look_file),
               self.source.get("wcid") if self.source else None, repr(self.look_kept))
        return key, dict(self.models_over), dict(self.textures_over), copy.deepcopy(colours)

    def _ask(self, new_target=False, quiet=False):
        super()._ask(new_target, quiet)
        if self._restoring or self.history is None:
            return
        state = self._look_state()
        if state is None:
            return
        if state[0] != self._base_key or not self.history.started():
            self._base_key = state[0]
            self.history.start(state)
        else:
            before = self.history.states[self.history.at][0]
            words = (STEP_MODEL if before[1] != state[1] else STEP_TEXTURE if before[2] != state[2]
                     else STEP_COLOURS)
            self.history.record(state, words)
        self._history_lights()

    def undo(self):
        got = self.history.undo() if self.history.started() else None
        if got is not None:
            self._restore(got[0])
        self._history_lights()
        return got is not None

    def redo(self):
        got = self.history.redo() if self.history.started() else None
        if got is not None:
            self._restore(got[0])
        self._history_lights()
        return got is not None

    def _restore(self, state):
        key, models, textures, colours = state
        base = key[0]
        self._restoring = True
        try:
            self.models_over, self.textures_over = dict(models), dict(textures)
            if base[0] == "wear" and colours is not None:
                self._restore_wear(colours)
            else:
                if colours is not None and colours.get("creature"):
                    w = self.wear
                    w.quiet = True
                    w.load_creature(colours.get("extra") or [], colours.get("shade"), colours.get("base"))
                    w.base_by_hand = bool(colours.get("base_by_hand"))
                    w.quiet = False
                    self.colours = w.request()
                else:
                    self.colours = colours
                self._ask()
        finally:
            self._restoring = False

    def _restore_wear(self, req):
        from .wearing import STEPS
        w = self.wear
        w.quiet = True
        w.pieces = {g: [list(p) for p in ps] for g, ps in (req.get("pieces") or {}).items()}
        w.extra = [[ps, o, n] for ps, ranges in req.get("extra") or [] for o, n in ranges]
        w.under = [list(u) for u in req.get("under") or []]
        template = req.get("template")
        at = w.option.findData(template) if w.option.count() else -1
        if at >= 0:
            w.option.setCurrentIndex(at)
        else:
            w.template = template
        w._set_shade(req.get("shade"))
        w.skin.setValue(round((req.get("skin") or 0.0) * STEPS))
        w._fill_under_pick()
        w.quiet = False
        self._wear(w.request())

    def _history_lights(self):
        """Undo and Redo lit or greyed, their tips naming the step; File and Edit told."""
        if self._lights():
            changed(self.services, self.pid)

    def _lights(self):
        h = self.history
        if h is None:
            return False
        u = h.undo_words() if h.started() else None
        r = h.redo_words() if h.started() else None
        row = getattr(self, "undo_row", None)
        if row is None:
            return False
        self.undo_row.setEnabled(u is not None)
        self.undo_row.setToolTip(f"Undo {u}" if u else NO_UNDO)
        self.redo_row.setEnabled(r is not None)
        self.redo_row.setToolTip(f"Redo {r}" if r else NO_REDO)
        return True

    def edit_rows(self):
        self._lights()
        return [(self.undo_row, "undo"), (self.redo_row, "redo")]


def _with_words(line, words):
    """The words on a Setup switched put before the line's " - the weenie is not saved."."""
    return line[:-len(NOT_SAVED)] + words + NOT_SAVED if words and line.endswith(NOT_SAVED) else line + words


def _listed(names):
    """"A", "A and B", "A, B and C"."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def ask_warned(parent, title, text):
    """A warning that asks, Yes or No, the default No (`core.prompts.warning_box`)."""
    box = prompts.warning_box(parent, title, text, QMessageBox.Yes | QMessageBox.No)
    box.setDefaultButton(QMessageBox.No)
    return box.exec() == QMessageBox.Yes


def ask_save(parent, title, text):
    """Save the weenie too, or leave it unsaved (`_then_save`): a warning, the default "Leave it unsaved"
    (`core.prompts.warning_box`). True to save."""
    box = prompts.warning_box(parent, title, text)
    yes = box.addButton(ASK_SAVE_YES, QMessageBox.AcceptRole)
    no = box.addButton(ASK_SAVE_NO, QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.exec()
    return box.clickedButton() is yes


def build(services, tab_id, opener=None):
    return AppearanceTab(services, tab_id, opener)
