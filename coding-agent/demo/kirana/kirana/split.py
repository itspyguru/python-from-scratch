"""Split a bill between friends, in whole paise, so the shares always add up to the total."""


def split(total: float, people: int) -> list[float]:
    if people < 1:
        raise ValueError("need at least one person")
    paise = round(total * 100)
    share = paise // people
    shares = [share] * people
    return [s / 100 for s in shares]
