"""Saved views: View ▸ Saved views, View ▸ Save this view as…, step 3 of the window's rebuild.

A view is a layout kept by name (`core.panes.SavedView`): each pane open, folded or closed,
its edge, size and pin; the window's size; which whole panels are popped out, with each
window's place and size. No tabs. Views are kept with his settings (`VIEWS_KEY`, one JSON
string), the same for every project, each entry read by itself so a bad or older one loses
none of the rest (`core.panes.read_views`).

- **View ▸ Saved views** lists "Default" first, then his views by name. Picking one lays the
  window out as saved (`apply_view`); "Default" does what "Reset to the default view" does,
  which stays as it was (`Frame.reset_view`). A tick marks the view he is on until a pane is
  moved or changed (`view_moved`, called by the frame wherever a pane or a popped-out window
  changes; a pane's edge dragged wider is seen when the menu opens, `_still_on`).
- **Save this view as…** asks a name (`ViewNameWindow`); a name in use asks before going over
  it. "Default" can never be gone over, nor taken as a name.
- **A right click on one of his views** in the menu: Rename… and Delete… (Delete asks).
  "Default" has neither. A menu triggers its row on any button's release, so the right
  button's press and release are taken here and never reach it (`_RowClicks`).
- **Picking a view with a popped-out panel** opens that panel as a tab first if it is not
  open, then pops it out into the window's place and size; panels popped out now but not in
  the view are put back, not shown.
- **At the next start**, the panels popped out when he quit come back popped out in their
  windows (`POPPED_KEY`, `pop_back_kept`; this replaced "every start shows every panel as a
  tab"). A weenie tab or another tab of one thing is never kept: tabs are not.

The questions go through `ask_view_name` and `ask_view_yes` when a suite sets them, so no
suite reaches a real modal window; otherwise through `_ask_view_name` and `_ask_view_yes`.
"""
import base64
import copy
import json

from PySide6.QtCore import QByteArray, QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox,
                               QPushButton, QVBoxLayout)

from core import panes as P
from core import settings

VIEWS_KEY = "window.views"           # his saved views, one JSON string
VIEW_ON_KEY = "window.view_on"       # the view ticked when he quit, ticked again at the start
POPPED_KEY = "window.popped"         # the whole panels popped out when he quit, a JSON list
SAVED_VIEWS = "Saved views"
SAVED_VIEWS_TIP = "Lay the window out as a view you saved: panes, the window's size and the panels popped out"
SAVE_VIEW = "Save this view as…"
SAVE_VIEW_TIP = ("Keep the panes, the window's size and the panels popped out under a name, "
                 "for every project")
DEFAULT_TIP = "The default view: what View ▸ Reset to the default view does"
VIEW_TIP = "Lay the window out as {name}; right click to rename or delete it"
NONE_SAVED = "No views of your own yet"
NONE_SAVED_TIP = "View ▸ Save this view as… keeps the layout you have now under a name"
RENAME, DELETE = "Rename…", "Delete…"
NAME_TITLE, RENAME_TITLE = "Save this view as", "Rename the view"
NAME_LABEL = "Name of the view"
NAME_HINT = "e.g. Building, Testing, Two screens"
NAME_KEEPS = ("Keeps each pane open, folded or closed with its edge, size and pin, the window's size, "
              "and the panels popped out with their windows. Not the tabs.")
NAME_IN_USE = "A view named {name} is saved: Save asks before going over it."
SAVE_BUTTON, RENAME_BUTTON, CANCEL = "Save", "Rename", "Cancel"
GO_OVER_TITLE = "Go over the view?"
GO_OVER = "A view named {name} is saved already.\n\nGo over it with the layout you have now?"
GO_OVER_BUTTON = "Go over it"
DELETE_TITLE = "Delete the view?"
DELETE_TEXT = "Delete the saved view {name}?\n\nThe layout you have now stays as it is."
DELETE_BUTTON = "Delete"
SAID_SAVED = "Saved the view {name}."
SAID_KEPT = "Not saved: the view {name} was kept as it was."
SAID_LAID = "Laid out as {name}."
SAID_RENAMED = "Renamed the view {old} to {new}."
SAID_DELETED = "Deleted the view {name}."
SAID_GONE = "No view named {name} is saved."
STILL_ON = 3                          # pixels a pane's size may differ and the view stay ticked


def _b64(data):
    return base64.b64encode(bytes(data)).decode("ascii")


def _unb64(text):
    try:
        return QByteArray(base64.b64decode(text.encode("ascii"), validate=True))
    except (ValueError, AttributeError):
        return None


class ViewNameWindow(QDialog):
    """A view's name: a new one (`old` None), Save lit while the name is one a view may take,
    a line saying when it would go over one; or `old`'s new name, a name in use refused."""

    def __init__(self, views, old=None, parent=None):
        super().__init__(parent)
        self.views, self.old = views, old
        self.answer = None
        self.setWindowTitle(RENAME_TITLE if old else NAME_TITLE)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(NAME_LABEL))
        self.name = QLineEdit()
        self.name.setPlaceholderText(NAME_HINT)
        self.name.setMaxLength(P.VIEW_NAME_MAX + 1)       # one past, so the reason shows
        if old:
            self.name.setText(old)
            self.name.selectAll()
        v.addWidget(self.name)
        self.keeps = QLabel(NAME_KEEPS)
        self.keeps.setWordWrap(True)
        v.addWidget(self.keeps)
        self.why = QLabel("")
        self.why.setWordWrap(True)
        v.addWidget(self.why)
        row = QHBoxLayout()
        row.addStretch(1)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        self.ok = QPushButton(RENAME_BUTTON if old else SAVE_BUTTON)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        row.addWidget(self.cancel)
        row.addWidget(self.ok)
        v.addLayout(row)
        self.name.textChanged.connect(lambda _t: self._check())
        self.resize(440, self.sizeHint().height())
        self._check()

    def _check(self):
        text = self.name.text().strip()
        why = P.view_name_problem(text, self.views, self.old)
        if why is None and self.old is not None and text == self.old:
            why = ""                     # the same name: nothing to rename, said by nothing
        said = why
        if why is None and self.old is None and P.find_view(self.views, text) is not None:
            said = NAME_IN_USE.format(name=P.find_view(self.views, text).name)
        self.why.setText(said or "")
        self.why.setStyleSheet("" if why is None else "color: #d9534f;")
        self.ok.setEnabled(why is None)
        if self.height() < self.sizeHint().height():         # a reason on two lines: room for it
            self.resize(self.width(), self.sizeHint().height())
        return why is None

    def _done(self):
        if self._check():
            self.answer = self.name.text().strip()
            self.accept()


class _RowClicks(QObject):
    """A right click on a row of Saved views: his view's own small menu (Rename…, Delete…),
    nothing on Default. The right button's press and release are taken so the menu does not
    run the row as a pick."""

    def __init__(self, win, menu):
        super().__init__(menu)
        self.win, self.menu = win, menu

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseButtonDblClick) \
                and event.button() == Qt.RightButton:
            if kind == QEvent.MouseButtonRelease:
                self._show(self.menu.actionAt(event.position().toPoint()), event.globalPosition().toPoint())
            return True
        if kind == QEvent.ContextMenu:
            act = (self.menu.activeAction() if event.reason() == event.Keyboard
                   else self.menu.actionAt(event.pos()))
            at = event.globalPos() if event.reason() != event.Keyboard else \
                self.menu.mapToGlobal(self.menu.actionGeometry(act).center()) if act else event.globalPos()
            self._show(act, at)
            return True
        return False

    def _show(self, act, at):
        name = act.data() if act is not None else None
        menu = self.win.view_row_menu(name) if name else None
        if menu is not None:
            self.win.pop_view_menu(menu, at)
        return menu


class SavedViews:
    """The saved views' part of the main window (`shell.frame.Frame` takes it in)."""

    # ---- kept with his settings ----------------------------------------------------------
    def load_views(self):
        self.views, self._views_unread = P.read_views(settings.load_value(VIEWS_KEY))
        on = settings.load_value(VIEW_ON_KEY)
        self.view_on = None
        if isinstance(on, str) and (P.is_default(on) or P.find_view(self.views, on) is not None):
            self.view_on = P.DEFAULT_VIEW if P.is_default(on) else P.find_view(self.views, on).name
        self._view_sizes = None
        return self.views

    def keep_views(self):
        settings.save_value(VIEWS_KEY, P.kept_views(self.views, getattr(self, "_views_unread", ())))

    def keep_view_on(self):
        settings.save_value(VIEW_ON_KEY, self.view_on or "")

    # ---- the menu ------------------------------------------------------------------------
    def build_saved_views(self, view):
        """View ▸ Saved views (a list made each time it opens) and Save this view as…. The
        views are read here and again once the layout is restored (`Frame.restore_view`), so
        restoring it does not untick the view he was on."""
        self.load_views()
        self.saved_views_menu = view.addMenu(SAVED_VIEWS)
        self.saved_views_menu.menuAction().setToolTip(SAVED_VIEWS_TIP)
        self.saved_views_menu.setToolTipsVisible(True)
        self.saved_views_menu.aboutToShow.connect(self.fill_saved_views)
        self._row_clicks = _RowClicks(self, self.saved_views_menu)
        self.saved_views_menu.installEventFilter(self._row_clicks)
        self.save_view_action = view.addAction(SAVE_VIEW)
        self.save_view_action.setToolTip(SAVE_VIEW_TIP)
        self.save_view_action.triggered.connect(lambda _c=False: self.save_view_as())
        view.aboutToShow.connect(self._still_on)
        self.fill_saved_views()

    def fill_saved_views(self):
        """Default first, then his views by name, the one he is on ticked."""
        self._still_on()
        m = self.saved_views_menu
        m.clear()
        self.view_actions = {}
        rows = [(P.DEFAULT_VIEW, DEFAULT_TIP)] + [(v.name, VIEW_TIP.format(name=v.name))
                                                 for v in P.sorted_views(self.views)]
        for i, (name, tip) in enumerate(rows):
            act = m.addAction(name)
            act.setData(name)
            act.setToolTip(tip)
            # only the ticked row is checkable: Qt's style draws an empty box at a checkable
            # row's left while it is hovered or right-clicked, and the others draw none
            act.setCheckable(name == self.view_on)
            act.setChecked(name == self.view_on)
            act.triggered.connect(lambda _c=False, n=name: self.pick_view(n))
            self.view_actions[name] = act
            if i == 0:
                m.addSeparator()
        if not self.views:
            none = m.addAction(NONE_SAVED)
            none.setEnabled(False)
            none.setToolTip(NONE_SAVED_TIP)
        return m

    def view_row_menu(self, name):
        """A right click on one of his views: Rename… and Delete…; None for Default, which is
        never among his views (`core.panes.read_view` and `save_view_as` refuse its name)."""
        if P.find_view(self.views, name) is None:
            return None
        menu = QMenu(self)
        menu.addAction(RENAME).triggered.connect(lambda _c=False, n=name: self._row_later(self.rename_view, n))
        menu.addAction(DELETE).triggered.connect(lambda _c=False, n=name: self._row_later(self.delete_view, n))
        return menu

    def _row_later(self, run, name):
        """Asked once the menus have closed, not from inside them."""
        self.saved_views_menu.hide()
        self.view_menu.hide() if getattr(self, "view_menu", None) is not None else None
        QTimer.singleShot(0, lambda: run(name))

    def pop_view_menu(self, menu, at):
        if menu is not None:
            menu.popup(at)

    # ---- the tick ------------------------------------------------------------------------
    def view_moved(self):
        """A pane moved or changed, or a panel popped out or put back: no view is ticked."""
        if not getattr(self, "_applying_view", False):
            self.view_on = None
            self._view_sizes = None

    def _sizes_now(self):
        return {pid: self._pane_size(pane) for pid, pane in self.panes.items()
                if pane.isVisible() and not self.pane_states[pid].folded and not pane.isFloating()}

    def _mark_on(self, name):
        """`name` ticked, the panes' sizes noted once laid out (a drag on an edge unticks it)."""
        self.view_on = name
        self._view_sizes = None
        QTimer.singleShot(0, self._note_sizes)

    def _note_sizes(self):
        if self.view_on is not None:
            self._view_sizes = self._sizes_now()

    def _still_on(self):
        """As View opens: a pane dragged wider or narrower since the view was laid out unticks it."""
        if self.view_on is None or self._view_sizes is None:
            return self.view_on
        now = self._sizes_now()
        if set(now) != set(self._view_sizes) or any(abs(now[k] - self._view_sizes[k]) > STILL_ON for k in now):
            self.view_on = None
            self._view_sizes = None
        return self.view_on

    # ---- what a view holds ---------------------------------------------------------------
    def current_view(self, name):
        """The layout shown now, as a view named `name`."""
        for pid, pane in self.panes.items():
            if not self.pane_states[pid].folded and pane.isVisible() and not pane.isFloating():
                self.pane_states[pid].size = self._pane_size(pane) or self.pane_states[pid].size
        view = P.SavedView(name, panes=copy.deepcopy(self.pane_states))
        view.edges = {pid: self._edge(self.dockWidgetArea(pane)) or pane.spec.edge
                      for pid, pane in self.panes.items()}
        view.maximized = self.isMaximized()
        size = self.normalGeometry().size() if view.maximized else self.size()
        view.size = (size.width(), size.height()) if size.width() > 0 and size.height() > 0 else None
        view.popped = {pid: _b64(pop.saveGeometry().data()) for pid, pop in self.popped.items()
                       if ":" not in str(pid)}
        return view

    def apply_view(self, view):
        """Lay the window out as `view` says. Panels popped out now and not in it are put back."""
        self._applying_view = True
        try:
            if view.maximized:
                self.showMaximized()
            else:
                if self.isMaximized():
                    self.showNormal()
                if view.size:
                    self.resize(*view.size)
            self.pane_states = copy.deepcopy(view.panes)
            for spec in P.PANES:
                pane = self.panes[spec.id]
                pane.setFloating(False)
                edge = view.edges.get(spec.id, spec.edge)
                self.addDockWidget(self._area(edge), pane)
                pane.show_folded(self.pane_states[spec.id].folded, edge)
            self.apply_panes()
            for pid in list(self.popped):
                if pid not in view.popped:
                    self.put_back(pid, show=False)
            installed = {s.id for s in self.specs if s.id in self.whole}
            for pid, geo in view.popped.items():
                if pid not in installed:
                    continue                 # a panel no longer installed: left out, nothing said
                if pid not in self.popped:
                    if pid not in self.tabs_open.ids:
                        self.open_panel(pid)
                    self.pop_out(pid)
                pop = self.popped.get(pid)
                data = _unb64(geo)
                if pop is not None and data is not None:
                    pop.restoreGeometry(data)
        finally:
            self._applying_view = False
        QTimer.singleShot(0, lambda: self._settle(view))
        self._mark_on(view.name)
        return True

    def _settle(self, view):
        """Each open pane at its size again once the window has its new size."""
        if not shiboken_valid(self):
            return
        self._applying_view = True
        try:
            for pid, pane in self.panes.items():
                st = self.pane_states[pid]
                if not st.folded and not st.closed:
                    self._size_pane(pane, st.size)
        finally:
            self._applying_view = False
        if self.view_on == view.name:
            self._view_sizes = None
            QTimer.singleShot(0, self._note_sizes)

    # ---- picking, saving, renaming, deleting ---------------------------------------------
    def pick_view(self, name):
        """A row of View ▸ Saved views. Whether a view was laid out."""
        if P.is_default(name):
            return self.reset_view()
        view = P.find_view(self.views, name)
        if view is None:
            self.say(SAID_GONE.format(name=name))
            return False
        self.apply_view(view)
        self.say(SAID_LAID.format(name=view.name))
        return True

    def _ask_view_name(self, old=None):
        box = ViewNameWindow(self.views, old, self)
        box.exec()
        return box.answer

    def _ask_view_yes(self, title, text, yes):
        box = QMessageBox(QMessageBox.Question, title, text, QMessageBox.NoButton, self)
        go = box.addButton(yes, QMessageBox.AcceptRole)
        back = box.addButton(CANCEL, QMessageBox.RejectRole)
        box.setDefaultButton(back)
        box.setEscapeButton(back)
        box.exec()
        return box.clickedButton() is go

    def _asker(self, name):
        return getattr(self, name, None) or getattr(self, "_" + name)

    def save_view_as(self, name=None):
        """View ▸ Save this view as…: the name asked (or given), a name in use asked about.
        The name saved under, or None."""
        typed = name if name is not None else self._asker("ask_view_name")()
        if not typed:
            return None
        typed = str(typed).strip()
        why = P.view_name_problem(typed, self.views)
        if why:
            self.say(f"Not saved: {why}.")
            return None
        there = P.find_view(self.views, typed)
        if there is not None:
            if not self._asker("ask_view_yes")(GO_OVER_TITLE, GO_OVER.format(name=there.name), GO_OVER_BUTTON):
                self.say(SAID_KEPT.format(name=there.name))
                return None
            self.views.remove(there)
        view = self.current_view(typed)
        self.views.append(view)
        self.keep_views()
        self._mark_on(view.name)
        self.say(SAID_SAVED.format(name=view.name))
        return view.name

    def rename_view(self, name, new=None):
        """Rename… on one of his views. The new name, or None."""
        view = P.find_view(self.views, name)
        if view is None:
            return None
        typed = new if new is not None else self._asker("ask_view_name")(view.name)
        typed = str(typed or "").strip()
        if not typed or typed == view.name or P.view_name_problem(typed, self.views, view.name):
            return None
        old, view.name = view.name, typed
        if self.view_on == old:
            self.view_on = typed
        self.keep_views()
        self.say(SAID_RENAMED.format(old=old, new=typed))
        return typed

    def delete_view(self, name):
        """Delete… on one of his views, after one question. Whether it was deleted."""
        view = P.find_view(self.views, name)
        if view is None:
            return False
        if not self._asker("ask_view_yes")(DELETE_TITLE, DELETE_TEXT.format(name=view.name), DELETE_BUTTON):
            return False
        self.views.remove(view)
        if self.view_on == view.name:
            self.view_on = None
        self.keep_views()
        self.say(SAID_DELETED.format(name=view.name))
        return True

    # ---- the panels popped out when he quit ----------------------------------------------
    def keep_popped(self):
        """As the main window closes, before each is put back: the whole panels popped out."""
        settings.save_value(POPPED_KEY, json.dumps([pid for pid in self.popped if ":" not in str(pid)]))

    def pop_back_kept(self):
        """At the start, once the window shows: each panel popped out when he quit, popped out
        again in its window (its place and size are kept under `POPOUT_KEY`). Those popped."""
        raw = settings.load_value(POPPED_KEY)
        try:
            kept = json.loads(raw) if isinstance(raw, str) else []
        except ValueError:
            kept = []
        if not isinstance(kept, list):
            kept = []
        installed = {s.id for s in self.specs if s.id in self.whole}
        done = []
        shown = self.current_pid()
        self._applying_view = True       # the view he was on when he quit stays ticked
        try:
            for pid in kept:
                if not isinstance(pid, str) or pid not in installed or pid in self.popped:
                    continue
                if pid not in self.tabs_open.ids:
                    self.open_panel(pid)
                if self.pop_out(pid):
                    done.append(pid)
        finally:
            self._applying_view = False
        if shown is not None and shown not in self.popped and self.current_pid() != shown:
            self.show_tab(shown)
        return done


def shiboken_valid(obj):
    try:
        import shiboken6
        return shiboken6.isValid(obj)
    except ImportError:                  # pragma: no cover - PySide6 ships it
        return True
