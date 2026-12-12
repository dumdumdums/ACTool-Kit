"""Tool panes: a tool that works on the project's folder, shown in the right pane (the Inspector) of the
Projects tab as a heading of its own (step 6 of the window's rebuild, piece 4; S of Nov 30 and
his answers of Dec 2; moved item 10 and his answer of Dec 8: "let's put it in the inspector
pane inside the projects panel"). The first is the Encounters panel's Test levers (`core.panes.TOOL_PANE`,
`panels/encounters/levertool.py`).

- **Where it shows.** Only on the Projects tab (`HOME`), always there while that tab is shown: a heading
  of the frame's own row of the right pane, the tool's page under it. Every other tab's right pane is its
  own, with no tool heading beside it, and with no tab open the pane shows no tool. Nothing of the panel's
  code is imported until the right pane is open on the Projects tab (or a way in asks), then it is made
  once and kept (made as the window starts it would import Encounters' code every start). The Projects
  panel imports nothing of the tool's: the tool is offered by its own panel as a `TOOL_PANE` part and
  `core.panes` names it, the frame places it.
- **Ways in.** Tools, a row each after the tabs of their own; a right click on a row of the Events and
  signals tab; a right click on a top generator under Explorer ▸ Scripted fights. Each opens or switches
  to the Projects tab, opens the right pane unfolded when it was closed or folded, and shows the heading
  (the right clicks' row or fight carried to it). There is no tick to hide it (View ▸ Tool panes and a
  heading's right click no longer list it).
- **What it writes** (`files_offered`, `files_to_write`, `files_columns`, `pick_file`, `sql_preview`,
  as a tab's): the bottom dock's Files to write and SQL Preview are the tool's while its heading is the
  one shown in the right pane of the Projects tab, the tab's otherwise; Problems stays the tab's. File
  holds the tool's rows under its own heading after the tab's (`tool_file_rows`), with no key: the top
  bar's Save and Ctrl+S stay the open tab's own.
- **Lent to a tab** (`lend_tools`): `weenie_opener` (open a weenie as a weenie tab), `lever_opener`
  (show the panel's tool pane set for a signal or event), `explorer_lighter` (light weenies under the
  panel's Explorer folder) and `back_opener` (the frame's `back_from`: the tab shown before it, or the one it is given while open -
  the Appearance editor tab's "Back to my view", to the weenie tab its look came from).
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QStackedWidget, QToolButton, QVBoxLayout, QWidget

from core import dock as D
from core import panes as P
from core.roomy import Flow
from core.services import ServiceError, hand

HOME = "projects"                  # the tab whose right pane holds the tool panes
TOOL_ROW_TIP = "Show {title} in the right pane of the Projects tab"
NOT_MADE = "{title} could not be shown: {why}"


class ToolPanes:
    """The frame's part of the tool panes (`MainWindow` has it through `Frame`)."""

    # ---- made with the right pane ----------------------------------------------------------
    def _side_body(self):
        """The right pane's body: the side of the tab shown (`side_stack`), and, while a tool pane is
        shown and the tab lends it no headings of its own, the frame's own row and the tool's page."""
        self.tool_parts = []               # (owner, title, part, spec), every panel's, in the panels' order
        for spec in self.specs:
            try:
                parts = P.tool_panes_of(spec)
            except ValueError:
                continue
            self.tool_parts += [(spec.id, part.title, part, spec) for part in parts]
        self.tool_widgets = {}             # (owner, title) -> its widget, once made
        self.tool_on = [(o, t) for o, t, _p, _s in self.tool_parts]    # always there on the Projects tab
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.side_heads = QWidget()
        self._side_flow = Flow(self.side_heads, gap=2)
        self.side_heads.hide()
        lay.addWidget(self.side_heads)
        self.side_views = QStackedWidget()
        self.side_views.addWidget(self.side_stack)
        self.tool_box = QStackedWidget()
        self.side_views.addWidget(self.tool_box)
        lay.addWidget(self.side_views, 1)
        self._head_buttons = []
        return body

    def tool_rows_for_tools(self):
        """[(owner, title)] Tools lists after the tabs of their own."""
        return [(owner, title) for owner, title, _p, _s in self.tool_parts]

    # ---- shown and hidden ------------------------------------------------------------------
    def tool_widget(self, owner, title):
        """The tool pane's widget, made the first time (its panel's code imported then), or None
        with the window's line saying why."""
        key = (owner, title)
        w = self.tool_widgets.get(key)
        if w is not None:
            return w
        got = next(((p, s) for o, t, p, s in self.tool_parts if (o, t) == key), None)
        if got is None:
            return None
        part, spec = got
        try:
            w = P.load_part(part)(hand(spec, self.services), f"{owner}:{title}")
        except (ServiceError, Exception) as exc:    # a broken part, not a broken window
            self.say(NOT_MADE.format(title=title, why=f"{type(exc).__name__}: {exc}"))
            return None
        self.tool_widgets[key] = w
        self.lend_tools(w, owner)
        if hasattr(w, "dock_changed"):
            w.dock_changed.connect(self._dock_timer.start)
        return w

    def show_tool_pane(self, owner, title):
        """Show the tool pane: the Projects tab opened or switched to, the right pane open and unfolded,
        the tool's heading the one shown. Its widget, or None."""
        key = (owner, title)
        if self.current_pid() != HOME and not self.show_panel(HOME):
            return None
        w = self.tool_widget(owner, title)
        if w is not None and hasattr(w, "lever_fight_end"):
            w.lever_fight_end()            # shown any way but a fight's right click: no longer for a fight
        if w is None:
            return None
        st = self.pane_states[P.INSPECTOR]
        if st.closed:
            self.bring_back(P.INSPECTOR)
        elif st.folded:
            self.fold_pane(P.INSPECTOR, False)
        pid = self.current_pid()
        self._give_room(pid)
        self.place_tools(pid)
        self._pick_tool(key)
        self.fill_file()
        return w

    def tools_shown(self):
        """Whether the tool panes are placed now: the Projects tab is the one shown."""
        return bool(getattr(self, "tool_on", None)) and self.current_pid() == HOME

    # ---- the frame's own row on the Projects tab -------------------------------------------
    def place_tools(self, pid):
        """The Projects tab shown: each tool pane made (the first time) and its heading in the frame's
        own row, the first one shown. Any other tab (or none): no tool heading, the tab's own side."""
        if not hasattr(self, "tool_box"):
            return
        if pid != HOME or not self.tool_on:
            self._own_heads([])
            self.side_heads.hide()
            self.side_views.setCurrentWidget(self.side_stack)
            return
        # the heading is always there; the tool's widget is made (its panel's code imported) once the
        # right pane is open to show it, or when a way in asks, never as the window starts
        for key in self.tool_on:
            if key in self.tool_widgets or self._pane_open(P.INSPECTOR):
                self._put_tool(key)
        self._own_heads(list(self.tool_on))
        self._own_show()
        self._dock_timer.start()

    def _put_tool(self, key):
        """The tool pane's widget made if need be and put in the pane's page box; it, or None."""
        w = self.tool_widget(*key)
        if w is not None and self.tool_box.indexOf(w) < 0:
            self.tool_box.addWidget(w)
        return w

    def _own_heads(self, keys):
        """The frame's own row: each tool's title, as a heading; none while there is no tool to show."""
        for b in self._head_buttons:
            self._side_flow.removeWidget(b)
            b.deleteLater()
        self._head_buttons = []
        self._head_keys = list(keys)
        if not keys:
            self.side_heads.hide()
            return
        for key in keys:
            b = QToolButton()
            b.setText(key[1])
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonTextOnly)
            b.setStyleSheet(D.heading_sheet())     # as the dock's headings: the one shown bold, lined
            b.setToolTip(TOOL_ROW_TIP.format(title=key[1]))
            b.clicked.connect(lambda _c=False, k=key: self._pick_tool(k))
            self._side_flow.addWidget(b)
            self._head_buttons.append(b)
        self.side_heads.show()

    def _own_show(self):
        self.side_views.setCurrentWidget(self.tool_box)
        cur = self.tool_box.currentWidget()
        for b, key in zip(self._head_buttons, getattr(self, "_head_keys", [])):
            b.setChecked(self.tool_widgets.get(key) is cur)

    def _pick_tool(self, key):
        """The tool's heading made the one shown."""
        w = self._put_tool(key)
        if w is None:
            return
        self.tool_box.setCurrentWidget(w)
        self._own_show()
        self._dock_timer.start()

    def tool_showing(self):
        """The tool pane whose heading is the one shown in the right pane of the Projects tab, open and
        unfolded: (key, widget), or None."""
        if not self.tools_shown() or not self._pane_open(P.INSPECTOR):
            return None
        if self.side_views.currentWidget() is not self.tool_box:
            return None
        cur = self.tool_box.currentWidget()
        for key in self.tool_on:
            w = self.tool_widgets.get(key)
            if w is not None and w is cur:
                return key, w
        return None

    # ---- the bottom dock and File --------------------------------------------------------
    def files_source(self):
        """(widget, title) whose Files to write and SQL Preview the dock shows: the tool pane's while
        its heading is shown and it offers them, else (None, "") for the tab's."""
        got = self.tool_showing()
        if got is None or not hasattr(got[1], "files_offered"):
            return None, ""
        return got[1], got[0][1]

    def tool_file_rows(self):
        """[Row or None] File holds for the tool panes shown, after the tab's: each tool's rows under
        its own heading, with no key."""
        fm = self.services.get("filemenu")
        out = []
        for owner, title in (self.tool_on if self.tools_shown() else []):
            if (owner, title) not in self.tool_widgets or fm is None:
                continue
            rows = [r for r in fm.rows(f"{owner}:{title}") if r is not None]   # rows with no role: no key
            if rows:
                out += [None] + rows
        return out

    # ---- lent ---------------------------------------------------------------------------
    def lend_tools(self, w, owner=None):
        """What a tab of its own or a tool pane may be lent (module docstring)."""
        owner = owner or self._owner(getattr(w, "tab_id", "") or "")
        if hasattr(w, "weenie_opener"):
            w.weenie_opener = self._open_weenie_tab
        if hasattr(w, "lever_opener"):
            w.lever_opener = lambda is_signal, name, o=owner: self.lever_for(o, is_signal, name)
        if hasattr(w, "explorer_lighter"):
            w.explorer_lighter = lambda wcids, o=owner: self.explorer.light(o, wcids)
        if hasattr(w, "back_opener"):        # "Back to my view" (the Appearance editor's tab, step 10)
            w.back_opener = lambda to=None, t=getattr(w, "tab_id", ""): self.back_from(t, to)

    def lever_for(self, owner, is_signal, name):
        """Show the panel's tool pane that makes levers, set for that signal or event (a right click
        on a row of Events and signals). What it did, or None."""
        for o, title, _p, _s in self.tool_parts:
            if o != owner:
                continue
            w = self.show_tool_pane(o, title)
            if w is not None and hasattr(w, "lever_for"):
                return w.lever_for(is_signal, name)
        return None

