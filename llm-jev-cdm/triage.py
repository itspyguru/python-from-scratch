"""Read one customer complaint three ways: an LLM, Jev and a ScaleDown CDM.
Every function returns the same ticket: category, urgency, order_id, amount, plus how long it took and what it cost."""
import json
import os
import re
import time

import requests
from dotenv import load_dotenv

load_dotenv()
HEADERS = {"Authorization": f"Bearer {os.getenv('OPENROUTER_API_KEY')}"}
CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
JEV_URL = "https://openrouter.ai/api/alpha/decisions"
session = requests.Session()   # one open connection, so every call after the first is faster


def call(url, body):
    """POST to OpenRouter and time it."""
    start = time.perf_counter()
    response = session.post(url, headers=HEADERS, json=body, timeout=60)
    ms = (time.perf_counter() - start) * 1000
    response.raise_for_status()
    return response.json(), ms


# 1. The LLM: ask in plain English, get text back, dig the JSON out of it
PROMPT = """Read this customer complaint. Reply with JSON only:
{"category": "refund" | "replacement" | "delivery" | "other",
 "urgency": "high" | "normal",
 "order_id": string or null,
 "amount": number or null}
urgency is high if the customer is angry, it is a repeat problem, the item is dangerous, or money is stuck.

Complaint: """


def ask_llm(text, model="anthropic/claude-haiku-5.5"):
    data, ms = call(CHAT_URL, {"model": model, "max_tokens": 1500,
                               "messages": [{"role": "user", "content": PROMPT + text}]})
    reply = data["choices"][0]["message"]["content"] or ""
    found = re.search(r"\{.*\}", reply, re.S)          # the model may wrap the JSON in words
    ticket = json.loads(found.group(0)) if found else {}
    return {"ticket": ticket, "ms": ms, "cost": data["usage"]["cost"], "raw": reply}


# 2. Jev: no text at all, just pick an answer for each question
QUESTIONS = {
    "category": {"type": "choice", "criteria": {
        "refund": "wants their money back",
        "replacement": "wants a new or exchanged item",
        "delivery": "late, missing, lost or misdelivered parcel, or a delivery change",
        "other": "anything else: account, questions, feedback"}},
    "urgency": {"type": "choice", "criteria": {
        "high": "angry, a repeat problem, a dangerous item, or money stuck",
        "normal": "calm"}},
}


def ask_jev(text):
    data, ms = call(JEV_URL, {"model": "typesafe/jev-1.14", "state": {"complaint": text}, "questions": QUESTIONS})
    answers = data["answers"]
    ticket = {name: answers[name]["choice"] for name in QUESTIONS}
    confidence = min(answers[name]["confidence"] for name in QUESTIONS)
    return {"ticket": ticket, "ms": ms, "cost": data["usage"]["cost"], "confidence": confidence, "raw": answers}


# 3. The CDM: it can only answer by calling our tool, so the output always fits the form
TICKET_TOOL = {"type": "function", "function": {
    "name": "file_ticket",
    "description": "File a customer complaint as a support ticket",
    "parameters": {"type": "object", "required": ["category", "urgency", "order_id", "amount"], "properties": {
        "category": {"type": "string", "enum": ["refund", "replacement", "delivery", "other"]},
        "urgency": {"type": "string", "enum": ["high", "normal"],
                    "description": "high if angry, a repeat problem, a dangerous item, or money stuck"},
        "order_id": {"type": ["string", "null"]},
        "amount": {"type": ["number", "null"], "description": "rupees paid or to refund"}}}}}


def ask_cdm(text):
    data, ms = call(CHAT_URL, {"model": "scaledown/toolcall:free", "tools": [TICKET_TOOL], "tool_choice": "required",
                               "messages": [{"role": "user", "content": text}]})
    arguments = data["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]
    return {"ticket": json.loads(arguments), "ms": ms, "cost": data["usage"]["cost"], "raw": arguments}


ENGINES = {"llm": ask_llm, "jev": ask_jev, "cdm": ask_cdm}

if __name__ == "__main__":
    complaint = "Order #A10234, paid Rs 2,499. The speaker came cracked and won't charge. I want my money back. Second time!"
    for name, ask in ENGINES.items():
        result = ask(complaint)
        print(f"{name:4} {result['ms']:6.0f} ms  ${result['cost']:.6f}  {result['ticket']}")
