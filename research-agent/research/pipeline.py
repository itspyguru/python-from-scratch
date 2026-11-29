import asyncio
import time
from typing import AsyncIterator

from pydantic_ai import PartDeltaEvent, PartStartEvent, TextPart, TextPartDelta, UsageLimits
from pydantic_ai.usage import RunUsage

from research.agents import ResearchDeps, follow_up, planner, reflector, researcher, verifier, writer
from research.models import Finding, Source

DEPTHS = {"quick": {"questions": 3, "rounds": 1}, "deep": {"questions": 5, "rounds": 2}}
MAX_PARALLEL = 3
RESEARCHER_LIMITS = UsageLimits(request_limit=12, tool_calls_limit=10)


async def research(question: str, depth: str, emit) -> dict:
    started = time.perf_counter()
    settings = DEPTHS[depth]
    deps = ResearchDeps(emit=emit)
    usage = RunUsage()
    findings: list[Finding] = []

    await emit({"type": "status", "text": "Planning the research"})
    plan = await planner.run(question, deps=settings["questions"], usage=usage)
    questions = plan.output.sub_questions
    await emit({"type": "plan", "questions": questions})

    semaphore = asyncio.Semaphore(MAX_PARALLEL)

    async def research_one(sub_question: str) -> list[Finding]:
        async with semaphore:
            await emit({"type": "researching", "question": sub_question})
            try:
                result = await researcher.run(sub_question, deps=deps, usage_limits=RESEARCHER_LIMITS)
            except Exception as e:
                await emit({"type": "error", "text": f"Skipped '{sub_question}': {type(e).__name__}"})
                return []
            usage.incr(result.usage)
            await emit({"type": "notes", "question": sub_question, "count": len(result.output.findings)})
            return result.output.findings

    for round_number in range(1, settings["rounds"] + 1):
        results = await asyncio.gather(*(research_one(q) for q in questions))
        findings += [f for notes in results for f in notes]

        if round_number == settings["rounds"]:
            break
        await emit({"type": "status", "text": "Looking for gaps"})
        known = "\n".join(f"- {f.fact}" for f in findings)
        gaps = await reflector.run(f"Question: {question}\n\nFacts so far:\n{known}", usage=usage)
        if gaps.output.is_complete or not gaps.output.new_questions:
            break
        questions = gaps.output.new_questions
        await emit({"type": "gaps", "questions": questions})

    if not findings:
        raise RuntimeError("No findings at all. Check your internet connection and try again.")
    await emit({"type": "status", "text": f"Verifying {len(findings)} findings"})
    url_to_id = {url: s.id for url, s in deps.sources.items()}
    notes = "\n".join(f"- {f.fact} (source {url_to_id[f.url]})" for f in findings if f.url in url_to_id)
    verified = await verifier.run(f"Question: {question}\n\nNotes:\n{notes}", usage=usage)
    facts = verified.output.facts
    await emit({"type": "verified", "facts": len(facts), "conflicts": verified.output.conflicts})

    # keep only cited sources and number them 1, 2, 3...
    cited_ids = sorted({i for fact in facts for i in fact.source_ids})
    new_id = {old: n for n, old in enumerate(cited_ids, start=1)}
    by_id = {s.id: s for s in deps.sources.values()}
    sources = [Source(id=new_id[i], title=by_id[i].title, url=by_id[i].url) for i in cited_ids if i in by_id]
    for fact in facts:
        fact.source_ids = [new_id[i] for i in fact.source_ids if i in by_id]
    await emit({"type": "sources", "sources": [s.model_dump() for s in sources]})

    await emit({"type": "status", "text": "Writing the report"})
    facts_text = "\n".join(f"- {f.statement} [sources: {f.source_ids}] ({f.confidence})" for f in facts)
    conflicts_text = "\n".join(f"- {c}" for c in verified.output.conflicts) or "None"
    prompt = f"Question: {question}\n\nVerified facts:\n{facts_text}\n\nConflicts:\n{conflicts_text}"
    report = ""
    async with writer.run_stream_events(prompt, deps=sources, usage=usage) as events:
        async for event in events:
            if isinstance(event, PartStartEvent) and isinstance(event.part, TextPart):
                report = event.part.content
                await emit({"type": "restart", "text": report})
            elif isinstance(event, PartDeltaEvent) and isinstance(event.delta, TextPartDelta):
                report += event.delta.content_delta
                await emit({"type": "token", "text": event.delta.content_delta})
            elif hasattr(event, "result"):
                report = event.result.output

    suggestions = await follow_up.run(f"Question: {question}\n\nReport:\n{report}", usage=usage)

    result = {
        "question": question,
        "depth": depth,
        "report": report,
        "sources": [s.model_dump() for s in sources],
        "follow_ups": suggestions.output[:3],
        "stats": {
            "seconds": round(time.perf_counter() - started, 1),
            "pages_read": len([p for p in deps.pages.values() if p]),
            "facts": len(facts),
            "requests": usage.requests,
            "tokens": usage.total_tokens,
        },
    }
    await emit({"type": "done", "result": result})
    return result


async def stream_research(question: str, depth: str = "quick") -> AsyncIterator[dict]:
    queue: asyncio.Queue = asyncio.Queue()
    task = asyncio.create_task(research(question, depth, queue.put))
    try:
        while True:
            get = asyncio.create_task(queue.get())
            done, _ = await asyncio.wait({get, task}, return_when=asyncio.FIRST_COMPLETED)
            if get in done:
                event = get.result()
                yield event
                if event["type"] == "done":
                    break
            else:
                get.cancel()
                if task.exception():
                    yield {"type": "error", "text": str(task.exception()), "fatal": True}
                break
    finally:
        task.cancel()  # the user closed the page: stop paying for a research nobody will read


if __name__ == "__main__":
    import sys

    async def main():
        async for event in stream_research(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "quick"):
            if event["type"] == "token":
                print(event["text"], end="", flush=True)
            elif event["type"] == "done":
                print("\n\n", event["result"]["stats"], event["result"]["follow_ups"])
            else:
                print(event)

    asyncio.run(main())
