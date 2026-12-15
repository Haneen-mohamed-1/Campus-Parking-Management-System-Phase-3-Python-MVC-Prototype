"""Dates and times are kept as text: "YYYY-MM-DD HH:MM" or "YYYY-MM-DD HH:MM:SS".

These helpers turn the text into datetime objects when we need to compare or subtract.
"""
from datetime import datetime

_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M")


def parse(text):
    """Returns a datetime, or None if the text is not a valid date/time."""
    for fmt in _FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt)
        except (ValueError, AttributeError):
            pass
    return None


def is_valid(text):
    return parse(text) is not None


def before(a, b):
    return parse(a) < parse(b)


def seconds_between(start, end):
    return (parse(end) - parse(start)).total_seconds()
