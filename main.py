from pathlib import Path

from app.application.answer_from_docs import AnswerFromDocs
from app.application.answer_from_tools import AnswerFromTools
from app.application.build_context import BuildContext
from app.application.chat_turn import ChatTurn
from app.application.count_tokens import CountTokens
from app.application.create_session import CreateSession
from app.application.index_message import IndexMessage
from app.application.ingest_pdf import IngestPdf
from app.application.plan_tools import PlanTools
from app.application.plan_write import PlanWrite
from app.application.retrieve_chunks import RetrieveChunks
from app.application.retrieve_messages import RetrieveMessages
from app.application.run_tools import RunTools
from app.application.save_message import SaveMessage
from app.application.scope_gate import ScopeGate
from app.application.summarize_session import SummarizeSession
from app.application.write_harness import WriteHarness
from app.infrastructure.config import load_settings
from app.infrastructure.db.connection import connect
from app.infrastructure.db.pg_acl_repository import PgAclRepository
from app.infrastructure.db.pg_chunk_embedding_repository import (
    PgChunkEmbeddingRepository,
)
from app.infrastructure.db.pg_chunk_repository import PgChunkRepository
from app.infrastructure.db.pg_document_repository import PgDocumentRepository
from app.infrastructure.db.pg_embedding_repository import PgEmbeddingRepository
from app.infrastructure.db.pg_message_repository import PgMessageRepository
from app.infrastructure.db.pg_metrics_repository import PgMetricsRepository
from app.infrastructure.db.pg_reminder_repository import PgReminderRepository
from app.infrastructure.db.pg_session_repository import PgSessionRepository
from app.infrastructure.db.pg_summary_repository import PgSummaryRepository
from app.infrastructure.db.pg_tool_trace_repository import PgToolTraceRepository
from app.infrastructure.db.pg_write_action_repository import PgWriteActionRepository
from app.infrastructure.db.pg_write_grant_repository import PgWriteGrantRepository
from app.infrastructure.docs.pdf_loader import PypdfLoader
from app.infrastructure.llm.e5_embedder import E5Embedder
from app.infrastructure.llm.model_gateway import ModelGateway, SafeFallbackModel
from app.infrastructure.llm.qwen_vl import QwenVL
from app.infrastructure.ops.canary import in_canary
from app.infrastructure.ops.circuit_breaker import CircuitBreaker
from app.infrastructure.tools.read_tools import (
    GetDocumentPagesTool,
    ListDocumentsTool,
    SearchDocumentsKeywordTool,
)
from app.presentation.cli import run_cli


def main() -> None:
    settings = load_settings()
    conn = connect(settings.database_url)
    try:
        print("Đang load model embedding...")
        embedder = E5Embedder()
        _ensure_document(conn, embedder, settings)

        session_id = CreateSession(PgSessionRepository(conn)).execute(settings.user_id)
        canary = in_canary(settings.user_id, settings.canary_percent)
        print(
            f"Session: {session_id} | user={settings.user_id} "
            f"| acl_owner={settings.acl_owner} | tz={settings.user_timezone}"
        )
        print(
            f"Canary: percent={settings.canary_percent}% "
            f"| user_in_canary={canary}"
        )
        print(
            "Flags: "
            f"rag={settings.feature_flags.rag} "
            f"read={settings.feature_flags.read_tools} "
            f"write={settings.feature_flags.write_tools}"
        )
        print("Lưu ý: cấu hình đọc từ file .env (không phải .env.example).")

        print("Đang load model (chỉ 1 lần)...")
        llm = QwenVL()
        model_circuit = CircuitBreaker(
            failure_threshold=settings.circuit_failure_threshold,
            open_seconds=settings.circuit_open_seconds,
            name="model",
        )
        tool_circuit = CircuitBreaker(
            failure_threshold=settings.circuit_failure_threshold,
            open_seconds=settings.circuit_open_seconds,
            name="read_tools",
        )
        gateway = ModelGateway(
            llm,
            SafeFallbackModel() if settings.fallback_enabled else None,
            timeout_sec=settings.model_timeout_sec,
            max_retries=settings.model_max_retries,
            backoff_base=settings.model_backoff_base,
            model_version=llm.model_id,
            on_event=print,
            circuit=model_circuit,
            chaos=settings.chaos,
        )
        print("Sẵn sàng.")

        budget = settings.token_budget or llm.max_context_tokens()
        print(
            f"Token budget: {budget}, ngưỡng summarize: "
            f"{int(budget * settings.summary_ratio)} ({int(settings.summary_ratio * 100)}%)"
        )

        messages = PgMessageRepository(conn)
        summaries = PgSummaryRepository(conn)
        embeddings = PgEmbeddingRepository(conn)
        chunks = PgChunkRepository(conn)
        count_tokens = CountTokens(llm)
        answer_from_docs = AnswerFromDocs(
            gateway,
            settings.support_channel,
            print,
            lambda token: print(token, end="", flush=True),
        )
        run_tools = RunTools(
            [
                ListDocumentsTool(chunks),
                SearchDocumentsKeywordTool(chunks),
                GetDocumentPagesTool(chunks),
            ],
            max_steps=settings.tool_max_steps,
            timeout_sec=settings.tool_timeout_sec,
            notify=print,
            flags=settings.feature_flags,
            circuit=tool_circuit,
            chaos=settings.chaos,
        )
        write_harness = WriteHarness(
            PgWriteGrantRepository(conn),
            PgWriteActionRepository(conn, settings.write_undo_hours),
            PgReminderRepository(conn),
        )
        write_harness.ensure_session(session_id, settings.user_id)

        chat_turn = ChatTurn(
            BuildContext(
                messages,
                summaries,
                count_tokens,
                SummarizeSession(
                    summaries, gateway, count_tokens, print, settings.summary_max_tokens
                ),
                RetrieveMessages(messages, embeddings, embedder, print),
                print,
                budget,
                settings.summary_ratio,
                settings.summary_target_ratio,
                settings.keep_recent,
            ),
            SaveMessage(messages),
            IndexMessage(embeddings, embedder, print),
            RetrieveChunks(chunks, embedder, print),
            answer_from_docs,
            ScopeGate(),
            settings.user_id,
            PlanTools(),
            run_tools,
            AnswerFromTools(answer_from_docs, print),
            PgToolTraceRepository(conn),
            PlanWrite(settings.user_timezone),
            write_harness,
            PgMetricsRepository(conn),
            settings.feature_flags,
            settings.canary_percent,
        )
        run_cli(chat_turn, session_id)
    finally:
        conn.close()


def _ensure_document(conn, embedder: E5Embedder, settings) -> None:
    pdf_path = Path(settings.rag_pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"Không thấy PDF RAG: {pdf_path}")
    IngestPdf(
        PgDocumentRepository(conn),
        PgChunkRepository(conn),
        PgChunkEmbeddingRepository(conn),
        PgAclRepository(conn),
        PypdfLoader(),
        embedder,
        print,
    ).execute(str(pdf_path), settings.acl_owner)


if __name__ == "__main__":
    main()
