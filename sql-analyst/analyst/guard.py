"""Check the AI's SQL before it touches the database.

sqlglot reads the SQL the way a database would, so we can look at what it really does instead of searching the text
for scary words: one statement, a SELECT, only our tables, and always a LIMIT.
"""
import sqlglot
from sqlglot import exp


class UnsafeSQL(ValueError):
    pass


def check(sql: str, allowed_tables: list[str], limit: int = 500, dialect: str = "sqlite") -> str:
    """-> the SQL, cleaned and with a LIMIT; raises UnsafeSQL with a reason the AI can fix"""
    try:
        statements = sqlglot.parse(sql, read=dialect)
    except sqlglot.errors.ParseError as e:
        raise UnsafeSQL(f"This is not valid SQL: {e.errors[0]['description'] if e.errors else e}") from e
    except sqlglot.errors.SqlglotError as e:   # e.g. a TokenError from an unclosed quote
        raise UnsafeSQL(f"This is not valid SQL: {e}") from e
    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise UnsafeSQL("Send exactly one SQL statement.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise UnsafeSQL(f"Only SELECT queries are allowed, not {tree.key.upper()}.")
    for node in tree.walk():
        if isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command)):
            raise UnsafeSQL("The query may only read data.")
    ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
    used = {t.name for t in tree.find_all(exp.Table)} - ctes
    unknown = sorted(used - set(allowed_tables))
    if unknown:
        raise UnsafeSQL(f"Unknown table(s): {', '.join(unknown)}. Use only: {', '.join(allowed_tables)}.")
    if isinstance(tree, exp.Select) and not tree.args.get("limit"):
        tree = tree.limit(limit)
    return tree.sql(dialect=dialect, pretty=True)
