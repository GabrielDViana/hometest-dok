from dataclasses import dataclass
from decimal import Decimal

from debts.domain.interest import assess_debt
from debts.domain.models import AssessedDebt, normalize_plate
from debts.domain.payment import PaymentOption, build_payment_options
from debts.infrastructure.providers.chain import ProviderChain, default_chain


@dataclass(frozen=True)
class ConsultationResult:
    plate: str
    debts: list[AssessedDebt]
    options: list[PaymentOption]

    @property
    def total_original(self) -> Decimal:
        return sum((d.original_amount for d in self.debts), Decimal(0))

    @property
    def total_updated(self) -> Decimal:
        return sum((d.updated_amount for d in self.debts), Decimal(0))


class DebtConsultationService:
    """Caso de uso: valida placa, consulta provedores (fallback), aplica juros
    e monta as opções de pagamento."""

    def __init__(self, chain: ProviderChain | None = None):
        self.chain = chain or default_chain()

    def consult(self, raw_plate: str) -> ConsultationResult:
        plate = normalize_plate(raw_plate)
        canonical = self.chain.fetch(plate)
        assessed = [assess_debt(debt) for debt in canonical]
        options = build_payment_options(assessed)
        return ConsultationResult(plate=plate, debts=assessed, options=options)
