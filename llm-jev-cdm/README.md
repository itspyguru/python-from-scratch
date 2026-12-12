# LLM vs Jev vs CDM: one support inbox, read three ways

Fifty customer complaints, each read by three kinds of model at the same time, with a live scoreboard:

- **LLM**: Claude Haiku 5.5 writes the answer as text, and we dig the JSON out of it.
- **Jev**: TypeSafe's `typesafe/jev-1.14` picks one answer per question (category, urgency), with a confidence. It never writes text.
- **CDM**: ScaleDown Toolcall (`scaledown/toolcall:free`), a constrained decoding model, can only fill our ticket form.

All three run through one OpenRouter key.

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # paste your OpenRouter key
python triage.py              # one complaint, all three engines, in the terminal
uvicorn app:app --port 8000   # the Triage app: open http://localhost:8000, then "Run this complaint" or "Race all 50"
```

| File | What it does |
|---|---|
| `triage.py` | `ask_llm()`, `ask_jev()`, `ask_cdm()`: every one returns the same ticket plus time (ms) and cost |
| `complaints.py` | the 50 complaints and the right answer for each (category, urgency, order ID, amount), labelled by hand |
| `app.py` | FastAPI: the complaint list (without answers), and one route that runs an engine and checks every field |
| `static/` | the page: inbox, three engine cards with live timers, the scoreboard |

What we measured (12 Dec 2026): Jev answered in about 0.3 s against about 1.3 s for Haiku, at about a quarter of the cost.
Against a big model (Opus) Jev was about 7x faster and 145x cheaper. So the "200x" is a cost story, not a speed story.
Watch out for `max_tokens`: on newer models the thinking counts towards it, so a small budget can return `content: None`.

Font: Plus Jakarta Sans, SIL Open Font License (`static/fonts/OFL-PlusJakartaSans.txt`).
