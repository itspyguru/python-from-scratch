"""Beat: the reply types itself out. Rich Live redraws a Markdown block as the model's words arrive."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from pydantic_ai import Agent
from rich.live import Live
from rich.markdown import Markdown

from kaarigar.team import model

agent = Agent(model, instructions="Answer in short markdown with one bullet list.")


async def main():
    text = ""
    async with agent.run_stream("In 4 bullets: what does a coding agent need to fix a bug safely?") as run:
        with Live(Markdown(""), refresh_per_second=12) as live:
            async for chunk in run.stream_text(delta=True):
                text += chunk
                live.update(Markdown(text))
    u = run.usage
    print(f"\n{u.input_tokens} tokens in, {u.output_tokens} out")

asyncio.run(main())
