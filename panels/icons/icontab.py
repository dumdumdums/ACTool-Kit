"""The Icon Editor as a tab of its own, for browsing (step 11 of the window's rebuild, piece 2, its right window).

With no weenie tab shown, Tools ▸ Icon Editor opens this tab, "Icon Editor", or shows it when it is
open: one at a time (the shell's `icon_tool` and `open_tool`; this panel offers it as a `core.panes.TOOL`
part of its own title, `meta.py`). With a weenie tab shown, Tools ▸ Icon Editor still shows the heading
on that tab (`ontab.py`). The panel is out of the panel list since this piece: nothing opens it whole.

**Today's panel, laid out as the heading lays it out.** The tab is an `IconsPanel` made with its tab id
(`on_tab`), as the heading's is: the middle the dat's line with Portal / Highres, the search row with
Group and Size, and the grid; the right pane (`side()`), titled "Icon Editor" (`side_heading`), its two
headings Layers and Details. It takes nothing else: the Explorer and the bottom dock stay as they are
(no `own_panes`). There is no weenie here (`alone`): "From this weenie" and "Put on this weenie" are
greyed, each with a tip, and a small line under them says why (`compose.ALONE_LINE`).

**File** holds New ▸, Save everything not saved, and Export ▸ with the Icon Editor's two picture saves
under a small heading (`export_rows`, shared with the heading). The status line's words go to the
window's status bar and Activity under the tab's id, as the heading's do.

**Where the work happens**: as on the panel, on its reader's thread, started when the dat opens and
asked for pictures only while the tab is shown (`IconsPanel._ask_for_visible`); stopped when the tab
closes (`let_go`) or the program quits.
"""
from core.fileact import FileRow

from .view import IconsPanel

TITLE = "Icon Editor"
NEW_WORDS, EXPORT_WORDS, SAVE_ALL_WORDS = "New ▸", "Export ▸", "Save everything not saved"
NEW_TIP = "New: a weenie, an NPC, a quest and the rest, as + New lists them"
EXPORT_TIP = "Export: the Icon Editor's pictures as PNG files"


class IconTab(IconsPanel):
    """The Icon Editor's tab of its own: the panel, its right column the frame's right pane."""
    alone = True                         # no weenie: From this weenie and Put on this weenie greyed
    path = ""                            # it holds no file
    closed = False

    def __init__(self, services, tab_id, opener=None):
        super().__init__(services, on_tab=tab_id, say=self._tell)
        self.tab_id = tab_id
        self.opener = opener
        self.new_row = FileRow(NEW_WORDS, self, tip=NEW_TIP, layout=True, submenu="new")
        self.save_all_row = FileRow(SAVE_ALL_WORDS, self, enabled=False, layout=True)   # the shell's own goes here
        self.export_row = FileRow(EXPORT_WORDS, self, tip=EXPORT_TIP, layout=True)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.offer(tab_id, self.file_rows)

    # ---- what the frame asks of a tab --------------------------------------------------------
    @staticmethod
    def tab_title():
        return TITLE

    @staticmethod
    def holds(_path):
        return False

    @staticmethod
    def holds_base(_wcid):
        return False

    def side(self):
        return self.tab_side

    @staticmethod
    def side_heading():
        """The right pane's title while the tab is shown."""
        return TITLE

    def file_rows(self):
        """File on the tab: New ▸, Save everything not saved, Export ▸ (the Icon Editor's two PNG rows
        under their small heading)."""
        self.export_row.submenu = tuple(self.export_rows())
        return [(self.new_row, "new"), (self.save_all_row, "save_all"), self.export_row]

    def _tell(self, text):
        fm = self.services.get("filemenu")
        if fm is not None and text:
            fm.say(self.on_tab, text)

    def let_go(self):
        """The tab closed: the reader's thread stopped, the previews written out, the dat closed."""
        if self.closed:
            return
        self.closed = True
        self._shutdown()


def build(services, tab_id, opener=None):
    return IconTab(services, tab_id, opener)
