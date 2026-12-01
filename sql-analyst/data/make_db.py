"""Build shop.db: two years of orders for "Kulhad & Co", a made-up Indian tea-and-snacks brand that sells online.

The data is random but seeded, so every run gives the same database. A few real-looking stories are hidden in it
for the analyst to find:
  1. Diwali: orders jump in the two weeks before Diwali (20 Oct 2025, 8 Nov 2026).
  2. July 2026 dip: the best seller, Masala Chai, was out of stock from 3 to 24 July 2026.
  3. Cash on delivery in Uttar Pradesh and Bihar gets returned far more often than UPI or card.
  4. The FIRST50 coupon (50% off) brings customers who rarely order again.
  5. Customers from Instagram come back more often than customers from Google ads.
"""
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

random.seed(42)
DB = Path(__file__).with_name("shop.db")
START, END = date(2025, 1, 1), date(2026, 11, 30)
DIWALI = [date(2025, 10, 20), date(2026, 11, 8)]
STOCKOUT = (date(2026, 7, 3), date(2026, 7, 24))

FIRST = ["Aarav", "Vivaan", "Aditya", "Ishaan", "Rohan", "Arjun", "Kabir", "Reyansh", "Ananya", "Diya", "Saanvi",
         "Aadhya", "Isha", "Meera", "Priya", "Neha", "Kavya", "Riya", "Tanvi", "Pooja", "Rahul", "Amit", "Sneha",
         "Vikram", "Nikhil", "Sanjay", "Lakshmi", "Farhan", "Zoya", "Imran", "Gurpreet", "Harleen", "Joseph", "Maria"]
LAST = ["Sharma", "Verma", "Patel", "Iyer", "Nair", "Reddy", "Gupta", "Singh", "Khan", "Das", "Mehta", "Joshi",
        "Kulkarni", "Deshpande", "Banerjee", "Chatterjee", "Pillai", "Menon", "Shah", "Agarwal", "Bose", "Rao"]
CITIES = [  # city, state, weight
    ("Mumbai", "Maharashtra", 14), ("Pune", "Maharashtra", 9), ("Bengaluru", "Karnataka", 13),
    ("Delhi", "Delhi", 12), ("Hyderabad", "Telangana", 8), ("Chennai", "Tamil Nadu", 7), ("Kolkata", "West Bengal", 6),
    ("Ahmedabad", "Gujarat", 6), ("Jaipur", "Rajasthan", 4), ("Lucknow", "Uttar Pradesh", 5),
    ("Kanpur", "Uttar Pradesh", 3), ("Patna", "Bihar", 4), ("Kochi", "Kerala", 3), ("Indore", "Madhya Pradesh", 3),
    ("Chandigarh", "Punjab", 3)]
CHANNELS = [("Instagram", 35), ("Google Ads", 30), ("Referral", 15), ("WhatsApp", 12), ("Organic", 8)]
PRODUCTS = [  # name, category, price, cost, popularity
    ("Masala Chai", "Tea", 349, 140, 30), ("Assam Gold", "Tea", 449, 190, 12), ("Kashmiri Kahwa", "Tea", 549, 240, 7),
    ("Elaichi Chai", "Tea", 329, 130, 11), ("Darjeeling First Flush", "Tea", 799, 380, 5),
    ("Ginger Lemon Tea", "Tea", 299, 115, 8), ("Bhujia Mix", "Snacks", 199, 85, 10), ("Banana Chips", "Snacks", 179, 70, 7),
    ("Khakhra Pack", "Snacks", 229, 95, 6), ("Nankhatai Cookies", "Snacks", 249, 100, 8),
    ("Diwali Gift Box", "Gift Box", 1499, 720, 2), ("Chai Lover Hamper", "Gift Box", 1999, 950, 2),
    ("Kulhad Set of 6", "Merch", 599, 260, 3), ("Steel Tea Strainer", "Merch", 149, 50, 3)]
COUPONS = [("FIRST50", 0.50), ("CHAI10", 0.10), ("FESTIVE20", 0.20)]


def pick(items, weight_index=-1):
    return random.choices(items, weights=[it[weight_index] for it in items])[0]


def season(d: date) -> float:
    """how busy a day is: slow growth, monsoon chai bump, Diwali rush, quiet after New Year"""
    f = 1.0 + (d - START).days / 700          # the brand grows over two years
    if d.month in (6, 7, 8):
        f *= 1.08                              # rainy days = chai days
    for dw in DIWALI:
        gap = (dw - d).days
        if 0 <= gap <= 14:
            f *= 2.4
    if d.month == 1 and d.day < 15:
        f *= 0.8
    if d.weekday() >= 5:
        f *= 1.2
    return f


def main() -> None:
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE customers (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL, state TEXT NOT NULL,
        signup_date DATE NOT NULL, channel TEXT NOT NULL);
    CREATE TABLE products (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
        price INTEGER NOT NULL, cost INTEGER NOT NULL);
    CREATE TABLE orders (
        id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id), order_date DATE NOT NULL,
        status TEXT NOT NULL, payment_method TEXT NOT NULL, coupon TEXT, discount INTEGER NOT NULL DEFAULT 0,
        shipping_fee INTEGER NOT NULL);
    CREATE TABLE order_items (
        id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
        product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL, unit_price INTEGER NOT NULL);
    CREATE TABLE marketing_spend (
        month TEXT NOT NULL, channel TEXT NOT NULL, amount INTEGER NOT NULL, PRIMARY KEY (month, channel));
    """)
    for i, p in enumerate(PRODUCTS, 1):
        con.execute("INSERT INTO products VALUES (?,?,?,?,?)", (i, p[0], p[1], p[2], p[3]))

    customers = []   # (id, state, channel, first_coupon, loyalty)
    weights = []
    orders, items = [], []
    oid = iid = 0
    d = START
    while d <= END:
        # new customers today, each places a first order
        for _ in range(int(random.gauss(9, 3) * season(d))):
            cid = len(customers) + 1
            city, state, _w = pick(CITIES)
            channel = pick(CHANNELS)[0]
            first_coupon = "FIRST50" if random.random() < 0.3 else None
            loyalty = {"Instagram": 0.020, "Referral": 0.022, "WhatsApp": 0.018, "Organic": 0.016, "Google Ads": 0.009}[channel]
            if first_coupon:
                loyalty *= 0.25                    # deal-hunters rarely come back
            con.execute("INSERT INTO customers VALUES (?,?,?,?,?,?)",
                        (cid, f"{random.choice(FIRST)} {random.choice(LAST)}", city, state, d.isoformat(), channel))
            customers.append((cid, state, channel, first_coupon, loyalty)); weights.append(loyalty)
            oid += 1; orders.append((oid, cid, d, state, first_coupon))
        # returning customers: loyal ones (higher weight) come back more often
        if customers:
            k = int(sum(weights) * season(d) * 0.22 + random.random())
            festive = any(0 <= (dw - d).days <= 14 for dw in DIWALI)
            for c in random.choices(customers, weights=weights, k=k):
                coupon = "FESTIVE20" if festive and random.random() < 0.5 else ("CHAI10" if random.random() < 0.15 else None)
                oid += 1; orders.append((oid, c[0], d, c[1], coupon))
        d += timedelta(days=1)

    for (oid, cid, d, state, coupon) in orders:
        if STOCKOUT[0] <= d <= STOCKOUT[1] and random.random() < 0.38:
            continue                               # came for Masala Chai, found it sold out, left without ordering
        n_lines = random.choices([1, 2, 3, 4], weights=[45, 32, 16, 7])[0]
        festive = any(0 <= (dw - d).days <= 14 for dw in DIWALI)
        chosen = set()
        for _ in range(n_lines):
            for _try in range(10):
                pi = PRODUCTS.index(pick(PRODUCTS))
                if PRODUCTS[pi][1] == "Gift Box" and not festive and random.random() < 0.85:
                    continue
                if PRODUCTS[pi][0] == "Masala Chai" and STOCKOUT[0] <= d <= STOCKOUT[1]:
                    continue                       # out of stock: nobody can buy it
                break
            if pi in chosen:
                continue
            chosen.add(pi)
            qty = random.choices([1, 2, 3, 5], weights=[60, 25, 10, 5])[0]
            iid += 1; items.append((iid, oid, pi + 1, qty, PRODUCTS[pi][2]))
        subtotal = sum(q * p for (_i, o, _p, q, p) in items[-len(chosen):]) if chosen else 0
        if not chosen:
            pi = PRODUCTS.index(("Elaichi Chai", "Tea", 329, 130, 11)); iid += 1
            items.append((iid, oid, pi + 1, 1, PRODUCTS[pi][2])); subtotal = PRODUCTS[pi][2]
        rate = dict(COUPONS).get(coupon, 0)
        discount = int(subtotal * rate)
        if coupon == "FIRST50":
            discount = min(discount, 300)
        payment = random.choices(["UPI", "Card", "COD"], weights=[58, 17, 25])[0]
        if state in ("Uttar Pradesh", "Bihar"):
            payment = random.choices(["UPI", "Card", "COD"], weights=[40, 8, 52])[0]
        ret = 0.04 if payment != "COD" else (0.28 if state in ("Uttar Pradesh", "Bihar") else 0.09)
        r = random.random()
        status = "returned" if r < ret else ("cancelled" if r < ret + 0.035 else "delivered")
        shipping = 0 if subtotal - discount >= 499 else 49
        con.execute("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?)",
                    (oid, cid, d.isoformat(), status, payment, coupon, discount, shipping))
    con.executemany("INSERT INTO order_items VALUES (?,?,?,?,?)", items)

    m = date(2025, 1, 1)
    while m <= END:
        for ch, base in [("Instagram", 90000), ("Google Ads", 140000), ("WhatsApp", 20000), ("Referral", 15000)]:
            boost = 2.2 if m.month in (10, 11) else 1.0
            con.execute("INSERT INTO marketing_spend VALUES (?,?,?)",
                        (m.strftime("%Y-%m"), ch, int(base * boost * random.uniform(0.85, 1.15) * (1 + (m - START).days / 900))))
        m = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
    con.commit()
    n = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ["customers", "orders", "order_items", "products", "marketing_spend"]}
    print(f"{DB.name}: " + ", ".join(f"{v:,} {k}" for k, v in n.items()))


if __name__ == "__main__":
    main()
