"""The app's own small database: question history and pinned charts. Separate from the shop data, which stays read-only."""
import json
import sqlite3
from pathlib import Path

PATH = Path(__file__).parent.parent / "data" / "app.db"


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(PATH)
    con.row_factory = sqlite3.Row
    con.executescript("""
    CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, question TEXT NOT NULL, result TEXT NOT NULL,
        created TEXT NOT NULL DEFAULT (datetime('now')));
    CREATE TABLE IF NOT EXISTS pins (
        id INTEGER PRIMARY KEY, title TEXT NOT NULL, question TEXT NOT NULL, sql TEXT NOT NULL, chart TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'shop',
        created TEXT NOT NULL DEFAULT (datetime('now')));
    """)
    return con


def save_history(kind: str, question: str, result: dict) -> int:
    with connect() as con:
        return con.execute("INSERT INTO history (kind, question, result) VALUES (?, ?, ?)",
                           (kind, question, json.dumps(result, default=str))).lastrowid


def list_history(limit: int = 30) -> list[dict]:
    with connect() as con:
        rows = con.execute("SELECT id, kind, question, created FROM history ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]


def get_history(hid: int) -> dict | None:
    with connect() as con:
        r = con.execute("SELECT * FROM history WHERE id = ?", (hid,)).fetchone()
        return {**dict(r), "result": json.loads(r["result"])} if r else None


def add_pin(title: str, question: str, sql: str, chart: dict, source: str = "shop") -> int:
    with connect() as con:
        return con.execute("INSERT INTO pins (title, question, sql, chart, source) VALUES (?, ?, ?, ?, ?)",
                           (title, question, sql, json.dumps(chart), source)).lastrowid


def list_pins() -> list[dict]:
    with connect() as con:
        return [{**dict(r), "chart": json.loads(r["chart"])} for r in con.execute("SELECT * FROM pins ORDER BY id")]


def delete_pin(pid: int) -> None:
    with connect() as con:
        con.execute("DELETE FROM pins WHERE id = ?", (pid,))
