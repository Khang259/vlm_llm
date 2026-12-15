from typing import Protocol
from uuid import UUID

from app.domain.document import DocumentChunk
from app.domain.message import Message, Role, Status
from app.domain.summary import SessionSummary
from app.domain.turn_meta import TurnMeta


class SessionRepository(Protocol):
    def create(self, user_id: str) -> UUID: ...


class MessageRepository(Protocol):
    def add(
        self,
        session_id: UUID,
        role: Role,
        content: str,
        status: Status,
        meta: TurnMeta | None = None,
    ) -> int: ...

    def list_recent_ok(self, session_id: UUID, limit: int) -> list[Message]: ...

    def list_ok_after(self, session_id: UUID, seq: int) -> list[Message]: ...

    def list_ok(self, session_id: UUID) -> list[Message]: ...

    def nth_user_ok(self, session_id: UUID, n: int) -> Message | None: ...


class SummaryRepository(Protocol):
    def latest(self, session_id: UUID) -> SessionSummary | None: ...

    def add(
        self, session_id: UUID, covers_up_to_seq: int, content: str
    ) -> SessionSummary: ...


class EmbeddingRepository(Protocol):
    def save(self, message_id: int, embedding: list[float], model: str) -> None: ...

    def search(
        self, session_id: UUID, embedding: list[float], limit: int
    ) -> list[Message]: ...


class DocumentRepository(Protocol):
    def find_by_path(self, source_path: str) -> int | None: ...

    def create(self, title: str, source_path: str, status: str = "approved") -> int: ...

    def title_of(self, document_id: int) -> str: ...


class ChunkRepository(Protocol):
    def replace_all(
        self,
        document_id: int,
        chunks: list[tuple[str, str, int, int]],
    ) -> list[int]: ...

    def list_for_user(self, user_id: str) -> list[DocumentChunk]: ...

    def list_documents_for_user(self, user_id: str) -> list[tuple[int, str, int]]: ...

    def list_by_pages(
        self, user_id: str, page_start: int, page_end: int
    ) -> list[DocumentChunk]: ...

    def search_vector(
        self,
        user_id: str,
        embedding: list[float],
        limit: int,
        max_distance: float = 0.55,
    ) -> list[DocumentChunk]: ...


class ToolTraceRepository(Protocol):
    def add_many(
        self,
        session_id: UUID,
        message_id: int | None,
        results: list,
    ) -> None: ...


class ChunkEmbeddingRepository(Protocol):
    def save(self, chunk_id: int, embedding: list[float], model: str) -> None: ...


class AclRepository(Protocol):
    def grant_read(self, user_id: str, document_id: int) -> None: ...

    def can_read(self, user_id: str, document_id: int) -> bool: ...
