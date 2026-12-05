"""Run the coding agent on a project: python fix.py demo/kirana [--yes]

Every edit stops for your approval (y = apply, n = refuse and tell the agent why). --yes approves everything,
for a recorded run. At the end you see the git diff of what changed, the tokens and the cost.
"""
import asyncio
import json
import os
import urllib.request
import sys
import time
from pathlib import Path

from pydantic_ai import DeferredToolRequests, DeferredToolResults, ToolDenied
from rich.console import Console
from rich.syntax import Syntax

from kaarigar.coder import CoderDeps, Report, coder
from kaarigar.workspace import Workspace

ROOT = Path(__file__).parent
con = Console()


def prices() -> tuple[float, float]:
    """$ per input and output token for our model, from OpenRouter's public price list (the key's own usage
    counter lags by minutes, so it can't price one run)."""
    name = os.getenv("MODEL", "anthropic/claude-haiku-5.5")
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models") as r:
        m = next(m for m in json.load(r)["data"] if m["id"] == name)
    return float(m["pricing"]["prompt"]), float(m["pricing"]["completion"])


def ask(call, auto: bool):
    args = call.args_as_dict()
    con.rule(f"[bold yellow]The agent wants to edit {args.get('path')}")
    con.print(f"[italic]{args.get('why', '')}")
    con.print(Syntax(args.get("old", ""), "python", theme="ansi_dark", line_numbers=False), style="red")
    con.print(Syntax(args.get("new", ""), "python", theme="ansi_dark", line_numbers=False), style="green")
    if auto:
        con.print("[green]approved (--yes)"); return True
    a = con.input("[bold]Apply this edit? [y/n] ").strip().lower()
    return True if a.startswith("y") else ToolDenied(con.input("Tell the agent why not: ") or "The human refused this edit.")


async def main(project: str, auto: bool) -> None:
    ws = Workspace.from_project(ROOT / project, ROOT / "work" / Path(project).name)
    deps = CoderDeps(ws)
    t0 = time.time(); p_in, p_out = prices()
    prompt = "Some tests in this project fail. Make them all pass."
    result = await coder.run(prompt, deps=deps)
    usage = result.usage()
    in_tok, out_tok, calls = usage.input_tokens, usage.output_tokens, usage.requests
    while isinstance(result.output, DeferredToolRequests):
        results = DeferredToolResults()
        for call in result.output.approvals:
            results.approvals[call.tool_call_id] = ask(call, auto)
        result = await coder.run(message_history=result.all_messages(), deferred_tool_results=results, deps=deps)
        u = result.usage()
        in_tok += u.input_tokens; out_tok += u.output_tokens; calls += u.requests
    report: Report = result.output
    con.rule("[bold]What the agent did")
    for step in deps.log:
        con.print(" •", step)
    con.rule("[bold]git diff")
    con.print(Syntax(ws.diff(), "diff", theme="ansi_dark"))
    ok, out = ws.run_tests()   # we check it ourselves, we don't take the agent's word for it
    con.rule("[bold]Result")
    con.print(report.summary)
    for c in report.root_causes:
        con.print(" -", c)
    cost = in_tok * p_in + out_tok * p_out
    con.print(f"tests: {'[green]ALL PASS' if ok else '[red]STILL FAILING'}  ·  {out.splitlines()[-1] if out else ''}")
    con.print(f"{calls} model calls · {in_tok:,} in + {out_tok:,} out tokens · ${cost:.4f} · {time.time() - t0:.0f} s")
    (ROOT / "runs").mkdir(exist_ok=True)
    (ROOT / "runs" / f"{int(t0)}.json").write_text(json.dumps({
        "project": project, "tests_pass": ok, "steps": deps.log, "calls": calls, "input_tokens": in_tok,
        "output_tokens": out_tok, "cost_usd": round(cost, 5), "seconds": round(time.time() - t0), "report": report.model_dump(),
    }, indent=1))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "demo/kirana", "--yes" in sys.argv))
