# Sticker Studio: an AI sticker + thumbnail maker as a Telegram Mini App

Describe a sticker → Nano Banana 2 Lite draws it on a green screen → Python cuts it out, adds a white border and makes a
512 × 512 WebP → add the stickers to Telegram as a real pack in one tap, or download WhatsApp-ready files. It can also
turn any sticker into a 16:9 YouTube thumbnail.

pyGuru Build (itspyguru), planned for 30 Dec 2026. Research: `../../sticker-miniapp-research.md`.

## Run it

```bash
python -m venv venv && venv/bin/pip install -r requirements.txt
cp .env.example .env          # fill in the keys
venv/bin/uvicorn app:app --port 8000      # the server + the Mini App page
cloudflared tunnel --url http://localhost:8000   # gives you an https URL → put it in PUBLIC_URL
venv/bin/python bot.py        # /start + the "Stickers" menu button
```

To work on the UI in a normal browser, run the server with `ALLOW_DEV=1` and open http://localhost:8000.

## Files

| File | Lines | What it does |
|---|---|---|
| `ai.py` | 60 | One OpenRouter call that returns an image; styles; the green-screen prompt; thumbnail edit |
| `draw.py` | 11 | Try ai.py from the terminal: `python draw.py "a chai cup"` → raw.png + the cost |
| `stickers.py` | 43 | cut_out (green key + de-spill) → add_outline (white border) → fit (512 canvas) → to_webp (≤ 100 KB) |
| `cut.py` | 14 | Try stickers.py on raw.png: step1/2/3 PNGs + sticker.webp |
| `app.py` | 154 | FastAPI: check_init_data (HMAC), /api/generate, /api/stickers, /api/pack, /api/whatsapp, /api/thumbnail, /files/… |
| `bot.py` | 25 | /start with a web_app button + the "Stickers" menu button |
| `static/index.html` | 131 | Layout: compose card, stage, collection, detail and export sheets (pre-written) |
| `static/style.css` | 213 | Telegram theme variables only → light and dark for free (pre-written) |
| `static/ui.js` | 114 | Screen helpers: tiles, sheets, toasts, select mode (pre-written) |
| `static/app.js` | 134 | api(), MainButton/BackButton/haptics, generate, export to Telegram/WhatsApp, thumbnail (typed in the video) |

## What the video types and what it shows

Full length (owner, TG 10365): every Python file and `static/app.js` are typed and explained line by line;
`index.html`, `style.css` and `ui.js` are pre-written and toured section by section.
