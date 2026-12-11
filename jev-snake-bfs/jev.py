"""Ask Jev (TypeSafe's System One model on OpenRouter) one question: which way should the snake go?"""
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
            "up": "move one cell up",
            "down": "move one cell down",
            "left": "move one cell left",
            "right": "move one cell right",
        },
        "instructions": "You are the snake. Move towards the food. "
                        "Never move into a cell that is a wall or your body.",
    }
}

session = requests.Session()   # keeps one connection open, so every call after the first is faster


def ask_jev(state):
    """Send the snake's situation, get back Jev's choice, its probabilities and what the call cost."""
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
    print(ask_jev({"food": "3 cells up and 2 cells left", "heading": "right",
                   "up": "free", "down": "free", "left": "your body", "right": "wall"}))
