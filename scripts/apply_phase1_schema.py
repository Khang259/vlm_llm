from pathlib import Path

import psycopg
from dotenv import load_dotenv
import os

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    load_dotenv(ROOT / ".env")
    url = os.environ["DATABASE_URL"]
    sql = (ROOT / "db" / "phase1_rag.sql").read_text(encoding="utf-8")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql)
        cols = conn.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = 'messages'
              AND column_name IN (
                'citations', 'model_version', 'latency_ms',
                'prompt_tokens', 'completion_tokens', 'cost_usd'
              )
            ORDER BY 1
            """
        ).fetchall()
        tables = conn.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name IN (
                'documents', 'document_chunks',
                'chunk_embeddings', 'document_acl'
              )
            ORDER BY 1
            """
        ).fetchall()
    print("schema applied")
    print("message cols:", [row[0] for row in cols])
    print("tables:", [row[0] for row in tables])


if __name__ == "__main__":
    main()
