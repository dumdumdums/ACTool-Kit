"""GitHub for projects, on or off, and who is signed in: the `github` service.

So one
switch, `enabled()`, kept in the settings as `github.enabled`, decides both whether
any GitHub control is shown and whether any request can be made: the `Client` this
service holds asks it before every request (`core/github.py`), and nothing is sent
while it is off - nor at any time but when he presses a button (the reworded rule in
`CLAUDE.md`: nothing is fetched unless one of the two features that fetch is turned on,
and only when he presses its button).

Who is signed in is the credential store's (`core/credstore.py`): on Windows the login
and the token are kept in its Credential Manager, never in the settings, a project or
the repo. Starting the toolkit reads the login from there and asks GitHub nothing; the
token is read only when a request needs it. Turning the switch off signs nobody out: the sign-in stays where it is kept, unused, until it is on again.

Two ways to sign in, the author's "both with browser as default": through the
browser (GitHub's device flow, `core/githubsignin.py`), which gives a pair of tokens -
an access token that ends after 8 hours and a refresh token that ends after six months
(`core/github.py`) - or an access token pasted (`TOKEN`). Both are kept as one
credential where the store keeps it: a pasted token as itself, as before; a browser
sign-in as a short JSON text holding the way, the pair and when each ends. `way()` says which.

Before a step that needs the sign-in, a browser sign-in's access token that has ended
or ends within `MARGIN` seconds is renewed with its refresh token (`needs_renewal`,
then `renew` off the window thread, under the step's own progress window): one
renewal at a time (`_renewing`), since GitHub takes a refresh token once only, and the
new pair kept at once. A refresh GitHub refuses forgets the sign-in, both tokens, and
says "Sign in again" (`github.RENEW_REFUSED`); nothing else is touched. A refresh that
could not reach GitHub is said as that, and the pair kept as it was.

No Qt here beyond the settings store; the window that signs in is
`core/githubsignin.py`, and the shell and the Project panel listen here (`listen`)
for the switch and the sign-in, so neither imports the other.
"""
import json
import threading
import time
import weakref

from core import credstore, github, settings

KEY = "github.enabled"
REACH_KEY = "github.reach"     # what a browser sign-in's app may use, kept with the login it was found for
BROWSER, TOKEN = "browser", "token"
MARGIN = 120                 # seconds before its end that an access token is renewed


def _unpack(secret):
    """What the store keeps, as (way, Tokens): a pasted token is kept as itself, a browser
    sign-in as JSON. None for anything else."""
    if not secret:
        return None
    if not secret.startswith("{"):
        return TOKEN, github.Tokens(secret)
    try:
        got = json.loads(secret)
    except ValueError:
        return None
    if not isinstance(got, dict) or got.get("way") != BROWSER or not isinstance(got.get("access"), str):
        return None
    number = (lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None)
    refresh = got.get("refresh") if isinstance(got.get("refresh"), str) else None
    return BROWSER, github.Tokens(got["access"], refresh, number(got.get("expires")),
                                  number(got.get("refresh_expires")))


def _pack(tokens):
    return json.dumps({"way": BROWSER, "access": tokens.access, "refresh": tokens.refresh,
                       "expires": tokens.expires, "refresh_expires": tokens.refresh_expires})


class GitHubUse:
    def __init__(self, store=None, client=None):
        self.store = store if store is not None else credstore.system_store()
        self.client = client or github.Client(self.enabled)
        self._listeners = []
        self._login = None             # the login kept, read once at the start
        self._way = None               # BROWSER or TOKEN, read with it
        self._note = ""                # what went wrong reading the store, if anything
        self._renewing = threading.Lock()
        self.clock = time.time         # a test sets its own
        try:
            kept = self.store.read()
        except credstore.StoreError as err:
            kept, self._note = None, str(err)
        got = _unpack(kept[1]) if kept else None
        self._login = kept[0] if got else None
        self._way = got[0] if got else None

    # ---- the switch ----------------------------------------------------------
    def enabled(self):
        return bool(settings.load_value(KEY, False, bool))

    def set_enabled(self, on):
        on = bool(on)
        if on == self.enabled():
            return
        settings.save_value(KEY, on)
        self._tell("enabled")

    # ---- who is signed in ----------------------------------------------------
    def login(self):
        """The GitHub login signed in, or None."""
        return self._login

    def note(self):
        """A sentence about the store, when reading it went wrong; else empty."""
        return self._note

    def lasting(self):
        return bool(getattr(self.store, "lasting", False))

    def where(self):
        return getattr(self.store, "where", "")

    def way(self):
        """How the one signed in signed in: BROWSER, TOKEN, or None."""
        return self._way if self._login else None

    def _tokens(self):
        """The pair kept for the one signed in (a pasted token alone has no refresh token),
        read from where it is kept only now; None when there is none or the store cannot be
        read."""
        try:
            kept = self.store.read()
        except credstore.StoreError:
            return None
        got = _unpack(kept[1]) if kept and self._login else None
        return got[1] if got else None

    def token(self):
        """The access token kept for the one signed in, as a request needs it; None when
        nobody is signed in or the store cannot be read. Renewing it is `renew`'s."""
        tokens = self._tokens()
        return tokens.access if tokens is not None else None

    def needs_renewal(self):
        """A browser sign-in whose access token has ended, or ends within MARGIN seconds."""
        if self.way() != BROWSER:
            return False
        tokens = self._tokens()
        return tokens is not None and tokens.expires is not None and self.clock() >= tokens.expires - MARGIN

    def renew(self):
        """Renew a browser sign-in's access token with its refresh token, off the window
        thread (it asks GitHub). Keeps the new pair at once. Raises github.GitHubError:
        GitHub refusing it forgets the sign-in and says `RENEW_REFUSED`; anything else (no
        connection) leaves the pair as it was. Tells no listener: the caller, on the window
        thread, shows what changed."""
        with self._renewing:
            if not self.needs_renewal():
                return                 # renewed meanwhile, or signed out
            tokens = self._tokens()
            login = self._login
            try:
                if not tokens.refresh or (tokens.refresh_expires is not None
                                          and self.clock() >= tokens.refresh_expires):
                    raise github.RefreshRefused(github.ODD)
                new = self.client.refresh(tokens.refresh)
            except github.RefreshRefused:
                try:
                    self.store.delete()
                except credstore.StoreError:
                    pass
                self._login, self._way = None, None
                raise github.GitHubError(github.RENEW_REFUSED.format(login=login)) from None
            self._write(login, _pack(new))

    def installations(self):
        """Where the "AC Toolkit" app is installed that this sign-in reaches (GET
        /user/installations; a browser sign-in only). Raises github.GitHubError."""
        return self.client.installations(self.token())

    def reach(self):
        """What the app was last found to reach for the one signed in: a list of
        {"account", "selection"}, kept in the settings (no secret: names of accounts) and
        asked of GitHub only when `set_reach` is given it; None when unknown, when nothing
        was reachable, or when it was found for another login. Showing the pane asks nothing."""
        if not self._login:
            return None
        try:
            got = json.loads(settings.load_value(REACH_KEY, "", str) or "null")
            installs = got["installs"] if got["login"] == self._login else None
            return [{"account": str(i["account"]), "selection": str(i["selection"])} for i in installs] or None
        except (ValueError, KeyError, TypeError):
            return None

    def set_reach(self, installs):
        """Keep what a check of GitHub found (nothing reachable, or no sign-in, keeps nothing)."""
        got = [{"account": str(i["account"]), "selection": str(i["selection"])} for i in installs or ()]
        settings.save_value(REACH_KEY, json.dumps({"login": self._login, "installs": got})
                            if got and self._login else "")

    def check(self, token):
        """Who `token` belongs to, asked of GitHub. Raises github.GitHubError (github.Off
        while the switch is off). Runs on whatever thread calls it: the window calls it
        off its own thread."""
        return self.client.who(token)

    def keep(self, who, token):
        """Keep a checked sign-in made with a pasted token. Returns a sentence when it could
        be kept for this run only (the store refused), else empty."""
        return self._keep(who, token, TOKEN)

    def keep_browser(self, who, tokens):
        """Keep a browser sign-in: both tokens, and when each ends. As `keep`."""
        return self._keep(who, _pack(tokens), BROWSER)

    def _keep(self, who, secret, way):
        said = self._write(who.login, secret)
        self._login, self._way = who.login, way
        settings.save_value(REACH_KEY, "")
        self._note = ""
        self._tell("login")
        return said

    def _write(self, login, token):
        said = ""
        try:
            self.store.write(login, token)
        except credstore.StoreError as err:
            said = str(err) + " The sign-in lasts until the toolkit closes."
            self.store = credstore.Memory()
            self.store.write(login, token)
        return said

    def sign_out(self):
        """Forget the sign-in where it is kept. Returns a sentence when that failed."""
        said = ""
        try:
            self.store.delete()
        except credstore.StoreError as err:
            said = str(err)
        self._login, self._way = None, None
        settings.save_value(REACH_KEY, "")
        self._tell("login")
        return said

    # ---- listeners -----------------------------------------------------------
    def listen(self, method):
        """Call a bound method with "enabled" or "login" after either changes. Held
        weakly, as `Projects.listen` holds its listeners, so a closed panel stops hearing."""
        self._listeners.append(weakref.WeakMethod(method))

    def _tell(self, what):
        for ref in list(self._listeners):
            method = ref()
            if method is None:
                self._listeners.remove(ref)
            else:
                method(what)
