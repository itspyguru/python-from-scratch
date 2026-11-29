import asyncio

import httpx
import trafilatura
from ddgs import DDGS
from ddgs.exceptions import DDGSException

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}
MAX_PAGE_CHARS = 6000
SEARCH_BACKENDS = "google, yahoo, yandex"


async def search_web(query: str, max_results: int = 5) -> list[dict]:
    """Search the web for free with ddgs. Returns a list of {title, url, snippet}."""
    for attempt in range(3):
        try:
            results = await asyncio.to_thread(DDGS().text, query, max_results=max_results, backend=SEARCH_BACKENDS)
            break
        except DDGSException:
            if attempt == 2:
                return []
            await asyncio.sleep(1 + attempt)
    return [{"title": r["title"], "url": r["href"], "snippet": r["body"]} for r in results]


async def fetch_page(url: str) -> str:
    """Download a page and return only its main text."""
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=15) as client:
        response = await client.get(url)
        response.raise_for_status()
    text = trafilatura.extract(response.text, include_tables=False) or ""
    return text[:MAX_PAGE_CHARS]


if __name__ == "__main__":
    async def main():
        results = await search_web("how do solid state batteries work")
        for r in results:
            print(r["title"], "->", r["url"])
        text = await fetch_page(results[0]["url"])
        print(len(text), "characters")
        print(text[:500])

    asyncio.run(main())
