"""Chạy kiểm tra chaos/circuit không cần GPU."""

from app.infrastructure.llm.model_gateway import ModelGateway, SafeFallbackModel
from app.infrastructure.ops.chaos import ChaosConfig
from app.infrastructure.ops.circuit_breaker import CircuitBreaker


def main() -> None:
    circuit = CircuitBreaker(failure_threshold=2, open_seconds=5, name="chaos")
    gateway = ModelGateway(
        SafeFallbackModel(),
        SafeFallbackModel(),
        timeout_sec=1,
        max_retries=2,
        backoff_base=0.01,
        model_version="primary",
        circuit=circuit,
        chaos=ChaosConfig(model_timeout=True),
        on_event=print,
    )
    out = gateway.generate(
        [{"role": "user", "content": [{"type": "text", "text": "ping"}]}],
        8,
    )
    print("output:", out)
    print("circuit:", circuit.status(), "fallback:", gateway.used_fallback)
    print("PASS chaos_check")


if __name__ == "__main__":
    main()
