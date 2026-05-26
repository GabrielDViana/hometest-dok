import pytest

from debts.domain.exceptions import AllProvidersUnavailableError
from debts.domain.models import CanonicalDebt
from debts.infrastructure.providers.base import (
    DebtProvider,
    ProviderError,
    ProviderUnavailable,
)
from debts.infrastructure.providers.chain import ProviderChain
from debts.infrastructure.providers.resilience import (
    CircuitBreaker,
    ResilientProvider,
)


class StubProvider(DebtProvider):
    def __init__(self, name, debts=None, error=None):
        self.name = name
        self._debts = debts or []
        self._error = error
        self.calls = 0

    def fetch(self, plate):
        self.calls += 1
        if self._error:
            raise self._error
        return self._debts


class FlakyProvider(DebtProvider):
    """Falha as primeiras `fail_times` chamadas, depois tem sucesso."""

    def __init__(self, name, fail_times):
        self.name = name
        self._fail_times = fail_times
        self.calls = 0

    def fetch(self, plate):
        self.calls += 1
        if self.calls <= self._fail_times:
            raise ProviderUnavailable("timeout simulado")
        return []


class TestRetry:
    def test_retries_then_succeeds(self):
        inner = FlakyProvider("p", fail_times=2)
        provider = ResilientProvider(inner, retries=2, sleep=lambda d: None)
        assert provider.fetch("ABC1234") == []
        assert inner.calls == 3

    def test_exhausts_retries_and_raises_unavailable(self):
        inner = FlakyProvider("p", fail_times=5)
        provider = ResilientProvider(inner, retries=2, sleep=lambda d: None)
        with pytest.raises(ProviderUnavailable):
            provider.fetch("ABC1234")
        assert inner.calls == 3

    def test_parse_error_is_not_retried(self):
        inner = StubProvider("p", error=ProviderError("payload inválido"))
        provider = ResilientProvider(inner, retries=3, sleep=lambda d: None)
        with pytest.raises(ProviderUnavailable):
            provider.fetch("ABC1234")
        assert inner.calls == 1


class TestCircuitBreaker:
    def test_opens_after_threshold_and_short_circuits(self):
        clock = [0.0]
        breaker = CircuitBreaker(
            failure_threshold=1, recovery_timeout=30, clock=lambda: clock[0]
        )
        inner = StubProvider("p", error=ProviderUnavailable("down"))
        provider = ResilientProvider(
            inner, retries=0, breaker=breaker, sleep=lambda d: None
        )

        with pytest.raises(ProviderUnavailable):
            provider.fetch("ABC1234")
        assert inner.calls == 1

        # Circuito aberto: não chama o inner novamente.
        with pytest.raises(ProviderUnavailable):
            provider.fetch("ABC1234")
        assert inner.calls == 1

    def test_half_open_after_recovery_timeout(self):
        clock = [0.0]
        breaker = CircuitBreaker(
            failure_threshold=1, recovery_timeout=30, clock=lambda: clock[0]
        )
        inner = FlakyProvider("p", fail_times=1)
        provider = ResilientProvider(
            inner, retries=0, breaker=breaker, sleep=lambda d: None
        )

        with pytest.raises(ProviderUnavailable):
            provider.fetch("ABC1234")  # abre o circuito

        clock[0] = 31  # passa o tempo de recuperação
        assert provider.fetch("ABC1234") == []  # half-open -> sucesso
        assert inner.calls == 2


class TestFallbackChain:
    def test_falls_back_to_next_provider(self):
        a = StubProvider("a", error=ProviderUnavailable("down"))
        b = StubProvider("b", debts=[CanonicalDebt("IPVA", None, None)])
        chain = ProviderChain([a, b])
        assert chain.fetch("ABC1234") == b._debts
        assert a.calls == 1 and b.calls == 1

    def test_empty_result_is_success_no_fallback(self):
        a = StubProvider("a", debts=[])
        b = StubProvider("b", error=ProviderUnavailable("down"))
        chain = ProviderChain([a, b])
        assert chain.fetch("ABC1234") == []
        assert b.calls == 0

    def test_all_fail_raises_503_error(self):
        a = StubProvider("a", error=ProviderUnavailable("down"))
        b = StubProvider("b", error=ProviderError("bad payload"))
        chain = ProviderChain([a, b])
        with pytest.raises(AllProvidersUnavailableError):
            chain.fetch("ABC1234")
