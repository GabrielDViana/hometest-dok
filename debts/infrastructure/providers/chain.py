import logging

from debts.domain.exceptions import AllProvidersUnavailableError
from debts.domain.models import CanonicalDebt

from ..logging import mask_plate
from .base import DebtProvider, ProviderError
from .provider_a import ProviderA
from .provider_b import ProviderB
from .resilience import ResilientProvider

logger = logging.getLogger("debts.providers")


class ProviderChain:
    """Orquestra o fallback: tenta os provedores na ordem configurada."""

    def __init__(self, providers: list[DebtProvider]):
        self.providers = providers

    def fetch(self, plate: str) -> list[CanonicalDebt]:
        masked = mask_plate(plate)
        for provider in self.providers:
            try:
                debts = provider.fetch(plate)
                logger.info(
                    "provider success",
                    extra={"provider": provider.name, "plate": masked, "debts": len(debts)},
                )
                return debts
            except ProviderError as exc:
                logger.warning(
                    "provider failed, trying fallback",
                    extra={"provider": provider.name, "plate": masked, "reason": str(exc)},
                )
                continue
        raise AllProvidersUnavailableError()


def default_chain() -> ProviderChain:
    """Cadeia padrão de produção: Provedor A -> Provedor B, ambos resilientes."""
    return ProviderChain(
        [
            ResilientProvider(ProviderA()),
            ResilientProvider(ProviderB()),
        ]
    )
