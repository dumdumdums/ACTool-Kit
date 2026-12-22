"""What an emote set will actually do, read out of ACE's own source.

Two things here are not what anyone would guess from the data, and both decide
whether content works:

**Only one set per category ever runs, and it is the one with the LOWEST
probability above the roll.** `EmoteManager.GetEmoteSet` ends:

    if (useRNG)
    {
        var rng = ThreadSafeRandom.Next(0.0f, 1.0f);
        emoteSet = emoteSet.Where(e => e.Probability > rng).OrderBy(e => e.Probability);
    }
    return emoteSet.FirstOrDefault();

So probabilities are a rising ladder, like generator profiles: sorted ascending, a
set wins when the roll lands between the one below it and itself. Its real chance is
its probability minus the next lower one - not its probability. Sets that tie are
dead: `OrderBy` is stable, so the first of them wins every time. Nothing fires at all
when the roll lands above the highest probability. `useRNG` is never passed false
anywhere in ACE, so this always applies.

**A test emote hands its own `message` to the set it branches to, matched whole.**
`InqQuest` runs `ExecuteEmoteSet(success ? QuestSuccess : QuestFailure, emote.Message,
...)`, and `GetEmoteSet` matches `e.Quest.Equals(questName)`. Meanwhile `HasQuest`
runs the message through `GetQuestName`, which strips everything after an `@`. So
`WieldingGumDrop@5` stamps the quest `WieldingGumDrop` but looks for a set whose
quest is the whole `WieldingGumDrop@5`. Get that wrong and the chain is silently
broken - which is exactly how a drop stops happening with nothing in the logs.

The branch table is generated from EmoteManager.cs by tools/gen emotebranch.py.
"""
from dataclasses import dataclass

from ._emotebranch import BRANCHES
from .csfmt import enum_get_name
# Re-exported on purpose: the script tab and the tests import the severities and `worst`
# from here rather than reaching past this module into findings.
from .findings import (ERROR, NOTE, WARNING, Finding, in_order,  # noqa: F401
                       worst)

# Categories something branches into, which are therefore matched on `quest`.
QUEST_FILTERED = set()
for _ok, _bad in BRANCHES.values():
    QUEST_FILTERED.add(_ok)
    if _bad:
        QUEST_FILTERED.add(_bad)

# GetEmoteSet lets these match a set with no quest as well as an exact one:
#
#     if ((category == HearChat || category == ReceiveTalkDirect) && questName != null)
#         emoteSet = emoteSet.Where(e => e.Quest != null
#                                        && e.Quest.Equals(questName, OrdinalIgnoreCase)
#                                        || e.Quest == null);
#     else if (questName != null)
#         emoteSet = emoteSet.Where(e => e.Quest != null
#                                        && e.Quest.Equals(questName, OrdinalIgnoreCase));
#
# For these two the "quest" is the player's chat message (OnHearChat passes it
# straight through), so a set with a quest answers one phrase and a set with none
# answers everything - and when the phrase matches, both are in the same roll.
LOOSE_QUEST = {"HearChat", "ReceiveTalkDirect"}


def quest_name(message):
    """ACE's `QuestManager.GetQuestName`: everything before the first '@'.

    The stamp is recorded under this name, but `GetEmoteSet` matches a set's quest
    against the *whole* string. That gap is why a branch can look correct and find
    nothing.
    """
    if message is None:
        return None
    i = message.find("@")
    return message if i == -1 else message[:i]


def quest_key(quest):
    """A quest as ACE compares it: `Equals(questName, OrdinalIgnoreCase)`.

    Case is therefore not part of a set's identity. Two sets whose quests differ
    only in case are the same set as far as the filter is concerned, and they
    compete.
    """
    return None if quest is None else str(quest).lower()


def category_of(es):
    return enum_get_name("EmoteCategory", es.fields.get("category"))


def type_of(action):
    return enum_get_name("EmoteType", action.get("type"))


def group_key(es):
    """What a set competes against: every field GetEmoteSet filters on.

    Two sets only ever race each other if they survive the same filters, so the
    style of a HeartBeat and the health band of a WoundedTaunt are part of the key.
    """
    f = es.fields
    cat = category_of(es) or f.get("category")
    key = [cat, f.get("style"), f.get("substyle"), f.get("vendor_Type"),
           f.get("weenie_Class_Id")]
    if cat == "WoundedTaunt":
        key += [f.get("min_Health"), f.get("max_Health")]
    if cat in QUEST_FILTERED:
        key.append(quest_key(f.get("quest")))
    return tuple(key)


def groups(weenie):
    """{key: [(index, set)]} - the sets that compete with each other.

    Not a partition, and that is the point: for HearChat and ReceiveTalkDirect a
    set with no quest is kept alongside the ones that match the message, so it is
    in every pool rather than in one of its own.
    """
    base = {}
    for i, es in enumerate(weenie.emotes):
        base.setdefault(group_key(es), []).append((i, es))
    return _spread_catch_alls(base)


def _spread_catch_alls(base):
    """Split the loose categories by message, each with the catch-alls added.

    A HearChat set whose quest is "hello" only ever rolls against the other
    "hello" sets and against the ones with no quest at all. Pooling every HearChat
    together - which is what not filtering on quest amounts to - invents races
    between sets that answer different phrases, and reading each quest as its own
    pool loses the catch-alls that really are in the roll.
    """
    out = {}
    for key, members in base.items():
        if key[0] not in LOOSE_QUEST:
            out[key] = members
            continue
        catch_all = [(i, es) for i, es in members
                     if es.fields.get("quest") is None]
        quests = []
        for _i, es in members:
            q = quest_key(es.fields.get("quest"))
            if q is not None and q not in quests:
                quests.append(q)
        for q in quests:
            pool = [(i, es) for i, es in members
                    if quest_key(es.fields.get("quest")) == q] + catch_all
            out[key + (q,)] = sorted(pool, key=lambda p: p[0])
        # The catch-alls on their own are the pool for every other thing a player
        # might say. With no catch-alls there is no such pool: an unmatched
        # message finds nothing, which is not a fault worth reporting.
        if catch_all or not quests:
            out[key + (None,)] = catch_all
    return out


@dataclass
class Chance:
    """What a set's probability actually buys it."""
    index: int
    probability: float
    effective: float
    dead: bool = False          # ties with an earlier set, so it can never win
    reason: str = ""


def chances(group):
    """({index: Chance}, chance nothing runs) for one competing group.

    ACE rolls `rng` in [0,1), keeps the sets whose probability beats it, sorts them
    ascending and takes the first. So a set wins when the roll lands in
    [previous probability, its own) - its real chance is the gap above the set
    below it, not its own number. Ties keep their original order, so only the first
    of a tie can ever win, and whatever is left above the highest probability is
    how often nothing runs at all.

    Probabilities are clamped to [0,1]: the roll never exceeds 1, so a set written
    as 5 is simply certain, not 500%.
    """
    ordered = sorted(group, key=lambda p: (_prob(p[1]), p[0]))
    out, last, seen = [], 0.0, set()
    for idx, es in ordered:
        p = min(1.0, _prob(es))
        if p <= 0:
            out.append(Chance(idx, p, 0.0, True,
                              "probability 0 never beats the roll"))
            continue
        if p in seen:
            out.append(Chance(idx, p, 0.0, True,
                              "an earlier set has the same probability"))
            continue
        seen.add(p)
        out.append(Chance(idx, p, max(0.0, p - last)))
        last = p
    nothing = max(0.0, 1.0 - last)
    return {c.index: c for c in out}, nothing


def _prob(es):
    p = es.fields.get("probability")
    try:
        return float(p)
    except (TypeError, ValueError):
        return 0.0


def check(weenie):
    """Everything worth saying about this weenie's emotes, worst first."""
    if not weenie or not weenie.emotes:
        return []
    out = []
    out += _check_branches(weenie)
    out += _check_chances(weenie)
    return in_order(out)


def _have(weenie):
    """{(category, quest)} for every set on this weenie, quests case-folded.

    Folded because ACE matches them with OrdinalIgnoreCase: a branch looking for
    "WieldingGumDrop" does find a set whose quest is "wieldinggumdrop", and
    reporting that as a broken branch would send someone hunting a bug that is not
    there.
    """
    return {(category_of(es), quest_key(es.fields.get("quest")))
            for es in weenie.emotes}


def _check_branches(weenie):
    """Test emotes that branch nowhere.

    Of 11,949 branching actions in ACE-World, 30 land nowhere at all - so this is
    rare enough to be worth an error. Having only one of the two sides is ordinary
    (1,837 of them) and is not mentioned.
    """
    have = _have(weenie)
    out = []
    for i, es in enumerate(weenie.emotes):
        for a in es.actions:
            tname = type_of(a)
            if tname not in BRANCHES:
                continue
            ok, bad = BRANCHES[tname]
            msg = a.get("message")
            if not msg:
                out.append(Finding(
                    WARNING,
                    f"{tname} has no message, so it has no name to look up and "
                    f"can only find a set whose quest is empty.", i,
                    "EmoteManager.GetEmoteSet"))
                continue
            sides = [c for c in (ok, bad) if c and (c, quest_key(msg)) in have]
            if sides:
                continue
            stripped = quest_name(msg)
            near = [c for c in (ok, bad)
                    if c and (c, quest_key(stripped)) in have]
            if near:
                out.append(Finding(
                    ERROR,
                    f"{tname} looks for {msg!r}, and the only {near[0]} set has "
                    f"quest {stripped!r}. ACE strips everything after the @ when "
                    f"it stamps and reads the quest, so the quest is stamped as "
                    f"{stripped!r} - but it matches the set on the whole string, "
                    f"@ part included, so this branch finds nothing. "
                    f"Both have to read {msg!r}.",
                    i, "QuestManager.GetQuestName vs EmoteManager.GetEmoteSet"))
            else:
                where = ok if not bad else f"{ok} or {bad}"
                # A set of the right category with the wrong quest is the common
                # case by far, and "no such set" is a terrible thing to say about
                # it: the set is right there on the screen. Say which it is and
                # what is wrong with it.
                loose = [(c, es2.fields.get("quest"))
                         for c in (ok, bad) if c
                         for es2 in weenie.emotes
                         if category_of(es2) == c]
                blank = [c for c, q in loose if q is None]
                named = [(c, q) for c, q in loose if q is not None]
                if blank:
                    out.append(Finding(
                        ERROR,
                        f"{tname} branches to {where} with quest {msg!r}, and the "
                        f"{blank[0]} set here has no quest at all - ACE matches "
                        f"`e.Quest.Equals({msg!r})` and skips a set whose quest is "
                        f"empty, so nothing happens either way. In a script that "
                        f"means the block is not nested under the "
                        f"`- {tname}: {msg}` line: indent it so it inherits "
                        f"{msg!r}.",
                        i, "EmoteManager.GetEmoteSet"))
                elif named:
                    have_q = ", ".join(sorted({repr(q) for _c, q in named}))
                    out.append(Finding(
                        ERROR,
                        f"{tname} branches to {where} with quest {msg!r}, and the "
                        f"{named[0][0]} {'set here carries' if len(named) == 1 else 'sets here carry'} {have_q} "
                        f"instead - so this branch finds nothing. The two have to read the same.",
                        i, "EmoteManager.GetEmoteSet"))
                else:
                    out.append(Finding(
                        ERROR,
                        f"{tname} branches to {where} with quest {msg!r}, and this "
                        f"weenie has no such set - so nothing happens either way.",
                        i, "EmoteManager.ExecuteEmoteSet"))
    return out


def _message_of(key):
    """The chat message a loose pool is about, or None for the catch-all pool.

    A loose key is the ordinary key with the message appended, so it is one
    element longer than the five every key starts with.
    """
    return key[-1] if key[0] in LOOSE_QUEST and len(key) > 5 else None


def _check_chances(weenie):
    """Sets that cannot win, and groups that often do nothing.

    A catch-all HearChat set is in every pool of its category, so one of them can
    lose to a dozen different messages. Saying that a dozen times would bury the
    rest of the list, so the losses are collected and said once.
    """
    out, beaten, zeroed = [], {}, set()
    for key, group in groups(weenie).items():
        if not group:
            continue
        cs, _nothing = chances(group)
        cat = category_of(group[0][1]) or "?"
        message = _message_of(key)
        for idx, es in group:
            c = cs[idx]
            if c.dead and c.probability <= 0:
                # A warning rather than an error: no set in ACE-World's 58,033 is
                # written this way, but parking one at 0 is a reasonable way to
                # switch it off without deleting it.
                if idx in zeroed:
                    continue
                zeroed.add(idx)
                out.append(Finding(
                    WARNING,
                    f"probability {es.fields.get('probability')!r} means this "
                    f"{cat} set never runs. ACE keeps a set only when "
                    f"probability > roll, and the roll starts at 0.", idx,
                    "EmoteManager.GetEmoteSet"))
            elif c.dead:
                first = next((j for j, other in group
                              if _prob(other) == c.probability and j != idx), None)
                beaten.setdefault((idx, cat, c.probability), []).append(
                    (message, first))
    for (idx, cat, prob), losses in beaten.items():
        out.append(_tie_finding(idx, cat, prob, losses))
    return out


def _tie_finding(idx, cat, prob, losses):
    """One note for a set that cannot win, however many messages beat it."""
    def who(first):
        return f"set {first + 1}" if first is not None else "an earlier set"

    named = [m for m, _f in losses if m is not None]
    if len(losses) == 1:
        message, first = losses[0]
        when = "" if message is None else f"when a player says {message!r}, "
        return Finding(
            NOTE,
            f"{when}this {cat} set shares probability {prob:g} with "
            f"{who(first)}, which comes first - ACE sorts by probability and "
            f"takes the first, so {who(first)} runs every time and this one "
            f"never does.",
            idx, "EmoteManager.GetEmoteSet")
    shown = ", ".join(repr(m) for m in named[:3])
    more = f" and {len(named) - 3} more" if len(named) > 3 else ""
    return Finding(
        NOTE,
        f"this {cat} set answers anything the others do not name, but it shares "
        f"probability {prob:g} with all {len(named)} of them ({shown}{more}) - "
        f"ACE sorts by probability and takes the first, so for those messages "
        f"the named set runs and this one never does. It still answers "
        f"everything else.",
        idx, "EmoteManager.GetEmoteSet")


def summary(weenie):
    """One line per competing group, for showing the odds as they really are."""
    out = []
    for _key, group in groups(weenie).items():
        cs, nothing = chances(group)
        cat = category_of(group[0][1]) or "?"
        out.append((cat, [(idx, cs[idx]) for idx, _es in group], nothing))
    return out
