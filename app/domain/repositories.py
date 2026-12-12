from typing import Protocol
from uuid import UUID

from app.domain.message import Message, Role, Status


class SessionRepository(Protocol):
    def create(self, user_id: str) -> UUID: ...


class MessageRepository(Protocol):
    def add(self, session_id: UUID, role: Role, content: str, status: Status) -> int: ...

    def list_recent_ok(self, session_id: UUID, limit: int) -> list[Message]: ...
