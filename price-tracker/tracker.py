"""Game price tracker: compare one game across Steam, GOG and other stores, keep the history, alert on a drop.

Run:   python tracker.py           # check prices now, save them, alert on Telegram
       python tracker.py --chart   # draw the price history to chart.png
"""
import os
import sqlite3
import sys
from datetime import datetime

import requests
from dotenv import load_dotenv

load_dotenv()

# What we watch: the Steam app id, the GOG slug, and the price we'd happily pay (in rupees).
WATCHLIST = [
    {"name": "Stardew Valley", "steam": 413150, "gog": "stardew_valley", "target": 400},
    {"name": "Hollow Knight", "steam": 367520, "gog": "hollow_knight", "target": 500},
    {"name": "Cyberpunk 2077", "steam": 1091500, "gog": None, "target": 1000},
]

HEADERS = {"User-Agent": "pyGuruPriceTracker/1.0"}  # CheapShark asks every client to name itself
DB = "prices.db"


def steam_price(app_id):
    """Steam's public store API (JSON). cc=in gives the Indian price in paise."""
    url = "https://store.steampowered.com/api/appdetails"
    params = {"appids": app_id, "cc": "in", "filters": "price_overview"}
    data = requests.get(url, params=params, headers=HEADERS, timeout=20).json()
    price = data[str(app_id)]["data"]["price_overview"]
    return price["final"] / 100  # 89900 paise -> 899.0 rupees


def gog_price(slug, name):
    """GOG's catalog search, the call gog.com/games makes. Prices come back in US dollars."""
    url = "https://catalog.gog.com/v1/catalog"
    params = {"query": f"like:{name}", "limit": 10, "productType": "in:game"}
    data = requests.get(url, params=params, headers=HEADERS, timeout=20).json()
    for product in data["products"]:
        if product["slug"] == slug:
            return float(product["price"]["finalMoney"]["amount"])
    return None


def cheapshark_deals(app_id):
    """CheapShark is a free, official API that compares many stores at once (US dollars)."""
    base = "https://www.cheapshark.com/api/1.0"
    stores = requests.get(f"{base}/stores", headers=HEADERS, timeout=20).json()
    store_names = {s["storeID"]: s["storeName"] for s in stores}
    games = requests.get(f"{base}/games", params={"steamAppID": app_id}, headers=HEADERS, timeout=20).json()
    if not games:
        return {}
    game = requests.get(f"{base}/games", params={"id": games[0]["gameID"]}, headers=HEADERS, timeout=20).json()
    return {store_names[d["storeID"]]: float(d["price"]) for d in game["deals"]}


def usd_to_inr():
    data = requests.get("https://api.frankfurter.dev/v1/latest", params={"base": "USD", "symbols": "INR"}, timeout=20).json()
    return data["rates"]["INR"]


def compare(game, rate):
    """One price per store, all in rupees."""
    prices = {"Steam (India)": steam_price(game["steam"])}
    if game["gog"]:
        usd = gog_price(game["gog"], game["name"])
        if usd is not None:
            prices["GOG"] = round(usd * rate)
    for store, usd in cheapshark_deals(game["steam"]).items():
        if store != "Steam":  # CheapShark's Steam price is the US one; we already have India's
            prices.setdefault(store, round(usd * rate))
    return prices


def save(game, prices):
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS prices (checked_at TEXT, game TEXT, store TEXT, price REAL)")
    now = datetime.now().isoformat(timespec="minutes")
    con.executemany("INSERT INTO prices VALUES (?, ?, ?, ?)", [(now, game, s, p) for s, p in prices.items()])
    con.commit()
    con.close()


def lowest_before(game):
    """The cheapest price we had ever seen for this game before today's check."""
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS prices (checked_at TEXT, game TEXT, store TEXT, price REAL)")
    row = con.execute("SELECT MIN(price) FROM prices WHERE game = ?", (game,)).fetchone()
    con.close()
    return row[0]


def send_telegram(text):
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("  (no Telegram settings in .env, so no alert sent)")
        return False
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", data={"chat_id": chat_id, "text": text}, timeout=20)
    return r.ok


def check():
    rate = usd_to_inr()
    print(f"1 USD = ₹{rate:.2f}\n")
    for game in WATCHLIST:
        prices = compare(game, rate)
        store, best = min(prices.items(), key=lambda item: item[1])
        print(game["name"])
        for s, p in sorted(prices.items(), key=lambda item: item[1]):
            print(f"  {s:<20} ₹{p:>8,.0f}{'  <- cheapest' if s == store else ''}")
        before = lowest_before(game["name"])
        save(game["name"], prices)
        if best <= game["target"] or (before is not None and best < before):
            if send_telegram(f"Price drop: {game['name']} is ₹{best:,.0f} on {store} (your target ₹{game['target']:,})"):
                print("  -> alert sent on Telegram")
        print()


def chart():
    import matplotlib.pyplot as plt

    con = sqlite3.connect(DB)
    rows = con.execute(
        "SELECT game, checked_at, MIN(price) FROM prices GROUP BY game, checked_at ORDER BY checked_at").fetchall()
    con.close()
    for name in sorted({r[0] for r in rows}):
        points = [(r[1], r[2]) for r in rows if r[0] == name]
        plt.plot([p[0] for p in points], [p[1] for p in points], marker="o", label=name)
    plt.ylabel("Cheapest price (₹)")
    plt.xticks(rotation=30, ha="right")
    plt.legend()
    plt.tight_layout()
    plt.savefig("chart.png")
    print("saved chart.png")


if __name__ == "__main__":
    chart() if "--chart" in sys.argv else check()
