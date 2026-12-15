import psycopg

from app.domain.document import DocumentChunk

SELECT_FOR_USER = """
SELECT c.chunk_id, c.document_id, d.title, c.content, c.section,
       c.page_start, c.page_end
FROM document_chunks c
JOIN documents d ON d.document_id = c.document_id
JOIN document_acl a ON a.document_id = c.document_id
WHERE a.user_id = %s AND a.can_read = true AND d.status = 'approved'
ORDER BY c.document_id, c.chunk_index
"""

SEARCH_VECTOR = """
SELECT c.chunk_id, c.document_id, d.title, c.content, c.section,
       c.page_start, c.page_end, (e.embedding <=> %s::vector) AS distance
FROM chunk_embeddings e
JOIN document_chunks c ON c.chunk_id = e.chunk_id
JOIN documents d ON d.document_id = c.document_id
JOIN document_acl a ON a.document_id = c.document_id
WHERE a.user_id = %s AND a.can_read = true AND d.status = 'approved'
ORDER BY distance
LIMIT %s
"""


class PgChunkRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def replace_all(
        self,
        document_id: int,
        chunks: list[tuple[str, str, int, int]],
    ) -> list[int]:
        with self._conn.transaction():
            self._conn.execute(
                "DELETE FROM document_chunks WHERE document_id = %s",
                (document_id,),
            )
            ids: list[int] = []
            for index, (content, section, page_start, page_end) in enumerate(chunks):
                row = self._conn.execute(
                    """
                    INSERT INTO document_chunks
                      (document_id, content, section, page_start, page_end, chunk_index)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING chunk_id
                    """,
                    (document_id, content, section, page_start, page_end, index),
                ).fetchone()
                ids.append(row[0])
            return ids

    def list_for_user(self, user_id: str) -> list[DocumentChunk]:
        rows = self._conn.execute(SELECT_FOR_USER, (user_id,)).fetchall()
        return [_to_chunk(row) for row in rows]

    def list_documents_for_user(self, user_id: str) -> list[tuple[int, str, int]]:
        rows = self._conn.execute(
            """
            SELECT d.document_id, d.title, COUNT(c.chunk_id) AS chunks
            FROM documents d
            JOIN document_acl a ON a.document_id = d.document_id
            LEFT JOIN document_chunks c ON c.document_id = d.document_id
            WHERE a.user_id = %s AND a.can_read = true AND d.status = 'approved'
            GROUP BY d.document_id, d.title
            ORDER BY d.document_id
            """,
            (user_id,),
        ).fetchall()
        return [(row[0], row[1], int(row[2])) for row in rows]

    def list_by_pages(
        self, user_id: str, page_start: int, page_end: int
    ) -> list[DocumentChunk]:
        rows = self._conn.execute(
            """
            SELECT c.chunk_id, c.document_id, d.title, c.content, c.section,
                   c.page_start, c.page_end
            FROM document_chunks c
            JOIN documents d ON d.document_id = c.document_id
            JOIN document_acl a ON a.document_id = c.document_id
            WHERE a.user_id = %s AND a.can_read = true AND d.status = 'approved'
              AND c.page_end >= %s AND c.page_start <= %s
            ORDER BY c.page_start, c.chunk_index
            LIMIT 20
            """,
            (user_id, page_start, page_end),
        ).fetchall()
        return [_to_chunk(row) for row in rows]

    def search_vector(
        self,
        user_id: str,
        embedding: list[float],
        limit: int,
        max_distance: float = 0.55,
    ) -> list[DocumentChunk]:
        rows = self._conn.execute(
            SEARCH_VECTOR, (_to_vector(embedding), user_id, limit)
        ).fetchall()
        return [
            _to_chunk(row)
            for row in rows
            if row[7] is not None and float(row[7]) <= max_distance
        ]


def _to_chunk(row) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=row[0],
        document_id=row[1],
        title=row[2],
        content=row[3],
        section=row[4],
        page_start=row[5],
        page_end=row[6],
    )


def _to_vector(embedding: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in embedding) + "]"
