from dataclasses import dataclass, field

from app.domain.document import Citation


@dataclass(frozen=True)
class TurnMeta:
    citations: list[Citation] = field(default_factory=list)
    model_version: str | None = None
    latency_ms: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost_usd: float | None = None
