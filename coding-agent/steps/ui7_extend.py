"""Beat: teach it new tricks without touching its code: commands, skills and MCP servers from .kaarigar/."""
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from kaarigar import extend

HERE = Path(__file__).parent.parent
os.environ.setdefault("KAARIGAR_HOME", str(HERE / "examples/kaarigar-home"))
project = HERE / "demo/kirana"

for c in extend.load_commands(project).values():
    print(f"/{c.name} {' '.join('<' + a + '>' for a in c.args)}  {c.description}  ({c.source})")
print()
print(extend.skills_menu(extend.load_skills(project)))
print()


async def main():
    for name, server in extend.load_servers(project).items():
        raw, _ = extend.toolset(server)
        async with raw:
            tools = await raw.list_tools()
            print(f"{name} ({server.source}): {[t.name for t in tools]}")
            if name == "kirana-ops":
                print("  coupon_rules →", await raw.direct_call_tool("coupon_rules", {"code": "CHAI10"}))

asyncio.run(main())
