import json
from uuid import UUID

import psycopg

from app.domain.tool import ToolResult


class PgToolTraceRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def add_many(
        self,
        session_id: UUID,
        message_id: int | None,
        results: list[ToolResult],
    ) -> None:
        for result in results:
            self._conn.execute(
                """
                INSERT INTO tool_traces (
                  session_id, message_id, tool_name, arguments,
                  ok, output, error, latency_ms
                )
                VALUES (%s::uuid, %s, %s, %s::jsonb, %s, %s, %s, %s)
                """,
                (
                    str(session_id),
                    message_id,
                    result.name,
                    json.dumps(result.arguments, ensure_ascii=False),
                    result.ok,
                    result.output,
                    result.error,
                    result.latency_ms,
                ),
            )
