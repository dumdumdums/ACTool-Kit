"""A count and what is counted, in words: "1 row", "2 rows".

Every sentence on screen that says how many goes through `counted`, never "row(s)";
`tests/test_isolation.py` fails a "(s)" shown on screen. A word whose plural is not the word
and an s, or one with its verb ("1 file is", "2 files are"), gives its many as well.
"""


def counted(n, one, many=None):
    """"1 row", "1,234 rows"; `n` a number, or its words already made ("1", "from 1 to 3")."""
    return f"{n if isinstance(n, str) else format(n, ',')} {one if str(n) == '1' else (many or one + 's')}"
