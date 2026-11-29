import json
import os
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from livekit import api
from pydantic import BaseModel, Field

from crm.database import connect, init_db

load_dotenv(Path(__file__).parent.parent / ".env")
OPENING_HOURS = ["10:00", "11:00", "12:00", "14:00", "15:00", "16:00", "17:00", "18:00"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Smile Dental CRM", lifespan=lifespan)


class Lead(BaseModel):
    name: str = Field(min_length=2)
    phone: str = Field(pattern=r"^\d{10}$")
    notes: str = ""


class Booking(BaseModel):
    phone: str = Field(pattern=r"^\d{10}$")
    service: str
    day: date
    time: str


class CallLog(BaseModel):
    room: str
    outcome: str
    transcript: list[dict]


@app.get("/")
def call_page():
    return FileResponse(Path(__file__).parent / "call.html")


@app.get("/token")
def token(room: str):
    jwt = (api.AccessToken(os.getenv("LIVEKIT_API_KEY"), os.getenv("LIVEKIT_API_SECRET"))
           .with_identity("caller").with_name("Caller")
           .with_grants(api.VideoGrants(room_join=True, room=room)).to_jwt())
    return {"token": jwt, "url": os.getenv("LIVEKIT_URL")}


@app.get("/slots")
def free_slots(day: date):
    if day.weekday() == 6:
        return {"day": day, "free": [], "note": "Closed on Sunday"}
    with connect() as conn:
        taken = {r["time"] for r in conn.execute("SELECT time FROM appointments WHERE day = ?", (day.isoformat(),))}
    return {"day": day, "free": [t for t in OPENING_HOURS if t not in taken]}


@app.post("/leads")
def save_lead(lead: Lead):
    with connect() as conn:
        conn.execute("""INSERT INTO leads (name, phone, notes) VALUES (?, ?, ?)
                        ON CONFLICT(phone) DO UPDATE SET name = excluded.name,
                        notes = leads.notes || ' ' || excluded.notes""", (lead.name, lead.phone, lead.notes))
        return dict(conn.execute("SELECT * FROM leads WHERE phone = ?", (lead.phone,)).fetchone())


@app.patch("/leads/{phone}")
def update_lead(phone: str, status: str, notes: str = ""):
    with connect() as conn:
        updated = conn.execute("UPDATE leads SET status = ?, notes = notes || ' ' || ? WHERE phone = ?",
                               (status, notes, phone)).rowcount
    if not updated:
        raise HTTPException(status_code=404, detail="Lead not found")
    return {"phone": phone, "status": status}


@app.post("/appointments")
def book(booking: Booking):
    if booking.time not in free_slots(booking.day)["free"]:
        raise HTTPException(status_code=409, detail=f"{booking.time} on {booking.day} is not free")
    with connect() as conn:
        lead = conn.execute("SELECT id FROM leads WHERE phone = ?", (booking.phone,)).fetchone()
        if lead is None:
            raise HTTPException(status_code=404, detail="Save the lead first")
        cur = conn.execute("INSERT INTO appointments (lead_id, service, day, time) VALUES (?, ?, ?, ?)",
                           (lead["id"], booking.service, booking.day.isoformat(), booking.time))
        conn.execute("UPDATE leads SET status = 'booked' WHERE id = ?", (lead["id"],))
        return {"id": cur.lastrowid, **booking.model_dump(mode="json")}


@app.get("/appointments")
def appointments():
    with connect() as conn:
        return [dict(r) for r in conn.execute("""SELECT a.id, l.name, l.phone, a.service, a.day, a.time
            FROM appointments a JOIN leads l ON l.id = a.lead_id ORDER BY a.day, a.time""")]


@app.get("/leads")
def leads():
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM leads ORDER BY id DESC")]


@app.post("/calls")
def log_call(call: CallLog):
    with connect() as conn:
        cur = conn.execute("INSERT INTO calls (room, started_at, outcome, transcript) VALUES (?, ?, ?, ?)",
                           (call.room, datetime.now().isoformat(timespec="seconds"), call.outcome,
                            json.dumps(call.transcript)))
        return {"id": cur.lastrowid}


@app.get("/calls")
def calls():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM calls ORDER BY id DESC").fetchall()
    return [{**dict(r), "transcript": json.loads(r["transcript"])} for r in rows]
