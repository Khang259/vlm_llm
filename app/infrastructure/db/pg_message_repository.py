import json
from uuid import UUID

import psycopg

from app.domain.message import Message, Role, Status
from app.domain.turn_meta import TurnMeta

INSERT_NEXT_SEQ = """
INSERT INTO messages (
  session_id, seq, role, content, status,
  citations, model_version, latency_ms,
  prompt_tokens, completion_tokens, cost_usd
)
SELECT
  %s::uuid, COALESCE(MAX(seq), 0) + 1, %s, %s, %s,
  %s::jsonb, %s, %s, %s, %s, %s
FROM messages WHERE session_id = %s::uuid
RETURNING message_id
"""

SELECT_RECENT_OK = """
SELECT seq, role, content, status FROM messages
WHERE session_id = %s::uuid AND status = 'ok'
ORDER BY seq DESC
LIMIT %s
"""

SELECT_OK_AFTER = """
SELECT seq, role, content, status FROM messages
WHERE session_id = %s::uuid AND status = 'ok' AND seq > %s
ORDER BY seq ASC
"""

SELECT_OK = """
SELECT seq, role, content, status FROM messages
WHERE session_id = %s::uuid AND status = 'ok'
ORDER BY seq ASC
"""

SELECT_NTH_USER_OK = """
SELECT seq, role, content, status FROM messages
WHERE session_id = %s::uuid AND status = 'ok' AND role = 'user'
ORDER BY seq ASC
OFFSET %s LIMIT 1
"""


class PgMessageRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def add(
        self,
        session_id: UUID,
        role: Role,
        content: str,
        status: Status,
        meta: TurnMeta | None = None,
    ) -> int:
        sid = str(session_id)
        citations = None
        model_version = None
        latency_ms = None
        prompt_tokens = None
        completion_tokens = None
        cost_usd = None
        if meta is not None:
            citations = (
                json.dumps([c.to_dict() for c in meta.citations])
                if meta.citations
                else None
            )
            model_version = meta.model_version
            latency_ms = meta.latency_ms
            prompt_tokens = meta.prompt_tokens
            completion_tokens = meta.completion_tokens
            cost_usd = meta.cost_usd
        with self._conn.transaction():
            row = self._conn.execute(
                INSERT_NEXT_SEQ,
                (
                    sid,
                    role.value,
                    content,
                    status.value,
                    citations,
                    model_version,
                    latency_ms,
                    prompt_tokens,
                    completion_tokens,
                    cost_usd,
                    sid,
                ),
            ).fetchone()
            self._conn.execute(
                "UPDATE sessions SET updated_at = now() WHERE session_id = %s::uuid",
                (sid,),
            )
        return row[0]

    def list_recent_ok(self, session_id: UUID, limit: int) -> list[Message]:
        rows = self._conn.execute(SELECT_RECENT_OK, (str(session_id), limit)).fetchall()
        return _to_messages(reversed(rows))

    def list_ok_after(self, session_id: UUID, seq: int) -> list[Message]:
        rows = self._conn.execute(SELECT_OK_AFTER, (str(session_id), seq)).fetchall()
        return _to_messages(rows)

    def list_ok(self, session_id: UUID) -> list[Message]:
        rows = self._conn.execute(SELECT_OK, (str(session_id),)).fetchall()
        return _to_messages(rows)

    def nth_user_ok(self, session_id: UUID, n: int) -> Message | None:
        if n < 1:
            return None
        row = self._conn.execute(SELECT_NTH_USER_OK, (str(session_id), n - 1)).fetchone()
        if row is None:
            return None
        return _to_messages([row])[0]


def _to_messages(rows) -> list[Message]:
    return [
        Message(seq=seq, role=Role(role), content=content, status=Status(status))
        for seq, role, content, status in rows
    ]
