import io
import time

import arxiv
import requests
from pypdf import PdfReader

from app import db, search

QUERY = 'abs:"retrieval-augmented generation" AND abs:agent'
MAX_PAPERS = 40


def fetch_papers(max_results):
    query = arxiv.Search(query=QUERY, max_results=max_results, sort_by=arxiv.SortCriterion.SubmittedDate)
    return list(arxiv.Client().results(query))


def pdf_to_text(url):
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    reader = PdfReader(io.BytesIO(response.content))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def run(max_results=MAX_PAPERS):
    new, failed = 0, 0
    for result in fetch_papers(max_results):
        arxiv_id = result.get_short_id()
        if db.paper_exists(arxiv_id):
            continue
        try:
            paper = {
                "arxiv_id": arxiv_id,
                "title": result.title,
                "authors": ", ".join(author.name for author in result.authors),
                "published": result.published.date(),
                "pdf_url": result.pdf_url,
                "text": pdf_to_text(result.pdf_url),
            }
            chunks = search.index_paper(paper)
            db.save_paper(paper)
            new += 1
            print(f"{arxiv_id}: {chunks} chunks  {result.title[:60]}")
        except Exception as error:
            failed += 1
            print(f"{arxiv_id}: FAILED {error!r}")
        time.sleep(3)
    return {"new": new, "failed": failed, "total": len(db.list_papers())}

