"""The services the window hands each panel, named and checked.

`app.services()` makes the same objects it always has; this module is the one place
that says which names exist, what each one is, and who may ask for which. It lives in
`core` because both sides need it: the shell hands services over, a panel declares in
its `meta.py` (`PanelSpec.requires` and `PanelSpec.uses`) what it reaches for, and
neither may import the other.

Nothing here runs a type checker, so the checks are made by running code, with words
that name the panel and the service:

* `made(mapping)`, at startup: every service is made, and each is the class the table
  names. A wrong one stops the toolkit before the window opens.
* `Services(mapping, owner)`: a name the toolkit does not make, handed in, is refused
  at once. Stand-ins (a test's `Names()` for `lookups`) are checked by name only.
* `hand(spec, services)`, when a panel is made: a declared name the toolkit does not
  make, or a required one not handed over, is said before the panel's code is
  imported; the panel then gets a view that answers only the names it declared, so a
  misnamed `services.get("x")` raises at the line that asks, instead of quietly
  giving None.

The view is a `Mapping`: a panel still writes `services.get("handoff")` or
`services["projects"]`, and a test can still hand a panel's `build` a plain dict.
"""
import importlib
from collections.abc import MutableMapping

# name -> "module:Class" of what app.services() makes (as text, so nothing is
# imported here: the shell reads this before any panel, and core.places and the
# rest are imported only by app.services())
KNOWN = {
    "baseace": "core.baseace:BaseAce",            # base ACE's folders, read by every panel
    "drafts": "core.weenie.drafts:Drafts",        # unsaved weenie edits kept against a crash
    "filemenu": "core.filemenu:FileMenu",         # what File offers for the panel shown
    "github": "core.githubuse:GitHubUse",         # GitHub for projects, and who is signed in
    "handoff": "core.handoff:Handoff",            # one panel to another, without an import
    "lookups": "core.weenie.comments:Lookups",    # the corpus index's names
    "places": "core.places:Places",               # every file and folder set once
    "projects": "core.projects:Projects",         # the WCID registry and the current project
    "unsaved": "core.unsaved:Unsaved",            # every panel's unsaved work, asked at closing
}


class ServiceError(Exception):
    """A service misnamed, missing or the wrong thing. Not a KeyError on purpose: a
    panel's `except KeyError` must not swallow it."""


def _known():
    return ", ".join(sorted(KNOWN))


def unknown(owner, name):
    return f"{owner} asks for the service '{name}', which the toolkit does not make (it makes: {_known()})."


def missing(owner, name):
    return f"{owner} needs the service '{name}', which is not configured yet."


def undeclared(owner, name):
    return (f"{owner} asks for the service '{name}', which its meta.py does not declare "
            f"in requires or uses.")


class Services(MutableMapping):
    """The services handed to `owner` (the window, or a panel by its title). `allowed`
    is the names a panel declared; None lets every known name through (the window).

    A view, not a copy: a panel's Services reads the window's own dict, as the panel
    once held the window's dict itself, so a service put in or taken out later (a
    suite swapping in a stand-in) is seen by every panel already made."""

    def __init__(self, given=None, owner="The window", allowed=None):
        if isinstance(given, Services):
            given = given._have
        elif given is None:
            given = {}
        for name in given:
            if name not in KNOWN:
                raise ServiceError(unknown(owner, name))
        if allowed is not None:
            for name in allowed:
                if name not in KNOWN:
                    raise ServiceError(unknown(owner, name))
        self._have = given
        self.owner = owner
        self.allowed = None if allowed is None else frozenset(allowed)

    def _check(self, name):
        if name not in KNOWN:
            raise ServiceError(unknown(self.owner, name))
        if self.allowed is not None and name not in self.allowed:
            raise ServiceError(undeclared(self.owner, name))

    def __getitem__(self, name):
        self._check(name)
        if name not in self._have:
            raise ServiceError(missing(self.owner, name))
        return self._have[name]

    def get(self, name, default=None):
        self._check(name)
        return self._have.get(name, default)

    def __setitem__(self, name, value):
        self._check(name)
        self._have[name] = value

    def __delitem__(self, name):
        self._check(name)
        del self._have[name]

    def __contains__(self, name):
        return name in self._have and (self.allowed is None or name in self.allowed)

    def __iter__(self):
        return (n for n in list(self._have) if self.allowed is None or n in self.allowed)

    def __len__(self):
        return sum(1 for _ in self)

    def __repr__(self):
        return f"Services({self.owner!r}: {', '.join(sorted(self))})"


def made(given):
    """At startup: every known service made, each the class the table names."""
    for name, where in KNOWN.items():
        if name not in given:
            raise ServiceError(f"The toolkit does not make the service '{name}' ({where}).")
        mod, _, cls = where.partition(":")
        want = getattr(importlib.import_module(mod), cls)
        if not isinstance(given[name], want):
            raise ServiceError(f"The service '{name}' is a {type(given[name]).__name__}, "
                               f"not the {cls} ({mod}) the toolkit makes.")
    return Services(given)


def hand(spec, given):
    """The services one panel gets: its declared names checked, its required ones
    present. Raises ServiceError, with the panel's title and the service's name."""
    names = tuple(spec.requires) + tuple(spec.uses)
    for name in names:
        if name not in KNOWN:
            raise ServiceError(unknown(spec.title, name).replace(" asks for ", " declares ", 1))
    for name in spec.requires:
        if name not in given:
            raise ServiceError(missing(spec.title, name))
    return Services(given, owner=spec.title, allowed=names)
