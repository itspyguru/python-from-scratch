from kirana.split import split


def test_split_adds_up():
    shares = split(100, 3)
    assert round(sum(shares), 2) == 100


def test_split_is_fair():
    shares = split(100, 3)
    assert round(max(shares) - min(shares), 2) <= 0.01
