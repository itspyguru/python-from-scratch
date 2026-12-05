from kirana.bill import Bill, Item


def make():
    b = Bill()
    b.add(Item("Masala chai 250g", 120, qty=2, category="food"))
    b.add(Item("Bhujia", 60, qty=1, category="snacks"))
    return b


def test_subtotal_counts_quantity():
    assert make().subtotal() == 300


def test_gst_by_category():
    assert make().gst() == 19.2   # 240 x 5% + 60 x 12%


def test_total_with_first50():
    b = make(); b.coupon = "first50"
    assert b.total() == 269.2     # 300 + 19.2 - 50
