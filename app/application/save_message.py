from uuid import UUID

from app.domain.message import Role, Status
from app.domain.repositories import MessageRepository


class SaveMessage:
    def __init__(self, messages: MessageRepository) -> None:
        self._messages = messages

    def execute(
        self, session_id: UUID, role: Role, content: str, status: Status = Status.OK
    ) -> int:
        return self._messages.add(session_id, role, content, status)
