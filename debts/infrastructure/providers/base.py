from abc import ABC, abstractmethod

from debts.domain.models import CanonicalDebt


class ProviderError(Exception):
    """Falha ao consultar/parsear a resposta de um provedor."""


class ProviderUnavailable(ProviderError):
    """Provedor indisponível (timeout, erro de rede, 5xx)."""


class DebtProvider(ABC):
    """Port de saída: contrato que todo adapter de provedor deve cumprir."""

    name: str

    @abstractmethod
    def fetch(self, plate: str) -> list[CanonicalDebt]:
        """Retorna débitos canônicos ou lança ProviderUnavailable."""
