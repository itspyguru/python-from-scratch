# DataChai: an AI data analyst for your database

Ask your data questions in plain English. DataChai finds the right tables, checks the real values, writes the SQL,
runs it (read-only), fixes its own mistakes, and answers with a chart and the numbers. Ask it *why* something happened
and it runs several checks in parallel and writes a short report.

Built in the pyGuru series **Real-World AI Agents with Python** (episode 4).

```
 Streamlit UI ──HTTP/SSE──▶ FastAPI ──▶ PydanticAI analyst ──tools──▶ read-only database
 (Ask, Investigate,          (stream steps,   (describe_table,          (SQLite shop, or DuckDB
  Dashboard)                  history, pins)   column_values, run_sql)    from your CSV / Excel)
                                   ▲
 Claude Code ──MCP──▶ mcp_server ──┘
```

## What it does

- **Ask:** an answer in one sentence, a chart, the SQL (which you can edit and re-run), the data, and follow-up
  questions. You can pin any chart to the Dashboard.
- **Investigate:** a planner splits a "why" question into checks. Sub-analysts run them in parallel. A reviewer asks
  for deeper checks where something looks off, and a writer turns the findings into a cited report.
- **Your own data:** upload a CSV or Excel file. Each file or sheet becomes a table in a read-only DuckDB database.
- **Safe by design:**
  - The file is opened read-only.
  - An SQLite authorizer allows reads only.
  - A 5-second query timeout stops slow queries.
  - A sqlglot check allows exactly one SELECT, on known tables, with a LIMIT.
  - `python safety_check.py` tries to break it.
- **Measured:** `python evals/run.py` asks 20 questions with hand-checked answers and prints a score.

## Run it

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                       # add your OpenRouter key
python data/make_db.py                     # builds data/shop.db (a made-up tea shop, 2 years of orders)

uvicorn backend.main:app --port 8000       # terminal 1
streamlit run frontend/app.py              # terminal 2 -> http://localhost:8501
```

Try it from the terminal:

```bash
python ask.py "Which 5 cities brought the most revenue this year?"
python why.py "Why did revenue drop in July 2026?"
```

## Use it from Claude Code (MCP)

```bash
claude mcp add datachai -- $(pwd)/venv/bin/python $(pwd)/mcp_server/server.py
```

Tools: `list_data`, `ask_data`, `investigate_why`.

## Docker

```bash
docker build -t datachai .
docker run --rm -p 127.0.0.1:8501:8501 --env-file .env datachai
```

## The demo data

`data/make_db.py` builds a seeded, made-up shop: "Kulhad & Co", an Indian online tea and snacks brand, with about
10.6k customers and 27.7k orders from Jan 2025 to Nov 2026. A few stories are hidden in it for the analyst to find. One
is a July 2026 revenue dip, caused by the best seller being out of stock for three weeks. There are four more.

`data/make_sample_excel.py` builds `data/samples/fitzone_gym.xlsx` (gym members + payments) to try the upload.

## Model

The default is `anthropic/claude-haiku-5.5` through OpenRouter, about ₹0.25 per question. Change `MODEL` in `.env`.
