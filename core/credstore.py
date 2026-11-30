"""Where a GitHub sign-in is kept: Windows' own Credential Manager, and nowhere else.

The login is kept in Windows' own credential store, never in a
project folder, the settings or the repo. So no file of the toolkit's holds a token:
on Windows it is one generic credential, `TARGET`, written and read through
`advapi32` with `ctypes` (no new dependency), the account's login in its user name
and the token as its secret. It can be seen and removed in Control Panel ▸
Credential Manager ▸ Windows Credentials, under `TARGET`.

Read from Microsoft's documentation: CREDENTIALW, its twelve fields in
that order (https://learn.microsoft.com/en-us/windows/win32/api/wincred/ns-wincred-credentialw:
a blob of at most 5 x 512 bytes, with no trailing zero; CRED_PERSIST_LOCAL_MACHINE,
2, keeps it across logons on this computer only, never roaming to others); CredReadW
(https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-credreadw:
FALSE and ERROR_NOT_FOUND when there is none, and the block it gives must be freed
with CredFree); CredWriteW and CredDeleteW, the same pages' siblings.

On any other system (the suites) there is no store the toolkit uses: the
login is held in memory for the run only, and the sign-in window says so. `Store.lasting` says which.

A `Store` never puts the token into an error: a failure is said as a plain sentence
with Windows' error number at most.
"""
import ctypes
import os
import sys

TARGET = "ACToolkit GitHub"
ENV = "ACTK_CREDSTORE"
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168
BLOB_MAX = 5 * 512

DWORD = ctypes.c_uint32
LPWSTR = ctypes.c_wchar_p


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", DWORD), ("dwHighDateTime", DWORD)]


class CREDENTIALW(ctypes.Structure):
    _fields_ = [("Flags", DWORD),
                ("Type", DWORD),
                ("TargetName", LPWSTR),
                ("Comment", LPWSTR),
                ("LastWritten", FILETIME),
                ("CredentialBlobSize", DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", DWORD),
                ("AttributeCount", DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", LPWSTR),
                ("UserName", LPWSTR)]


class StoreError(Exception):
    """A failure of the store, said plainly; never holds the token."""


class Memory:
    """The login for this run only: nothing on disk, gone when the toolkit closes."""
    lasting = False
    where = "for this run only: this system has no credential store the toolkit uses"

    def __init__(self):
        self._kept = None

    def read(self):
        """(login, token), or None."""
        return self._kept

    def write(self, login, token):
        self._kept = (login, token)

    def delete(self):
        self._kept = None


class Windows:
    """Windows' Credential Manager. `api` is advapi32 (a stand-in in a test), `last_error`
    the thread's last error (ctypes.get_last_error there)."""
    lasting = True
    where = f'in Windows’ Credential Manager, as "{TARGET}"'

    def __init__(self, api=None, last_error=None):
        if api is None:
            api = ctypes.WinDLL("advapi32", use_last_error=True)
            last_error = ctypes.get_last_error
        self._api = api
        self._last = last_error or (lambda: 0)
        api.CredWriteW.argtypes = [ctypes.POINTER(CREDENTIALW), DWORD]
        api.CredWriteW.restype = ctypes.c_int
        api.CredReadW.argtypes = [LPWSTR, DWORD, DWORD, ctypes.POINTER(ctypes.POINTER(CREDENTIALW))]
        api.CredReadW.restype = ctypes.c_int
        api.CredDeleteW.argtypes = [LPWSTR, DWORD, DWORD]
        api.CredDeleteW.restype = ctypes.c_int
        api.CredFree.argtypes = [ctypes.c_void_p]
        api.CredFree.restype = None

    def read(self):
        got = ctypes.POINTER(CREDENTIALW)()
        if not self._api.CredReadW(TARGET, CRED_TYPE_GENERIC, 0, ctypes.byref(got)):
            err = self._last()
            if err == ERROR_NOT_FOUND:
                return None
            raise StoreError(f"Windows' Credential Manager could not be read (error {err}).")
        try:
            cred = got.contents
            size = int(cred.CredentialBlobSize)
            secret = ctypes.string_at(cred.CredentialBlob, size) if size else b""
            login = cred.UserName or ""
        finally:
            self._api.CredFree(got)
        try:
            token = secret.decode("utf-8")
        except UnicodeDecodeError:
            raise StoreError(f'What Windows keeps as "{TARGET}" is not a token: sign in again.') from None
        return (login, token) if token else None

    def write(self, login, token):
        secret = token.encode("utf-8")
        if len(secret) > BLOB_MAX:
            raise StoreError("The token is longer than Windows' Credential Manager keeps.")
        blob = (ctypes.c_ubyte * len(secret)).from_buffer_copy(secret)
        cred = CREDENTIALW()
        cred.Type = CRED_TYPE_GENERIC
        cred.TargetName = TARGET
        cred.Comment = "AC Toolkit: the GitHub sign-in"
        cred.CredentialBlobSize = len(secret)
        cred.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_ubyte))
        cred.Persist = CRED_PERSIST_LOCAL_MACHINE
        cred.UserName = login
        if not self._api.CredWriteW(ctypes.byref(cred), 0):
            raise StoreError(f"Windows' Credential Manager did not keep the sign-in (error {self._last()}).")

    def delete(self):
        if not self._api.CredDeleteW(TARGET, CRED_TYPE_GENERIC, 0):
            err = self._last()
            if err != ERROR_NOT_FOUND:
                raise StoreError(f"Windows' Credential Manager could not remove the sign-in (error {err}).")


def system_store():
    """Windows' Credential Manager on Windows; memory for the run anywhere else, where
    advapi32 cannot be loaded, or where `ACTK_CREDSTORE` says "memory" (set by
    `tests/sandbox.py`, so no suite run on Windows reads or writes his own store)."""
    if sys.platform == "win32" and os.environ.get(ENV) != "memory":
        try:
            return Windows()
        except (OSError, AttributeError):
            pass
    return Memory()
