from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
from decimal import Decimal

from .exceptions import UnknownDebtTypeError
from .models import AssessedDebt, CanonicalDebt
from .rounding import money

# Data de referência fixa definida pelo enunciado.
REFERENCE_DATE: date = datetime(2024, 5, 10, tzinfo=timezone.utc).date()


class InterestStrategy(ABC):
    """Strategy de cálculo de juros simples por tipo de débito."""

    @abstractmethod
    def interest(self, amount: Decimal, days_overdue: int) -> Decimal:
        ...


class SimpleDailyInterest(InterestStrategy):
    """Juros simples diários, com teto opcional sobre o valor do juro."""

    daily_rate: Decimal
    cap_rate: Decimal | None = None

    def interest(self, amount: Decimal, days_overdue: int) -> Decimal:
        if days_overdue <= 0:
            return Decimal("0")
        accrued = amount * self.daily_rate * days_overdue
        if self.cap_rate is not None:
            accrued = min(accrued, amount * self.cap_rate)
        return accrued


class IPVAInterest(SimpleDailyInterest):
    daily_rate = Decimal("0.0033")
    cap_rate = Decimal("0.20")


class MultaInterest(SimpleDailyInterest):
    daily_rate = Decimal("0.01")
    cap_rate = None


# Registry para extensibilidade: novos tipos = registrar uma nova Strategy.
_REGISTRY: dict[str, InterestStrategy] = {
    "IPVA": IPVAInterest(),
    "MULTA": MultaInterest(),
}


def register_strategy(debt_type: str, strategy: InterestStrategy) -> None:
    _REGISTRY[debt_type.upper()] = strategy


def assess_debt(debt: CanonicalDebt, reference_date: date = REFERENCE_DATE) -> AssessedDebt:
    strategy = _REGISTRY.get(debt.type.upper())
    if strategy is None:
        raise UnknownDebtTypeError(debt.type)

    days_overdue = (reference_date - debt.due_date).days
    interest = money(strategy.interest(debt.amount, days_overdue))
    updated = money(debt.amount + interest)
    return AssessedDebt(
        type=debt.type,
        original_amount=money(debt.amount),
        updated_amount=updated,
        due_date=debt.due_date,
        days_overdue=days_overdue,
    )
