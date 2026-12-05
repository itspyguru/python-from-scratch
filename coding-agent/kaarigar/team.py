"""Kaarigar's team: one lead who talks to you and edits code, and a crew of helpers it can send out in parallel.

    lead      plans, reads, edits (with your approval), runs tests, sends the crew
    explorer  reads and searches to answer one question about the code      (read-only)
    tester    runs the tests and explains what fails and why                  (read-only)
    reviewer  reads the diff and the tests and gives a verdict               (read-only)

Helpers can't edit anything, so the only hands on your code are the lead's, and those wait for your yes.
"""
import asyncio
import os
import time
from dataclasses import dataclass, field
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel
from pydantic_ai import Agent, DeferredToolRequests, ModelRetry, RunContext
from pydantic_ai.messages import ToolCallPart
from pydantic_ai.models.openrouter import OpenRouterModel
from pydantic_ai.providers.openrouter import OpenRouterProvider
from pydantic_ai.usage import RunUsage

from kaarigar.extend import Skill
from kaarigar.safety import Blocked
from kaarigar.ui import Crew, Member, Screen, short_tool
from kaarigar.workspace import Workspace

load_dotenv()
MODEL_NAME = os.getenv("MODEL", "anthropic/claude-haiku-5.5")
model = OpenRouterModel(MODEL_NAME, provider=OpenRouterProvider(api_key=os.environ["OPENROUTER_API_KEY"]))


@dataclass
class Deps:
    ws: Workspace
    screen: Screen
    skills: dict[str, Skill] = field(default_factory=dict)
    todos: list[str] = field(default_factory=list)
    done: set[int] = field(default_factory=set)
    crew_toolsets: list = field(default_factory=list)   # MCP servers marked ask:false, safe for helpers


# ------------------------------------------------------------------------------ shared read-only tools
def read_file(ctx: RunContext[Deps], path: str, start: int = 1, end: int | None = None) -> str:
    """Read a file with line numbers. Use start/end for a part of a long file."""
    try:
        return ctx.deps.ws.read(path, start, end)
    except (ValueError, FileNotFoundError, IsADirectoryError) as e:
        raise ModelRetry(str(e))


def search(ctx: RunContext[Deps], text: str) -> str:
    """Find a piece of text in every file. Returns file:line: line."""
    return "\n".join(ctx.deps.ws.grep(text)) or f"no hits for {text!r}"


def list_files(ctx: RunContext[Deps]) -> str:
    """Every source file in the project."""
    return "\n".join(ctx.deps.ws.files())


def run_tests(ctx: RunContext[Deps], target: str = "") -> str:
    """Run pytest in the Docker sandbox. target: a file or file::test, or empty for all."""
    try:
        ok, out = ctx.deps.ws.run_tests(target)
    except ValueError as e:
        raise ModelRetry(str(e))
    return ("PASS\n" if ok else "FAIL\n") + out


def show_diff(ctx: RunContext[Deps]) -> str:
    """Everything changed so far, as a unified diff."""
    return ctx.deps.ws.diff() or "no changes yet"


# ------------------------------------------------------------------------------ the crew
class Finding(BaseModel):
    answer: str                 # what the helper found, short, with file:line references
    one_line: str               # a 10-word summary for the crew panel


HELPERS = {
    "explorer": ("You explore a Python project to answer ONE question. Read and search, cite file:line, "
                 "answer in at most 8 lines. You cannot edit.", [list_files, read_file, search]),
    "tester": ("First call run_tests. Then explain each failure: the test, the line that is wrong, and why. "
               "Do not suggest big rewrites. You cannot edit.", [run_tests, read_file, search]),
    "reviewer": ("You review the diff like a strict senior developer: what could break, what lacks a test, "
                 "what reads badly. Run the tests. Short list. You cannot edit.", [show_diff, run_tests, read_file]),
}
helpers = {role: Agent(model, deps_type=Deps, output_type=Finding, instructions=prompt, tools=tools, retries=2)
           for role, (prompt, tools) in HELPERS.items()}


async def run_helper(m: Member, deps: Deps, crew: Crew) -> str:
    """Run one helper, updating its row in the crew panel after every step."""
    usage = RunUsage()          # each helper counts on its own, so the panel can show who spent what
    try:
        async with helpers[m.role].iter(m.brief, deps=deps, usage=usage, toolsets=deps.crew_toolsets) as run:
            async for node in run:
                if Agent.is_call_tools_node(node):
                    calls = [p for p in node.model_response.parts if isinstance(p, ToolCallPart)]
                    if calls:
                        m.tool = short_tool(calls[-1].tool_name, calls[-1].args_as_dict())
                        m.calls += len(calls)
                m.tin, m.tout = usage.input_tokens, usage.output_tokens
            out = run.result.output
        m.state, m.note = "done", out.one_line
        return f"[{m.role}] {out.answer}"
    except asyncio.CancelledError:
        m.state, m.note = "stopped", "stopped"
        raise
    except Exception as e:  # a helper failing must not take the lead down with it
        m.state, m.note = "failed", f"{type(e).__name__}: {e}"[:80]
        return f"[{m.role}] failed: {e}"
    finally:
        m.finished = time.time()
        m.tin, m.tout = usage.input_tokens, usage.output_tokens
        crew.spent.incr(usage)


# ------------------------------------------------------------------------------ the lead
class Job(BaseModel):
    role: Literal["explorer", "tester", "reviewer"]
    brief: str                  # one clear task, written so the helper needs nothing else


lead = Agent(
    model, deps_type=Deps, output_type=[str, DeferredToolRequests], retries=3,
    model_settings={"parallel_tool_calls": False},   # one step at a time, so an edit is approved before tests run
    instructions=(
        "You are Kaarigar, a careful coding agent working in a sandbox copy of the user's Python project. "
        "For any real task: first call plan with 3-6 short steps, and todo_done as you finish each. "
        "Then ALWAYS send helpers with ONE delegate call before reading code yourself: a tester to run the tests and "
        "explain each failure, plus an explorer per open question; they work in parallel and save you tokens. "
        "Use the user's MCP tools when they hold facts you need (rules, specs, data). "
        "Before editing, read the exact lines. Edit with the smallest replace_in_file; never weaken a test unless it "
        "is wrong, and say so. Run the tests after edits. Load a skill when one matches the task. "
        "You cannot delete, move or overwrite files, and that is by design. "
        "Finish with a short markdown answer: what was wrong, what you changed, test result."),
)


@lead.instructions
def menu(ctx: RunContext[Deps]) -> str:
    from kaarigar.extend import skills_menu
    return skills_menu(ctx.deps.skills)


@lead.tool
def plan(ctx: RunContext[Deps], steps: list[str]) -> str:
    """Write the to-do list for this task (replaces the old one)."""
    ctx.deps.todos, ctx.deps.done = steps, set()
    return "planned"


@lead.tool
def todo_done(ctx: RunContext[Deps], step: int) -> str:
    """Tick a step off the to-do list (1-based)."""
    ctx.deps.done.add(step - 1)
    return f"ticked {step}"


@lead.tool
async def delegate(ctx: RunContext[Deps], jobs: list[Job]) -> str:
    """Send 1-4 helpers at once; they run in parallel and report back."""
    screen = ctx.deps.screen
    crew = Crew(screen.price)
    screen.crew = crew
    members = [Member(j.role, j.brief) for j in jobs[:4]]
    crew.members = members
    try:
        reports = await asyncio.gather(*(run_helper(m, ctx.deps, crew) for m in members))
    finally:
        ctx.usage.incr(crew.spent)          # fold the crew's tokens into the lead's total (the usage= idea, per helper)
        screen.crew = None
        screen.print(crew.render(time.time()))   # the panel folds into lines that stay on screen
    return "\n\n".join(reports)


lead.tool(read_file)
lead.tool(search)
lead.tool(run_tests)


@lead.tool
def run_command(ctx: RunContext[Deps], command: str) -> str:
    """Run one plain shell command in the Docker sandbox (no network). Commands that could delete or overwrite are refused."""
    try:
        return ctx.deps.ws.run_command(command)
    except Blocked as e:
        return f"BLOCKED: {e}"


@lead.tool(requires_approval=True)
def replace_in_file(ctx: RunContext[Deps], path: str, old: str, new: str, why: str) -> str:
    """Replace one exact, unique piece of text in a file. Copy old from read_file without the line numbers."""
    try:
        ctx.deps.ws.replace(path, old, new)
    except (ValueError, SyntaxError, FileNotFoundError) as e:
        raise ModelRetry(str(e))
    ctx.deps.ws.apply_to_real(path)
    return f"edited {path}"


@lead.tool(requires_approval=True)
def create_file(ctx: RunContext[Deps], path: str, content: str, why: str) -> str:
    """Create a NEW file. Fails if it exists: Kaarigar never overwrites."""
    try:
        ctx.deps.ws.create(path, content)
    except (ValueError, SyntaxError) as e:
        raise ModelRetry(str(e))
    ctx.deps.ws.apply_to_real(path)
    return f"created {path}"


@lead.tool
def load_skill(ctx: RunContext[Deps], name: str) -> str:
    """Load a skill's full instructions."""
    if name not in ctx.deps.skills:
        raise ModelRetry(f"no skill {name}; have: {', '.join(ctx.deps.skills)}")
    return ctx.deps.skills[name].load()


@lead.tool
def read_skill_file(ctx: RunContext[Deps], skill: str, path: str) -> str:
    """Open one of the extra files a skill brought."""
    try:
        return ctx.deps.skills[skill].file(path)
    except (KeyError, ValueError, FileNotFoundError) as e:
        raise ModelRetry(str(e))
