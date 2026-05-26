import json
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Callable

from debts.domain.models import CanonicalDebt

from .base import DebtProvider, ProviderError, ProviderUnavailable
from .data import is_unavailable, raw_debts_for

Transport = Callable[[str], str]


def _default_transport(plate: str) -> str:
    """Simula a resposta JSON do Provedor A."""
    if is_unavailable(plate):
        raise ProviderUnavailable(f"provider_a indisponível para {plate}")
    return json.dumps(
        {"vehicle": plate, "debts": raw_debts_for(plate)},
        ensure_ascii=False,
    )


class ProviderA(DebtProvider):
    """Adapter do Provedor A (formato JSON)."""

    name = "provider_a"

    def __init__(self, transport: Transport | None = None):
        self._transport = transport or _default_transport

    def fetch(self, plate: str) -> list[CanonicalDebt]:
        raw = self._transport(plate)
        try:
            data = json.loads(raw)
            return [
                CanonicalDebt(
                    type=item["type"],
                    amount=Decimal(str(item["amount"])),
                    due_date=date.fromisoformat(item["due_date"]),
                )
                for item in data.get("debts", [])
            ]
        except (json.JSONDecodeError, KeyError, InvalidOperation, ValueError, TypeError) as exc:
            raise ProviderError(f"resposta inválida do {self.name}") from exc
