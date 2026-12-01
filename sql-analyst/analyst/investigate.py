"""Investigate mode: answer a "why" question the way an analyst would.

  1. a planner turns the question into 3-4 checks (hypotheses you can test with one query each),
  2. sub-analysts run the checks in parallel (at most 3 at a time),
  3. a reviewer reads the findings and asks for up to 2 deeper checks where something looks off,
  4. a writer turns all findings into a short report that cites them.
"""
import asyncio
from typing import Awaitable, Callable

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext

from analyst import db
from analyst.agent import GLOSSARY, AnalystDeps, analyst, model
from analyst.models import Answer

Emit = Callable[[dict], Awaitable[None]]


class Check(BaseModel):
    question: str = Field(description="one question a single SQL query can answer")
    why: str = Field(description="what this would show if it is the cause")


class Plan(BaseModel):
    checks: list[Check] = Field(min_length=2, max_length=4)


class Deeper(BaseModel):
    checks: list[Check] = Field(default_factory=list, max_length=2,
                                description="0-2 deeper checks; empty if the findings already explain the question")


class Finding(BaseModel):
    id: int
    question: str
    answer: Answer
    columns: list[str]
    rows: list[list]


class Report(BaseModel):
    headline: str = Field(description="the answer in one short sentence")
    summary: str = Field(description="3-5 sentences that explain what happened, citing findings like [2]")
    cause: str = Field(description="the most likely cause, in one sentence")
    next_steps: list[str] = Field(description="2-3 concrete actions for the business", max_length=3)
    key_findings: list[int] = Field(description="ids of the findings whose charts prove the cause, most important first")


planner = Agent(
    model, output_type=Plan,
    instructions="You plan a data investigation. Split the user's question into "
                 "checks that one SQL query each can answer. Check 1 confirms the effect over time. Then each other "
                 "check compares the bad period with the period before it along ONE driver: by product, by city, by "
                 "customer type or channel. Always include a product check when there are products: one product "
                 "often explains a change.",
)

reviewer = Agent(
    model, output_type=Deeper,
    instructions="You review findings from a data investigation. Find the segment that explains most of the change "
                 "(one product, city or channel). Ask up to 2 deeper checks that would confirm it, such as that "
                 "segment's daily sales around the change, or what changed on the day it started. If the findings "
                 "already prove the cause with a date and a segment, ask for nothing.",
)

writer = Agent(
    model, output_type=Report, deps_type=list,
    instructions="You write the result of a data investigation for a busy shop owner. Use only numbers from the "
                 "findings, and cite them like [1]. Plain words, no jargon.",
)


@writer.output_validator
async def cites_real_findings(ctx: RunContext[list], report: Report) -> Report:
    ids = {f.id for f in ctx.deps}
    bad = [i for i in report.key_findings if i not in ids]
    if bad or not report.key_findings:
        raise ModelRetry(f"key_findings must be ids from {sorted(ids)}.")
    return report


def _findings_text(findings: list[Finding]) -> str:
    out = []
    for f in findings:
        rows = "\n".join(str(r) for r in f.rows[:15])
        out.append(f"[{f.id}] {f.question}\nanswer: {f.answer.insight}\ncolumns: {f.columns}\n{rows}")
    return "\n\n".join(out)


async def investigate(question: str, emit: Emit, source: str | None = None) -> tuple[Report, list[Finding]]:
    d = db.connect(source)
    about = "\n\n".join(d.describe(t) for t in d.tables()) + ("\n\n" + GLOSSARY if d.name == "shop" else "")
    plan = (await planner.run(f"{question}\n\nThe data:\n{about}")).output
    await emit({"type": "plan", "checks": [c.model_dump() for c in plan.checks]})

    findings: list[Finding] = []
    gate = asyncio.Semaphore(3)

    async def run_check(check: Check) -> None:
        async with gate:
            await emit({"type": "check_start", "question": check.question})
            for attempt in (1, 2):   # one failed check must not sink the whole investigation: try twice, then skip it
                deps = AnalystDeps(db=db.connect(source))
                try:
                    result = await analyst.run(check.question, deps=deps)
                    break
                except Exception as e:
                    if attempt == 2:
                        await emit({"type": "check_failed", "question": check.question, "error": str(e)[:200]})
                        return
            f = Finding(id=len(findings) + 1, question=check.question, answer=result.output,
                        columns=deps.columns, rows=[list(r) for r in deps.rows])
            findings.append(f)
            await emit({"type": "finding", "finding": f.model_dump()})

    await asyncio.gather(*(run_check(c) for c in plan.checks))

    deeper = (await reviewer.run(f"Question: {question}\n\nFindings:\n{_findings_text(findings)}")).output
    if deeper.checks:
        await emit({"type": "deeper", "checks": [c.model_dump() for c in deeper.checks]})
        await asyncio.gather(*(run_check(c) for c in deeper.checks))

    await emit({"type": "writing"})
    report = (await writer.run(f"Question: {question}\n\nFindings:\n{_findings_text(findings)}", deps=findings)).output
    await emit({"type": "report", "report": report.model_dump()})
    return report, findings
