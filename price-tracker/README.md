# Game price tracker: compare Steam, GOG and more, alert on Telegram

`tracker.py` checks the price of each game in a watchlist on Steam (Indian prices), GOG and every store CheapShark
lists (Epic, Humble, Fanatical, Green Man Gaming and others). It converts dollars to rupees (frankfurter.dev), prints a
comparison with the cheapest store, keeps every price in SQLite, sends a Telegram message when a price is at or below
your target or lower than ever before, and draws the price history with `--chart`.

## Run it

1. Make a Telegram bot with @BotFather and copy its token. Send your bot a message, then open
   `https://api.telegram.org/bot<token>/getUpdates` to find your chat id.
2. Install and run:

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then fill in TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID
python tracker.py               # check prices now
python tracker.py --chart       # draw chart.png from the history
```

Edit `WATCHLIST` in `tracker.py`: the Steam app id is in the Steam store URL, the GOG slug is in the GOG URL.

## Run it every day

- Linux/Mac: `crontab -e`, then `0 9 * * * cd /path/to/price-tracker && venv/bin/python tracker.py`
- Windows: Task Scheduler → Create Basic Task → Daily → program `venv\Scripts\python.exe`, argument `tracker.py`,
  "Start in" this folder.

Uses public store APIs only (CheapShark asks every client to send a descriptive User-Agent). Amazon and Flipkart forbid
scraping in their terms, so they are not used. These are teaching builds, not production replacements.
