"""A path as it is said on screen: one kind of slash, the platform's own.

A path joined from parts (a folder the user typed with forward slashes, a name
taken from a file's own text) can hold both kinds of slash, and on Windows
"C:/Projects/Output/My Content\\ScratchTest" looks wrong and cannot be
copied into another program's box with confidence. `said` is what every line,
question and tooltip that names a path uses; it changes nothing on disk and no
path that is acted on (`os.path.normpath` is the whole of it, kept in one place so
a panel need not remember to call it, and a check can name it).
"""
import os


def said(path, module=os.path):
    """`path` written with `module`'s own separator ("" and None come back as they are).
    `module` is for a check that wants Windows' answer on any platform (`ntpath`)."""
    if not path:
        return path
    return module.normpath(str(path))
