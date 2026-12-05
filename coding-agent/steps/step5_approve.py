"""Step 5: the human in the loop. Every edit pauses the run; we answer yes, or no with a reason the agent must follow.
Here a scripted reviewer refuses the FIRST edit ("add a one-line comment saying what was wrong") and approves the rest,
so you can watch the agent take the feedback. Run: python steps/step5_approve.py"""
import asyncio, sys; sys.path.insert(0, ".")
from pathlib import Path
from pydantic_ai import DeferredToolRequests, DeferredToolResults, ToolDenied
from kaarigar.coder import CoderDeps, coder
from kaarigar.workspace import Workspace


async def main():
    deps = CoderDeps(Workspace.from_project(Path("demo/kirana"), Path("work/kirana")))
    result = await coder.run("Some tests in this project fail. Make them all pass.", deps=deps)
    refused = False
    while isinstance(result.output, DeferredToolRequests):
        answers = DeferredToolResults()
        for call in result.output.approvals:
            a = call.args_as_dict()
            if not refused:
                refused = True
                print(f"✋ REFUSED edit to {a['path']}: {a['why']}")
                answers.approvals[call.tool_call_id] = ToolDenied("Not yet: put a one-line comment above the changed line saying what was wrong.")
            else:
                print(f"✅ approved edit to {a['path']}:\n{a['new']}\n")
                answers.approvals[call.tool_call_id] = True
        result = await coder.run(message_history=result.all_messages(), deferred_tool_results=answers, deps=deps)
    print(result.output.summary)
    print(deps.ws.diff())

asyncio.run(main())
