"""A tiny kirana-store billing module: items, GST, coupons and splitting a bill."""
from dataclasses import dataclass, field

GST_RATES = {"food": 0.05, "snacks": 0.12, "household": 0.18}


@dataclass
class Item:
    name: str
    price: float      # price of one unit, before GST
    qty: int = 1
    category: str = "food"


@dataclass
class Bill:
    items: list[Item] = field(default_factory=list)
    coupon: str | None = None

    def add(self, item: Item) -> None:
        self.items.append(item)

    def subtotal(self) -> float:
        return sum(i.price for i in self.items)

    def gst(self) -> float:
        total = 0.0
        for i in self.items:
            total += i.price * i.qty * GST_RATES[i.category]
        return round(total, 2)

    def discount(self) -> float:
        from kirana.coupons import coupon_discount
        return coupon_discount(self.coupon, self.subtotal())

    def total(self) -> float:
        return round(self.subtotal() + self.gst() - self.discount(), 2)
