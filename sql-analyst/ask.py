"""python ask.py "your question" : try the analyst from the terminal"""
import sys
import time

from analyst.agent import ask

t = time.time()
answer, deps, usage = ask(" ".join(sys.argv[1:]))
print(answer.sql, "\n")
print("columns:", deps.columns)
for row in deps.rows[:10]:
    print(" ", row)
print(f"\nchart: {answer.chart.kind} x={answer.chart.x} y={answer.chart.y} color={answer.chart.color} '{answer.chart.title}'")
print("insight:", answer.insight)
print("follow-ups:", answer.follow_ups)
print(f"\n{time.time() - t:.1f}s  tries={len(deps.tried)}  tokens in={usage.input_tokens} out={usage.output_tokens}")
