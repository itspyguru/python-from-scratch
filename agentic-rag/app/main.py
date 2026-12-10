from typing import Literal

import gradio as gr
from fastapi import FastAPI

from app import agent, cache, db, ingest, rag, search, ui

app = FastAPI(title="arXiv agentic RAG")
db.create_tables()
search.create_index()


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"postgres": "ok", "opensearch": search.client.ping(), "redis": cache.client.ping()}


@app.get("/papers")
def papers():
    return db.list_papers()


@app.post("/ingest")
def run_ingest(max_results: int = ingest.MAX_PAPERS):
    return ingest.run(max_results)


@app.post("/reindex")
def run_reindex():
    return search.reindex()


@app.get("/search")
def search_chunks(q: str, mode: Literal["bm25", "vector", "hybrid"] = "hybrid"):
    modes = {"bm25": search.bm25, "vector": search.vector, "hybrid": search.hybrid}
    return [{"title": doc["title"], "score": doc["score"], "text": doc["text"][:200]} for doc in modes[mode](q)]


@app.get("/ask")
def ask(q: str):
    return cache.cached("ask", q, rag.answer)


@app.get("/agent")
def ask_agent(q: str):
    return cache.cached("agent", q, agent.run)


app = gr.mount_gradio_app(app, ui.demo, path="/ui")
