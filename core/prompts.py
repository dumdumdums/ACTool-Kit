"""Questions that can be turned off, and turned back on from one place.

So a question a
panel is willing to stop asking goes through here:

    prompts.ask("placement.switch", parent, "Landblock editor", question)

It is asked with a tick box, "Don't ask this again"; ticked with a Yes, the answer is
Yes from then on with nothing shown (`core.settings`, under `prompts/`), until it is
turned back on in the window's Help menu, under Confirmation prompts (`shell/window.py`), which lists every
question a panel has named (`NAMES`) with a tick on the ones still asked. A No is
never remembered: a question turned off always goes ahead.

Only questions whose yes loses nothing on disk belong here - work not yet saved, a
view about to change. A question before a file is written over, deleted or put on
the server is asked every time and never comes through this module. One exception, his: the Appearance editor's question
before templates are deleted. A template in the mod's folder (live on the server) adds a
warning to that same question, and its one tick box turns both off: turned off, a template of
the mod's folder is deleted with nothing asked, as the others are.

A test replaces `show` (the one place a window is made) and never sees a dialog.
"""
import re
import weakref

from PySide6.QtWidgets import QApplication, QCheckBox, QDialogButtonBox, QMessageBox, QStyle

from . import settings, theme
from .sharedpanes import warning_pixmap

K = "prompts/"
DONT = "Don't ask this again (Help ▸ Confirmation prompts turns it back on)"
# every question that can be turned off: key -> what the Help menu calls it
# The save confirmations are here only for a save that makes new files: each is asked through
# `ask` at a place that has already checked nothing is written over and nothing is wrong
# with the number - where a file would be changed, or a WCID has a problem, the panel asks
# its own question, which is never turned off.
NAMES = {
    "generator.new": "Landblock editor: before a new generator's file is written",
    "weenie.template": "Weenie tab: before a copy is saved as a template",
    "recipes.template": "Recipe tab: before a copy is saved as a template",
    "treasure.template": "Treasure table tab: before a copy is saved as a template",
    "encounters.write": "Scripted fight tab: before a draft that makes only new files is written",
    "encounters.edit": "Scripted fight tab: before a new weenie is saved to the project so it can be opened",
    "encounters.quest": "Quest tab: before a quest that makes only new files is saved",
    "projects.morerange": "Project tab: a new project's kind with no free block left (Yes asks for a range)",
    "projects.wcidrange": "Project tab: what a WCID range is",
    "file.reload": "Every tab: before File \u25b8 Reload from disk drops changes not saved",
    "wcid.alias": "Every tab: the warning that a WCID typed by hand is read by ACE's recipes as a stock item",
    "recipe.hardcoded": "Every tab: the warning that a recipe id typed by hand is one ACE's own code loads by number",
    "appearance.deletetemplate": "Appearance editor: before templates are deleted for good (and the warning for one in the server's mod folder)",
}
# the ones that are not questions but an explanation a window shows: turned off there is nothing to answer, so none goes ahead "as yes"; the Help
# menu says shown or not shown where it says asked or not asked. Each window has its own tick
# ("Don't show this again") and never comes through `ask`. "wcid.alias" is a warning line, not a window: only this menu row turns it off
# (`core.projects.alias_warning`); "recipe.hardcoded" likewise
# (`core.projects.recipe_id_warning`).
NOTES = frozenset({"projects.wcidrange", "wcid.alias", "recipe.hardcoded"})
_listeners = []


def asked(key):
    """Whether this question is still asked."""
    return not settings.load_value(K + key, False, cast=bool)


def warning_box(parent, title, text, buttons=QMessageBox.NoButton):
    """A question window with the Warning icon drawn as an outline in the theme's text colour
    in place of Qt's yellow
    triangle, at the size Qt's icon has there. Every window that warns is made here, so
    none is yellow."""
    box = QMessageBox(QMessageBox.Warning, title, text, buttons, parent)
    outline_warning(box)
    return box


def outline_warning(box):
    """Put the outline warning sign on a window already made (one that sets its icon
    after the fact)."""
    style = box.style() or QApplication.style()
    size = style.pixelMetric(QStyle.PM_MessageBoxIconSize, None, box)
    screen = box.screen() or QApplication.primaryScreen()
    ratio = max(2.0, float(screen.devicePixelRatio()) if screen is not None else 2.0)
    box.setIconPixmap(warning_pixmap(theme.frame_colours()["text"], size, ratio))
    return box


def warn(parent, title, text):
    """A plain warning with OK, for `QMessageBox.warning`."""
    return warning_box(parent, title, text, QMessageBox.Ok).exec()


def set_asked(key, on):
    """Turn a question back on (or off), and tell the Help menu."""
    settings.save_value(K + key, not on)
    for ref in list(_listeners):
        fn = ref()
        if fn is None:
            _listeners.remove(ref)
        else:
            fn()


def listen(method):
    """Call a bound method when a question is turned on or off. Held weakly."""
    _listeners.append(weakref.WeakMethod(method))


def _with_details(box, details):
    """Put `details` (the words that open it, the words that close it, the text) behind
    Qt's own details button on a question window, the button's words changed."""
    opens, closes, text = details
    box.setDetailedText(text)
    for b in box.buttons():
        if box.buttonRole(b) == QMessageBox.ActionRole:      # Qt's own details button
            b.setText(opens)
            # at the left, away from the answers: it stood after No;
            # before the slot below is connected, since Qt connects its own again here
            box.findChild(QDialogButtonBox).addButton(b, QDialogButtonBox.ResetRole)
            # Qt renames it on each click, before this slot runs
            b.clicked.connect(lambda _c=False, b=b: b.setText(
                closes if b.text().startswith("Hide") else opens))


DETAILS = ("Show Details\u2026", "Hide Details\u2026")


TITLE_ROOM = 48                 # letters of a question a window's title takes


def act(question, other="Are you sure"):
    """A yes-or-no window's title: what is asked, in the question's own words ("Forget the draft"),
    cut after a whole word where it is long; never the name of a panel. `other`
    is for words that ask nothing."""
    asks = [s for s in re.split(r"(?<=[.!?:])\s+", question) if s.endswith("?")]
    if not asks:
        return other
    said = asks[0][:-1]
    if len(said) <= TITLE_ROOM:
        return said
    return said[:TITLE_ROOM].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def confirm(parent, title, question, lines=None):
    """True for Yes: a question that cannot be turned off, its long list (`lines`, one a
    line) kept behind "Show Details..." so the window stays short however many there are."""
    box = QMessageBox(QMessageBox.Question, title, question, QMessageBox.Yes | QMessageBox.No, parent)
    if lines:
        _with_details(box, DETAILS + ("\n".join(lines),))
    return box.exec() == QMessageBox.Yes


def _show(parent, title, question, buttons=None, details=None, tick=None):
    """(yes, never again): the question, with its tick box. `buttons` is (the yes
    button's words, the no button's) where Yes and No do not say it. `details` is
    (the words that open it, the words that close it, the text): a long list kept
    out of the question until asked for. `tick` is the tick box's own words, where
    `DONT` does not say all that ticking it turns off."""
    box = QMessageBox(QMessageBox.Question, title, question, QMessageBox.Yes | QMessageBox.No, parent)
    if buttons:
        box.button(QMessageBox.Yes).setText(buttons[0])
        box.button(QMessageBox.No).setText(buttons[1])
    if details:
        _with_details(box, details)
    tick = QCheckBox(tick or DONT)
    box.setCheckBox(tick)
    yes = box.exec() == QMessageBox.Yes
    return yes, tick.isChecked()


show = _show


SAVE, DISCARD, CANCEL = "save", "discard", None


def _show_unsaved(parent, title, text):
    """SAVE, DISCARD or CANCEL: the window of `ask_unsaved`. No tick box."""
    box = warning_box(parent, title, text)
    save = box.addButton("Save", QMessageBox.AcceptRole)
    drop = box.addButton("Discard", QMessageBox.DestructiveRole)
    box.addButton(QMessageBox.Cancel)
    box.setDefaultButton(save)
    box.exec()
    return {id(save): SAVE, id(drop): DISCARD}.get(id(box.clickedButton()))


show_unsaved = _show_unsaved


def ask_unsaved(parent, title, names, doing):
    """SAVE, DISCARD or CANCEL, before something drops work not saved. It names each unsaved thing, offers Save, Discard and Cancel, and has no
    "Don't ask this again": a question that guards unsaved work cannot be turned off, so
    it is not in `NAMES` and never comes through `ask` (the answer -
   )."""
    listed = "\n".join(f"  - {n}" for n in names)
    return show_unsaved(parent, title, f"Not saved:\n{listed}\n\n{doing[0].upper()}{doing[1:]}? "
                        "Save writes what it can first; Discard lets it go; Cancel leaves it as it is.")


def swapped(owner, name, own=None):
    """A panel's own yes/no, when something has put another in its place (a test
    answering for him): the callable to ask instead of the tick-box window, else None.
    `own` is the callable the panel made for itself, where it keeps one in an
    attribute; without it, a method replaced on the instance is what counts."""
    now = getattr(owner, name)
    if own is not None:
        return None if now is own else now
    return now if name in vars(owner) else None


def ask(key, parent, title, question, instead=None, buttons=None, details=None, tick=None):
    """True to go ahead. Not asked at all once turned off. `instead()`, where given,
    is asked in place of the window with the tick box (`swapped`). `buttons`,
    `details`, `tick`: see `_show`."""
    if key not in NAMES:
        raise KeyError(f"not a question that can be turned off: {key!r}")
    if not asked(key):
        return True
    if instead is not None:
        return bool(instead())
    more = {**({} if details is None else {"details": details}), **({} if tick is None else {"tick": tick})}
    yes, never = show(parent, title, question) if buttons is None and not more \
        else show(parent, title, question, buttons, **more)
    if yes and never:
        set_asked(key, False)
    return yes
