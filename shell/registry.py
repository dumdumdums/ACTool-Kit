"""Panel discovery.

The one architectural rule this project has: a panel may depend on `core`, and on
nothing else. No panel imports another; no panel is imported by the shell at start-up.
That is what makes any panel deletable in a single commit, which is the property
WeenieFab lost.

Panels are found by looking in `panels/` for packages that declare a `PANEL` spec in
their `meta.py`. The spec carries only metadata - the widget itself is imported the
first time the panel is opened, so a panel that fails to import takes itself out of
service instead of the whole application.
"""
import importlib
import os
import pkgutil

from core.panel import PanelSpec


def discover(package="panels"):
    """Every panel that declares a spec, in display order.

    A panel whose meta.py is broken is skipped with its error recorded rather than
    taking the application down with it.
    """
    specs, errors = [], []
    try:
        pkg = importlib.import_module(package)
    except ImportError as exc:
        return [], [(package, str(exc))]

    for info in pkgutil.iter_modules(pkg.__path__):
        if not info.ispkg or info.name.startswith("_"):
            continue
        name = f"{package}.{info.name}"
        try:
            meta = importlib.import_module(f"{name}.meta")
        except Exception as exc:                       # a broken panel, not a broken app
            errors.append((name, f"{type(exc).__name__}: {exc}"))
            continue
        spec = getattr(meta, "PANEL", None)
        if not isinstance(spec, PanelSpec):
            errors.append((name, "meta.py declares no PANEL spec"))
            continue
        if not spec.entry:
            errors.append((name, "PANEL spec has no entry"))
            continue
        specs.append(spec)

    specs.sort(key=lambda s: (s.order, s.title))
    return specs, errors


def panel_dirs(package="panels"):
    """Each panel's directory, so the isolation test can read their sources."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root = os.path.join(here, package)
    if not os.path.isdir(root):
        return {}
    # a folder with no __init__.py holds no panel: only a panel's notes, left until its folder goes
    # (panels/propsearch/ since step 13: Property search is the Search pane's, core/searchpane.py)
    return {n: os.path.join(root, n) for n in sorted(os.listdir(root))
            if os.path.isfile(os.path.join(root, n, "__init__.py")) and not n.startswith("_")}
