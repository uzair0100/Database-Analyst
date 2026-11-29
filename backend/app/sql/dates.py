"""Relative dates: what "last year" means for one date column, worked out in Python.

Why: the model counted a rolling twelve months and then described it as a calendar
year. So the exact bounds are computed here from the column's latest date, given to
the model, and a time span is only spoken if the SQL really uses those bounds.
"""
import datetime
import re

# words that mean "relative to today"
RELATIVE = re.compile(
    r"\b(?:today|yesterday|last|past|previous|recent|recently|this (?:year|quarter|month|week))\b",
    re.IGNORECASE,
)
FULL_UNIT = re.compile(r"\b(?:last|past|previous) (year|quarter|month)\b", re.IGNORECASE)
MONTHS = {"year": 12, "quarter": 3, "month": 1}
FROM_LATEST = "Counting back from the latest date in the data"


def asked_unit(question):
    """'year', 'quarter' or 'month' for "last year" and the like, else None."""
    match = FULL_UNIT.search(question)
    return match.group(1).lower() if match else None


def add_months(day, months):
    """The first day of the month that is `months` away."""
    total = day.year * 12 + day.month - 1 + months
    return datetime.date(total // 12, total % 12 + 1, 1)


def full_span(latest, unit):
    """(start, end) of the last complete unit up to `latest`. end is the day after it."""
    last = datetime.date.fromisoformat((latest + "-01")[:10])
    size = MONTHS[unit]
    after = last + datetime.timedelta(days=1)  # a unit ending on `latest` is complete
    end = datetime.date(after.year, (after.month - 1) // size * size + 1, 1)
    return add_months(end, -size), end


def label(start, unit):
    if unit == "year":
        return str(start.year)
    if unit == "quarter":
        return f"Q{(start.month - 1) // 3 + 1} {start.year}"
    return start.strftime("%B %Y")


def uses_span(sql, start, end, unit):
    """True if the SQL filters on exactly this span."""
    last_day = end - datetime.timedelta(days=1)
    if str(start) in sql and (str(end) in sql or str(last_day) in sql):
        return True
    return unit == "year" and bool(
        re.search(rf"(?:YEAR|%Y)[^=<>]{{0,60}}=\s*'?{start.year}\b", sql, re.IGNORECASE)
    )


def spoken_period(question, sql, profile):
    """The words that introduce the answer, or None if nothing true can be said."""
    if not RELATIVE.search(question):
        return None
    unit = asked_unit(question)
    if not unit:
        return FROM_LATEST if re.search(r"\bMAX\s*\(", sql, re.IGNORECASE) else None
    for table in profile["tables"].values():
        for column in table["columns"]:
            if "range" not in column:
                continue
            start, end = full_span(column["range"][1], unit)
            if uses_span(sql, start, end, unit):
                return f"In {label(start, unit)}, the last full {unit} in the data"
    return None
