"""The Plan's "Notes" sub tab ("Home and Plan", piece 6; his: "plan should also have a scratch pad they can dump
random notes into", "so you can put in project notes"): one plain text box filling the tab, and under it the
lighter line "Anything you like. Saved with this project's plan; it changes no weenie."

It is the plan's own notes text (`Plan.notes`), saved at once like the rest of the plan, but not on every
keystroke: the text is written `SETTLE_MS` after the last one, and at once when the tab
is left, the project changes, the tab is hidden or the program quits, so nothing typed is lost. The Inspector has nothing to
show here (`PlanInspector.show_notes`).
"""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from core import theme
from core.roomy import loose

FOOT = "Anything you like. Saved with this project's plan; it changes no weenie."
HINT = "Project notes, ideas, things to remember…"
SETTLE_MS = 800


class NotesPage(QWidget):
    """`host` is the Plan tab (its plan, its save, its status line)."""

    def __init__(self, host):
        super().__init__()
        self.host = host
        self.shown = None                  # the plan object the box was last set from
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 0)
        self.box = QPlainTextEdit()
        self.box.setPlaceholderText(HINT)
        self.box.setMinimumHeight(self.fontMetrics().height() * 10)
        self.box.textChanged.connect(self._typed)
        lay.addWidget(self.box, 1)
        self.foot = loose(QLabel(FOOT))
        self.foot.setWordWrap(True)
        theme.secondary(self.foot)
        lay.addWidget(self.foot)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(SETTLE_MS)
        self.timer.timeout.connect(self.flush)
        self.unwritten = 0             # how many times running what is in the box could not be written
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.flush)

    def usable(self):
        return self.host.plan is not None and not self.host.plan.broken

    def show_plan(self):
        """The box set from the plan (after the plan was read again). What he was typing in another plan was
        written before it changed (`PlanTab.reload` flushes first); what he is typing in this one is left alone."""
        plan = self.host.plan
        if (plan is self.shown and self.pending()) or self.unwritten:
            return
        text = plan.notes if self.usable() else ""
        self.box.blockSignals(True)
        if self.box.toPlainText() != text:
            self.box.setPlainText(text)
        self.box.blockSignals(False)
        self.shown = plan
        self.box.setEnabled(self.usable())

    def _typed(self):
        if self.usable():
            self.timer.start()

    def pending(self):
        return self.timer.isActive()

    def flush(self):
        """Write what was typed, now, if it is not written yet. Whether the plan was written."""
        self.timer.stop()
        plan = self.host.plan
        text = self.box.toPlainText()
        if plan is None or plan.broken:
            return False
        if text == plan.notes:
            self.unwritten = 0
            return False
        was = plan.notes
        try:
            plan.set_notes(text)
        except Exception as exc:       # noqa: BLE001 - a refusal is said, never lost silently
            self.host.say(str(exc))
            return False
        self.unwritten += 1            # until it is on disk the box is his: a plan read again does not set it
        if self.host.save("typing in the plan's Notes"):
            self.unwritten = 0
            return True
        now = self.host.plan           # read again: the change made from outside, or the file as it was
        if now is not None and not now.broken and now.notes != was:
            self.box.blockSignals(True)
            self.box.setPlainText(now.notes + "\n\n" + text)     # the notes changed there too: both are kept
            self.box.blockSignals(False)
        if self.unwritten == 1:
            self.timer.start()         # once more by itself; after that with the next key, or as the tab is left
        return False

    def hideEvent(self, event):
        self.flush()
        super().hideEvent(event)
