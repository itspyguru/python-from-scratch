import pytest
from kirana.coupons import coupon_discount


def test_first50_at_exactly_300():
    assert coupon_discount("FIRST50", 300) == 50


def test_first50_below_300():
    assert coupon_discount("FIRST50", 299) == 0


def test_chai10_is_capped_at_100():
    assert coupon_discount("CHAI10", 2500) == 100


def test_chai10_small_order():
    assert coupon_discount("CHAI10", 400) == 40


def test_unknown_coupon():
    with pytest.raises(ValueError):
        coupon_discount("FREE", 100)
