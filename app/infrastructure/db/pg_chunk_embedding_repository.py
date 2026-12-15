import psycopg


class PgChunkEmbeddingRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def save(self, chunk_id: int, embedding: list[float], model: str) -> None:
        vector = "[" + ",".join(f"{value:.8f}" for value in embedding) + "]"
        self._conn.execute(
            """
            INSERT INTO chunk_embeddings (chunk_id, embedding, model)
            VALUES (%s, %s::vector, %s)
            ON CONFLICT (chunk_id) DO UPDATE
            SET embedding = EXCLUDED.embedding, model = EXCLUDED.model
            """,
            (chunk_id, vector, model),
        )
