from __future__ import annotations

from dataclasses import dataclass
from time import monotonic


@dataclass
class CircuitBreaker:
    max_failures: int = 3
    cooldown_seconds: int = 180
    failures: int = 0
    opened_at: float | None = None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        return monotonic() - self.opened_at > self.cooldown_seconds

    def success(self) -> None:
        self.failures = 0
        self.opened_at = None

    def fail(self) -> None:
        self.failures += 1
        if self.failures >= self.max_failures:
            self.opened_at = monotonic()
