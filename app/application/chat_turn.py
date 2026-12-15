import time
from uuid import UUID

from app.application.answer_from_docs import AnswerFromDocs
from app.application.answer_from_tools import AnswerFromTools
from app.application.build_context import BuildContext
from app.application.index_message import IndexMessage
from app.application.plan_tools import PlanTools
from app.application.plan_write import PlanWrite
from app.application.retrieve_chunks import RetrieveChunks
from app.application.run_tools import RunTools
from app.application.save_message import SaveMessage
from app.application.scope_gate import ScopeGate
from app.application.write_harness import WriteHarness
from app.domain.message import Role, Status
from app.domain.repositories import ToolTraceRepository
from app.domain.turn_meta import TurnMeta
from app.infrastructure.db.pg_metrics_repository import PgMetricsRepository
from app.infrastructure.ops.canary import in_canary
from app.infrastructure.ops.feature_flags import FeatureFlags
from app.infrastructure.ops.pii import redact_pii


class ChatTurn:
    def __init__(
        self,
        build_context: BuildContext,
        save_message: SaveMessage,
        index_message: IndexMessage,
        retrieve_chunks: RetrieveChunks,
        answer_from_docs: AnswerFromDocs,
        scope_gate: ScopeGate,
        user_id: str,
        plan_tools: PlanTools,
        run_tools: RunTools,
        answer_from_tools: AnswerFromTools,
        tool_traces: ToolTraceRepository,
        plan_write: PlanWrite,
        write_harness: WriteHarness,
        metrics: PgMetricsRepository,
        flags: FeatureFlags,
        canary_percent: int,
    ) -> None:
        self._build_context = build_context
        self._save_message = save_message
        self._index_message = index_message
        self._retrieve_chunks = retrieve_chunks
        self._answer_from_docs = answer_from_docs
        self._scope_gate = scope_gate
        self._user_id = user_id
        self._plan_tools = plan_tools
        self._run_tools = run_tools
        self._answer_from_tools = answer_from_tools
        self._tool_traces = tool_traces
        self._plan_write = plan_write
        self._write_harness = write_harness
        self._metrics = metrics
        self._flags = flags
        self._canary_percent = canary_percent

    def execute(self, session_id: UUID, question: str) -> tuple[str, bool]:
        started = time.perf_counter()
        route = "unknown"
        ok = True
        error_type: str | None = None
        canary = in_canary(self._user_id, self._canary_percent)
        streamed = False
        try:
            if not canary:
                answer = (
                    "Tài khoản này chưa nằm trong nhóm canary "
                    f"({self._canary_percent}%). Thử lại khi tăng CANARY_PERCENT."
                )
                route = "canary_blocked"
                self._store(
                    session_id,
                    Role.USER,
                    question,
                    Status.OK,
                )
                self._store(
                    session_id,
                    Role.ASSISTANT,
                    answer,
                    Status.OK,
                    TurnMeta(model_version="ops/canary-block"),
                )
                return answer, False

            answer, streamed, route = self._execute_routed(session_id, question)
            return answer, streamed
        except Exception as exc:
            ok = False
            error_type = type(exc).__name__
            route = "error"
            error_text = f"Lỗi: {redact_pii(str(exc))}"
            self._store(
                session_id,
                Role.ASSISTANT,
                error_text,
                Status.ERROR,
                TurnMeta(model_version="error"),
            )
            return error_text, False
        finally:
            latency_ms = int((time.perf_counter() - started) * 1000)
            try:
                self._metrics.add(
                    session_id=session_id,
                    user_id=self._user_id,
                    route=route,
                    ok=ok,
                    latency_ms=latency_ms,
                    error_type=error_type,
                    canary=canary,
                )
            except Exception:
                pass

    def _execute_routed(
        self, session_id: UUID, question: str
    ) -> tuple[str, bool, str]:
        self._write_harness.ensure_session(session_id, self._user_id)
        history = self._build_context.execute(session_id, question)
        self._store(session_id, Role.USER, question, Status.OK)

        control = self._write_harness.handle_control(
            session_id, self._user_id, question
        )
        if control is not None:
            self._store(
                session_id,
                Role.ASSISTANT,
                control,
                Status.OK,
                self._write_harness.last_meta,
            )
            return control, False, "write_control"

        proposal, clarify = self._plan_write.execute(question, self._user_id)
        if clarify is not None:
            self._store(
                session_id,
                Role.ASSISTANT,
                clarify,
                Status.OK,
                TurnMeta(model_version="write/clarify"),
            )
            return clarify, False, "write_clarify"
        if proposal is not None:
            if not self._flags.write_tools or not self._flags.tool_enabled(
                proposal.tool_name
            ):
                answer = (
                    f"Feature flag đang tắt cho thao tác ghi '{proposal.tool_name}'."
                )
                self._store(
                    session_id,
                    Role.ASSISTANT,
                    answer,
                    Status.OK,
                    TurnMeta(model_version="ops/ff-write-off"),
                )
                return answer, False, "write_flag_off"
            answer = self._write_harness.propose(
                session_id, self._user_id, proposal
            )
            self._store(
                session_id,
                Role.ASSISTANT,
                answer,
                Status.OK,
                self._write_harness.last_meta,
            )
            return answer, False, "write_propose"

        refused = self._scope_gate.decide(question)
        if refused is not None:
            answer = self._answer_from_docs.refuse(refused)
            self._store(
                session_id,
                Role.ASSISTANT,
                answer,
                Status.OK,
                self._answer_from_docs.last_meta,
            )
            return answer, self._answer_from_docs.streamed, "scope_refuse"

        planned = self._plan_tools.execute(question)
        if planned:
            if not self._flags.read_tools:
                answer = "Feature flag FF_READ_TOOLS đang tắt."
                self._store(
                    session_id,
                    Role.ASSISTANT,
                    answer,
                    Status.OK,
                    TurnMeta(model_version="ops/ff-read-off"),
                )
                return answer, False, "read_flag_off"
            results = self._run_tools.execute(planned, self._user_id)
            answer = self._answer_from_tools.execute(history, question, results)
            message_id = self._store(
                session_id,
                Role.ASSISTANT,
                answer,
                Status.OK,
                self._answer_from_tools.last_meta,
            )
            self._tool_traces.add_many(session_id, message_id, results)
            return answer, self._answer_from_tools.streamed, "read_tools"

        if not self._flags.rag:
            answer = "Feature flag FF_RAG đang tắt."
            self._store(
                session_id,
                Role.ASSISTANT,
                answer,
                Status.OK,
                TurnMeta(model_version="ops/ff-rag-off"),
            )
            return answer, False, "rag_flag_off"

        chunks = self._retrieve_chunks.execute(self._user_id, question)
        if not chunks:
            answer = self._answer_from_docs.no_evidence()
            self._store(
                session_id,
                Role.ASSISTANT,
                answer,
                Status.OK,
                self._answer_from_docs.last_meta,
            )
            return answer, self._answer_from_docs.streamed, "rag_no_evidence"

        citations = self._retrieve_chunks.citations(chunks)
        answer = self._answer_from_docs.execute(
            history, question, chunks, citations
        )
        self._store(
            session_id,
            Role.ASSISTANT,
            answer,
            Status.OK,
            self._answer_from_docs.last_meta,
        )
        return answer, self._answer_from_docs.streamed, "rag"

    def _store(
        self,
        session_id: UUID,
        role: Role,
        content: str,
        status: Status,
        meta: TurnMeta | None = None,
    ) -> int:
        message_id = self._save_message.execute(
            session_id, role, content, status, meta
        )
        self._index_message.execute(message_id, content, status)
        return message_id
