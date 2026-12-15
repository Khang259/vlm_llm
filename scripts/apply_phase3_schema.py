from pathlib import Path
import os

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    load_dotenv(ROOT / ".env")
    url = os.environ["DATABASE_URL"]
    sql = (ROOT / "db" / "phase3_write.sql").read_text(encoding="utf-8")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql)
        tables = conn.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name IN (
                'session_write_grants', 'write_actions', 'reminders'
              )
            ORDER BY 1
            """
        ).fetchall()
    print("phase3 schema:", [row[0] for row in tables])


if __name__ == "__main__":
    main()
