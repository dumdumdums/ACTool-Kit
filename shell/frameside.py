"""Room for a tab: a tool panel's tab (`open_tool`), the right pane hidden or the dock folded for a
tab that asks (`_alone`, `_no_side`, `_give_room`), the panes lent to a tab with its own
(`_lend_panes`), and `back_from`.

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
from PySide6.QtCore import QModelIndex

from core import panes as P
from core import theme
from core.sharedpanes import inspector_icon
from core.services import hand

from . import framewords as W
from .framewords import NOT_OPENED


class FrameSide:
    """Room for a tab: the frame's part."""

    def open_tool(self, owner, title, then=None):
        """A panel's tab of its own (`core.panes.TOOL`: Dereth Surface), from its row in the Explorer
        or in Tools: shown when it is open, else made and shown; `then(widget)` after (the Events and
        signals tab told which row to show). Its tab id, or None with the line saying why."""
        tid = self._tool_tabs.get((owner, title))
        if tid in self.part_tabs:
            self.show_tab(tid)
            if then is not None:
                then(self.part_tabs[tid][1])
            return tid
        spec = next((s for s in self.specs if s.id == owner), None)
        try:
            part = next((p for p in P.tools_of(spec) if p.title == title), None) if spec is not None else None
        except ValueError:
            part = None
        if part is None:
            return None
        self._part_count += 1
        tid = f"{owner}:{self._part_count}"
        unsaved = self.services.get("unsaved")
        start = unsaved.mark() if unsaved is not None else 0
        try:
            w = P.load_part(part)(hand(spec, self.services), tid,
                                  lambda p, o=owner, **kw: self.open_item(o, p, **kw))
        except Exception as exc:                   # a broken part, not a broken window
            self.say(NOT_OPENED.format(file=title, why=f"{type(exc).__name__}: {exc}"))
            return None
        if unsaved is not None:                    # its unsaved work, for its × and Modified (AoE hot spots)
            self._unsaved_marks[tid] = range(start, unsaved.mark())
        self.part_tabs[tid] = (owner, w)
        self._pages[tid] = self.stack.addWidget(w)
        self._tool_tabs[(owner, title)] = tid
        self.lend_tools(w)                         # a weenie tab, the Test levers pane, the Explorer's lights
        self.show_tab(tid)
        if then is not None:
            then(w)
        return tid

    def _alone(self, pid):
        """Whether the tab wants the middle to itself: no right pane, the dock folded."""
        entry = self.part_tabs.get(pid) if pid else None
        return entry is not None and bool(getattr(entry[1], "middle_alone", False))

    def _no_side(self, pid):
        """Whether the tab has nothing for the right pane and asks it hidden (a death row's Treasure table
        tab, step 8): only the right pane, the dock left as it is."""
        entry = self.part_tabs.get(pid) if pid else None
        return entry is not None and bool(getattr(entry[1], "no_side", False))

    def _room_hides(self, pid):
        """Whether a pane is hidden for the tab shown, its state left as it is: the right pane
        while a tab that wants the middle to itself, or has nothing for it, is shown."""
        cur = self.current_pid()
        return pid == P.INSPECTOR and (self._alone(cur) or self._no_side(cur))

    def _inspector_why_hidden(self):
        """The words for why the right pane is hidden for the tab shown, or "" when it is not."""
        cur = self.current_pid()
        if self._alone(cur):
            return W.INSPECTOR_TIP_ALONE
        return W.INSPECTOR_TIP_NONE if self._no_side(cur) else ""

    def inspector_clicked(self):
        """The top bar's Inspector button, a toggle as the icon bar's Content is: lit while the
        pane is open, a click folds it; folded or closed, it shows it open (`fold_pane`, `bring_back`, the
        ones View's tick uses). the button and its place. Returns whether the pane is open."""
        pid = P.INSPECTOR
        st = self.pane_states[pid]
        if self._pane_open(pid):
            self.fold_pane(pid, True)
        elif st.closed:
            self.bring_back(pid)
        else:
            self.fold_pane(pid, False)
        self._sync_inspector_button()
        return self._pane_open(pid)

    def open_side(self):
        """A tab asks for the right pane (`side_asked`: the AoE tab's "Choose from the list…"): opened if it
        was folded or closed, as `show_tool_pane` does, and the button lit. Never folds it."""
        st = self.pane_states[P.INSPECTOR]
        if self._inspector_why_hidden():
            return False
        if st.closed:
            self.bring_back(P.INSPECTOR)
        elif st.folded:
            self.fold_pane(P.INSPECTOR, False)
        self._sync_inspector_button()
        return self._pane_open(P.INSPECTOR)

    def _sync_inspector_button(self):
        """Lit while the Inspector is open, greyed with the reason while this tab hides it; View's row says the same."""
        btn = getattr(self, "inspector_button", None)
        st = getattr(self, "pane_states", None)
        if btn is None or st is None or P.INSPECTOR not in self.pane_actions:
            return
        st = st[P.INSPECTOR]
        why = self._inspector_why_hidden()
        btn.setEnabled(not why)
        btn.setChecked(not why and not st.closed and not st.folded)
        if why:
            tip = why
        else:
            tip = W.INSPECTOR_TIP_FOLD if btn.isChecked() else W.INSPECTOR_TIP_OPEN
        btn.setToolTip(tip)
        c = theme.frame_colours()
        btn.setIcon(inspector_icon(c["text"] if btn.isEnabled() else c["faint"]))
        self.pane_actions[P.INSPECTOR].setToolTip(why)

    def _wants_side_open(self, pid):
        """Whether the tab says `side_open`: the right pane is opened by itself while it is shown
        (the Plan's Inspector; AoE hot spots', whose whole form is there)."""
        w = self.part_tabs[pid][1] if pid in self.part_tabs else \
            self.stack.widget(self._pages[pid]) if pid in self._pages else None
        return w is not None and bool(getattr(w, "side_open", False))

    def _open_side_for(self, pid, st):
        """The right pane opened for the tab shown that asks it (`side_open`) and folded back as another is
        shown, to how he had it. a pane he folds by hand while that tab is shown stays folded
        when it is shown again this session (`_side_declined`), until he opens it; one he closed (×) is left
        closed; one he had open stays open."""
        if self._wants_side_open(pid) and pid not in self.popped:
            if st.closed:
                return
            if st.folded and not self._side_opened and not self._side_declined:
                self.fold_pane(P.INSPECTOR, False)
                self._side_opened = True
            elif not st.folded and not self._side_opened:
                self._side_declined = False           # open already, or opened by him: his again
        elif self._side_opened:
            self._side_opened = False
            if st.folded:
                self._side_declined = True            # he folded it on that tab: it stays so
            elif not st.closed:
                self.fold_pane(P.INSPECTOR, True)

    def _give_room(self, pid):
        """The panes as the tab shown wants them: a tab that wants the middle to itself hides the
        right pane (only while it is shown: its state, its width and View's tick stay) and folds the
        bottom dock; another tab shows it again only when this hid it and it is not closed. Its row
        in the Explorer is picked."""
        alone = self._alone(pid)
        hide = alone or self._no_side(pid)    # the tool panes show only on the Projects tab, which is neither
        pane, st = self.panes[P.INSPECTOR], self.pane_states[P.INSPECTOR]
        # only what this hid is shown again: a pane hidden by anything else stays as it was
        if hide and not st.closed and not pane.isHidden():
            pane.hide()                       # Qt keeps its width for its return
            self._room_hid = True
            self._fit_gaps()
        elif not hide and self._room_hid:
            self._room_hid = False
            if not st.closed:
                pane.show()
                self._fit_gaps()
        # a tab with nothing for the right pane that asks it folded (a Spell tab, step 13): folded while it
        # is shown, unfolded with the next tab only when this folded it
        entry = self.part_tabs.get(pid) if pid else None
        fold = entry is not None and bool(getattr(entry[1], "side_folded", False))
        if fold and not st.closed and not st.folded:
            self.fold_pane(P.INSPECTOR, True)
            self._room_folded = True
        elif not fold and self._room_folded:
            self._room_folded = False
            if st.folded and not st.closed:
                self.fold_pane(P.INSPECTOR, False)
        self._open_side_for(pid, st)
        if alone and not self.pane_states[P.DOCK].folded:
            self.fold_pane(P.DOCK, True)
        if alone:
            owner, w = self.part_tabs[pid]
            try:
                self.explorer.select_row(owner, getattr(w, "row_title", None) or w.tab_title())
            except Exception:
                pass
        else:                             # another tab shown: a row of its own is no longer picked
            cur = self.explorer.model.node_at(self.explorer.tree.currentIndex())
            if cur is not None and cur.kind == "row":
                self.explorer.tree.setCurrentIndex(QModelIndex())
        self._lend_panes(pid)

    def _owns_panes(self, pid):
        """Whether the tab says `own_panes` (the Appearance editor's tab, step 10): while it is
        shown, the left pane shows its `left()` part under its `left_heading`, the right pane is
        open on its `side()` and the bottom dock is folded."""
        entry = self.part_tabs.get(pid) if pid else None
        return entry is not None and bool(getattr(entry[1], "own_panes", False))

    def _lend_panes(self, pid):
        """The panes as a tab that says `own_panes` wants them while it is shown, and as they
        were once another is shown. Only what is shown changes, never a pane's state: folded,
        closed, its size and View's tick stay his, so another tab puts each back exactly as it
        was (a pane he closed stays closed, a dock he had open is open again). A pane he folds or
        closes meanwhile is his to have done."""
        if self._owns_panes(pid) and pid not in self.popped:
            w = self.part_tabs[pid][1]
            left = w.left() if hasattr(w, "left") else None
            wants = ((P.INSPECTOR, False), (P.DOCK, True))
            if left is not None and self.left_shows == "GitHub":
                wants = ((P.CONTENT, False),) + wants            # the GitHub pane he chose stays
            elif left is not None:
                if self.left_stack.indexOf(left) < 0:
                    self.left_stack.addWidget(left)
                if self._lent != pid:         # as it comes into view: its own part, not the Explorer
                    self.left_pick = "lent"
                self._show_lent_left(w, left)
                wants = ((P.CONTENT, False),) + wants
            elif self._lent is not None:
                self._left_back()
            if self._lent != pid:         # as it comes into view; afterwards his folds and closes stand
                for p_id, folded in wants:
                    pane, st = self.panes[p_id], self.pane_states[p_id]
                    if not folded:
                        pane.show()
                    pane.show_folded(folded)
                    if not folded:
                        self._size_pane(pane, st.size)
            self._lent = pid
            self._sync_left_tabs()
        elif self._lent is not None:
            self._lent = None
            self._left_back()
            for p_id in (P.CONTENT, P.INSPECTOR, P.DOCK):
                pane, st = self.panes[p_id], self.pane_states[p_id]
                pane.show_folded(st.folded)
                pane.setVisible(not st.closed and not self._room_hides(p_id))
                if not st.folded and not st.closed:
                    self._size_pane(pane, st.size)
            if not self.pane_states[P.DOCK].folded:
                self._fill_dock()
        else:
            return
        self._fit_gaps()
        self._sync_icons()

    def back_from(self, tid, to=None):
        """A tab's "Back to my view" (the Appearance editor's): `to` while it is open (the weenie tab
        whose Edit appearance sent the look, step 10 piece 3; a popped-out one comes to the front),
        else the tab shown before it, the last one shown other than it, or with none the Project tab.
        What was shown."""
        if to is not None and to != tid and to in self.tabs_open.ids:
            self.show_tab(to)
            return to
        nxt = self.tabs_open.last_shown(skip=set(self.popped) | {tid})
        if nxt is not None:
            self.show_tab(nxt)
            return nxt
        self.open_panel("projects")
        return self.current_pid()

    def _show_side(self, pid):
        """The right pane shows what the tab shown offers it (a weenie's Preview;
        References waits for step 7), else nothing; its heading is the pane's own, or what the tab's
        heading shown says (`_retitle_side`, step 11)."""
        self._retitle_side(pid)
        entry = self.part_tabs.get(pid)
        side = None
        whole = self.stack.widget(self._pages[pid]) if entry is None and pid in self._pages else None
        for w in ((entry[1],) if entry is not None else (whole,)):    # a whole panel's tab may offer a side too (the Plan's)
            if w is not None and hasattr(w, "side"):
                try:
                    side = w.side()
                except Exception:
                    side = None
        if side is None:
            self.side_stack.setCurrentWidget(self.side_empty)
            self.place_tools(pid)
            if entry is not None and getattr(entry[1], "no_side", False):   # its row picked all the same (step 8)
                try:
                    self.explorer.select(entry[1].path or "", owner=entry[0])
                except Exception:
                    pass
            return
        if self.side_stack.indexOf(side) < 0:
            self.side_stack.addWidget(side)
        if entry is not None and hasattr(entry[1], "side_asked") and not getattr(entry[1], "_side_wired", False):
            entry[1]._side_wired = True
            entry[1].side_asked.connect(self.open_side)      # "Choose from the list…" opens the Inspector
        self.side_stack.setCurrentWidget(side)
        self.place_tools(pid)             # a tool pane shown: lent to its headings, or beside it
        if entry is None:
            return
        try:
            self.explorer.select(entry[1].path or getattr(entry[1], "_first", "") or "", owner=entry[0])
        except Exception:
            pass
