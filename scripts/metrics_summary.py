import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.infrastructure.db.connection import connect
from app.infrastructure.db.pg_metrics_repository import PgMetricsRepository


def main() -> None:
    conn = connect(os.environ["DATABASE_URL"])
    try:
        summary = PgMetricsRepository(conn).summary(500)
        print(summary)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
