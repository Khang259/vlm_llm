import time
from collections.abc import Callable, Iterator

from app.domain.gateways import ChatModel
from app.infrastructure.ops.chaos import ChaosConfig, maybe_break_model
from app.infrastructure.ops.circuit_breaker import CircuitBreaker

FALLBACK_TEXT = (
    "Hệ thống đang gặp sự cố khi gọi model chính. "
    "Vui lòng thử lại sau hoặc liên hệ kênh hỗ trợ."
)


class SafeFallbackModel:
    model_version = "safe-fallback"

    def generate(self, messages: list[dict], max_new_tokens: int) -> str:
        return FALLBACK_TEXT

    def generate_stream(
        self, messages: list[dict], max_new_tokens: int
    ) -> Iterator[str]:
        yield FALLBACK_TEXT


class ModelGateway:
    def __init__(
        self,
        primary: ChatModel,
        fallback: ChatModel | None,
        *,
        timeout_sec: float,
        max_retries: int,
        backoff_base: float,
        model_version: str,
        on_event: Callable[[str], None] | None = None,
        circuit: CircuitBreaker | None = None,
        chaos: ChaosConfig | None = None,
    ) -> None:
        self._primary = primary
        self._fallback = fallback or SafeFallbackModel()
        self._timeout_sec = timeout_sec
        self._max_retries = max_retries
        self._backoff_base = backoff_base
        self._model_version = model_version
        self._on_event = on_event or (lambda _msg: None)
        self._circuit = circuit or CircuitBreaker(name="model")
        self._chaos = chaos or ChaosConfig()
        self.last_model_version = model_version
        self.used_fallback = False

    @property
    def model_version(self) -> str:
        return self.last_model_version

    def generate(self, messages: list[dict], max_new_tokens: int) -> str:
        parts = list(self.generate_stream(messages, max_new_tokens))
        return "".join(parts)

    def generate_stream(
        self, messages: list[dict], max_new_tokens: int
    ) -> Iterator[str]:
        self.used_fallback = False
        if not self._circuit.allow():
            self._on_event(
                f"[gateway] circuit {self._circuit.status()} → fallback ngay"
            )
            self.used_fallback = True
            self.last_model_version = getattr(
                self._fallback, "model_version", "fallback"
            )
            yield from self._fallback.generate_stream(messages, max_new_tokens)
            return

        last_error: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                maybe_break_model(self._chaos)
                yield from self._stream_with_timeout(
                    self._primary, messages, max_new_tokens
                )
                self._circuit.record_success()
                self.last_model_version = self._model_version
                return
            except Exception as exc:
                last_error = exc
                self._circuit.record_failure()
                self._on_event(
                    f"[gateway] Lần {attempt}/{self._max_retries} lỗi: {exc} "
                    f"(circuit={self._circuit.status()})"
                )
                if attempt < self._max_retries:
                    delay = self._backoff_base * (2 ** (attempt - 1))
                    self._on_event(f"[gateway] Retry sau {delay:.1f}s")
                    time.sleep(delay)

        self._on_event(f"[gateway] Chuyển fallback sau lỗi: {last_error}")
        self.used_fallback = True
        self.last_model_version = getattr(
            self._fallback, "model_version", "fallback"
        )
        yield from self._fallback.generate_stream(messages, max_new_tokens)

    def _stream_with_timeout(
        self,
        model: ChatModel,
        messages: list[dict],
        max_new_tokens: int,
    ) -> Iterator[str]:
        deadline = time.monotonic() + self._timeout_sec
        for chunk in model.generate_stream(messages, max_new_tokens):
            if time.monotonic() > deadline:
                raise TimeoutError(
                    f"Model vượt timeout {self._timeout_sec:.0f}s"
                )
            yield chunk
