"""The coding agent: read and search freely, ask before every edit, prove the fix by running the tests."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel
from pydantic_ai import Agent, DeferredToolRequests, ModelRetry, RunContext
from pydantic_ai.models.openrouter import OpenRouterModel
from pydantic_ai.providers.openrouter import OpenRouterProvider

from kaarigar.workspace import Workspace

load_dotenv(Path(__file__).parent.parent / ".env")

model = OpenRouterModel(
    os.getenv("MODEL", "anthropic/claude-haiku-5.5"),
    provider=OpenRouterProvider(api_key=os.getenv("OPENROUTER_API_KEY")),
)


@dataclass
class CoderDeps:
    ws: Workspace
    log: list[str] = field(default_factory=list)   # what the agent did, step by step (the UI prints this)


class Report(BaseModel):
    """What the agent hands back when it is done."""
    summary: str
    files_changed: list[str]
    tests_passing: bool
    root_causes: list[str]


coder = Agent(
    model,
    deps_type=CoderDeps,
    output_type=[Report, DeferredToolRequests],
    instructions=(
        "You are a careful Python coding agent working in one project. Work like a senior developer: "
        "1) run the tests to see what fails, 2) read the failing tests and the code they call, 3) find the root cause, "
        "4) make the smallest edit that fixes it with replace_in_file, copying the old text exactly from read_file, "
        "5) run the tests again. Never change a test to make it pass unless the test itself is wrong, and say so. "
        "Repeat until every test passes, then report."
    ),
    retries=3,
    # one tool call per step: with parallel calls the model ran the tests in the same step as its (still pending)
    # edits and saw stale failures. One at a time also makes every edit its own approval on camera.
    model_settings={"parallel_tool_calls": False},
)


@coder.tool
async def list_files(ctx: RunContext[CoderDeps]) -> list[str]:
    """Every source file in the project."""
    ctx.deps.log.append("list files")
    return ctx.deps.ws.files()


@coder.tool
async def read_file(ctx: RunContext[CoderDeps], path: str, start: int = 1, end: int | None = None) -> str:
    """A file with line numbers. Use start/end for long files."""
    ctx.deps.log.append(f"read {path}")
    try:
        return ctx.deps.ws.read(path, start, end)
    except (ValueError, FileNotFoundError) as e:
        raise ModelRetry(str(e))


@coder.tool
async def search(ctx: RunContext[CoderDeps], text: str) -> list[str]:
    """Find lines that contain the text, across the project (file:line: code)."""
    ctx.deps.log.append(f"search {text!r}")
    return ctx.deps.ws.grep(text)


@coder.tool
async def run_tests(ctx: RunContext[CoderDeps], target: str = "") -> str:
    """Run pytest in the sandbox. target can be a file or file::test_name; empty = all tests."""
    ok, out = ctx.deps.ws.run_tests(target)
    ctx.deps.log.append(f"tests {'PASS' if ok else 'FAIL'} {target or 'all'}")
    return out


@coder.tool(requires_approval=True)
async def replace_in_file(ctx: RunContext[CoderDeps], path: str, old: str, new: str, why: str) -> str:
    """Replace one exact snippet in a file. old must appear exactly once. why = one line for the human approving it."""
    try:
        ctx.deps.ws.replace(path, old, new)
    except (ValueError, FileNotFoundError, SyntaxError) as e:
        raise ModelRetry(str(e))
    ctx.deps.log.append(f"edit {path}: {why}")
    return f"edited {path}"
