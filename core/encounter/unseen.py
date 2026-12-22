"""A line no player sees: what a weenie hidden with Visibility says.

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b, under `Source/ACE.Server/`):

* **Visibility hides the weenie, and what it says.** A weenie with Visibility (PropertyBool 18) true
  is sent to no player's client unless the player is in `/adminvision`
  (`WorldObjects/Player_Tracking.cs:59-60`), and both of ACE's broadcasts skip every such player
  while the sender has it: `EnqueueBroadcast(msgs)` (`WorldObjects/WorldObject_Networking.cs:1420-1445`,
  the test `:1439-1440`) and `EnqueueBroadcast(msg, range)` (`:1378-1409`, the test `:1401-1402`).
* **The lines that go through them** (`WorldObjects/Managers/EmoteManager.cs`): a room message,
  LocalBroadcast (17), is `EnqueueBroadcast(msgs)` (`:849-853`); a line said aloud, Say (8), is
  `EnqueueBroadcast(msg, LocalBroadcastRange)` (`:1118-1131`). So neither reaches a player from a
  Visibility weenie: these are `LINE_TYPES`.
* **The lines that do not**: a Tell (10) is sent straight to the target player's session
  (`:1372-1379`), DirectBroadcast (2) likewise (`:327-334`): Visibility does not stop them, and
  they are not warned of. Both need a player target, which a set run on a signal does not have
  (`Entity/Landblock.cs:986-999`, `EmoteManager.cs:2056-2059`).

Every place the builder writes a line, and whether it reaches players:

* "On hearing a signal, say something" (`templates.hear_say`) and "When it dies, say something"
  (`templates.death_say`, and the Scripted fight's "When it dies" room message, which goes through
  it, `fightwhens.SAME_STEP`): a LocalBroadcast on the box picked. Every generator the builder makes
  is Visibility true (`templates.GEN_BOOLS`, and the player check's, `CHECK_GEN_BOOLS`), so a line
  hung on one reached no player. Mended below.
* The Scripted fight's other "when" rows (`fightwhens`: a room message, a line aloud) are on the
  fight's creatures, which are seen; a creature of his hidden with Visibility is warned of in
  Problems (below), its look not changed.
* The start's "and says" (`templates.arrival_start`), a by-chance outcome's shout
  (`fightchance.make_controller`) and the time limit's room message (`fightends`, the ender): each
  is written on a weenie of the builder's own without Visibility, drawn tiny and UiHidden. They
  reach players and are left as they are.

**The mend** (`after_line`, run by both "say" steps after the line is added):

* On a weenie of the builder's own - made by a step of this draft and not yet written
  (`own_helper`: in `Draft.new` and `Draft.made_by`) - Visibility is taken off and it is drawn as the
  start's generator is when it has a line (`draw_tiny`: UiHidden, DefaultScale 0.01, Setup
  0x02000D79, his Room 1 controller's, as `templates.SAYER_SETUP`). UiHidden (PropertyBool 24) sets
  the object's UiHidden description flag (`WorldObject_Properties.cs:1789-1792`,
  `WorldObject_Networking.cs:76, 869`).
* On any other weenie its look is not changed: the step
  says the line will not be seen and why, its form says so before (`warning`) and offers the mend as a
  tick ("show"), Problems says so while it lasts (`findings`), and the box's Signal menu offers the
  mend in one click ("Draw it tiny so players see what it says", the template "show_lines").
* A weenie not hidden with Visibility is not touched: the step's bytes are today's.

Problems looks only at the draft's weenies (new and changed): a file on disk never opened is not
read for it.

"the builder's own" as made by a step of this draft and not yet
written; a creature mended the same way as a generator (drawn tiny too); the words.
"""
from ..propmeta import ENUMS
from . import draft as D
from . import wiring as W

_ET = ENUMS["EmoteType"]
LINE_TYPES = {_ET["LocalBroadcast"]: "a room message", _ET["Say"]: "a line said aloud"}
VISIBILITY, UI_HIDDEN = D._PB["Visibility"], D._PB["UiHidden"]
SCALE, SETUP = D._PF["DefaultScale"], D._PD["Setup"]
TINY = 0.01
SAYER_SETUP = 0x02000D79           # the same as `templates.SAYER_SETUP` (the suite checks they agree)
KIND = "line no player sees"
MENU = "Draw it tiny so players see what it says"
SHOW_LABEL = "Draw it tiny instead, so players see the line"
SHOW_TIP = ("Takes off Visibility and draws it at a hundredth of its size (DefaultScale 0.01), UiHidden, with the "
            "Setup 0x02000D79, as the toolkit's own weenies that speak are drawn")
WHY = ("ACE sends nothing a weenie hidden with Visibility says to a player who is not in /adminvision")
WARN = ("{label} is hidden with Visibility, so no player will see this line: " + WHY + ". Tick \"" + SHOW_LABEL
        + "\" to show it instead.")
DRAWN = ("{label} was hidden with Visibility, which " + "would have kept this line from every player; it is now drawn "
         "at a hundredth of its size (DefaultScale 0.01) and UiHidden instead.")
NOT_SEEN = ("{label} is hidden with Visibility, so no player sees this line: " + WHY + ". Its Signal menu's \""
            + MENU + "\" shows it instead; its look is left as it is.")
FINDING = ("{label} is hidden with Visibility, so no player sees {what}: " + WHY + ". Its Signal menu's \"" + MENU
           + "\" shows it, drawn at a hundredth of its size and UiHidden.")
SOURCE = "WorldObject_Networking.cs:1378-1445; EmoteManager.cs:849-853, 1118-1131"


def hidden(w):
    """Whether the weenie is hidden with Visibility."""
    return bool(D.get_prop(w, D.BOOL, VISIBILITY))


def lines(w):
    """[(EmoteType, message)] of every room message and line aloud the weenie has."""
    return [(a.get("type"), a.get("message")) for es in w.emotes for a in es.actions
            if a.get("type") in LINE_TYPES]


def own_helper(d, wcid):
    """A weenie made by a step of this draft, not yet written: the builder's own."""
    return wcid in d.new and wcid in d.made_by


def draw_tiny(w):
    """Visibility off; UiHidden, DefaultScale 0.01 and the speaker's Setup, as `templates._helper_gen(seen=True)`."""
    w.tables[D.BOOL] = [r for r in w.rows(D.BOOL) if r.get("type") != VISIBILITY]
    D.set_prop(w, D.BOOL, UI_HIDDEN, True)
    D.set_prop(w, D.FLOAT, SCALE, TINY)
    D.set_prop(w, D.DID, SETUP, SAYER_SETUP)


def after_line(d, at, w, show=False):
    """After a line was added to `w` (the box `at`): mended when it is the builder's own or `show`
    is ticked, else said. [] when it is not hidden."""
    if not hidden(w):
        return []
    if show or own_helper(d, at):
        draw_tiny(w)
        return [DRAWN.format(label=d.label(at))]
    return [NOT_SEEN.format(label=d.label(at))]


def warning(d, at):
    """The form's line before a line is added to `at`, or "": only for a hidden weenie not the builder's own."""
    try:
        w = d.peek(at)
    except ValueError:
        return ""
    if not hidden(w) or own_helper(d, at):
        return ""
    return WARN.format(label=d.label(at))


def mendable(d, wcid):
    """Whether the box's Signal menu offers the mend: hidden, with a line."""
    try:
        w = d.peek(wcid)
    except ValueError:
        return False
    return hidden(w) and bool(lines(w))


def show_lines(d, at):
    """The Signal menu's one click: the box drawn tiny, so its lines reach players."""
    if not d.editable(at):
        raise ValueError(f"{d.label(at)} is not in this folder, so it cannot be changed here.")
    w = d.weenie(at)
    if not hidden(w):
        return [f"{d.label(at)} is not hidden with Visibility: players already see what it says."]
    draw_tiny(w)
    return [f"{d.label(at)}: Visibility taken off; drawn at a hundredth of its size (DefaultScale 0.01), UiHidden, "
            f"Setup 0x02000D79, so players see what it says."]


def unseen(d):
    """[(wcid, words)] of the draft's weenies (new and changed) hidden with a line."""
    out = []
    for wcid in sorted(d.weenies if d is not None else ()):
        w = d.weenies[wcid]
        got = lines(w) if hidden(w) else []
        if got:
            whats = list(dict.fromkeys(LINE_TYPES[t] for t, _m in got))
            what = " or ".join(f"{x} it has" if i == len(whats) - 1 else x for i, x in enumerate(whats))
            out.append((wcid, FINDING.format(label=d.label(wcid), what=what)))
    return out


def findings(d):
    """A warning on the Problems page for each (`unseen`)."""
    return [W.Finding(W.WARNING, KIND, words, [wcid], [p for p in [d.path_of(wcid)] if p], SOURCE)
            for wcid, words in unseen(d)]
