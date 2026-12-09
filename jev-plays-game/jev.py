"""Ask Jev (TypeSafe's System One model on OpenRouter) one question: flap or wait?"""
import os

import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("OPENROUTER_API_KEY")
URL = "https://openrouter.ai/api/alpha/decisions"

QUESTIONS = {
    "move": {
        "type": "choice",
        "criteria": {
            "flap": "jump up now",
            "wait": "do nothing and let the bird fall",
        },
        "instructions": "Keep the bird in the middle of the gap. "
                        "If it is below the gap and falling, jump. If it is above the gap or rising, wait.",
    }
}

session = requests.Session()   # keeps one connection open, so every call after the first is faster


def ask_jev(state):
    """Send the game state, get back Jev's choice, its probabilities and what the call cost."""
    response = session.post(
        URL,
        headers={"Authorization": f"Bearer {API_KEY}"},
        json={"model": "typesafe/jev-1.14", "state": state, "questions": QUESTIONS},
        timeout=10,
    )
    response.raise_for_status()
    data = response.json()
    move = data["answers"]["move"]
    return move["choice"], move["probabilities"], data["usage"]["cost"]


if __name__ == "__main__":
    print(ask_jev({"bird": "far below the gap", "bird_is": "falling"}))
