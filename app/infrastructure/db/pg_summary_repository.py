from uuid import UUID

import psycopg

from app.domain.summary import SessionSummary

SELECT_LATEST = """
SELECT version, covers_up_to_seq, content FROM session_summaries
WHERE session_id = %s::uuid
ORDER BY version DESC
LIMIT 1
"""

INSERT_NEXT_VERSION = """
INSERT INTO session_summaries (session_id, version, covers_up_to_seq, content)
SELECT %s::uuid, COALESCE(MAX(version), 0) + 1, %s, %s
FROM session_summaries WHERE session_id = %s::uuid
RETURNING version
"""


class PgSummaryRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def latest(self, session_id: UUID) -> SessionSummary | None:
        row = self._conn.execute(SELECT_LATEST, (str(session_id),)).fetchone()
        if row is None:
            return None
        return SessionSummary(version=row[0], covers_up_to_seq=row[1], content=row[2])

    def add(
        self, session_id: UUID, covers_up_to_seq: int, content: str
    ) -> SessionSummary:
        sid = str(session_id)
        row = self._conn.execute(
            INSERT_NEXT_VERSION, (sid, covers_up_to_seq, content, sid)
        ).fetchone()
        return SessionSummary(
            version=row[0], covers_up_to_seq=covers_up_to_seq, content=content
        )
