"""What a rule has to say about a weenie.

Shared by the generator and emote rules, and by anything later that checks content.
The levels mean what they say:

  error    this will not do what it looks like it does
  warning  this works, but ACE will change it or complain
  note     worth knowing, nothing to fix

Every finding carries the ACE code it came from. A rule that cannot name its source
does not belong in this program: a confident warning that is wrong is worse than no
warning, and it only takes a couple of those before the list gets ignored.
"""
from dataclasses import dataclass

ERROR, WARNING, NOTE = "error", "warning", "note"
_ORDER = {ERROR: 0, WARNING: 1, NOTE: 2}


@dataclass
class Finding:
    level: str
    text: str
    row: int = None             # index of the row/set it is about, or None
    source: str = ""            # the ACE code this comes from

    def __str__(self):
        where = "" if self.row is None else f"row {self.row + 1}: "
        return f"[{self.level}] {where}{self.text}"


def worst(findings):
    """The most severe level present, or None."""
    for level in (ERROR, WARNING, NOTE):
        if any(f.level == level for f in findings):
            return level
    return None


def in_order(findings):
    """Worst first, then by the row they are about."""
    return sorted(findings,
                  key=lambda f: (_ORDER.get(f.level, 3),
                                 -1 if f.row is None else f.row))
