import psycopg


class PgDocumentRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def find_by_path(self, source_path: str) -> int | None:
        row = self._conn.execute(
            "SELECT document_id FROM documents WHERE source_path = %s",
            (source_path,),
        ).fetchone()
        return row[0] if row else None

    def create(self, title: str, source_path: str, status: str = "approved") -> int:
        row = self._conn.execute(
            """
            INSERT INTO documents (title, source_path, status)
            VALUES (%s, %s, %s)
            RETURNING document_id
            """,
            (title, source_path, status),
        ).fetchone()
        return row[0]

    def title_of(self, document_id: int) -> str:
        row = self._conn.execute(
            "SELECT title FROM documents WHERE document_id = %s",
            (document_id,),
        ).fetchone()
        if row is None:
            raise LookupError(f"document_id={document_id} không tồn tại")
        return row[0]
