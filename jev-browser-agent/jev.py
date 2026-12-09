import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

URL = "https://openrouter.ai/api/alpha/decisions"
MODEL = "typesafe/jev-1.14"


def ask_jev(state, questions):
    headers = {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}
    body = {"model": MODEL, "state": state, "questions": questions}

    start = time.time()
    response = requests.post(URL, headers=headers, json=body, timeout=30)
    seconds = time.time() - start

    if response.status_code != 200:
        print(response.text[:300])
    response.raise_for_status()
    data = response.json()
    return data["answers"], data["usage"]["cost"], seconds


if __name__ == "__main__":
    state = "My order arrived broken, I want my money back"
    questions = {
        "topic": {
            "type": "choice",
            "instructions": "What is the customer asking for in this message?",
            "criteria": {"refund": None, "delivery": None, "other": None},
        }
    }
    answers, cost, seconds = ask_jev(state, questions)
    print(answers)
    print(f"cost ${cost:.6f}, {seconds:.2f} s")
