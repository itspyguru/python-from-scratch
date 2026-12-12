# Python from scratch

Projects built from an empty file in Python, one folder per [itsPyguru](https://github.com/itspyguru) video.

| Folder | What it builds |
|---|---|
| [redis-style-cache](redis-style-cache) | In-memory cache: TTLs, a cleaner thread, a stampede fix, LRU eviction |
| [load-balancer](load-balancer) | Round robin across 3 FastAPI backends, health checks, a kill-a-server test |
| [pdf-chat](pdf-chat) | AI PDF chat app: LangChain RAG over FAISS, Gemini via OpenRouter, Streamlit chat with page sources |
| [telegram-ai-bot](telegram-ai-bot) | Telegram AI assistant: python-telegram-bot + Gemini via OpenRouter, per-chat memory, photo questions, private to you |
| [banking-ai](banking-ai) | Banking app (FastAPI, SQLite, JWT, ledger, Streamlit dashboard) + a PydanticAI assistant with human-approved transfers, hooks and an MCP server |
| [research-agent](research-agent) | Perplexity-style deep research agent: planner + parallel researchers + fact-checking verifier + cited writer (PydanticAI), FastAPI SSE, Streamlit UI, PDF export, MCP server, Docker |
| [voice-telecaller](voice-telecaller) | Voice AI receptionist that talks on calls: LiveKit Agents, local speech-to-text (faster-whisper) and voice (Piper), tools for slots/booking/human handoff, FastAPI + SQLite CRM, Streamlit dashboard, headless test caller |
| [sql-analyst](sql-analyst) | DataChai, an AI data analyst: text-to-SQL with a read-only database and a sqlglot guard, PydanticAI tools + self-correction, parallel "why" investigations, evals, Excel/CSV via DuckDB, FastAPI SSE, Streamlit UI, MCP server, Docker |
| [coding-agent](coding-agent) | Kaarigar, a Claude Code-style AI coding agent in the terminal: PydanticAI tools, diffs with approvals, /undo, a Docker sandbox and a command guard, parallel helper sub-agents with live token/cost metrics, slash commands, skills and MCP (local + DeepWiki/Context7), Rich + prompt_toolkit UI |
| [drive-sheets-automation](drive-sheets-automation) | Back up a folder to Google Drive (only changed files, md5) and log every run to Google Sheets with gspread; OAuth drive.file scope, cron / Task Scheduler |
| [price-tracker](price-tracker) | Game price tracker: compare Steam (India), GOG and CheapShark stores, ₹ conversion, SQLite history, Telegram price-drop alerts, matplotlib chart, cron |
| [file-organizer](file-organizer) | Automatic file organizer: sort Downloads by type and month, dry run first, safe name clashes, undo log, live mode with watchdog |
| [jev-plays-game](jev-plays-game) | Jev plays a game: an AI plays our own Flappy-style pygame game (Gap Flyer) about 10 times a second, with threads and the latency fix (ask about where the bird will be, drop stale answers) |
| [jev-browser-agent](jev-browser-agent) | Browser agent with Jev + Playwright: type a command, a real Chromium window clicks, types and searches; asks you when Jev is unsure or a button looks risky (demo shop checkout) |
| [agentic-rag](agentic-rag) | Production agentic RAG over arXiv papers (7-part course): Docker Compose, FastAPI, Postgres, an Airflow pipeline, OpenSearch BM25 + vector + RRF hybrid search, cited answers, Redis cache, Langfuse tracing, a LangGraph agent (guardrail, grade, rewrite) and a Gradio chat UI |
| [jev-snake-bfs](jev-snake-bfs) | Jev vs a 40-line BFS bot at Snake: pygame Snake, BFS explained from zero (queue, visited, parent arrows, shortest path), a live race with a scoreboard, and the tail check that stops BFS trapping itself |
| [sticker-miniapp](sticker-miniapp) | Sticker Studio, a Telegram Mini App: type an idea and AI draws a sticker (Nano Banana via OpenRouter), green-screen cut-out + white border + 512 px WebP with Pillow, FastAPI + initData HMAC check, MainButton/popups, a real Telegram sticker pack via the Bot API, WhatsApp sticker files and a YouTube thumbnail from any sticker |
| [llm-jev-cdm](llm-jev-cdm) | LLM vs Jev vs CDM: one support inbox read three ways (Claude Haiku writes text, TypeSafe's Jev picks answers, ScaleDown's constrained decoding model fills a form), a FastAPI + live scoreboard app racing 50 hand-labelled complaints, and the max_tokens thinking trap |
| [opusclip](opusclip) | Build your own OpusClip: long video → 9:16 Shorts. faster-whisper word timestamps, an LLM picks the best moments (Pydantic-checked JSON), ffmpeg cuts with word-by-word captions |
| [pdf-chat-short](pdf-chat-short) | Chat with any PDF in 16 lines: Streamlit + Gemini via OpenRouter + pypdf (Short) |
| [sketch-to-site](sketch-to-site) | Sketch to website: a photo of a hand-drawn page → an animated HTML page with a vision LLM, in 24 lines (Short) |

These are teaching builds, not production replacements.
