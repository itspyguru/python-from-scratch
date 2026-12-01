"""DataChai API: ask, investigate, re-run SQL, pins and history. Run: uvicorn backend.main:app --port 8000"""
import asyncio
import json
import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from analyst import db, guard
from analyst.agent import ask_async
from analyst.investigate import investigate
from backend import store

app = FastAPI(title="DataChai")


UPLOADS = Path(__file__).parent.parent / "data" / "uploads"


def source_path(source: str | None) -> str | None:
    """"shop" (or nothing) is the shop database; anything else is an uploaded file"""
    if not source or source == "shop":
        return None
    path = UPLOADS / f"{Path(source).name}.duckdb"
    if not path.exists():
        raise HTTPException(404, f"No uploaded data called {source!r}")
    return str(path)


class AskIn(BaseModel):
    question: str
    previous: list[dict] = []
    source: str = "shop"


class SqlIn(BaseModel):
    sql: str
    source: str = "shop"


class PinIn(BaseModel):
    title: str
    question: str
    sql: str
    chart: dict
    source: str = "shop"


def stream(work):
    """run `work(emit)` in the background and send every event it emits to the browser as it happens"""
    queue: asyncio.Queue = asyncio.Queue()

    async def emit(event: dict) -> None:
        await queue.put(event)

    async def runner():
        try:
            await work(emit)
        except Exception as e:
            await queue.put({"type": "error", "text": str(e)[:300]})
        await queue.put(None)

    async def events():
        task = asyncio.create_task(runner())
        while (event := await queue.get()) is not None:
            yield {"data": json.dumps(event, default=str)}
        await task

    return EventSourceResponse(events())


@app.post("/ask")
async def ask(body: AskIn):
    async def work(emit):
        answer, deps, usage = await ask_async(body.question, emit, body.previous, source_path(body.source))
        result = {**answer.model_dump(), "columns": deps.columns, "rows": [list(r) for r in deps.rows],
                  "queries": len(deps.tried), "tokens": usage.input_tokens + usage.output_tokens}
        result["id"] = store.save_history("ask", body.question, result)
        await emit({"type": "answer", "answer": result})
    return stream(work)


@app.post("/investigate")
async def investigate_route(body: AskIn):
    async def work(emit):
        report, findings = await investigate(body.question, emit, source_path(body.source))
        result = {"report": report.model_dump(), "findings": [f.model_dump() for f in findings]}
        result["id"] = store.save_history("investigate", body.question, result)
        await emit({"type": "done", "id": result["id"]})
    return stream(work)


@app.post("/sql")
def run_sql(body: SqlIn):
    """re-run SQL the user edited by hand: same guard, same read-only connection as the AI gets"""
    d = db.connect(source_path(body.source))
    try:
        safe = guard.check(body.sql, d.tables(), dialect=d.dialect)
        cols, rows = d.run(safe)
    except Exception as e:
        raise HTTPException(400, str(e))
    return {"sql": safe, "columns": cols, "rows": [list(r) for r in rows]}


OVERVIEW_SQL = {
    "Revenue this year": "SELECT strftime('%Y-%m', o.order_date) AS m, SUM(t.items - o.discount) AS v FROM orders o JOIN (SELECT order_id, SUM(quantity * unit_price) AS items FROM order_items GROUP BY order_id) t ON t.order_id = o.id WHERE o.status = 'delivered' AND o.order_date >= '2026-01-01' GROUP BY m ORDER BY m",
    "Orders this year": "SELECT strftime('%Y-%m', order_date) AS m, COUNT(*) AS v FROM orders WHERE order_date >= '2026-01-01' GROUP BY m ORDER BY m",
    "New customers": "SELECT strftime('%Y-%m', signup_date) AS m, COUNT(*) AS v FROM customers WHERE signup_date >= '2026-01-01' GROUP BY m ORDER BY m",
    "Return rate": "SELECT strftime('%Y-%m', order_date) AS m, ROUND(100.0 * AVG(status = 'returned'), 1) AS v FROM orders WHERE order_date >= '2026-01-01' GROUP BY m ORDER BY m",
}


@app.get("/overview")
def overview():
    """the four numbers on the home screen, each with a month-by-month sparkline"""
    d = db.connect()
    out = []
    for title, sql in OVERVIEW_SQL.items():
        _cols, rows = d.run(sql)
        series = [r[1] for r in rows]
        total = series[-1] if title == "Return rate" else sum(series)
        out.append({"title": title, "value": total, "series": series, "months": [r[0] for r in rows]})
    return out


@app.get("/schema")
def schema(source: str = "shop"):
    d = db.connect(source_path(source))
    return {t: d.describe(t) for t in d.tables()}


@app.get("/sources")
def sources():
    return [{"id": "shop", "label": "Kulhad & Co shop"}] + [
        {"id": p.stem, "label": p.stem.replace("_", " ")} for p in sorted(UPLOADS.glob("*.duckdb"))]


@app.post("/upload")
def upload(file: UploadFile):
    """a CSV or Excel file becomes its own read-only DuckDB database the analyst can query"""
    if Path(file.filename).suffix.lower() not in (".csv", ".xlsx", ".xls"):
        raise HTTPException(400, "Upload a .csv or .xlsx file")
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / Path(file.filename).name
        with local.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        target = db.load_upload(local, UPLOADS)
    d = db.connect(str(target))
    return {"id": target.stem, "tables": {t: d.describe(t) for t in d.tables()}}


@app.get("/history")
def history():
    return store.list_history()


@app.get("/history/{hid}")
def history_item(hid: int):
    item = store.get_history(hid)
    if not item:
        raise HTTPException(404, "not found")
    return item


@app.get("/pins")
def pins():
    """every pin re-runs its SQL, so the dashboard always shows today's numbers"""
    out = []
    for p in store.list_pins():
        cols, rows = db.connect(source_path(p["source"])).run(p["sql"])
        out.append({**p, "columns": cols, "rows": [list(r) for r in rows]})
    return out


@app.post("/pins")
def add_pin(body: PinIn):
    return {"id": store.add_pin(body.title, body.question, body.sql, body.chart, body.source)}


@app.delete("/pins/{pid}")
def delete_pin(pid: int):
    store.delete_pin(pid)
    return {"ok": True}
