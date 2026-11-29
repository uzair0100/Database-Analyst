"""Answer cache: remembers model replies for 30 minutes, in memory.

Why: asking the same question again (a demo, a retry) should cost no tokens. A cached
reply is still checked by the guard and run again, so the rows are always fresh.
"""
import time
from collections import OrderedDict

KEEP_SECONDS = 30 * 60
MAX_ENTRIES = 200

entries = OrderedDict()  # key -> (stored at, value)


def normalise(question):
    """Same question despite capitals, spacing or the closing mark. Accents are kept."""
    return " ".join(question.lower().split()).rstrip(" ?.!")


def get(key):
    found = entries.get(key)
    if found is None:
        return None
    if time.monotonic() - found[0] > KEEP_SECONDS:
        del entries[key]
        return None
    return found[1]


def put(key, value):
    entries[key] = (time.monotonic(), value)
    entries.move_to_end(key)
    while len(entries) > MAX_ENTRIES:
        entries.popitem(last=False)


def clear():
    entries.clear()
