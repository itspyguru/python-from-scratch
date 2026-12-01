"""Talk to the FastAPI backend. stream() yields every event the backend sends while it works."""
import json
import os

import httpx

API = os.getenv("API_URL", "http://localhost:8000")


def stream(path: str, body: dict):
    with httpx.stream("POST", f"{API}{path}", json=body, timeout=None) as r:
        for line in r.iter_lines():
            if line.startswith("data:"):
                yield json.loads(line[5:].strip())


def get(path: str):
    return httpx.get(f"{API}{path}", timeout=60).json()


def post(path: str, body: dict):
    r = httpx.post(f"{API}{path}", json=body, timeout=60)
    return r.status_code, r.json()


def delete(path: str):
    return httpx.delete(f"{API}{path}", timeout=30).json()


def upload(name: str, data: bytes):
    r = httpx.post(f"{API}/upload", files={"file": (name, data)}, timeout=120)
    return r.status_code, r.json()
