# Browser agent with Jev + Playwright (pyGuru Build #10)

Type a command, and a real Chromium window does it: clicks links, types into boxes, presses Enter.
Every step is a **decision** by Jev (TypeSafe's System One model, through OpenRouter): which action,
which element, is it risky. Jev never writes text; it only picks from options our code gives it,
and returns a probability for each one. Our code decides what to do with those numbers: act, ask
you first, or stop.

Inspired by [moritzkremb/jev-voice-browser](https://github.com/moritzkremb/jev-voice-browser) (MIT, Node, voice).
This one is Python and typed commands, about 200 lines.

```bash
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium

# .env (never commit it)
echo "OPENROUTER_API_KEY=sk-or-..." > .env

python jev.py                       # one test decision: "refund" with its probability
python page_reader.py https://books.toscrape.com    # the elements the agent can see
python agent.py https://books.toscrape.com          # then type commands at "You:"
```

Commands we tested (8–9 Dec 2026):

| Start URL | You type | What happens |
|---|---|---|
| https://books.toscrape.com | `open the travel category and then the book about the Himalayas` | Travel (0.90–0.94) → It's Only the Himalayas (0.99) → done |
| https://books.toscrape.com | `open a good book for a long train journey` | Travel only 0.47–0.52 → **asks you** → The Great Railway Bazaar (0.75) → done |
| https://en.wikipedia.org | `search wikipedia for masala chai` | types "masala chai" → click the suggestion or press Enter (Jev ~0.45, asks) → Masala chai article → done |
| https://www.saucedemo.com | `log in with username standard_user and password secret_sauce`, then `add the backpack to the cart and open the cart`, then `checkout as Ravi Kumar with pin code 411001` | logs in, adds, fills Ravi / Kumar / 411001; **Finish** scores risky 0.82–0.85 → asks you before placing the (demo) order |

books.toscrape.com and saucedemo.com are public practice sites built for scraping and test automation.
Each decision takes about 0.4–0.9 s and costs about $0.00002–0.00018; the four commands above cost about $0.0017 in total.

Files:
- `jev.py`: `ask_jev(state, questions)`, one POST to `https://openrouter.ai/api/alpha/decisions`.
- `page_reader.py`: Playwright's AI snapshot (`page.aria_snapshot(mode="ai")`) → a list of `{id, role, name}`
  (at most 150; Jev's Choice takes at most 255 options).
- `agent.py`: the questions (action, target, risky), the thresholds (`SURE = 0.6`, `RISKY = 0.7`) and the loop.

Limits: Jev only sees element names, not pictures or prices ("the cheapest book" gets ~0.46 for the wrong link,
so the agent asks). Up to 10 steps per command. Don't log in to real accounts with it; the risky check is a seat
belt, not a guarantee.
