import time
from collections.abc import Callable

from app.domain.tool import ReadTool, ToolCall, ToolResult
from app.infrastructure.ops.chaos import ChaosConfig, maybe_break_tool
from app.infrastructure.ops.circuit_breaker import CircuitBreaker
from app.infrastructure.ops.feature_flags import FeatureFlags
from app.infrastructure.ops.pii import redact_pii


class RunTools:
    def __init__(
        self,
        tools: list[ReadTool],
        *,
        max_steps: int,
        timeout_sec: float,
        notify: Callable[[str], None],
        flags: FeatureFlags | None = None,
        circuit: CircuitBreaker | None = None,
        chaos: ChaosConfig | None = None,
    ) -> None:
        self._tools = {tool.spec.name: tool for tool in tools}
        self._max_steps = max_steps
        self._timeout_sec = timeout_sec
        self._notify = notify
        self._flags = flags or FeatureFlags()
        self._circuit = circuit or CircuitBreaker(name="read_tools")
        self._chaos = chaos or ChaosConfig()
        self.last_results: list[ToolResult] = []

    def catalog(self) -> list[dict]:
        return [
            {
                "name": tool.spec.name,
                "description": tool.spec.description,
                "parameters": tool.spec.parameters,
                "scopes": list(tool.spec.scopes),
            }
            for tool in self._tools.values()
            if self._flags.tool_enabled(tool.spec.name)
        ]

    def execute(self, calls: list[ToolCall], user_id: str) -> list[ToolResult]:
        results: list[ToolResult] = []
        if not self._flags.read_tools:
            disabled = ToolResult(
                name="read_tools",
                arguments={},
                ok=False,
                output="",
                error="Feature flag FF_READ_TOOLS đang tắt.",
                latency_ms=0,
            )
            self.last_results = [disabled]
            self._notify(f"[tool] {disabled.error}")
            return self.last_results

        if not self._circuit.allow():
            blocked = ToolResult(
                name="read_tools",
                arguments={},
                ok=False,
                output="",
                error=f"Circuit breaker {self._circuit.status()}, tạm dừng tool đọc.",
                latency_ms=0,
            )
            self.last_results = [blocked]
            self._notify(f"[tool] {blocked.error}")
            return self.last_results

        deadline = time.monotonic() + self._timeout_sec
        for index, call in enumerate(calls[: self._max_steps], start=1):
            if time.monotonic() > deadline:
                timed_out = ToolResult(
                    name=call.name,
                    arguments=call.arguments,
                    ok=False,
                    output="",
                    error=(
                        f"Đã vượt giới hạn thời gian công cụ "
                        f"({self._timeout_sec:.0f}s), dừng tại bước {index}."
                    ),
                    latency_ms=0,
                )
                results.append(timed_out)
                self._notify(f"[tool] timeout: {timed_out.error}")
                self._circuit.record_failure()
                break

            if not self._flags.tool_enabled(call.name):
                result = ToolResult(
                    name=call.name,
                    arguments=call.arguments,
                    ok=False,
                    output="",
                    error=f"Feature flag đang tắt cho tool '{call.name}'.",
                    latency_ms=0,
                )
                results.append(result)
                self._notify(f"[tool] disabled: {call.name}")
                continue

            tool = self._tools.get(call.name)
            if tool is None:
                result = ToolResult(
                    name=call.name,
                    arguments=call.arguments,
                    ok=False,
                    output="",
                    error=f"Không có công cụ tên '{call.name}'.",
                    latency_ms=0,
                )
                results.append(result)
                self._notify(f"[tool] unknown: {call.name}")
                continue

            started = time.perf_counter()
            try:
                maybe_break_tool(self._chaos, call.name)
                output = tool.run(call.arguments, user_id)
                result = ToolResult(
                    name=call.name,
                    arguments=call.arguments,
                    ok=True,
                    output=output,
                    error=None,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )
                self._circuit.record_success()
                self._notify(
                    f"[tool] ok {call.name} args={redact_pii(str(call.arguments))} "
                    f"latency_ms={result.latency_ms}"
                )
            except Exception as exc:
                self._circuit.record_failure()
                result = ToolResult(
                    name=call.name,
                    arguments=call.arguments,
                    ok=False,
                    output="",
                    error=str(exc),
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )
                self._notify(f"[tool] lỗi {call.name}: {redact_pii(str(exc))}")
            results.append(result)

        self.last_results = results
        return results
