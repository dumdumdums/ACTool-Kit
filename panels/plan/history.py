"""The Plan tab's undo history. Each state is the plan's own text as `Plan.json` holds it, kept in memory; no Qt. `at` is the
state shown; undo moves it back, redo forward, a new change drops what was ahead of it. At most `LIMIT` steps.

Make is not a step and is not undone: it writes weenie files, and Plan.json only records what it wrote
(`made_as`). `made()` puts that record into every state kept, so an earlier state brought back still says
what the file is, and notes how far back the files Make wrote are older than (`floor`): an Undo or Redo of a
step that came before a Make says so."""
import json

LIMIT = 200


def stamp(text, made):
    """`text` (a plan's JSON) with each weenie row whose WCID is in `made` ({WCID: fingerprint}) given that
    fingerprint; anything that is not a plan is returned as it was."""
    try:
        data = json.loads(text)
        rows = data["weenies"]
        for r in rows:
            if isinstance(r, dict) and r.get("wcid") in made:
                r["made_as"] = made[r["wcid"]]
    except (ValueError, KeyError, TypeError):
        return text
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


class History:
    def __init__(self):
        self.clear()

    def clear(self):
        self.states, self.whats, self.at, self.floor = [], [], -1, -1

    def reset(self, text):
        """The history dropped, `text` the one state."""
        self.states, self.whats, self.at, self.floor = [text], [""], 0, -1

    def now(self):
        return self.states[self.at] if self.states else None

    def steps(self):
        return len(self.states) - 1 if self.states else 0

    def can_undo(self):
        return self.at > 0

    def can_redo(self):
        return 0 <= self.at < len(self.states) - 1

    def push(self, text, what):
        """A change was made: `text` is the plan now. False when it is the state already shown."""
        if not self.states:
            self.reset(text)
            return False
        if text == self.states[self.at]:
            return False
        del self.states[self.at + 1:], self.whats[self.at + 1:]
        self.states.append(text)
        self.whats.append(what)
        self.at += 1
        if len(self.states) > LIMIT + 1:
            del self.states[0], self.whats[0]
            self.at -= 1
            self.floor -= 1
        return True

    def made(self, text, made):
        """Make wrote files and the plan recorded them: no step. Every state keeps the record, `text` is
        the plan now, and steps up to here are those from before a Make."""
        self.states = [stamp(s, made) for s in self.states]
        if self.states:
            self.states[self.at] = text
            self.floor = self.at

    def peek(self, direction):
        """(text, words, before a Make) of the state a step in `direction` (-1 undo, 1 redo) reaches."""
        n = self.at + direction
        step = self.at if direction < 0 else n
        return self.states[n], self.whats[step], step <= self.floor

    def move(self, direction, text):
        """Go there; `text` is what was written (the plan as it normalises)."""
        self.at += direction
        self.states[self.at] = text
