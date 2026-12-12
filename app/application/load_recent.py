from uuid import UUID

from app.application.model_message import to_model_message
from app.domain.message import Role
from app.domain.repositories import MessageRepository

MODEL_ROLES = {Role.USER, Role.ASSISTANT, Role.SYSTEM}


class LoadRecent:
    def __init__(self, messages: MessageRepository) -> None:
        self._messages = messages

    def execute(self, session_id: UUID, n: int) -> list[dict]:
        recent = self._messages.list_recent_ok(session_id, n)
        return [
            to_model_message(m.role.value, m.content)
            for m in recent
            if m.role in MODEL_ROLES
        ]
