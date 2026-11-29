import json
import os

import httpx

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")


def stream_research(question: str, depth: str):
    """Yield events from the backend's Server-Sent Events stream."""
    params = {"q": question, "depth": depth}
    with httpx.stream("GET", f"{API_URL}/research", params=params, timeout=None) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith("data:"):
                yield json.loads(line[5:])


def list_reports() -> list[dict]:
    return httpx.get(f"{API_URL}/reports").json()


def get_report(report_id: int) -> dict:
    return httpx.get(f"{API_URL}/reports/{report_id}").json()


def delete_report(report_id: int):
    httpx.delete(f"{API_URL}/reports/{report_id}")
