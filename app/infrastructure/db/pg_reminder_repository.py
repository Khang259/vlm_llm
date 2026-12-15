from datetime import datetime

import psycopg


class PgReminderRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def create(
        self, user_id: str, title: str, due_at: datetime, action_id: int
    ) -> int:
        row = self._conn.execute(
            """
            INSERT INTO reminders (user_id, title, due_at, created_by_action)
            VALUES (%s, %s, %s, %s)
            RETURNING reminder_id
            """,
            (user_id, title, due_at, action_id),
        ).fetchone()
        return row[0]

    def soft_delete(self, reminder_id: int, user_id: str, action_id: int) -> bool:
        row = self._conn.execute(
            """
            UPDATE reminders
            SET status = 'deleted',
                deleted_by_action = %s,
                updated_at = now()
            WHERE reminder_id = %s AND user_id = %s AND status = 'active'
            RETURNING reminder_id
            """,
            (action_id, reminder_id, user_id),
        ).fetchone()
        return row is not None

    def restore(self, reminder_id: int, user_id: str) -> bool:
        row = self._conn.execute(
            """
            UPDATE reminders
            SET status = 'active',
                deleted_by_action = NULL,
                updated_at = now()
            WHERE reminder_id = %s AND user_id = %s AND status = 'deleted'
            RETURNING reminder_id
            """,
            (reminder_id, user_id),
        ).fetchone()
        return row is not None

    def get(self, reminder_id: int, user_id: str) -> tuple | None:
        return self._conn.execute(
            """
            SELECT reminder_id, title, due_at, status
            FROM reminders
            WHERE reminder_id = %s AND user_id = %s
            """,
            (reminder_id, user_id),
        ).fetchone()

    def list_active(self, user_id: str, limit: int = 20) -> list[tuple]:
        return self._conn.execute(
            """
            SELECT reminder_id, title, due_at, status
            FROM reminders
            WHERE user_id = %s AND status = 'active'
            ORDER BY due_at ASC
            LIMIT %s
            """,
            (user_id, limit),
        ).fetchall()
