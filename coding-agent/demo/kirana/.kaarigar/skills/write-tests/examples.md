```python
def test_first50_applies_at_exactly_300():
    cart = Cart([Item("atta", 300, 1)])
    assert apply_coupon(cart, "FIRST50") == 250

def test_split_three_ways_keeps_every_paisa():
    shares = split(100, 3)
    assert round(sum(shares), 2) == 100
```
