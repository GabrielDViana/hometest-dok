from decimal import ROUND_HALF_UP, Decimal

CENTS = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    """Arredonda para 2 casas com política HALF_UP (afastando do zero)."""
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)
