"""The one walk over a folder of .sql files.

Every reader of a weenie, recipe or landblock folder wants the same list: every
.sql file under it, folders and names in sorted order, dot-folders skipped, a
folder that cannot be listed giving nothing. It was written out in four modules;
it is here once so the order and the skipping can only change in one place.
`recursive=False` stops after the folder itself (the weenie index's option).
"""
import os


def sql_files(folder, recursive=True):
    """Every .sql file under a folder, in a stable order, skipping dot-folders."""
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
        for name in sorted(names):
            if name.lower().endswith(".sql"):
                yield os.path.join(dirpath, name)
        if not recursive:
            break
