import logging
import time
from typing import Callable

from debts.domain.models import CanonicalDebt

from .base import DebtProvider, ProviderError, ProviderUnavailable

logger = logging.getLogger("debts.providers")


class CircuitBreaker:
    """Circuit breaker simples (closed -> open -> half-open)."""

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._clock = clock
        self._failures = 0
        self._opened_at: float | None = None

    def allow(self) -> bool:
        if self._opened_at is None:
            return True
        if self._clock() - self._opened_at >= self.recovery_timeout:
            return True  # half-open: permite uma tentativa de recuperação.
        return False

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self._opened_at = self._clock()


class ResilientProvider(DebtProvider):
    """Decorator que adiciona retry com backoff e circuit breaker a um provedor."""

    def __init__(
        self,
        inner: DebtProvider,
        retries: int = 2,
        backoff_base: float = 0.1,
        breaker: CircuitBreaker | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.inner = inner
        self.name = inner.name
        self.retries = retries
        self.backoff_base = backoff_base
        self.breaker = breaker or CircuitBreaker()
        self._sleep = sleep

    def fetch(self, plate: str) -> list[CanonicalDebt]:
        if not self.breaker.allow():
            raise ProviderUnavailable(f"{self.name}: circuit aberto")

        last_error: ProviderError | None = None
        for attempt in range(self.retries + 1):
            try:
                result = self.inner.fetch(plate)
                self.breaker.record_success()
                return result
            except ProviderUnavailable as exc:
                last_error = exc
                if attempt < self.retries:
                    delay = self.backoff_base * (2 ** attempt)
                    logger.warning(
                        "provider retry",
                        extra={"provider": self.name, "attempt": attempt + 1, "delay": delay},
                    )
                    self._sleep(delay)
                    continue
            except ProviderError as exc:
                # Erro determinístico (ex.: parsing): não adianta repetir.
                last_error = exc
                break

        self.breaker.record_failure()
        raise ProviderUnavailable(str(last_error)) from last_error
