"""The program's icon, and the Windows taskbar identity it needs.

The icon is one QIcon with every PNG size added (`icons/AC Toolkit <N>.png`, 16 to 256),
so Qt picks the hand-made small ones for the title bar and the larger for the taskbar and
Alt+Tab. The files sit beside this module, so they are found the same way run from
source and frozen (the PyInstaller spec carries everything under `shell/`). The .ico is
for the .exe and the installer (`release/`), not loaded here.

Windows groups a taskbar button by the process's AppUserModelID, which for a Python
program is Python's own, so the taskbar shows Python's icon. `set_app_id` gives the
process its own, before the first window. Standard library ctypes only; any failure is
ignored, since the icon is a nicety.
"""
import os
import sys

from PySide6.QtGui import QIcon

HERE = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.path.join(HERE, "icons")
SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
APP_ID = "ACToolkit.ACToolkit"


def load():
    """The QIcon with every size's PNG added."""
    icon = QIcon()
    for n in SIZES:
        path = os.path.join(ICON_DIR, f"AC Toolkit {n}.png")
        if os.path.exists(path):
            icon.addFile(path)
    return icon


def set_app_id():
    """On Windows, name the process so the taskbar shows this icon and not Python's."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        return True
    except Exception:
        return False
