import time


class CircuitBreaker:
    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        open_seconds: float = 30.0,
        name: str = "default",
    ) -> None:
        self._failure_threshold = failure_threshold
        self._open_seconds = open_seconds
        self._name = name
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def name(self) -> str:
        return self._name

    def allow(self) -> bool:
        if self._opened_at is None:
            return True
        if time.monotonic() - self._opened_at >= self._open_seconds:
            self._opened_at = None
            self._failures = 0
            return True
        return False

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self._failure_threshold:
            self._opened_at = time.monotonic()

    def status(self) -> str:
        if self._opened_at is None:
            return "closed"
        if time.monotonic() - self._opened_at >= self._open_seconds:
            return "half_open"
        return "open"
