from datetime import datetime

import requests
from airflow.sdk import dag, task

API = "http://api:8000"


@dag(schedule="0 6 * * *", start_date=datetime(2026, 12, 1), catchup=False)
def arxiv_ingest():
    @task
    def check_api():
        requests.get(f"{API}/health", timeout=10).raise_for_status()

    @task
    def ingest():
        response = requests.post(f"{API}/ingest", timeout=1800)
        response.raise_for_status()
        return response.json()

    @task
    def report(result):
        print(f"new papers: {result['new']}, failed: {result['failed']}, total papers: {result['total']}")
        if result["total"] == 0:
            raise ValueError("the papers table is empty")

    result = ingest()
    check_api() >> result
    report(result)


arxiv_ingest()
