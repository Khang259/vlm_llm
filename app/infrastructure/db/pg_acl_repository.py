import psycopg


class PgAclRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def grant_read(self, user_id: str, document_id: int) -> None:
        self._conn.execute(
            """
            INSERT INTO document_acl (user_id, document_id, can_read)
            VALUES (%s, %s, true)
            ON CONFLICT (user_id, document_id) DO UPDATE
            SET can_read = true
            """,
            (user_id, document_id),
        )

    def can_read(self, user_id: str, document_id: int) -> bool:
        row = self._conn.execute(
            """
            SELECT can_read FROM document_acl
            WHERE user_id = %s AND document_id = %s
            """,
            (user_id, document_id),
        ).fetchone()
        return bool(row and row[0])
