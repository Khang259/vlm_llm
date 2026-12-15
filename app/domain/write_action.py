from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class WriteProposal:
    tool_name: str
    arguments: dict[str, Any]
    summary: str
    idempotency_key: str


@dataclass(frozen=True)
class WriteAction:
    action_id: int
    session_id: UUID
    user_id: str
    tool_name: str
    arguments: dict[str, Any]
    idempotency_key: str
    status: str
    summary: str
    result_ref: str | None
    undo_until: datetime | None
