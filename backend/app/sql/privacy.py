"""Privacy check: no query may return the contents of a sensitive column.

Why: the model's instructions alone did not stop it listing e-mail addresses. This
follows every output column back to the table columns it is made from, through *,
aliases, sub-queries, WITH and UNION. Counting is allowed, and so is using a sensitive
column to filter or group, as long as it is not part of the output. Whatever cannot be
followed is treated as sensitive.

A "column list" below is [(name, is_sensitive)].
"""
from sqlglot import exp

# the only functions whose result does not reveal the values
COUNTS = tuple(getattr(exp, n) for n in ("Count", "CountIf", "ApproxDistinct") if hasattr(exp, n))


def table_columns(info):
    return [(c["name"].lower(), bool(c.get("sensitive"))) for c in info["columns"]]


def any_sensitive(columns):
    return any(flag for _, flag in columns)


class Checker:
    def __init__(self, tables):
        self.tables = {name.lower(): table_columns(info) for name, info in tables.items()}
        self.secret_names = {n for cols in self.tables.values() for n, flag in cols if flag}

    def outputs(self, query, ctes, outer):
        """The column list a query returns. ctes: WITH names; outer: enclosing sources."""
        ctes = dict(ctes)
        with_clause = next((v for v in query.args.values() if isinstance(v, exp.With)), None)
        for cte in with_clause.expressions if with_clause else ():
            name = cte.alias_or_name.lower()
            if with_clause.args.get("recursive") and isinstance(cte.this, exp.Union):
                # the first branch tells what the name holds while the second reads it
                ctes[name] = renamed(self.outputs(cte.this.left, ctes, outer), cte)
            ctes[name] = renamed(self.outputs(cte.this, ctes, outer), cte)
        if isinstance(query, exp.Subquery):
            return self.outputs(query.this, ctes, outer)
        if isinstance(query, exp.SetOperation):
            left = self.outputs(query.left, ctes, outer)
            right = self.outputs(query.right, ctes, outer)
            if len(left) != len(right):
                flag = any_sensitive(left) or any_sensitive(right)
                return [(name, flag) for name, _ in left]
            return [(name, a or b) for (name, a), (_, b) in zip(left, right)]
        if not isinstance(query, exp.Select):
            return [("?", self.mentions_secret(query))]
        return self.select_outputs(query, ctes, outer)

    def sources_of(self, query, ctes, outer):
        """{alias: column list} for everything in FROM and JOIN."""
        found = {}
        from_clause = query.args.get("from") or query.args.get("from_")
        parts = [from_clause.this] if from_clause else []
        parts += [join.this for join in query.args.get("joins") or []]
        for part in parts:
            if isinstance(part, exp.Table):
                name = part.name.lower()
                columns = ctes.get(name) if not part.db else None
                columns = columns if columns is not None else self.tables.get(name, [])
            elif isinstance(part, exp.Subquery):
                columns = self.outputs(part.this, ctes, {**outer, **found})
            else:  # VALUES, UNNEST, LATERAL ...
                columns = [("?", self.mentions_secret(part))]
            found[(part.alias_or_name or "?").lower()] = renamed(columns, part)
        return found

    def select_outputs(self, query, ctes, outer):
        sources = self.sources_of(query, ctes, outer)
        everything = [column for columns in sources.values() for column in columns]
        result = []
        for item in query.expressions:
            if isinstance(item, exp.Star):  # expand * into the real columns
                result += everything
            elif isinstance(item, exp.Column) and isinstance(item.this, exp.Star):
                result += sources.get(item.table.lower(), everything)
            else:
                flag = self.reveals(item, sources, ctes, outer)
                result.append((item.alias_or_name.lower(), flag))
        return result

    def reveals(self, node, sources, ctes, outer):
        """True if the value of this expression can show a sensitive column."""
        if isinstance(node, COUNTS) or isinstance(node, exp.Exists):
            return False
        if isinstance(node, (exp.Select, exp.SetOperation, exp.Subquery)):
            return any_sensitive(self.outputs(node, ctes, {**outer, **sources}))
        if isinstance(node, exp.Column):
            return self.column_reveals(node, sources, outer)
        if isinstance(node, exp.Star) or type(node).__name__ == "Columns":
            return any(any_sensitive(columns) for columns in sources.values())
        if isinstance(node, (exp.Filter, exp.Window)):  # conditions and ordering are not output
            children = [node.this]
        elif isinstance(node, exp.If):
            children = [node.args.get("true"), node.args.get("false")]
        elif isinstance(node, exp.Case):
            children = [i.args.get("true") for i in node.args.get("ifs") or []]
            children.append(node.args.get("default"))
        else:
            children = list(node.iter_expressions())
        return any(self.reveals(c, sources, ctes, outer) for c in children if c is not None)

    def column_reveals(self, column, sources, outer):
        name, table = column.name.lower(), column.table.lower()
        visible = {**outer, **sources}
        if table:
            if table not in visible:
                return name in self.secret_names
            return any(flag for n, flag in visible[table] if n in (name, "?"))
        matches = [flag for columns in visible.values() for n, flag in columns if n == name]
        if matches:
            return any(matches)
        if name in visible:  # a whole row, as in SELECT c FROM customers c
            return any_sensitive(visible[name])
        return any(flag for columns in visible.values() for n, flag in columns if n == "?")

    def mentions_secret(self, node):
        return any(c.name.lower() in self.secret_names for c in node.find_all(exp.Column))


def renamed(columns, node):
    """Apply a column alias list, as in WITH t(a, b) or AS t(a, b)."""
    alias = node.args.get("alias")
    names = [c.name.lower() for c in getattr(alias, "columns", []) or []]
    if not names:
        return columns
    if columns and columns[0][0] == "?":  # contents unknown: every new name inherits the flag
        return [(n, any_sensitive(columns)) for n in names] + list(columns)
    return [(names[i] if i < len(names) else n, flag) for i, (n, flag) in enumerate(columns)]


def exposes_personal_data(tree, tables):
    """True if the query's output includes a raw sensitive column."""
    if not isinstance(tables, dict):  # only names given: nothing is flagged
        return False
    checker = Checker(tables)
    if not checker.secret_names:
        return False
    if tree.find(exp.Pivot):  # renames columns in ways this check does not follow
        used = [t.name.lower() for t in tree.find_all(exp.Table)]
        return any(any_sensitive(checker.tables.get(name, [])) for name in used)
    try:
        return any_sensitive(checker.outputs(tree, {}, {}))
    except RecursionError:
        return True
