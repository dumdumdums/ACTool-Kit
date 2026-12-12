"""A weenie's tab: the Icon Editor beside the weenie's own headings (step 11 of the window's
rebuild, piece 1).

"Edit Icon" at the foot of the Inspector, and Tools ▸ Icon Editor while this tab is shown, ask the
shell's maker (`icon_maker`, lent by `Frame.open_item`: this panel imports nothing of the Icon
Editor's) for the heading, the first time, and show it. What comes back - a "companion" - is the
Icon Editor's `IconHeading` (`panels/icons/ontab.py`), and this module is all the weenie tab knows of it:

* its page, a heading "Icon Editor" last in the tab's bar, after the weenie's own headings; kept for the tab's life
  once made.
* its right pane: while the heading is shown, the companion's - Layers and Details - in place of
  the weenie's Inspector and References, the foot's Edit appearance and Edit Icon hidden with them; the pane's title "Icon Editor" (`side_heading`, which the shell
  reads when `side_heading_changed` is said). Any other heading puts Inspector and References back.
* one weenie: "From this weenie" reads the tab's weenie as it is now, unsaved edits and all
  (`icon_layers`); "Put on this weenie" puts the layers on it (`icon_put`) as one step of the tab's
  Undo, Modified, nothing saved: Save stays the tab's.
* File ▸ Export ▸ (piece 2): the Icon Editor's two PNG rows under a small heading "Icon Editor" - the
  companion's own (`export_rows`) while the heading is shown, lit when it has something to save;
  otherwise stand-ins with the same words, greyed with a tip saying how to show it (`icon_export_rows`).
  Listed on every weenie tab while the window has an Icon Editor to lend.
"""
from core.fileact import FileRow
HEADING = "Icon Editor"
NOT_SAVED = "Not saved: the Icon Editor's layers could not be put on this weenie: {why}"
PUT_STEP = "Icon Editor: icon layers"     # the step of Undo "Put on this weenie" makes
NO_EDITOR = "This window has no Icon Editor to show"
NOT_SHOWN = "The Icon Editor could not be shown: {why}"
SHOWN = "{title}: the Icon Editor heading"
# File ▸ Export ▸'s rows while the heading is not shown: the Icon Editor's words (`panels/icons/view.py`),
# greyed (step 11, piece 2; a suite checks the two agree)
RESULT_PNG, PICKED_PNG = "The result as a PNG\u2026", "The picked icon as a PNG\u2026"
NOT_SHOWN_TIP = "Lit while this tab's Icon Editor heading is shown: Edit Icon, or Tools \u25b8 Icon Editor, shows it"
EXPORT_TIP = "Export: the Icon Editor's pictures as PNG files"


class IconHeadings:
    """Mixed into `WeenieTab`."""
    icon_maker = None         # (host) -> companion or None: lent by the shell
    icon = None               # the companion, once made

    def icon_shown(self):
        """Whether the Icon Editor heading is the one shown."""
        return self.icon is not None and self.tabs.currentWidget() is self.icon.page

    def side_heading(self):
        """The right pane's title while this tab is shown: "" for its own ("Inspector")."""
        return HEADING if self.icon_shown() else ""

    def icon_show(self, load=True):
        """Edit Icon, and Tools ▸ Icon Editor on this tab: the heading shown (made the first time),
        with this weenie's layers in it (`load`). What it did, in words."""
        if self.icon is None:
            if self.icon_maker is None or self.closed:
                return NO_EDITOR
            try:
                comp = self.icon_maker(self)
            except Exception as exc:              # noqa: BLE001 - a broken heading, not a broken tab
                said = NOT_SHOWN.format(why=f"{type(exc).__name__}: {exc}")
                self.status.setText(said)
                return said
            if comp is None:
                return NO_EDITOR
            self.icon = comp
            self.tabs.addTab(comp.page, HEADING)
            self.tabs.currentChanged.connect(lambda _i: self._icon_side())
        self.tabs.setCurrentWidget(self.icon.page)
        self._icon_side()
        if load and self.weenie is not None:
            return self.icon.load()
        self._icon_wants_load = bool(load)    # still being read: its layers once it is (`icon_read`)
        return SHOWN.format(title=self.tab_title())

    def icon_read(self):
        """The weenie is read: the layers asked for while it was still being read (Tools \u25b8 Icon Editor on a
        weenie tab still reading its file), loaded now."""
        if getattr(self, "_icon_wants_load", False) and self.weenie is not None and self.icon is not None:
            self._icon_wants_load = False
            said = self.icon.load()
            self.status.setText(said)

    def _icon_side(self):
        """The right pane as the heading shown wants it: the companion's Layers and Details while
        it is the Icon Editor, the weenie's own (or a generator heading's, or a saved NPC's
        Preview) otherwise."""
        if self.icon is None or self._side is None:
            return
        on = self.icon_shown()
        part = self.icon.side_part()
        if not self._side.isAncestorOf(part):
            self.side_add(part)
        part.setVisible(on)
        npc_on = bool(getattr(self.npc, "look_ok", False))
        own = getattr(self, "own_side", None)
        if own is not None:
            own.setVisible(not on and not self.gen_shown() and not npc_on)
        npart = self.npc.side_part() if self.npc is not None else None
        if npart is not None and self._side.isAncestorOf(npart):
            npart.setVisible(npc_on and not on)
        self._foot_follow()
        self.side_heading_changed.emit()

    def icon_put(self, chosen):
        """"Put on this weenie": the layers on the tab's weenie, one step of its Undo. What it did."""
        self.next_step(PUT_STEP)
        try:
            return self.apply_icon_layers(chosen)
        finally:
            self._step_note = None            # nothing changed: no step, and no note left for the next

    def icon_save_row(self):
        """Save (File ▸ Save, Ctrl+S) while the Icon Editor heading is shown: "Put on this weenie", then the
        tab's own Save, as one action. If the layers cannot be put on, nothing is saved and the line
        says why."""
        comp = self.icon.panel.composer if self.icon_shown() else None
        if comp is None:
            return self.save_current()
        chosen, bad = comp.chosen()
        if bad:
            return self._icon_not_saved("; ".join(bad))
        if not chosen:
            return self.save_current()                  # nothing composed: Save as it always was
        if self._open_job is not None or self.weenie is None or self.stock is not None:
            return self._icon_not_saved(comp.add_to_weenie() or "")   # its own refusal, said
        comp.add_to_weenie()
        return self.save_current()

    def _icon_not_saved(self, why):
        said = NOT_SAVED.format(why=why)
        self.status.setText(said)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.say(self.tab_id, said)
        return False

    def icon_let_go(self):
        if self.icon is not None:
            self.icon.let_go()

    def icon_export_rows(self):
        """File ▸ Export ▸'s rows for the Icon Editor: the companion's while its heading is shown, else
        greyed stand-ins saying how to show it; None when the window has no Icon Editor to lend."""
        if self.icon_maker is None:
            return None
        if self.icon is not None and self.icon_shown():
            return tuple(self.icon.export_rows())
        rows = getattr(self, "_icon_stand_ins", None)
        if rows is None:
            rows = self._icon_stand_ins = (
                FileRow(HEADING, self, layout=True, heading=True),
                FileRow(RESULT_PNG, self, tip=NOT_SHOWN_TIP, enabled=False, layout=True),
                FileRow(PICKED_PNG, self, tip=NOT_SHOWN_TIP, enabled=False, layout=True))
        return rows
