from uuid import UUID

import psycopg

from app.domain.message import Message, Role, Status

INSERT_EMBEDDING = """
INSERT INTO message_embeddings (message_id, embedding, model)
VALUES (%s, %s::vector, %s)
ON CONFLICT (message_id) DO UPDATE
SET embedding = EXCLUDED.embedding, model = EXCLUDED.model
"""

SEARCH_SIMILAR = """
SELECT m.seq, m.role, m.content, m.status
FROM message_embeddings e
JOIN messages m ON m.message_id = e.message_id
WHERE m.session_id = %s::uuid AND m.status = 'ok'
ORDER BY e.embedding <=> %s::vector
LIMIT %s
"""


class PgEmbeddingRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def save(self, message_id: int, embedding: list[float], model: str) -> None:
        self._conn.execute(INSERT_EMBEDDING, (message_id, _to_vector(embedding), model))

    def search(
        self, session_id: UUID, embedding: list[float], limit: int
    ) -> list[Message]:
        rows = self._conn.execute(
            SEARCH_SIMILAR, (str(session_id), _to_vector(embedding), limit)
        ).fetchall()
        return [
            Message(seq=seq, role=Role(role), content=content, status=Status(status))
            for seq, role, content, status in rows
        ]


def _to_vector(embedding: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in embedding) + "]"
