"""Kiểm chứng Phase 2: schema tool, plan, run, ACL, lỗi rõ, giới hạn bước."""

from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

from app.application.plan_tools import PlanTools
from app.application.run_tools import RunTools
from app.infrastructure.config import load_settings
from app.infrastructure.db.connection import connect
from app.infrastructure.db.pg_chunk_repository import PgChunkRepository
from app.infrastructure.db.pg_tool_trace_repository import PgToolTraceRepository
from app.infrastructure.tools.read_tools import (
    GetDocumentPagesTool,
    ListDocumentsTool,
    SearchDocumentsKeywordTool,
)
from app.domain.tool import ToolCall


def main() -> None:
    settings = load_settings()
    conn = connect(settings.database_url)
    failures: list[str] = []
    try:
        exists = conn.execute(
            """
            SELECT 1 FROM information_schema.tables
            WHERE table_name = 'tool_traces'
            """
        ).fetchone()
        if not exists:
            failures.append("missing tool_traces table")

        chunks = PgChunkRepository(conn)
        runner = RunTools(
            [
                ListDocumentsTool(chunks),
                SearchDocumentsKeywordTool(chunks),
                GetDocumentPagesTool(chunks),
            ],
            max_steps=settings.tool_max_steps,
            timeout_sec=settings.tool_timeout_sec,
            notify=print,
        )
        catalog = {item["name"]: item for item in runner.catalog()}
        for name in (
            "list_documents",
            "search_documents_keyword",
            "get_document_pages",
        ):
            if name not in catalog:
                failures.append(f"missing tool schema {name}")
            elif "scopes" not in catalog[name]:
                failures.append(f"missing scopes for {name}")

        planner = PlanTools()
        list_calls = planner.execute("danh sách tài liệu tôi được đọc")
        page_calls = planner.execute("đọc trang 250")
        kw_calls = planner.execute("tìm theo từ khóa Repository")
        if not list_calls or list_calls[0].name != "list_documents":
            failures.append("planner failed list_documents")
        if not page_calls or page_calls[0].name != "get_document_pages":
            failures.append("planner failed get_document_pages")
        if not kw_calls or kw_calls[0].name != "search_documents_keyword":
            failures.append("planner failed search_documents_keyword")

        listed = runner.execute(list_calls, settings.user_id)
        if not listed or not listed[0].ok:
            failures.append("list_documents failed for allowed user")
        denied = runner.execute(list_calls, "denied")
        if not denied or "Không có tài liệu" not in denied[0].output:
            failures.append("denied user should see empty document list")

        pages = runner.execute(page_calls, settings.user_id)
        if not pages or not pages[0].ok:
            failures.append("get_document_pages failed")

        search = runner.execute(kw_calls, settings.user_id)
        if not search or not search[0].ok:
            failures.append("search_documents_keyword failed")

        too_many = [
            ToolCall(name="list_documents", arguments={}) for _ in range(8)
        ]
        limited = runner.execute(too_many, settings.user_id)
        if len(limited) > settings.tool_max_steps:
            failures.append("tool max_steps not enforced")

        bad = runner.execute(
            [ToolCall(name="get_document_pages", arguments={"page_start": -1})],
            settings.user_id,
        )
        if not bad or bad[0].ok or not bad[0].error:
            failures.append("invalid args should return clear error, not fake ok")

        session_id = conn.execute(
            "INSERT INTO sessions (user_id) VALUES (%s) RETURNING session_id",
            ("verify-phase2",),
        ).fetchone()[0]
        PgToolTraceRepository(conn).add_many(session_id, None, listed + bad)
        count = conn.execute(
            "SELECT COUNT(*) FROM tool_traces WHERE session_id = %s::uuid",
            (str(session_id),),
        ).fetchone()[0]
        if count < 2:
            failures.append("tool_traces not persisted")

        if failures:
            print("FAIL:")
            for item in failures:
                print(" -", item)
            raise SystemExit(1)
        print("PASS phase2 verify")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
