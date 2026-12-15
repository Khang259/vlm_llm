import json
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import psycopg

from app.domain.write_action import WriteAction


class PgWriteActionRepository:
    def __init__(self, conn: psycopg.Connection, undo_hours: int = 24) -> None:
        self._conn = conn
        self._undo_hours = undo_hours

    def find_by_idempotency(self, key: str) -> WriteAction | None:
        row = self._conn.execute(
            """
            SELECT action_id, session_id, user_id, tool_name, arguments,
                   idempotency_key, status, summary, result_ref, undo_until
            FROM write_actions WHERE idempotency_key = %s
            """,
            (key,),
        ).fetchone()
        return _to_action(row) if row else None

    def create_pending(
        self,
        session_id: UUID,
        user_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        idempotency_key: str,
        summary: str,
    ) -> WriteAction:
        existing = self.find_by_idempotency(idempotency_key)
        if existing is not None:
            return existing
        row = self._conn.execute(
            """
            INSERT INTO write_actions (
              session_id, user_id, tool_name, arguments,
              idempotency_key, status, summary
            )
            VALUES (%s::uuid, %s, %s, %s::jsonb, %s, 'pending', %s)
            RETURNING action_id, session_id, user_id, tool_name, arguments,
                      idempotency_key, status, summary, result_ref, undo_until
            """,
            (
                str(session_id),
                user_id,
                tool_name,
                json.dumps(arguments, ensure_ascii=False),
                idempotency_key,
                summary,
            ),
        ).fetchone()
        return _to_action(row)

    def latest_pending(self, session_id: UUID) -> WriteAction | None:
        row = self._conn.execute(
            """
            SELECT action_id, session_id, user_id, tool_name, arguments,
                   idempotency_key, status, summary, result_ref, undo_until
            FROM write_actions
            WHERE session_id = %s::uuid AND status = 'pending'
            ORDER BY action_id DESC
            LIMIT 1
            """,
            (str(session_id),),
        ).fetchone()
        return _to_action(row) if row else None

    def mark_executed(self, action_id: int, result_ref: str) -> WriteAction:
        undo_until = datetime.now(timezone.utc) + timedelta(hours=self._undo_hours)
        row = self._conn.execute(
            """
            UPDATE write_actions
            SET status = 'executed',
                result_ref = %s,
                executed_at = now(),
                undo_until = %s
            WHERE action_id = %s
            RETURNING action_id, session_id, user_id, tool_name, arguments,
                      idempotency_key, status, summary, result_ref, undo_until
            """,
            (result_ref, undo_until, action_id),
        ).fetchone()
        return _to_action(row)

    def mark_cancelled(self, action_id: int) -> None:
        self._conn.execute(
            """
            UPDATE write_actions
            SET status = 'cancelled'
            WHERE action_id = %s AND status = 'pending'
            """,
            (action_id,),
        )

    def get(self, action_id: int) -> WriteAction | None:
        row = self._conn.execute(
            """
            SELECT action_id, session_id, user_id, tool_name, arguments,
                   idempotency_key, status, summary, result_ref, undo_until
            FROM write_actions WHERE action_id = %s
            """,
            (action_id,),
        ).fetchone()
        return _to_action(row) if row else None

    def mark_undone(self, action_id: int) -> WriteAction:
        row = self._conn.execute(
            """
            UPDATE write_actions
            SET status = 'undone', undone_at = now()
            WHERE action_id = %s AND status = 'executed'
            RETURNING action_id, session_id, user_id, tool_name, arguments,
                      idempotency_key, status, summary, result_ref, undo_until
            """,
            (action_id,),
        ).fetchone()
        return _to_action(row)


def _to_action(row) -> WriteAction:
    arguments = row[4]
    if isinstance(arguments, str):
        arguments = json.loads(arguments)
    return WriteAction(
        action_id=row[0],
        session_id=row[1],
        user_id=row[2],
        tool_name=row[3],
        arguments=arguments or {},
        idempotency_key=row[5],
        status=row[6],
        summary=row[7],
        result_ref=row[8],
        undo_until=row[9],
    )
