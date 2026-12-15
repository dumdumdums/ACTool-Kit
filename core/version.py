"""The program's one version, and the words Help > About shows.

VERSION is the only place the version is written. The release build reads it: the
workflow stops if the tag it was started by (v0.9.0 for "0.9.0") differs from it, and
the installer and the zip take their names from the tag. A bug-fix release raises the
last number (0.9.0 to 0.9.1); a release with new features raises the middle one
(0.9.1 to 0.10.0). No Qt here: the shell shows it, the build reads it.
"""

VERSION = "0.12.0"
LICENCE = "AGPL-3.0"
REPO_URL = "https://github.com/dumdumdums/ACTool-Kit"


def about_text():
    """What the About box says: the name and version, the licence, and where the program lives."""
    return (f"AC Toolkit {VERSION}\n\nLicence: {LICENCE}\n\n{REPO_URL}")
