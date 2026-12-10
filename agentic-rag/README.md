# Production agentic RAG over arXiv papers (pyGuru code-along)

Ask questions about recent AI research papers and get answers with citations. An Airflow job pulls new
arXiv papers every morning, OpenSearch finds the right passages (BM25 + vectors, merged with RRF), an
LLM answers through OpenRouter, Redis caches answers, Langfuse traces every call, and a LangGraph agent
decides when to search, when to rewrite the query, and when to refuse.

## Credit

Based on the course **[jamwithai/production-agentic-rag-course](https://github.com/jamwithai/production-agentic-rag-course)**
("The Mother of AI Project", MIT licence). This is our own, smaller code-along of the same arc, written
from scratch for the video. Differences: OpenRouter instead of local Ollama, OpenRouter embeddings instead
of Jina, pypdf instead of Docling, plain SQL instead of SQLAlchemy, RRF in Python instead of an OpenSearch
search pipeline, Airflow calls the API instead of importing the code, Gradio is mounted inside FastAPI.

## The seven parts

| Part | Adds | Services |
|---|---|---|
| 1 | Docker, FastAPI, Postgres, `/health` | postgres, api |
| 2 | arXiv fetch + PDF text into Postgres, `/ingest`, Airflow DAG | + airflow |
| 3 | Chunking + BM25 search in OpenSearch, `/search?mode=bm25` | + opensearch |
| 4 | Embeddings + vector search + hybrid (RRF) | — |
| 5 | RAG answers with citations, `/ask` | — |
| 6 | Redis cache + Langfuse tracing | + redis, clickhouse, minio, langfuse-web, langfuse-worker |
| 7 | LangGraph agent with guardrail, grading and query rewriting, `/agent`, Gradio UI at `/ui` | — |

## Run it

```bash
cp .env.example .env          # put your OpenRouter key in .env
docker compose up -d --build  # first start: ~1.5 min build, ~45 s for OpenSearch
curl -X POST "localhost:8000/ingest?max_results=40"
curl "localhost:8000/agent?q=How+do+agentic+RAG+systems+decide+when+to+retrieve"
```

| URL | What |
|---|---|
| http://localhost:8000/docs | API |
| http://localhost:8000/ui | chat UI |
| http://localhost:8080 | Airflow (DAG `arxiv_ingest`, unpause it to run daily at 06:00 UTC) |
| http://localhost:3000 | Langfuse (admin@example.com / password123, local only) |

Stop with `docker compose down` (add `-v` to delete the data volumes).

Needs about 6 GB of free RAM with everything running.
