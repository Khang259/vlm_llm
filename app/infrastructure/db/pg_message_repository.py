from uuid import UUID

import psycopg

from app.domain.message import Message, Role, Status

INSERT_NEXT_SEQ = """
INSERT INTO messages (session_id, seq, role, content, status)
SELECT %s::uuid, COALESCE(MAX(seq), 0) + 1, %s, %s, %s
FROM messages WHERE session_id = %s::uuid
RETURNING seq
"""

SELECT_RECENT_OK = """
SELECT seq, role, content, status FROM messages
WHERE session_id = %s::uuid AND status = 'ok'
ORDER BY seq DESC
LIMIT %s
"""


class PgMessageRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def add(self, session_id: UUID, role: Role, content: str, status: Status) -> int:
        sid = str(session_id)
        with self._conn.transaction():
            row = self._conn.execute(
                INSERT_NEXT_SEQ, (sid, role.value, content, status.value, sid)
            ).fetchone()
            self._conn.execute(
                "UPDATE sessions SET updated_at = now() WHERE session_id = %s::uuid",
                (sid,),
            )
        return row[0]

    def list_recent_ok(self, session_id: UUID, limit: int) -> list[Message]:
        rows = self._conn.execute(SELECT_RECENT_OK, (str(session_id), limit)).fetchall()
        return [
            Message(seq=seq, role=Role(role), content=content, status=Status(status))
            for seq, role, content, status in reversed(rows)
        ]
