import os
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Awaitable, Callable

from dotenv import load_dotenv
from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.models.openrouter import OpenRouterModel
from pydantic_ai.providers.openrouter import OpenRouterProvider

from research import tools
from research.models import Gaps, Notes, ResearchPlan, Source, VerifiedFacts

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

model = OpenRouterModel(
    os.getenv("MODEL", "google/gemini-4-hydrogen"),
    provider=OpenRouterProvider(api_key=os.getenv("OPENROUTER_API_KEY")),
)

TODAY = date.today().strftime("%d %B %Y")


@dataclass
class ResearchDeps:
    emit: Callable[[dict], Awaitable[None]]
    titles: dict[str, str] = field(default_factory=dict)
    sources: dict[str, Source] = field(default_factory=dict)
    pages: dict[str, str] = field(default_factory=dict)

    def add_source(self, title: str, url: str) -> Source:
        if url not in self.sources:
            self.sources[url] = Source(id=len(self.sources) + 1, title=title, url=url)
        return self.sources[url]


planner = Agent(
    model,
    deps_type=int,
    output_type=ResearchPlan,
    instructions=(
        f"Today is {TODAY}. You plan web research. Split the user's question into focused sub-questions "
        "that can each be answered by searching the web. Cover the what, the how, the latest numbers "
        "and the problems or criticism."
    ),
)


@planner.instructions
def how_many(ctx: RunContext[int]) -> str:
    return f"Give exactly {ctx.deps} sub-questions."


researcher = Agent(
    model,
    deps_type=ResearchDeps,
    output_type=Notes,
    instructions=(
        f"Today is {TODAY}. You research ONE question on the web. "
        "Call search_web once or twice, then call read_page on the 2 or 3 most useful results. "
        "Return 4 to 8 findings. Every finding must be a specific fact from a page you read, "
        "with that page's exact url. Prefer recent numbers and dates. Never invent facts."
    ),
)


@researcher.tool
async def search_web(ctx: RunContext[ResearchDeps], query: str) -> list[dict]:
    """Search the web. Returns titles, urls and short snippets."""
    await ctx.deps.emit({"type": "search", "query": query})
    results = await tools.search_web(query)
    if not results:
        return [{"note": "No results. Try a shorter or different query."}]
    for r in results:
        ctx.deps.titles[r["url"]] = r["title"]
    return results


@researcher.tool
async def read_page(ctx: RunContext[ResearchDeps], url: str) -> str:
    """Read the main text of a web page."""
    source = ctx.deps.add_source(ctx.deps.titles.get(url, url), url)
    await ctx.deps.emit({"type": "read", "url": url, "title": source.title})
    if url not in ctx.deps.pages:
        try:
            ctx.deps.pages[url] = await tools.fetch_page(url)
        except Exception as e:
            ctx.deps.pages[url] = ""
            return f"Could not read this page ({type(e).__name__}). Try another result."
    return ctx.deps.pages[url] or "This page had no readable text. Try another result."


verifier = Agent(
    model,
    output_type=VerifiedFacts,
    instructions=(
        "You fact-check research notes. Merge findings that say the same thing into one statement and list "
        "every source id that supports it. confidence: high = 2 or more sources agree, medium = one good "
        "source, low = vague or only from a blog. Drop anything off-topic. List any conflicts where sources "
        "give different numbers or claims."
    ),
)

reflector = Agent(
    model,
    output_type=Gaps,
    instructions=(
        f"Today is {TODAY}. You review research. Given the question and the facts found so far, decide if "
        "a reader would still be missing something important. If yes, set is_complete to false and give up "
        "to 3 new search questions that fill the gaps. Do not repeat questions already covered."
    ),
)

writer = Agent(
    model,
    deps_type=list[Source],
    instructions=(
        f"Today is {TODAY}. You write a research report in Markdown from verified facts. "
        "Start with a # title, then a short **TL;DR** paragraph, then sections with ## headings, "
        "then a ## Key takeaways list. Cite sources inline like [1] or [2][5] using the source ids "
        "you were given, after every factual sentence. Use only the facts given. Mention any conflicts "
        "honestly. Do not add a sources list at the end, the app shows it. Around 500 to 800 words."
    ),
)


@writer.output_validator
def check_citations(ctx: RunContext[list[Source]], report: str) -> str:
    if ctx.partial_output:
        return report
    valid = {s.id for s in ctx.deps}
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", report)}
    if not cited:
        raise ModelRetry("The report has no citations. Cite sources like [1] after every fact.")
    fake = cited - valid
    if fake:
        raise ModelRetry(f"These citations do not exist: {sorted(fake)}. Only use ids {sorted(valid)}.")
    return report


follow_up = Agent(
    model,
    output_type=list[str],
    instructions="Suggest 3 short follow-up questions a curious reader would ask next. Under 12 words each.",
)


if __name__ == "__main__":
    import asyncio

    async def show(event: dict):
        print(event)

    async def main():
        deps = ResearchDeps(emit=show)
        result = await researcher.run("How fast is the Mumbai-Ahmedabad bullet train?", deps=deps)
        for finding in result.output.findings:
            print("-", finding.fact, "->", finding.url)
        print(result.usage)

    asyncio.run(main())
