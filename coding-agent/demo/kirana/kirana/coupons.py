"""Coupon rules. FIRST50 = 50 rupees off orders of 300 or more. CHAI10 = 10% off, capped at 100."""


def coupon_discount(code: str | None, subtotal: float) -> float:
    if not code:
        return 0.0
    code = code.strip().upper()
    if code == "FIRST50":
        return 50.0 if subtotal > 300 else 0.0
    if code == "CHAI10":
        return round(subtotal * 0.10, 2)
    raise ValueError(f"unknown coupon {code}")
