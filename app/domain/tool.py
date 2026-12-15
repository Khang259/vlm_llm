from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    scopes: tuple[str, ...]


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    name: str
    arguments: dict[str, Any]
    ok: bool
    output: str
    error: str | None = None
    latency_ms: int = 0

    def to_trace_dict(self) -> dict[str, Any]:
        return {
            "tool": self.name,
            "arguments": self.arguments,
            "ok": self.ok,
            "output": self.output[:2000],
            "error": self.error,
            "latency_ms": self.latency_ms,
        }


class ReadTool(Protocol):
    spec: ToolSpec

    def run(self, arguments: dict[str, Any], user_id: str) -> str: ...
