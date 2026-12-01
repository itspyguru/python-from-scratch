"""DataChai as an MCP server, so Claude Code (or any MCP client) can ask your data questions.
Add it: claude mcp add datachai -- /path/to/venv/bin/python /path/to/mcp_server/server.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)   # data/shop.db and .env are found from the project folder, wherever the MCP client starts us

from mcp.server.mcpserver import MCPServer

from analyst import db
from analyst.agent import ask_async
from analyst.investigate import investigate

server = MCPServer("DataChai")


async def ignore(event: dict):
    pass


def table(columns: list[str], rows: list) -> str:
    head = "| " + " | ".join(columns) + " |\n|" + "---|" * len(columns)
    return head + "\n" + "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in rows[:30])


@server.tool()
async def list_data() -> str:
    """The tables in the shop database, with their columns."""
    d = db.connect()
    return "\n\n".join(d.describe(t) for t in d.tables())


@server.tool()
async def ask_data(question: str) -> str:
    """Answer a question about the shop's data (orders, customers, products, marketing).
    Returns the answer, the SQL it ran and the result table."""
    answer, deps, _usage = await ask_async(question, ignore)
    return f"{answer.insight}\n\nSQL:\n```sql\n{answer.sql}\n```\n\n{table(deps.columns, deps.rows)}"


@server.tool()
async def investigate_why(question: str) -> str:
    """Investigate a "why" question (like "why did revenue drop in July?") with several checks.
    Takes about a minute. Returns a short report that cites its findings."""
    report, findings = await investigate(question, ignore)
    cited = "\n".join(f"[{f.id}] {f.question}: {f.answer.insight}" for f in findings)
    steps = "\n".join(f"- {s}" for s in report.next_steps)
    return f"# {report.headline}\n\n{report.summary}\n\n**Cause:** {report.cause}\n\n**Next steps:**\n{steps}\n\n## Findings\n{cited}"


if __name__ == "__main__":
    server.run()
