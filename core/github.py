"""GitHub over HTTPS, with Python's standard library alone: who a token belongs to.

The connection came first; a project's repo
(upload, attach, the latest) adds its calls below, and history and restoring theirs. No Qt in this module.

Nothing is fetched unless "Use GitHub for projects" is ticked (the Project menu) and
he presses a button: a `Client` is made with `allowed`, a function asked before every
request, and refuses with `Off` while it says no - the request is never made.

The calls, each written from GitHub's own documentation, read Nov 25, 2026:

* `who(token)`: GET /user, "Get the authenticated user"
  (https://docs.github.com/en/rest/users/users#get-the-authenticated-user). A
  fine-grained personal access token needs no permission for it; a classic token
  without `read:user` gets the public answer, which still has `login` and `name`.
  200 is the answer; 401 "Requires authentication" a token GitHub does not take; 403
  forbidden; 304 not modified (never asked for: no conditional headers are sent).
* Every request (https://docs.github.com/en/rest/authentication/authenticating-to-the-rest-api,
  https://docs.github.com/en/rest/about-the-rest-api/api-versions,
  https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api):
  `Authorization: Bearer <token>`; `Accept: application/vnd.github+json`;
  `X-GitHub-Api-Version: 2026-03-10`, the newest the versions page lists (2022-11-28,
  the default when none is sent, ends March 10, 2028; an unsupported one is answered
  410); a `User-Agent`, without which GitHub refuses a request. Several bad tokens in a
  short time make GitHub refuse every sign-in for a while with 403; a rate limit is 403
  or 429 with `x-ratelimit-remaining: 0` or a `retry-after`.

A project's repo (`core/githubsync.py`), each call read in GitHub's documentation on
Nov 25, 2026; a fine-grained token needs Contents: Read and write for the repo
(Metadata comes with it), and Administration or Repository creation to make one:

* `repo`: GET /repos/{owner}/{repo}, "Get a repository"
  (https://docs.github.com/en/rest/repos/repos#get-a-repository): `full_name`,
  `default_branch`, `private`, `permissions.push`; 404 not there (or not visible to the
  token), 301 moved (not followed here: said as unexpected).
* `make_repo`: POST /user/repos, "Create a repository for the authenticated user"
  (same page): `name`, `private` (GitHub's default is public: always sent), `auto_init`
  (a first commit with a README, so the branch exists); 201, 422 a name already used,
  403 the token may not.
* `head`: GET /repos/{owner}/{repo}/git/ref/heads/{branch}, "Get a reference"
  (https://docs.github.com/en/rest/git/refs#get-a-reference): `object.sha`; 404 or 409
  for a repo with no commit.
* `move_head`: PATCH /repos/{owner}/{repo}/git/refs/heads/{branch}, "Update a reference"
  (same page): `sha`, `force` false - "not overwriting work": refused unless a fast
  forward; 409 or 422.
* `commit`: GET .../git/commits/{sha}, "Get a commit object", and `make_commit`: POST
  .../git/commits, "Create a commit" (https://docs.github.com/en/rest/git/commits):
  `message`, `tree`, `parents`; 201.
* `tree`: GET .../git/trees/{sha}?recursive=1, "Get a tree", and `make_tree`: POST
  .../git/trees, "Create a tree" (https://docs.github.com/en/rest/git/trees): with
  `base_tree`, each entry's `content` (GitHub writes the blob) or `sha`, `sha` null to
  delete (deleting a path not there is an error); a recursive list is cut at 100,000
  entries or 7 MB and says `truncated`.
* `blob`: GET .../git/blobs/{sha}, "Get a blob" (content always base64, at most 100 MB),
  and `make_blob`: POST .../git/blobs, "Create a blob", `encoding` base64
  (https://docs.github.com/en/rest/git/blobs).
* `first_file`: PUT /repos/{owner}/{repo}/contents/{path}, "Create or update file
  contents" (https://docs.github.com/en/rest/repos/contents#create-or-update-file-contents):
  `message` and `content` (base64) required, `sha` only to replace a file, `branch` by
  default the repo's default; 201 created, 409, 422; the new commit is `commit.sha`; used
  "serially", never beside another. Only for a repo with no commit at all: GitHub's guide
  (https://docs.github.com/en/rest/guides/using-the-rest-api-to-interact-with-your-git-database,
  "Overview") says the Git database calls answer 409 for an empty repository and that for
  one "you can use the PUT /repos/{owner}/{repo}/contents/{path}" endpoint to create
  content and initialize it.
History and restoring (`core/githubhistory.py`), read in GitHub's documentation on Nov
25, 2026; Contents: Read is all they need:

* `commits`: GET /repos/{owner}/{repo}/commits, "List commits"
  (https://docs.github.com/en/rest/commits/commits#list-commits): `sha` the branch or
  commit to start from, `path` "only commits containing this file path", `per_page` at
  most 100 (default 30), `page`; each commit's `sha`, `commit.message`,
  `commit.author.name` and `.date`, `commit.tree.sha`, `author.login` (a GitHub
  account, null when git's author is none), `parents[].sha`; 200, 400, 404, 409 (an
  empty repo), 500. The page says nothing of renames: a file's list is of its path
  alone, so a renamed file's history ends where it took its name.
* `content`: GET /repos/{owner}/{repo}/contents/{path}?ref=, "Get repository content"
  (https://docs.github.com/en/rest/repos/contents#get-repository-content): for a file,
  `type` "file", `encoding` "base64", `size`, `sha`, `content`; "1 MB or smaller: All
  features of this endpoint are supported", 1-100 MB only through the raw or object
  media types (content empty, encoding "none"), over 100 MB not at all; 404 not there
  at that commit (a file removed by it), 403, 302.

Base ACE updates (`core/baseupdate.py`), read in GitHub's documentation on Nov 25,
2026. ACEmulator's repos are public, and each of these pages says the call "can be used
without authentication ... if only public resources are requested", so **no token is
ever sent with them** (`PUBLIC`), signed in or not; the update needs no sign-in:

* `newest`: GET /repos/{owner}/{repo}/commits?per_page=1, "List commits" (the page
  above): with no `sha`, the default branch; the newest commit's `sha` and
  `commit.committer.date`.
* `behind`: GET /repos/{owner}/{repo}/compare/{base}...{head}, "Compare two commits"
  (https://docs.github.com/en/rest/commits/commits#compare-two-commits): `ahead_by`, the
  commits the newer has that the library's has not.
* `zipball`: GET /repos/{owner}/{repo}/zipball/{ref}, "Download a repository archive
  (zip)" (https://docs.github.com/en/rest/repos/contents#download-a-repository-archive-zip):
  302 with the archive's address in `Location` ("Your HTTP client needs to follow
  redirects. Otherwise, you must read the Location header and make a second GET request");
  the page does not name the host it points to, so it is followed only to an https
  address, and with no token, as every request here is.
* Without a token GitHub allows 60 requests an hour from one address (the rate-limit
  page below); a check is one to two requests a repo and an update one more a repo.

* The repos his sign-in reaches, for the window of Attach to a repo… and Upload to a repo
  you made… (`core/githubsync.py`'s `list_repos`), each read in GitHub's documentation on
  Dec 6, 2026:
  - `my_repos`: GET /user/repos, "List repositories for the authenticated user"
    (https://docs.github.com/en/rest/repos/repos#list-repositories-for-the-authenticated-user):
    "repositories that the authenticated user has explicit permission (:read, :write, or
    :admin) to access" - his own, those he collaborates on and his organisations'; `sort`
    one of created, updated, pushed, full_name (default full_name), `direction` desc by
    default for any sort but full_name, `per_page` at most 100, `page`; an array of
    repositories, each with `full_name`, `private` and `pushed_at` (a date-time, or null);
    answers 200, 304, 401, 403, 422. A fine-grained token needs "Metadata" (read) for it
    (https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens,
    "Repository permissions for Metadata"), which every fine-grained token has. Sent as
    `sort=pushed&direction=desc&per_page=100&page=N`. Used for a pasted token.
  - `installation_repos`: GET /user/installations/{installation_id}/repositories, "List
    repositories accessible to the user access token"
    (https://docs.github.com/en/rest/apps/installations#list-repositories-accessible-to-the-user-access-token):
    for GitHub App user access tokens only, "Metadata" (read); `per_page` at most 100,
    `page`; no sort; `total_count` and `repositories[]` with `full_name`, `private`,
    `pushed_at`; answers 200, 304, 403, 404. Used for a browser sign-in, once for each
    installation `installations` gives (paged the same way), so the list is exactly the
    repos he let the app use; sorted here by `pushed_at`, newest first.
* Rate limits (https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api):
  5,000 requests an hour for a token; at most about 80 content-creating requests a
  minute and 500 an hour, which is why files go up many to one "Create a tree"; a
  refusal for a limit is 403 or 429, and the wait is `retry-after`, else until
  `x-ratelimit-reset`, else a minute (`HttpError.wait`).

The token is a password. It goes into one header of one request and nowhere else (a
redirect is not followed, since urllib would carry the header on to wherever it points):
never into an error, a log line, a tooltip, the settings or a file. Every error this
module raises is one of the sentences below, chosen by status or by the kind of
failure - never the server's own text, never anything that held the request.

Signing in through the browser (`core/githubsignin.py`), GitHub's device flow for a
GitHub App, each step read in GitHub's documentation on Nov 25, 2026.

* `device_code`: POST https://github.com/login/device/code with `client_id`
  ("Generating a user access token for a GitHub App", "Using the device flow",
  https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app):
  `device_code` (40 characters), `user_code` (8 characters with a hyphen in the middle,
  "WDJB-MJHT"), `verification_uri` (https://github.com/login/device), `expires_in`
  (default 900 seconds), `interval` (default 5 seconds, the least time between polls).
* `poll`: POST https://github.com/login/oauth/access_token with `client_id`,
  `device_code` and `grant_type` "urn:ietf:params:oauth:grant-type:device_code" (the
  same page): no faster than `interval`; `authorization_pending` keep waiting;
  `slow_down` "add 5 seconds" to the interval (the answer carries the new `interval`,
  taken when larger); `expired_token` a new code is needed; `access_denied` the user
  pressed Cancel on GitHub and the code cannot be used again; `device_flow_disabled`
  the app's device flow is off; `incorrect_client_credentials`, `incorrect_device_code`,
  `unsupported_grant_type` and the troubleshooting section's `bad_verification_code`
  are said as an answer not expected. Granted: `access_token` (`ghu_`), `expires_in`
  ("always 28800 (8 hours)"), `refresh_token` (`ghr_`), `refresh_token_expires_in`
  ("always 15897600 (6 months)"); the last three are left out for a token that does
  not expire, and such a token is kept as never expiring. The device flow's
  parameters are listed without `client_secret`; the page lists the secret as needed
  only by the web application flow.
* `refresh`: POST https://github.com/login/oauth/access_token with `client_id`,
  `grant_type` "refresh_token" and `refresh_token` ("Refreshing user access tokens",
  https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/refreshing-user-access-tokens):
  `client_secret` is "Required unless the user access token was generated using the
  device flow", so none is sent; the answer is a new pair as above, and "Once you use a
  refresh token, that refresh token and the old user access token will no longer
  work" - so the new pair is kept before anything else is done, and one refresh at a
  time (`core/githubuse.py`). The page names no error codes: any answer that is not a
  new pair is taken as the sign-in refused (`RefreshRefused`), a connection that failed
  as only that.
* The answer's form: by default GitHub answers these two addresses as
  `key=value&...`, and "you can also receive the response in different formats if you
  provide the format in the Accept header" ("Authorizing OAuth apps", device flow,
  https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps):
  `Accept: application/json` is sent. Neither page says whether an error comes as 200
  or as an error status, so both are read for their `error`. Both pages pass the
  parameters "as query parameters", and so they are sent (over https; never into a
  sentence, a log or a file).
* `installations`: GET /user/installations, "List app installations accessible to the
  user access token" (https://docs.github.com/en/rest/apps/installations#list-app-installations-accessible-to-the-user-access-token):
  "installations of your GitHub App that the authenticated user has explicit permission
  ... to access"; for GitHub App user access tokens; `per_page` at most 100;
  `total_count`, `installations[]` with `id`, `account.login`, `app_slug`,
  `repository_selection` ("all" or "selected"); 200, 304, 401, 403. A user access token
  "only has permissions that both the user and the app have" (the device-flow page),
  and reaches only the repos the app is installed on ("The app can only access
  resources in an account where it is installed", "Authenticating with a GitHub App on
  behalf of a user").
* `INSTALL`: the page to install the app, "something like
  https://github.com/apps/APP-NAME/installations/new" ("Sharing your GitHub App",
  https://docs.github.com/en/apps/sharing-github-apps/sharing-your-github-app); opened
  in his browser, never fetched. Signing out cannot take a token back from GitHub: the
  one way, "Delete an app token" (https://docs.github.com/en/rest/apps/oauth-applications#delete-an-app-token),
  needs "the `client_secret` as the password", which the toolkit does not have; so
  Sign out forgets both tokens where they are kept, and nothing more.
* Making a repo (`make_repo` below, and what is said when GitHub refuses it,
  `core/githubsignin.py`'s `MakeRefused`), read Nov 25, 2026:
  "Create a repository for the authenticated user"
  (https://docs.github.com/en/rest/repos/repos#create-a-repository-for-the-authenticated-user):
  "The fine-grained token must have at least one of the following permission sets":
  "Administration" repository permissions (write) or "Repository creation" repository
  permissions (write); supported token types: GitHub App user access tokens, GitHub App
  installation access tokens, fine-grained personal access tokens; answers 201, 304,
  400, 401, 403, 404, 422, 451. The same two permissions, both at write, are listed for
  POST /user/repos in https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens
  and https://docs.github.com/en/rest/overview/permissions-required-for-github-apps.
  A GitHub App's permissions are changed at its settings, "Permissions & events", and
  "Updated permissions won't take effect on an installation or user authorization until
  the new permissions are approved" by the account that installed it
  (https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration);
  the way there: your picture ▸ Settings ▸ Developer settings ▸ GitHub Apps ▸ Edit (the
  same page). `new_repo_url` is GitHub's own new-repo page, https://github.com/new, with
  the documented query parameters `name` and `visibility` (`public` or `private`)
  (https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository);
  opened in his browser, never fetched. Not in the documentation, so not said anywhere:
  whether a fine-grained token limited to chosen repositories may make a repo at all, and
  whether GitHub's 403 for a missing permission is told apart from any other 403.

The login address is `LOGIN`, overridable only by `ACTK_GITHUB_LOGIN` (the same rule
as the API's below): `tests/sandbox.py` points it at a closed port on this machine.

The API's address is `API`, overridable only by the environment variable
`ACTK_GITHUB_API`, which `tests/sandbox.py` sets so that no suite can reach the real
GitHub (a suite points it at a stand-in on its own machine). An address must be
https, or http to this machine itself (127.0.0.1, ::1, localhost) for that stand-in.
"""
import base64
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
ENV = "ACTK_GITHUB_API"
LOGIN = "https://github.com"
LOGIN_ENV = "ACTK_GITHUB_LOGIN"
CLIENT_ID = "Iv23liBs76BC6MgbjlnU"         # the "AC Toolkit" GitHub App's Client ID: public by design
APP_SLUG = "ac-toolkit"
INSTALL = f"https://github.com/apps/{APP_SLUG}/installations/new"
NEW_REPO = "https://github.com/new"          # GitHub's own page to make a repo (documented above)
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
VERSION = "2026-03-10"
AGENT = "ACToolkit"
TIMEOUT = 20                  # seconds for one request
TOKEN_MAX = 255               # longer than any token GitHub makes
READ_MAX = 160 << 20         # the longest answer read: a 100 MB blob in base64
PIECE = 1 << 20              # an archive is written a megabyte at a time
PAGE = 100                   # repos asked for a page: the most GitHub gives (documented above)
PUBLIC = object()            # in place of a token: a request that carries none

# the sentences an error can say: chosen, never built from what came back
OFF = "GitHub is turned off: tick Project ▸ Use GitHub for projects first."
EMPTY = "Paste a token first."
BAD_SHAPE = ("That does not look like a token: a token is one line of letters, digits and "
             "underscores, with no spaces inside.")
REFUSED = ("GitHub did not accept that token: it may be mistyped, expired or revoked. "
           "Make a new one and paste it again.")
FORBIDDEN = ("GitHub refused the token (403). After several wrong tokens GitHub refuses "
             "every sign-in for a while: wait a few minutes and try again.")
LIMITED = "GitHub is limiting requests just now: wait a few minutes and try again."
UNREACHABLE = "GitHub could not be reached: check the internet connection and try again."
SLOW = "GitHub did not answer in time: try again in a moment."
INSECURE = ("The connection to GitHub could not be proved secure (its certificate was not "
            "accepted), so nothing was sent. Check the computer's date and time, and any "
            "program that inspects web traffic.")
ODD = "GitHub's answer could not be read: try again later."
BAD_ADDRESS = ("The GitHub address set in ACTK_GITHUB_API is not https: nothing was sent.")
CUT_SHORT = "The download stopped before the end: try again."
# the browser sign-in's sentences
EXPIRED = ("The code ran out before it was entered on GitHub (a code works for about 15 minutes). "
           "Press Get a new code to try again.")
DENIED = ("You pressed Cancel on GitHub's page, so you are not signed in. Press Get a new code "
          "to try again.")
FLOW_OFF = ("GitHub says browser sign-in is turned off for AC Toolkit. Use an access token "
            "instead, below.")
BAD_LOGIN_ADDRESS = "The GitHub address set in ACTK_GITHUB_LOGIN is not https: nothing was sent."
RENEW_REFUSED = ("GitHub no longer accepts the sign-in kept for {login} (a sign-in through the browser "
                 "lasts six months unused). Sign in again: GitHub ▸ Sign in to GitHub…. Nothing else "
                 "was changed.")


def repo_url(repo):
    """A repo's own page on GitHub, "owner/name", for his browser; never fetched."""
    return "https://github.com/" + urllib.parse.quote(str(repo), safe="/")


def new_repo_url(name, private=True):
    """GitHub's new-repo page with the name filled in and the visibility chosen (`name`
    and `visibility`, as GitHub documents them); opened in his browser, never fetched."""
    return NEW_REPO + "?" + urllib.parse.urlencode({"name": name, "visibility": "private" if private else "public"})


class GitHubError(Exception):
    """A failure said in plain words. Its text is one of this module's sentences, never
    the token and never the server's own text."""


class Off(GitHubError):
    """The feature is turned off: no request was made."""


class HttpError(GitHubError):
    """GitHub answered with a status that is not success: `status`, and `wait`, the
    seconds GitHub asked a rate-limited client to wait (None when it is no limit);
    `location`, where a redirect pointed (never followed here)."""

    def __init__(self, text, status, wait=None):
        super().__init__(text)
        self.status = status
        self.wait = wait
        self.location = None
        self.body = None              # read only for the sign-in address (its `error`)


class Expired(GitHubError):
    """The device code ran out: a new one is needed."""


class Denied(GitHubError):
    """He pressed Cancel on GitHub's page."""


class FlowOff(GitHubError):
    """The app's device flow is turned off."""


class RefreshRefused(GitHubError):
    """GitHub answered a refresh with anything but a new pair: sign in again."""


class DeviceCode:
    """The answer to `device_code`: what he types (`user_code`), where (`uri`), for how
    long (`expires_in` seconds) and how often it may be asked about (`interval`)."""

    def __init__(self, device_code, user_code, uri, expires_in, interval):
        self.device_code, self.user_code, self.uri = device_code, user_code, uri
        self.expires_in, self.interval = expires_in, interval

    def __repr__(self):
        return f"DeviceCode({self.user_code!r})"


class Tokens:
    """A browser sign-in's pair: `access` and `refresh`, and when each ends (seconds since
    the epoch; None: never). Its repr names neither token."""

    def __init__(self, access, refresh=None, expires=None, refresh_expires=None):
        self.access, self.refresh = access, refresh
        self.expires, self.refresh_expires = expires, refresh_expires

    def __repr__(self):
        return "Tokens(…)"


class Who:
    """Who a token belongs to: the account's login, and its display name if it has one."""

    def __init__(self, login, name=""):
        self.login = login
        self.name = name or ""

    def text(self):
        return f"{self.login} ({self.name})" if self.name and self.name != self.login else self.login

    def __repr__(self):
        return f"Who({self.login!r})"


def api_address():
    """GitHub's API address, or the one `ACTK_GITHUB_API` names."""
    return (os.environ.get(ENV) or API).rstrip("/")


def login_address():
    """GitHub's sign-in address, or the one `ACTK_GITHUB_LOGIN` names."""
    return (os.environ.get(LOGIN_ENV) or LOGIN).rstrip("/")


def _loopback(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def address_ok(base):
    """True for an https address, or an http one on this machine itself (a suite's stand-in)."""
    parts = urllib.parse.urlsplit(base)
    if parts.scheme == "https" and parts.hostname:
        return True
    return parts.scheme == "http" and bool(parts.hostname) and _loopback(parts.hostname)


def clean_token(text):
    """The token as pasted, without the spaces or line ends a paste brings with it.
    Raises GitHubError for nothing at all, or for anything that cannot be a token (a
    space or a control character inside would also be a way to add a header)."""
    token = (text or "").strip()
    if not token:
        raise GitHubError(EMPTY)
    if len(token) > TOKEN_MAX or not all(c.isascii() and (c.isalnum() or c in "_-.") for c in token):
        raise GitHubError(BAD_SHAPE)
    return token


def secure_context():
    """`ssl`'s own default: the system's certificates, the host name checked."""
    return ssl.create_default_context()


class Client:
    """GitHub's REST API for one purpose at a time. `allowed` is asked before every
    request; while it says no, `Off` is raised and nothing is sent."""

    def __init__(self, allowed, base=None, timeout=TIMEOUT):
        self._allowed = allowed
        self._base = base
        self._timeout = timeout

    def _call(self, method, path, token, body=None):
        """One request; the JSON answer. Raises `HttpError` (with its status) for an
        answer GitHub refused, GitHubError for anything else, `Off` while switched off."""
        if not self._allowed():
            raise Off(OFF)
        token = None if token is PUBLIC else clean_token(token)
        base = (self._base or api_address()).rstrip("/")
        if not address_ok(base):
            raise GitHubError(BAD_ADDRESS)
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": VERSION,
            "User-Agent": AGENT}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
        with self._opened(req) as resp:
            got = _guarded(lambda: resp.read(READ_MAX + 1))
        if len(got) > READ_MAX:
            raise GitHubError(ODD)
        try:
            return json.loads(got.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise GitHubError(ODD) from None

    def _get(self, path, token):
        return self._call("GET", path, token)

    def who(self, token):
        """Who the token belongs to (GET /user). Raises GitHubError, or Off."""
        got = self._get("/user", token)
        login = got.get("login") if isinstance(got, dict) else None
        if not isinstance(login, str) or not login:
            raise GitHubError(ODD)
        name = got.get("name")
        return Who(login, name if isinstance(name, str) else "")

    # ---- signing in through the browser: GitHub's device flow ----
    def _login(self, path, params):
        """One POST to GitHub's sign-in address, the parameters in the body (form-encoded:
        a code or a refresh token in the address would be kept by servers, proxies and
        logs; the address is only ever the path), JSON asked for: the answer as a dict, read whether GitHub sent it as 200 or as an error status
        (the documentation does not say which). Raises GitHubError for anything else, Off
        while switched off."""
        if not self._allowed():
            raise Off(OFF)
        base = login_address()
        if not address_ok(base):
            raise GitHubError(BAD_LOGIN_ADDRESS)
        body = urllib.parse.urlencode(params).encode("ascii")
        req = urllib.request.Request(base + path, data=body, method="POST",
                                     headers={"Accept": "application/json", "User-Agent": AGENT,
                                              "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with self._opened(req) as resp:
                got = _guarded(lambda: resp.read(1 << 16))
        except HttpError as err:
            got = err.body or b""
            if not got:
                raise
        try:
            answer = json.loads(got.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise GitHubError(ODD) from None
        return self._dict(answer)

    def device_code(self):
        """POST /login/device/code: a code for him to type on GitHub (`DeviceCode`)."""
        got = self._login("/login/device/code", {"client_id": CLIENT_ID})
        if got.get("error"):
            raise _device_error(got.get("error"))
        device, user, uri = got.get("device_code"), got.get("user_code"), got.get("verification_uri")
        if not (isinstance(device, str) and _CODE.fullmatch(device) and isinstance(user, str)
                and _USER_CODE.fullmatch(user) and isinstance(uri, str) and address_ok(uri)):
            raise GitHubError(ODD)
        return DeviceCode(device, user, uri, _seconds(got.get("expires_in"), 900),
                          _seconds(got.get("interval"), 5))

    def poll(self, device_code):
        """POST /login/oauth/access_token for the code: ("pending", None), ("slow_down", the
        interval GitHub now asks for or None), or ("granted", Tokens). Raises Expired,
        Denied, FlowOff, or GitHubError."""
        got = self._login("/login/oauth/access_token",
                          {"client_id": CLIENT_ID, "device_code": device_code, "grant_type": DEVICE_GRANT})
        error = got.get("error")
        if error == "authorization_pending":
            return "pending", None
        if error == "slow_down":
            interval = got.get("interval")
            return "slow_down", interval if isinstance(interval, int) and not isinstance(interval, bool) else None
        if error:
            raise _device_error(error)
        return "granted", _tokens(got)

    def refresh(self, refresh_token):
        """POST /login/oauth/access_token with the refresh token, no client secret (the
        token came from the device flow): a new `Tokens`. Raises RefreshRefused when GitHub
        answers with anything but a new pair, GitHubError when it could not be asked."""
        try:
            refresh_token = clean_token(refresh_token)
        except GitHubError:
            raise RefreshRefused(ODD) from None
        try:
            got = self._login("/login/oauth/access_token",
                              {"client_id": CLIENT_ID, "grant_type": "refresh_token",
                               "refresh_token": refresh_token})
        except (Off, HttpError):
            raise
        except GitHubError as err:
            if str(err) == ODD:
                raise RefreshRefused(ODD) from None
            raise
        if got.get("error"):
            raise RefreshRefused(ODD)
        try:
            return _tokens(got)
        except GitHubError:
            raise RefreshRefused(ODD) from None

    def installations(self, token, page=1):
        """GET /user/installations: where the app is installed that this sign-in reaches, a
        list of {"id", "account", "selection"} ("all" or "selected"); 100 a page."""
        got = self._dict(self._get("/user/installations?per_page=100"
                                   + (f"&page={int(page)}" if page != 1 else ""), token))
        out = []
        for i in got.get("installations") or ():
            i = _dict_of(i)
            account = _dict_of(i.get("account")).get("login")
            out.append({"id": i.get("id"),
                        "account": account if isinstance(account, str) else "",
                        "selection": i.get("repository_selection")
                        if i.get("repository_selection") in ("all", "selected") else "selected"})
        return out

    def my_repos(self, token, page=1):
        """GET /user/repos, newest pushed first, 100 a page: a list of {"full", "private",
        "pushed"} (`pushed` as GitHub gives it, ISO 8601, or "")."""
        got = self._get(f"/user/repos?sort=pushed&direction=desc&per_page={PAGE}&page={int(page)}", token)
        if not isinstance(got, list):
            raise GitHubError(ODD)
        return _repo_rows(got)

    def installation_repos(self, token, installation, page=1):
        """GET /user/installations/{id}/repositories, 100 a page: the repos of one of the
        app's installations this sign-in reaches, as `my_repos` gives them."""
        got = self._dict(self._get(f"/user/installations/{int(installation)}/repositories"
                                   f"?per_page={PAGE}&page={int(page)}", token))
        rows = got.get("repositories")
        return _repo_rows(rows if isinstance(rows, list) else ())

    # ---- a project's repo (core/githubsync.py): each call as GitHub documents it ----
    def repo(self, token, full):
        """GET /repos/{owner}/{repo}: its `full_name`, `default_branch`, `private` and
        `permissions` (push: may this account write to it)."""
        return self._dict(self._get(f"/repos/{full}", token))

    def make_repo(self, token, name, private=True):
        """POST /user/repos, with a first commit holding a short README (`auto_init`), so
        the Git database calls below have a branch to build on."""
        return self._dict(self._call("POST", "/user/repos", token,
                                     {"name": name, "private": bool(private), "auto_init": True,
                                      "description": "A project of AC Toolkit"}))

    def head(self, token, full, branch):
        """GET /repos/{owner}/{repo}/git/ref/heads/{branch}: the commit the branch is at."""
        got = self._dict(self._get(f"/repos/{full}/git/ref/heads/{_quoted(branch)}", token))
        return _sha(_dict_of(got.get("object")).get("sha"))

    def commit(self, token, full, sha):
        """GET /repos/{owner}/{repo}/git/commits/{sha}: the tree a commit holds."""
        got = self._dict(self._get(f"/repos/{full}/git/commits/{_sha(sha)}", token))
        return _sha(_dict_of(got.get("tree")).get("sha"))

    def tree(self, token, full, sha):
        """GET /repos/{owner}/{repo}/git/trees/{sha}?recursive=1: {path: blob sha} of every
        file, and whether GitHub cut the list short (`truncated`)."""
        got = self._dict(self._get(f"/repos/{full}/git/trees/{_sha(sha)}?recursive=1", token))
        files = {}
        for e in got.get("tree") or ():
            if isinstance(e, dict) and e.get("type") == "blob" and isinstance(e.get("path"), str):
                files[e["path"]] = _sha(e.get("sha"))
        return files, bool(got.get("truncated"))

    def blob(self, token, full, sha):
        """GET /repos/{owner}/{repo}/git/blobs/{sha}: a file's bytes (sent in base64)."""
        got = self._dict(self._get(f"/repos/{full}/git/blobs/{_sha(sha)}", token))
        if got.get("encoding") != "base64" or not isinstance(got.get("content"), str):
            raise GitHubError(ODD)
        try:
            return base64.b64decode(got["content"])
        except ValueError:
            raise GitHubError(ODD) from None

    def make_blob(self, token, full, data):
        """POST /repos/{owner}/{repo}/git/blobs, the bytes in base64: its sha."""
        got = self._dict(self._call("POST", f"/repos/{full}/git/blobs", token,
                                    {"content": base64.b64encode(data).decode("ascii"), "encoding": "base64"}))
        return _sha(got.get("sha"))

    def make_tree(self, token, full, base_tree, entries):
        """POST /repos/{owner}/{repo}/git/trees on `base_tree`: `entries` are dicts of
        path, mode, type and either `content` (text), `sha` (a blob), or `sha` None (the
        file removed). Its sha."""
        got = self._dict(self._call("POST", f"/repos/{full}/git/trees", token,
                                    {"base_tree": _sha(base_tree), "tree": entries}))
        return _sha(got.get("sha"))

    def make_commit(self, token, full, message, tree, parent):
        """POST /repos/{owner}/{repo}/git/commits with one parent: its sha."""
        got = self._dict(self._call("POST", f"/repos/{full}/git/commits", token,
                                    {"message": message, "tree": _sha(tree), "parents": [_sha(parent)]}))
        return _sha(got.get("sha"))

    def first_file(self, token, full, path, data, message):
        """PUT /repos/{owner}/{repo}/contents/{path} into a repo with no commit: one file,
        the repo's first commit on its default branch. The new commit's sha."""
        got = self._dict(self._call("PUT", f"/repos/{full}/contents/{urllib.parse.quote(str(path), safe='/')}",
                                    token, {"message": message,
                                            "content": base64.b64encode(data).decode("ascii")}))
        return _sha(_dict_of(got.get("commit")).get("sha"))

    def move_head(self, token, full, branch, sha):
        """PATCH /repos/{owner}/{repo}/git/refs/heads/{branch}, never forced: GitHub refuses
        (409 or 422) unless the branch's commit is the new one's parent."""
        self._call("PATCH", f"/repos/{full}/git/refs/heads/{_quoted(branch)}", token,
                   {"sha": _sha(sha), "force": False})

    # ---- History and restoring (core/githubhistory.py) ----
    def commits(self, token, full, ref, path=None, per_page=30, page=1):
        """GET /repos/{owner}/{repo}/commits?sha=&path=&per_page=&page=: the commits from
        `ref` back, newest first, or only those that touch `path`. Each a dict of `sha`,
        `tree`, `parents` (shas), `note` (the message), `who` (the GitHub login, else the
        name git recorded) and `date` (ISO 8601, as GitHub gives it)."""
        query = {"sha": ref, "per_page": int(per_page), "page": int(page)}
        if path:
            query["path"] = path
        got = self._get(f"/repos/{full}/commits?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote),
                        token)
        if not isinstance(got, list):
            raise GitHubError(ODD)
        out = []
        for c in got:
            c = _dict_of(c)
            inner = _dict_of(c.get("commit"))
            author = _dict_of(inner.get("author"))
            login = _dict_of(c.get("author")).get("login")
            who = login if isinstance(login, str) and login else author.get("name")
            out.append({"sha": _sha(c.get("sha")), "tree": _sha(_dict_of(inner.get("tree")).get("sha")),
                        "parents": [_sha(_dict_of(p).get("sha")) for p in c.get("parents") or ()],
                        "note": inner.get("message") if isinstance(inner.get("message"), str) else "",
                        "who": who if isinstance(who, str) else "",
                        "date": author.get("date") if isinstance(author.get("date"), str) else ""})
        return out

    def content(self, token, full, path, ref):
        """GET /repos/{owner}/{repo}/contents/{path}?ref=: the file at that commit, as
        (its blob sha, its bytes). A file over 1 MB comes without its content (GitHub's
        documentation: only the raw or object media types carry it), so its bytes are
        then asked for as the blob its sha names. 404: not there at that commit."""
        got = self._dict(self._get(f"/repos/{full}/contents/{urllib.parse.quote(str(path), safe='/')}"
                                   f"?ref={_sha(ref)}", token))
        if got.get("type") != "file":
            raise GitHubError(ODD)
        sha = _sha(got.get("sha"))
        text = got.get("content")
        if got.get("encoding") == "base64" and isinstance(text, str) and (text or got.get("size") == 0):
            try:
                return sha, base64.b64decode(text)
            except ValueError:
                raise GitHubError(ODD) from None
        return sha, self.blob(token, full, sha)

    # ---- Base ACE updates (core/baseupdate.py): public repos, no token ever ----
    def newest(self, full):
        """GET /repos/{owner}/{repo}/commits?per_page=1, with no token: the newest commit
        of the repo's default branch, as (sha, its committer's date as GitHub gives it)."""
        got = self._get(f"/repos/{full}/commits?per_page=1", PUBLIC)
        if not isinstance(got, list) or not got:
            raise GitHubError(ODD)
        c = _dict_of(got[0])
        date = _dict_of(_dict_of(c.get("commit")).get("committer")).get("date")
        return _sha(c.get("sha")), date if isinstance(date, str) else ""

    def behind(self, full, old, new):
        """GET /repos/{owner}/{repo}/compare/{old}...{new}, with no token: how many commits
        `new` has that `old` has not (`ahead_by`)."""
        got = self._dict(self._get(f"/repos/{full}/compare/{_sha(old)}...{_sha(new)}", PUBLIC))
        n = got.get("ahead_by")
        if not isinstance(n, int) or isinstance(n, bool) or n < 0:
            raise GitHubError(ODD)
        return n

    def zipball(self, full, sha, out, job):
        """GET /repos/{owner}/{repo}/zipball/{sha}, with no token: GitHub answers 302 with
        the archive's address in `Location`, which is asked for in turn - also with no
        token, and only if it is https (or this machine, for a suite's stand-in) - and its
        bytes written to `out` as they come, a piece at a time, never held whole.
        `job.check()` between pieces stops it (Cancelled); `job.tell(text, done, total)`
        says how far, `total` 0 while GitHub has not said the size. Returns the bytes
        written. `out` is made new (`_new_file`: never over a file, never through a link of
        that name) and left as far as it got: the caller removes it."""
        if not self._allowed():
            raise Off(OFF)
        base = (self._base or api_address()).rstrip("/")
        if not address_ok(base):
            raise GitHubError(BAD_ADDRESS)
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": VERSION,
                   "User-Agent": AGENT}
        req = urllib.request.Request(f"{base}/repos/{full}/zipball/{_sha(sha)}", headers=headers)
        try:
            with self._opened(req):
                raise GitHubError(ODD)               # an archive is never answered here
        except HttpError as err:
            if err.status != 302 or not err.location:
                raise
            where = err.location
        where = urllib.parse.urljoin(base + "/", where)
        if not address_ok(where):
            raise GitHubError(BAD_ADDRESS)
        name = full.rsplit("/", 1)[-1]
        done = 0
        req = urllib.request.Request(where, headers={"User-Agent": AGENT})
        with self._opened(req) as resp, _new_file(out) as fh:
            try:
                total = max(0, int(resp.headers.get("Content-Length") or 0))
            except ValueError:
                total = 0
            while True:
                job.check()
                piece = _guarded(lambda: resp.read(PIECE))
                if not piece:
                    break
                fh.write(piece)
                done += len(piece)
                job.tell(f"Downloading {name}: " + (f"{_mb(done)} of {_mb(total)}" if total
                                                    else f"{_mb(done)} so far"),
                         done if total else 0, total)
        if total and done != total:
            raise GitHubError(CUT_SHORT)
        return done

    def _opened(self, req):
        """The answer to one request, opened: a redirect is not followed; every failure
        said as one of this module's sentences (HttpError with its status and, for a
        redirect, its `location`)."""
        if req.full_url.startswith("https:"):
            # the system's proxy, if it has one, is used as a browser would use it
            opener = urllib.request.build_opener(_NoRedirect(),
                                                 urllib.request.HTTPSHandler(context=secure_context()))
        else:
            # the stand-in on this machine: never through a proxy
            opener = urllib.request.build_opener(_NoRedirect(), urllib.request.ProxyHandler({}))
        try:
            return _guarded(lambda: opener.open(req, timeout=self._timeout))
        except urllib.error.HTTPError as err:
            status, headers = err.code, err.headers
            location = headers.get("Location") if headers is not None and 300 <= status < 400 else None
            body = None
            if req.full_url.startswith(login_address() + "/login/"):
                try:
                    body = err.read(1 << 16)
                except (OSError, http.client.HTTPException):
                    body = None
            err.close()
            failure = HttpError(_said(status, headers), status, _wait_of(status, headers))
            failure.location = location
            failure.body = body
            raise failure from None

    @staticmethod
    def _dict(got):
        if not isinstance(got, dict):
            raise GitHubError(ODD)
        return got


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is not followed: urllib would send the token's header on to wherever it
    points. It comes back as the status it is (3xx), said as unexpected."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _said(status, headers):
    """The sentence for a status GitHub answered with."""
    headers = headers or {}
    if status == 401:
        return REFUSED
    if status in (403, 429):
        if status == 429 or headers.get("x-ratelimit-remaining") == "0" or headers.get("retry-after"):
            return LIMITED
        return FORBIDDEN
    return f"GitHub answered {int(status)}, which the toolkit did not expect: try again later."


def _dict_of(got):
    return got if isinstance(got, dict) else {}


def _repo_rows(got):
    """A page of repositories as {"full", "private", "pushed"}; one with no `full_name`
    left out."""
    out = []
    for r in got:
        r = _dict_of(r)
        full = r.get("full_name")
        if not isinstance(full, str) or not full:
            continue
        pushed = r.get("pushed_at")
        out.append({"full": full, "private": r.get("private") is True,
                    "pushed": pushed if isinstance(pushed, str) else ""})
    return out


_SHA = re.compile(r"[0-9a-f]{40}")
_CODE = re.compile(r"[A-Za-z0-9_.-]{1,255}")
_USER_CODE = re.compile(r"[A-Z0-9]{2,12}-[A-Z0-9]{2,12}")


def _seconds(value, default):
    """A whole number of seconds GitHub gave, or its documented default."""
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return default


def _device_error(error):
    if error == "expired_token":
        return Expired(EXPIRED)
    if error == "access_denied":
        return Denied(DENIED)
    if error == "device_flow_disabled":
        return FlowOff(FLOW_OFF)
    return GitHubError(ODD)


def _tokens(got):
    """A granted answer's pair, its ends worked out from now; GitHubError if it holds no
    token."""
    access = got.get("access_token")
    if not isinstance(access, str):
        raise GitHubError(ODD)
    access = clean_token(access)
    refresh = got.get("refresh_token")
    refresh = clean_token(refresh) if isinstance(refresh, str) and refresh else None
    now = time.time()
    expires = got.get("expires_in")
    lasts = got.get("refresh_token_expires_in")
    return Tokens(access, refresh,
                  now + expires if isinstance(expires, int) and not isinstance(expires, bool) else None,
                  now + lasts if refresh and isinstance(lasts, int) and not isinstance(lasts, bool) else None)


def _new_file(path):
    """A file made new to write a download into: never one already there, and never
    through a link of that name (`O_EXCL` follows none, on Linux and Windows alike)."""
    flags = (os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_CLOEXEC", 0)
             | getattr(os, "O_NOINHERIT", 0))
    return os.fdopen(os.open(path, flags, 0o666), "wb")


def _sha(text):
    """A full sha as GitHub writes one, or the answer is not one it gives."""
    if not isinstance(text, str) or not _SHA.fullmatch(text):
        raise GitHubError(ODD)
    return text


def _quoted(branch):
    return urllib.parse.quote(str(branch), safe="/")


def _wait_of(status, headers):
    """For a rate limit, the seconds to wait before trying again: `retry-after`, else
    until `x-ratelimit-reset`, else a minute (GitHub's documentation, "Rate limits for
    the REST API"); None for any other refusal."""
    headers = headers or {}
    if _said(status, headers) != LIMITED:
        return None
    try:
        return max(1, int(headers.get("retry-after")))
    except (TypeError, ValueError):
        pass
    try:
        return max(1, int(headers.get("x-ratelimit-reset")) - int(time.time()))
    except (TypeError, ValueError):
        return 60


def _guarded(fn):
    """`fn()`, a failure of the connection said as one of this module's sentences (an
    answer GitHub refused, urllib's HTTPError, is let through for the caller)."""
    try:
        return fn()
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError as err:
        raise GitHubError(_reason(err.reason)) from None
    except (socket.timeout, TimeoutError):
        raise GitHubError(SLOW) from None
    except ssl.SSLError:
        raise GitHubError(INSECURE) from None
    except (OSError, http.client.HTTPException):
        raise GitHubError(UNREACHABLE) from None


def _mb(n):
    return f"{n / 1e6:.1f} MB"


def _reason(reason):
    if isinstance(reason, ssl.SSLError) or isinstance(reason, ssl.CertificateError):
        return INSECURE
    if isinstance(reason, (socket.timeout, TimeoutError)):
        return SLOW
    return UNREACHABLE
