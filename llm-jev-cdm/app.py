"""The support inbox: a FastAPI server around triage.py, plus the page in static/."""
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from complaints import COMPLAINTS
from triage import ENGINES

NAMES = ["Priya Nair", "Rahul Verma", "Ananya Iyer", "Vikram Singh", "Sneha Kulkarni", "Arjun Mehta", "Kavya Reddy",
         "Rohan Das", "Meera Joshi", "Aditya Rao", "Ishita Ghosh", "Karan Malhotra", "Pooja Bhat", "Nikhil Jain",
         "Divya Menon", "Sameer Khan", "Neha Kapoor", "Manish Gupta", "Ritika Shah", "Aman Chawla"]
FIELDS = ["category", "urgency", "order_id", "amount"]
app = FastAPI(title="Complaint triage: LLM vs Jev vs CDM")


@app.get("/api/complaints")
def complaints():
    return [{"id": i, "name": NAMES[i % len(NAMES)], "text": c["text"]} for i, c in enumerate(COMPLAINTS)]


def same(field, got, want):
    if field == "order_id":
        return (got or "").lstrip("#").upper() == (want or "").upper()
    if field == "amount":
        return (got is None and want is None) or (got is not None and want is not None and abs(float(got) - want) < 0.5)
    return str(got).lower() == str(want).lower()


def run_one(engine, i):
    truth = COMPLAINTS[i]
    try:
        result = ENGINES[engine](truth["text"])
    except Exception as error:   # a failed call still shows up in the scoreboard
        return {"engine": engine, "id": i, "error": str(error)[:200]}
    ticket = result["ticket"]
    result["check"] = {f: same(f, ticket.get(f), truth[f]) for f in FIELDS if f in ticket}
    result["truth"] = {f: truth[f] for f in FIELDS}
    return {"engine": engine, "id": i, **result}


class Run(BaseModel):
    id: int
    engines: list[str] = list(ENGINES)


@app.post("/api/run")
def run(body: Run):
    """Send one complaint to every engine at the same time, so the race is fair."""
    with ThreadPoolExecutor(len(body.engines)) as pool:
        return list(pool.map(lambda e: run_one(e, body.id), body.engines))


@app.post("/api/run/{engine}")
def run_engine(engine: str, body: Run):
    return run_one(engine, body.id)


app.mount("/", StaticFiles(directory="static", html=True), name="static")
