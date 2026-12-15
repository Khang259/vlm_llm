from uuid import UUID

import psycopg


class PgMetricsRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def add(
        self,
        *,
        session_id: UUID | None,
        user_id: str,
        route: str,
        ok: bool,
        latency_ms: int | None,
        error_type: str | None,
        canary: bool,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO request_metrics (
              session_id, user_id, route, ok, latency_ms, error_type, canary
            )
            VALUES (%s::uuid, %s, %s, %s, %s, %s, %s)
            """,
            (
                str(session_id) if session_id else None,
                user_id,
                route,
                ok,
                latency_ms,
                error_type,
                canary,
            ),
        )

    def summary(self, limit: int = 200) -> dict:
        rows = self._conn.execute(
            """
            SELECT route, ok, latency_ms
            FROM request_metrics
            ORDER BY metric_id DESC
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
        if not rows:
            return {"count": 0, "error_rate": 0.0, "p50": None, "p95": None, "p99": None}
        latencies = sorted(row[2] for row in rows if row[2] is not None)
        errors = sum(1 for row in rows if not row[1])
        return {
            "count": len(rows),
            "error_rate": errors / len(rows),
            "p50": _percentile(latencies, 50),
            "p95": _percentile(latencies, 95),
            "p99": _percentile(latencies, 99),
        }


def _percentile(values: list[int], pct: int) -> int | None:
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    rank = int(round((pct / 100) * (len(values) - 1)))
    return values[rank]
