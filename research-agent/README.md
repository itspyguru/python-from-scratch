# pyGuru Research Agent

A Perplexity-style **deep research agent** in Python. Ask a question; a team of AI agents plans the research, searches the
web in parallel, reads the pages, checks the facts across sources and writes a Markdown report with numbered citations,
streamed live to a dark UI.

Built on camera in the pyGuru YouTube series **Real-World AI Agents with Python** (#02).

## How it works

```
question
   │
   ▼
Planner agent ──► 3–5 sub-questions
   │
   ▼
Researcher agents (parallel, asyncio + semaphore)
   │   tools: search_web (free ddgs search, no key) · read_page (httpx + trafilatura)
   ▼
Reflector agent (deep mode) ──► gaps? ──► another research round
   │
   ▼
Verifier agent ──► merged facts + source ids + confidence + conflicts
   │
   ▼
Writer agent ──► Markdown report, [1][2] citations checked by an output validator
   │
   ▼
FastAPI  ──SSE──►  Streamlit UI (live timeline, source cards, history, PDF export)
   │
   └── MCP server: use the same agent from Claude Code, Cursor or any MCP client
```

## Run it

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add your OpenRouter key

uvicorn backend.main:app --reload            # terminal 1
cd frontend && streamlit run app.py           # terminal 2
```

Open http://localhost:8501.

Command line only: `python -m research.pipeline "your question" deep`

### Docker

```bash
docker build -t pyguru-research .
docker run -p 127.0.0.1:8501:8501 --env-file .env pyguru-research
```

### MCP (Claude Code, Cursor, Claude Desktop)

```json
{"mcpServers": {"research": {"command": "/full/path/venv/bin/python", "args": ["/full/path/mcp_server/server.py"]}}}
```

## Files

| Path | What it does |
|---|---|
| `research/tools.py` | web search with retries, page download + main-text extraction |
| `research/models.py` | Pydantic models for plans, findings, verified facts, gaps, sources |
| `research/agents.py` | the five agents: planner, researcher, verifier, reflector, writer (+ follow-ups) |
| `research/pipeline.py` | the orchestration: parallel rounds, gap loop, verification, streamed writing |
| `backend/` | FastAPI app: `/research` SSE stream, `/reports` history in SQLite |
| `frontend/` | Streamlit UI, SSE client, Markdown/PDF export |
| `mcp_server/server.py` | the agent as an MCP tool |

Model: any OpenRouter model (`MODEL` in `.env`, default `google/gemini-4-hydrogen`). Search is free (ddgs, using
Google, Yahoo and Yandex), which can rate-limit; the tools retry.
