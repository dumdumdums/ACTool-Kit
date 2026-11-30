# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for AC Toolkit: a one-folder, windowed build.
#
#     pyinstaller --noconfirm "AC Toolkit.spec"      (run from this folder)
#
# PyInstaller is a build-time tool only: the program never imports it and it is not in
# requirements.txt. The build is made by .github/workflows/build.yml, on Windows.
#
# Data: the program finds its files by `os.path.dirname(__file__)`, so each data file
# is placed at the same path under the bundle (core/data/..., and `icon sort.json` at
# the top), which is where PyInstaller 6 puts a frozen module's package directory
# (in `_internal`). Settings and caches go to the user's own folders (core/settings.py),
# never beside the program, so a read-only install folder works.
import os
import sys

from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(SPECPATH)

# Panels are imported by name at run time (shell/registry.py, core/panel.py), which
# PyInstaller cannot see: name every module of the three packages.
hidden = []
for pkg in ("core", "panels", "shell"):
    hidden += collect_submodules(pkg)

# Every file the program reads, other than .py: the generated tables and libraries
# under core/, and anything a panel or the shell may carry.
datas = []
for top in ("core", "panels", "shell"):
    for here, dirs, files in os.walk(os.path.join(ROOT, top)):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in files:
            if f.endswith((".py", ".pyc", ".orig")) or f.lower() == "claude.md":
                continue
            dest = os.path.relpath(here, ROOT)
            datas.append((os.path.join(here, f), dest))
datas.append((os.path.join(ROOT, "icon sort.json"), "."))

# Beside the program, where a user looks: the licence, the notices, the README.
docs = [(os.path.join(ROOT, n), ".") for n in
        ("LICENSE", "NOTICE", "README.md", "THIRD PARTY NOTICES.txt")
        if os.path.exists(os.path.join(ROOT, n))]

# The program imports only these three Qt libraries, and the two OpenGL ones for its
# 3D views; the rest of PySide6 is left out to keep the folder small.
UNUSED_QT = [
    "Qt3DAnimation", "Qt3DCore", "Qt3DExtras", "Qt3DInput", "Qt3DLogic", "Qt3DRender",
    "QtBluetooth", "QtCharts", "QtConcurrent", "QtDataVisualization", "QtDBus",
    "QtDesigner", "QtGraphs", "QtGraphsWidgets", "QtHelp", "QtHttpServer", "QtLocation",
    "QtMultimedia", "QtMultimediaWidgets", "QtNetwork", "QtNetworkAuth", "QtNfc",
    "QtPdf", "QtPdfWidgets", "QtPositioning", "QtPrintSupport", "QtQml", "QtQuick",
    "QtQuick3D", "QtQuickControls2", "QtQuickWidgets", "QtRemoteObjects", "QtScxml",
    "QtSensors", "QtSerialBus", "QtSerialPort", "QtSpatialAudio", "QtSql", "QtStateMachine",
    "QtSvg", "QtSvgWidgets", "QtTest", "QtTextToSpeech", "QtUiTools", "QtWebChannel",
    "QtWebEngineCore", "QtWebEngineQuick", "QtWebEngineWidgets", "QtWebSockets",
    "QtWebView", "QtXml",
]
excludes = ["PySide6." + m for m in UNUSED_QT] + ["tkinter", "unittest", "pydoc_data", "PyInstaller"]

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas + docs,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AC Toolkit",
    debug=False,
    strip=False,
    upx=False,
    console=False,          # windowed: no console window (ignored off Windows)
    icon=os.path.join(ROOT, "shell", "icons", "AC Toolkit.ico"),    # the .exe's own icon
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AC Toolkit",
)
