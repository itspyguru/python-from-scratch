import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp.server.mcpserver import MCPServer

from research.pipeline import research

server = MCPServer("pyGuru Research")


async def ignore(event: dict):
    pass


@server.tool()
async def deep_research(question: str, depth: str = "quick") -> str:
    """Research a question on the web and return a Markdown report with numbered sources.
    depth is "quick" (about 2 minutes) or "deep" (about 5 minutes, more sources)."""
    result = await research(question, depth, emit=ignore)
    sources = "\n".join(f"[{s['id']}] {s['title']} - {s['url']}" for s in result["sources"])
    return f"{result['report']}\n\n## Sources\n{sources}"


if __name__ == "__main__":
    server.run()
