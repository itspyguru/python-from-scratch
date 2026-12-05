"""Step 4: the brain, read-only. An agent with eyes and the test runner but no hands: it explains the bugs.
Run: python steps/step4_diagnose.py"""
import asyncio, sys; sys.path.insert(0, ".")
from pathlib import Path
from pydantic_ai import Agent
from kaarigar.coder import CoderDeps, model, list_files, read_file, search, run_tests
from kaarigar.workspace import Workspace

detective = Agent(model, deps_type=CoderDeps, tools=[list_files, read_file, search, run_tests],
                  instructions="Run the tests, read the code they call, and explain the root cause of each failure. "
                               "Point at file and line. You cannot edit files.")


async def main():
    deps = CoderDeps(Workspace.from_project(Path("demo/kirana"), Path("work/kirana")))
    r = await detective.run("Why do the tests fail?", deps=deps)
    for s in deps.log: print(" •", s)
    print(r.output)
    u = r.usage(); print(f"{u.requests} calls · {u.input_tokens:,} in · {u.output_tokens:,} out")

asyncio.run(main())
