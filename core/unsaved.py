"""Every panel's unsaved work, asked about once when the window closes. No Qt here.

Before this
only the Weenie panel asked, by catching the window's close itself; a recipe, a
treasure table, an encounter draft or a landblock's placements were lost without a
word. The shell imports no panel's code, so the panels come to it: the application
makes one `Unsaved` (`app.py`, the `unsaved` service) and each panel that can hold
unsaved work registers itself when it is built:

    services["unsaved"].register("Recipes", self.unsaved_work,
                                 self.save_unsaved, self.discard_unsaved)

- `unsaved()` -> a list of plain descriptions ("recipe 9001"), empty when there is
  nothing; one that Save all cannot write without asking something first (a new
  file needing a name and a folder) says so in its own words.
- `save_all()` -> a list of what was not written, each a sentence; one Save all
  skips is in it too, so the window stays open and he is told which.
- `discard()` -> nothing: the panel lets its edits go (a weenie's crash draft
  with them, so nothing is offered back next time).

The three are held weakly (`weakref.WeakMethod`): a panel closed and gone just
stops being asked, and a panel never opened never registered. `pending()` asks
each, in the order they registered; `said(pending)` is the question's text, a
line a panel ("Weenies: weenie 300 Clay (300 Clay.sql)"); `save_all(pending)` and
`discard_all(pending)` act on what was asked about. The shell's close
(`shell/window.py`, `may_close`) asks once: Save all, Discard all, Cancel.

Closing one tab of the window asks about that panel's work alone: each registration
gets the next number, `mark()` says the number the next one will get, and the shell
notes the numbers given while it built a panel, so `pending(within=those)` is the
work of that panel's tab only, whatever title it registered under.
"""
import weakref


class Unsaved:
    def __init__(self):
        self._held = []                 # (title, unsaved, save_all, discard, number), the three WeakMethods
        self._next = 0                  # the number the next registration gets

    def register(self, title, unsaved, save_all, discard, files=None):
        """A panel's three bound methods, held weakly, under the panel's title. The title
        is words, or a bound method answering them afresh each time (a weenie tab is
        named for its weenie as its tab reads, which changes:, "B"). `files`
        is an optional bound method answering the paths that hold unsaved changes now,
        for `holds`."""
        self._held.append((weakref.WeakMethod(title) if callable(title) else str(title),
                           weakref.WeakMethod(unsaved), weakref.WeakMethod(save_all),
                           weakref.WeakMethod(discard), self._next,
                           weakref.WeakMethod(files) if files is not None else None))
        self._next += 1

    def mark(self):
        """The number the next registration will get (see the module's note)."""
        return self._next

    def _alive(self, within=None):
        out = []
        for entry in list(self._held):
            got = [ref() for ref in entry[1:4]]
            title = entry[0]
            if not isinstance(title, str):
                title = title()
                if title is not None:
                    try:
                        title = str(title())
                    except Exception:
                        title = None
            if any(g is None for g in got) or title is None:
                self._held.remove(entry)        # its panel is gone
                continue
            if within is None or entry[4] in within:
                out.append((title, *got))
        return out

    def holds(self, path):
        """The title of a panel holding unsaved changes to this file now, or None: asked
        of each registration that said which files (`register`'s `files`)."""
        from core.projects import norm
        key = norm(path)
        for entry in list(self._held):
            ref = entry[5]
            fn = ref() if ref is not None else None
            if fn is None:
                continue
            try:
                held = [norm(p) for p in (fn() or ())]
            except Exception:
                continue
            if key in held:
                return next((t for t, *_ in self._alive({entry[4]})), None) or "another panel"
        return None

    def pending(self, within=None):
        """[(title, [descriptions], save_all, discard)] of the panels holding
        unsaved work now; a panel whose question fails is listed with why. With
        `within` (numbers `mark()` gave), only the registrations it holds."""
        out = []
        for title, unsaved, save_all, discard in self._alive(within):
            try:
                what = [str(w) for w in (unsaved() or ())]
            except Exception as exc:            # a broken panel must not stop the window closing
                what = [f"could not be asked ({type(exc).__name__}: {exc})"]
            if what:
                out.append((title, what, save_all, discard))
        return out

    @staticmethod
    def said(pending):
        """The question's list: a line a panel, its descriptions after its title."""
        return "\n".join(f"{title}: " + "; ".join(what) for title, what, _s, _d in pending)

    @staticmethod
    def save_all(pending):
        """Save each panel's work; [sentence] of what was not written, each named
        by its panel."""
        failed = []
        for title, _what, save_all, _d in pending:
            try:
                got = save_all() or ()
            except Exception as exc:
                got = [f"not saved ({type(exc).__name__}: {exc})"]
            failed += [f"{title}: {g}" for g in got]
        return failed

    @staticmethod
    def discard_all(pending):
        for _t, _what, _s, discard in pending:
            try:
                discard()
            except Exception:
                pass                            # closing goes ahead: the edits are not kept anyway
