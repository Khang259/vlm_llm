from uuid import UUID

import psycopg


class PgWriteGrantRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def ensure(self, session_id: UUID, user_id: str) -> None:
        self._conn.execute(
            """
            INSERT INTO session_write_grants (session_id, user_id, can_write)
            VALUES (%s::uuid, %s, false)
            ON CONFLICT (session_id) DO NOTHING
            """,
            (str(session_id), user_id),
        )

    def can_write(self, session_id: UUID) -> bool:
        row = self._conn.execute(
            """
            SELECT can_write FROM session_write_grants
            WHERE session_id = %s::uuid
            """,
            (str(session_id),),
        ).fetchone()
        return bool(row and row[0])

    def grant(self, session_id: UUID, user_id: str) -> None:
        self._conn.execute(
            """
            INSERT INTO session_write_grants
              (session_id, user_id, can_write, granted_at, revoked_at, updated_at)
            VALUES (%s::uuid, %s, true, now(), NULL, now())
            ON CONFLICT (session_id) DO UPDATE
            SET can_write = true,
                user_id = EXCLUDED.user_id,
                granted_at = now(),
                revoked_at = NULL,
                updated_at = now()
            """,
            (str(session_id), user_id),
        )

    def revoke(self, session_id: UUID) -> None:
        self._conn.execute(
            """
            UPDATE session_write_grants
            SET can_write = false, revoked_at = now(), updated_at = now()
            WHERE session_id = %s::uuid
            """,
            (str(session_id),),
        )
