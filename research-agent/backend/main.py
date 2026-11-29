import json
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from sse_starlette import EventSourceResponse

from backend import database
from research.pipeline import stream_research


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    yield


app = FastAPI(title="pyGuru Research API", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/research")
async def research(
    q: str = Query(min_length=5, max_length=300),
    depth: Literal["quick", "deep"] = "quick",
):
    async def events():
        async for event in stream_research(q, depth):
            if event["type"] == "done":
                event["result"]["id"] = database.save_report(event["result"])
            yield {"event": event["type"], "data": json.dumps(event)}

    return EventSourceResponse(events())


@app.get("/reports")
def reports():
    return database.list_reports()


@app.get("/reports/{report_id}")
def report(report_id: int):
    found = database.get_report(report_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return found


@app.delete("/reports/{report_id}")
def delete(report_id: int):
    if not database.delete_report(report_id):
        raise HTTPException(status_code=404, detail="Report not found")
    return {"deleted": report_id}
