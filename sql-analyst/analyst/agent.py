import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Awaitable, Callable

from dotenv import load_dotenv
from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.models.openrouter import OpenRouterModel
from pydantic_ai.providers.openrouter import OpenRouterProvider

from analyst import db, guard
from analyst.models import Answer

load_dotenv(Path(__file__).parent.parent / ".env")

model = OpenRouterModel(
    os.getenv("MODEL", "anthropic/claude-haiku-5.5"),
    provider=OpenRouterProvider(api_key=os.getenv("OPENROUTER_API_KEY")),
)
GLOSSARY = (Path(__file__).parent / "glossary.md").read_text()


async def _quiet(event: dict) -> None:
    pass


@dataclass
class AnalystDeps:
    db: db.Database
    emit: Callable[[dict], Awaitable[None]] = _quiet   # tells the UI what the agent is doing right now
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    tried: list[str] = field(default_factory=list)


analyst = Agent(
    model,
    deps_type=AnalystDeps,
    output_type=Answer,
    instructions=(
        "You are a careful data analyst. You answer questions by writing "
        "SQL SELECT queries. First look at the tables you need with describe_table, check real values with "
        "column_values before filtering on text, and try your query with run_sql. Only answer with numbers you "
        "have seen in a result."
    ),
    retries=3,
)


@analyst.instructions
def about_the_data(ctx: RunContext[AnalystDeps]) -> str:
    d = ctx.deps.db
    text = f"Database: {d.name} ({d.dialect} SQL). Tables: " + ", ".join(d.tables())
    if d.name == "shop":   # our own shop data comes with a glossary of business terms
        text += "\n\n" + GLOSSARY
    return text


@analyst.tool
async def describe_table(ctx: RunContext[AnalystDeps], table: str) -> str:
    """Columns, types, links to other tables and the row count of one table."""
    await ctx.deps.emit({"type": "step", "tool": "describe_table", "text": f"Reading the {table} table"})
    try:
        return ctx.deps.db.describe(table)
    except ValueError as e:
        raise ModelRetry(str(e))


@analyst.tool
async def column_values(ctx: RunContext[AnalystDeps], table: str, column: str) -> list:
    """The most common values in a column, to spell filters exactly as they are stored."""
    await ctx.deps.emit({"type": "step", "tool": "column_values", "text": f"Checking values in {table}.{column}"})
    try:
        return ctx.deps.db.sample_values(table, column)
    except ValueError as e:
        raise ModelRetry(str(e))


@analyst.tool
async def run_sql(ctx: RunContext[AnalystDeps], sql: str) -> str:
    """Run a SELECT query and see up to 20 rows of the result."""
    ctx.deps.tried.append(sql)
    await ctx.deps.emit({"type": "step", "tool": "run_sql", "text": "Running a query", "sql": sql})
    try:
        safe = guard.check(sql, ctx.deps.db.tables(), dialect=ctx.deps.db.dialect)
        cols, rows = ctx.deps.db.run(safe)
    except Exception as e:   # unsafe SQL, a database error or a timeout: the AI reads the message and fixes it
        await ctx.deps.emit({"type": "step", "tool": "error", "text": f"Query failed, fixing it: {str(e)[:120]}"})
        raise ModelRetry(f"That query failed: {e}")
    if not rows:
        return f"columns: {cols}\n0 rows. Check your filters with column_values."
    shown = "\n".join(str(r) for r in rows[:20])
    return f"columns: {cols}\n{len(rows)} rows{' (first 20)' if len(rows) > 20 else ''}:\n{shown}"


@analyst.output_validator
async def check_answer(ctx: RunContext[AnalystDeps], answer: Answer) -> Answer:
    """the final query must be safe, must run, must return rows, and the chart must use its real columns"""
    try:
        answer.sql = guard.check(answer.sql, ctx.deps.db.tables(), dialect=ctx.deps.db.dialect)
        cols, rows = ctx.deps.db.run(answer.sql)
    except Exception as e:
        raise ModelRetry(f"Your final SQL failed: {e}. Fix it.")
    if not rows:
        raise ModelRetry("Your final SQL returns no rows. Check the filters.")
    for name in (answer.chart.x, answer.chart.y, answer.chart.color):
        if name and name not in cols:
            raise ModelRetry(f"The chart uses {name!r}, but the result columns are {cols}.")
    ctx.deps.columns, ctx.deps.rows = cols, rows
    return answer


def with_context(question: str, previous: list[dict] | None = None) -> str:
    """follow-up questions ("now split it by city") need the last question and its SQL"""
    if not previous:
        return question
    lines = [f"- Q: {p['question']}\n  SQL: {p['sql']}" for p in previous[-2:]]
    return "Earlier in this conversation:\n" + "\n".join(lines) + f"\n\nNew question: {question}"


async def ask_async(question: str, emit=_quiet, previous: list[dict] | None = None, source: str | None = None):
    deps = AnalystDeps(db=db.connect(source), emit=emit)
    result = await analyst.run(with_context(question, previous), deps=deps)
    return result.output, deps, result.usage


def ask(question: str, source: str | None = None) -> tuple[Answer, AnalystDeps, object]:
    deps = AnalystDeps(db=db.connect(source))
    result = analyst.run_sync(question, deps=deps)
    return result.output, deps, result.usage
