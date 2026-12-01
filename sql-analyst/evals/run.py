"""python evals/run.py : ask the analyst all 20 questions and score it against our hand-checked SQL"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from analyst import db
from analyst.agent import ask_async
from evals.questions import QUESTIONS


def close(a, b) -> bool:
    """same answer? numbers may differ by rounding (1000.85 vs 1001), text must match exactly"""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= max(1.0, abs(a) * 0.005)
    return str(a) == str(b)


def passed(gold: list, got: list) -> bool:
    """every value of the hand-checked answer must appear in the analyst's result (extra columns are fine)"""
    got_values = [v for row in got for v in row]
    return all(any(close(g, v) for v in got_values) for row in gold for g in row)


def values(rows: list) -> list:
    return [v for row in rows for v in row]


async def main() -> None:
    con = db.connect()
    gate = asyncio.Semaphore(4)
    results = []

    async def one(i: int, q: str, sql: str):
        gold = con.run(sql)[1]
        async with gate:
            t = time.time()
            try:
                _answer, deps, usage = await ask_async(q)
                ok, got, tokens = passed(gold, deps.rows), deps.rows[:3], usage.input_tokens + usage.output_tokens
            except Exception as e:
                ok, got, tokens = False, f"error: {str(e)[:80]}", 0
        results.append((i, ok))
        print(f"{'PASS' if ok else 'FAIL'}  {i + 1:2}. {q}  ({time.time() - t:.0f}s)" + ("" if ok else f"\n      want {values(gold)[:4]} got {got}"), flush=True)

    t0 = time.time()
    await asyncio.gather(*(one(i, q, s) for i, (q, s) in enumerate(QUESTIONS)))
    score = sum(ok for _i, ok in results)
    print(f"\nScore: {score}/{len(QUESTIONS)} ({100 * score / len(QUESTIONS):.0f}%) in {time.time() - t0:.0f}s")


asyncio.run(main())
