"""The fields the Quest row and Event tabs (`rowtab.py`) share: the words of each kind and an event's time row.

Step 14 took out the old whole panel that was here (its two `Creator` tabs and `QuestEventPanel`);
what a field means, how the SQL is written and what is checked are in `core/questevent.py`.

The field names are ACEForge's, each with its SQL column beside it, as the Recipes
panel's are (MIT, (c) 2025 ACEForge Contributors; credited on the page and in the
README). One thing is not ACEForge's: its event form labels the state "2=On, 3=Off",
and 2 is Disabled in ACE (`GameEventState.cs:3-10`), so the State here is a drop-down
of ACE's own names.
"""
from PySide6.QtCore import QDateTime, QTimeZone
from PySide6.QtWidgets import QCheckBox, QDateTimeEdit, QLineEdit, QWidget

from core import projectfolders
from core import questevent as qe
from core.roomy import Flow

MAX_BYTES = 1 << 20
ACCOUNT_SAID = ("ACCOUNT_: on a server with an account-quest mod, as yours has, this quest is kept once for "
                "the whole account and shared by all its characters. ACE itself has no such rule: without "
                "the mod it is a quest like any other.")
CREDIT = "Field names after ACEForge's quest and event editors (MIT licence, © 2025 ACEForge Contributors)"

BIG = 2 ** 31 - 1

WORDS = {
    qe.QUEST: dict(
        noun="quest", folder=projectfolders.QUESTS, tab="Quest",
        about="A quest row is the entry that a quest emote looks up by name (the emotes that mark, "
              "check or update a quest: StampQuest, InqQuest, UpdateQuest): how long a player waits "
              "between solves, and how many solves there can be. Without a row, after the first stamp "
              "the check always takes its success branch (QuestSuccess) and the quest cannot be done again."),
    qe.EVENT: dict(
        noun="event", folder=projectfolders.EVENTS, tab="Event",
        about="An event row is a switch with a name: generators that name it spawn only while it "
              "is On, and emotes (StartEvent, StopEvent) or the /event command turn it on and off."),
}


class TimeRow(QWidget):
    """An event's start or end time: none (-1), or a date in UTC with its seconds."""

    def __init__(self, changed, parent=None):
        super().__init__(parent)
        self.changed, self._filling = changed, False
        flow = Flow(self)
        self.none = QCheckBox("None (-1)")
        self.none.setToolTip("No time: -1 in the SQL. The server never turns the event on or off by this time.")
        self.when = QDateTimeEdit()
        self.when.setTimeZone(QTimeZone.utc())
        self.when.setDisplayFormat("yyyy-MM-dd HH:mm:ss 'UTC'")
        self.when.setCalendarPopup(True)
        self.seconds = QLineEdit()
        self.seconds.setMaximumWidth(130)
        self.seconds.setToolTip("The same time as the SQL holds it: seconds since 1970-01-01 00:00:00 UTC.")
        for w in (self.none, self.when, self.seconds):
            flow.addWidget(w)
        self.none.toggled.connect(self._none)
        self.when.dateTimeChanged.connect(self._dated)
        self.seconds.textEdited.connect(self._typed)
        self.set_value(-1)

    def value(self):
        return self._value

    def set_value(self, seconds):
        self._value = int(seconds)
        self._filling = True
        try:
            unset = self._value == -1
            self.none.setChecked(unset)
            self.when.setEnabled(not unset)
            if not unset and 0 <= self._value <= 253402300799:
                self.when.setDateTime(QDateTime.fromSecsSinceEpoch(self._value, QTimeZone.utc()))
            if self.seconds.text().strip() != str(self._value):
                self.seconds.setText(str(self._value))
        finally:
            self._filling = False

    def _take(self, seconds):
        self.set_value(seconds)
        self.changed()

    def _none(self, on):
        if self._filling:
            return
        # unticked: now, to the minute, as somewhere to start from
        self._take(-1 if on else QDateTime.currentSecsSinceEpoch() // 60 * 60)

    def _dated(self, when):
        if not self._filling:
            self._take(when.toSecsSinceEpoch())

    def _typed(self, text):
        try:
            seconds = int(text.strip())
        except ValueError:
            return                      # half typed: the row keeps the last whole number
        self._take(seconds)
