from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Callable
from xml.etree import ElementTree

from debts.domain.models import CanonicalDebt

from .base import DebtProvider, ProviderError, ProviderUnavailable
from .data import is_unavailable, raw_debts_for

Transport = Callable[[str], str]


def _default_transport(plate: str) -> str:
    """Simula a resposta XML do Provedor B."""
    if is_unavailable(plate):
        raise ProviderUnavailable(f"provider_b indisponível para {plate}")
    debts = raw_debts_for(plate)
    if not debts:
        # Sem débitos: elemento autofechado conforme exigido pelo enunciado.
        return f"<response><plate>{plate}</plate><debts/></response>"
    children = "".join(
        f"<debt><category>{d['type']}</category>"
        f"<value>{d['amount']}</value>"
        f"<expiration>{d['due_date']}</expiration></debt>"
        for d in debts
    )
    return f"<response><plate>{plate}</plate><debts>{children}</debts></response>"


class ProviderB(DebtProvider):
    """Adapter do Provedor B (formato XML)."""

    name = "provider_b"

    def __init__(self, transport: Transport | None = None):
        self._transport = transport or _default_transport

    def fetch(self, plate: str) -> list[CanonicalDebt]:
        raw = self._transport(plate)
        try:
            root = ElementTree.fromstring(raw)
            return [
                CanonicalDebt(
                    type=debt.findtext("category"),
                    amount=Decimal(debt.findtext("value")),
                    due_date=date.fromisoformat(debt.findtext("expiration")),
                )
                for debt in root.findall("./debts/debt")
            ]
        except (ElementTree.ParseError, InvalidOperation, ValueError, TypeError) as exc:
            raise ProviderError(f"resposta inválida do {self.name}") from exc
