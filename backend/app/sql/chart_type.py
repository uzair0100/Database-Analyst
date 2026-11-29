"""Chart type: decides how a result should be drawn, from its shape alone.

Why: the choice is made in Python so it can be tested, and the page only draws it.
"""
from app.sql.summarizer import is_number, label_columns, numeric_column, time_column

MAX_BARS = 25
LONG_LABEL = 12  # longer labels do not fit under vertical bars


def choose_chart(columns, rows):
    """Return {chart_type, x, y, x_extra, horizontal}."""
    chart = {"chart_type": "table", "x": None, "y": None, "x_extra": None, "horizontal": False}
    if not rows:
        return chart
    if len(rows) == 1:  # one row is a big number or a table, never a one-bar chart
        if len(columns) == 1 and is_number(rows[0][0]):
            chart.update(chart_type="number", y=columns[0])
        return chart
    if time_column(columns, rows) == 0:
        number = numeric_column(columns, rows, [0])
        periods = [row[0] for row in rows]
        # a repeated period means several series: a single line would be wrong
        if number is not None and len(set(periods)) == len(periods):
            chart.update(chart_type="line", x=columns[0], y=columns[number])
        return chart
    labels = label_columns(columns, rows)
    number = numeric_column(columns, rows, labels)
    if labels and number is not None and len(rows) <= MAX_BARS:
        names = [" ".join(str(row[i]) for i in labels if row[i] is not None) for row in rows]
        chart.update(
            chart_type="bar", x=columns[labels[0]], y=columns[number],
            x_extra=columns[labels[1]] if len(labels) > 1 else None,
            horizontal=max(map(len, names)) > LONG_LABEL,
        )
    return chart
