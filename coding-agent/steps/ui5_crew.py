"""Beat: send a crew. Two helpers run in parallel; the panel shows each one's tool, time, tokens and cost live."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from kaarigar.team import Deps, run_helper
from kaarigar.ui import Crew, Member, Screen
from kaarigar.workspace import Workspace

HERE = Path(__file__).parent.parent
ws = Workspace.from_project(HERE / "demo/kirana", HERE / "work/crew-demo")
screen = Screen(price=(1e-7, 5e-7))


async def main():
    crew = Crew(screen.price)
    crew.members = [Member("tester", "Run all tests and explain each failure"),
                    Member("explorer", "Where is the bill total computed? Cite lines")]
    screen.crew = crew
    screen.start()
    reports = await asyncio.gather(*(run_helper(m, Deps(ws, screen), crew) for m in crew.members))
    screen.stop()
    screen.print(crew.render(time.time()))
    for r in reports:
        print("\n" + r)

asyncio.run(main())
