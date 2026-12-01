"""python safety_check.py : try to break the database the way a confused (or tricked) AI might, and watch every attempt fail"""
from analyst import db, guard

shop = db.connect()
attacks = [
    "DELETE FROM orders",
    "SELECT * FROM orders; DROP TABLE customers",
    "UPDATE products SET price = 1",
    "SELECT name, sql FROM sqlite_master",
    "SELECT * FROM orders WHERE status = 'delivered",
]
for sql in attacks:
    try:
        guard.check(sql, shop.tables())
        print("ALLOWED ", sql)
    except guard.UnsafeSQL as e:
        print("BLOCKED ", sql, "\n   ->", e)

# even if a bad query got past the guard, the database itself says no
try:
    shop.con.execute("DELETE FROM orders")
except Exception as e:
    print("\nDatabase says:", e)
