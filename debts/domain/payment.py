from dataclasses import dataclass
from decimal import Decimal

from .models import AssessedDebt
from .rounding import money

INSTALLMENT_OPTIONS = (1, 6, 12)
MONTHLY_RATE = Decimal("0.025")
PIX_FACTOR = Decimal("0.95")


@dataclass(frozen=True)
class Installment:
    quantity: int
    value: Decimal


@dataclass(frozen=True)
class PaymentOption:
    kind: str
    base: Decimal
    pix_amount: Decimal
    installments: list[Installment]


def pix_amount(base: Decimal) -> Decimal:
    return money(base * PIX_FACTOR)


def installment_value(base: Decimal, n: int) -> Decimal:
    """Valor da parcela: 1x à vista; demais via Price/PMT a 2,5% a.m."""
    if n == 1:
        return money(base)
    factor = (Decimal(1) + MONTHLY_RATE) ** n
    pmt = base * MONTHLY_RATE * factor / (factor - Decimal(1))
    return money(pmt)


def _option(kind: str, base: Decimal) -> PaymentOption:
    base = money(base)
    return PaymentOption(
        kind=kind,
        base=base,
        pix_amount=pix_amount(base),
        installments=[Installment(n, installment_value(base, n)) for n in INSTALLMENT_OPTIONS],
    )


def build_payment_options(debts: list[AssessedDebt]) -> list[PaymentOption]:
    options = [_option("TOTAL", sum((d.updated_amount for d in debts), Decimal(0)))]

    # Agrupa por tipo preservando a ordem de primeira ocorrência.
    by_type: dict[str, Decimal] = {}
    for debt in debts:
        by_type[debt.type] = by_type.get(debt.type, Decimal(0)) + debt.updated_amount

    for debt_type, total in by_type.items():
        options.append(_option(f"SOMENTE_{debt_type}", total))

    return options
