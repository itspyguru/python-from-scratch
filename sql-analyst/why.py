"""python why.py "a why question" : run Investigate mode in the terminal"""
import asyncio
import sys
import time

from analyst.investigate import investigate


async def show(e: dict) -> None:
    t = e["type"]
    if t == "plan":
        print("PLAN:"); [print("  -", c["question"]) for c in e["checks"]]
    elif t == "check_start":
        print("  ...", e["question"])
    elif t == "finding":
        f = e["finding"]; print(f"  [{f['id']}] {f['answer']['insight']}")
    elif t == "deeper":
        print("DEEPER:"); [print("  -", c["question"]) for c in e["checks"]]
    elif t == "check_failed":
        print("  FAILED", e["question"], e["error"])


t0 = time.time()
report, findings = asyncio.run(investigate(" ".join(sys.argv[1:]), show))
print("\n" + report.headline)
print(report.summary)
print("cause:", report.cause)
print("next:", report.next_steps)
print("key findings:", report.key_findings)
print(f"{time.time() - t0:.0f}s, {len(findings)} findings")
