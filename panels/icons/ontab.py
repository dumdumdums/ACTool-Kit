"""The Icon Editor on a weenie's tab (step 11 of the window's rebuild, piece 1).

"Edit Icon" in a weenie tab's Inspector, and Tools ▸ Icon Editor while a weenie tab is shown, show
the Icon Editor on that weenie's own tab: a heading "Icon Editor" in its bar beside the weenie's
property headings, the tab staying the weenie's. This panel offers a part of the kind
`core.panes.HEADINGS` (`meta.py`); the shell lends every weenie tab a maker for it
(`Frame._icon_headings`), as it lends the Relative placement generator's and the NPC Builder's, so
neither panel imports the other. What `build` gives back - a "companion" - is all the weenie tab
knows of it (`panels/weenie/iconheads.py`):

* `page`: the middle of the heading - today's Icon Editor (`IconsPanel`, made with the tab's id),
  laid out as the drawing has it: one line with the dat's file name and Portal / Highres, the
  search box with Group and Size, then the grid. Nothing is written twice: the same widgets and
  words, laid out again (`IconsPanel._tab_side`).
* `side_part()`: the right pane while the heading is shown, two headings - Layers (today's Editor
  tab, with "From this weenie" and "Put on this weenie" at its foot) and Details (today's Details
  tab, with Load all icons and Clear previews at its foot) - in place of the weenie's Inspector
  and References.
* the layers go to and come from the tab itself (`icon_layers`, `icon_put`), not through the
  hand-off: "Put on this weenie" is one step of the tab's Undo, marked Modified, saved by nothing
  but the tab's own Save.
* the status line's words go to the window's status bar and Activity (`filemenu.say`, under the
  tab's id), with no line in the pane.

Its thread (the icon reader, `worker.py`) is started when the dat opens, which is when the
heading is first shown, and asked for pictures only while the grid is on screen; it is stopped when
the tab closes (`let_go`) or the program quits.
"""
from .view import IconsPanel

LOADED = "{title}: its icon layers are on the Icon Editor heading"


class IconHeading:
    """The Icon Editor over one weenie tab."""

    def __init__(self, services, host):
        self.services = services or {}
        self.host = host
        self.panel = IconsPanel(self.services, on_tab=getattr(host, "tab_id", None) or "icons", say=self.say)
        self.page = self.panel
        comp = self.panel.composer
        comp.fetch = host.icon_layers         # From this weenie: the tab's weenie, unsaved edits and all
        comp.put = host.icon_put              # Put on this weenie: one step of the tab's Undo

    def side_part(self):
        return self.panel.tab_side

    def say(self, text):
        """The words the whole panel's status line would hold: the window's status bar and Activity."""
        fm = self.services.get("filemenu")
        if fm is not None and text:
            fm.say(getattr(self.host, "tab_id", None) or "icons", text)

    def load(self):
        """Edit Icon: Layers shown with the tab's weenie's layers in it. What it did, in words."""
        panel = self.panel
        panel.side_tabs.setCurrentWidget(panel.composer)
        if panel.composer.load_from_weenie():
            said = LOADED.format(title=self.host.tab_title())
        else:
            said = panel.composer.note.text()
        panel.status.setText(said)
        return said

    def export_rows(self):
        """File ▸ Export ▸ while the heading is shown (piece 2): the Icon Editor's two PNG rows."""
        return self.panel.export_rows()

    def let_go(self):
        """The tab closed: the reader's thread stopped, the previews written out, the dat closed."""
        self.panel._shutdown()


def build(services, host):
    """The shell's maker (`Frame._icon_headings`): the Icon Editor over a weenie's tab."""
    return IconHeading(services, host)
