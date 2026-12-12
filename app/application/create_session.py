from uuid import UUID

from app.domain.repositories import SessionRepository


class CreateSession:
    def __init__(self, sessions: SessionRepository) -> None:
        self._sessions = sessions

    def execute(self, user_id: str) -> UUID:
        return self._sessions.create(user_id)
