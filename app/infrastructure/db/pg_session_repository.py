from uuid import UUID

import psycopg


class PgSessionRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def create(self, user_id: str) -> UUID:
        row = self._conn.execute(
            "INSERT INTO sessions (user_id) VALUES (%s) RETURNING session_id",
            (user_id,),
        ).fetchone()
        return row[0]
