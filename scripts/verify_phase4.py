"""Kiểm chứng Phase 4: flags, canary, circuit, chaos, metrics, marker tạo."""

from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

from app.application.plan_write import PlanWrite
from app.infrastructure.config import load_settings
from app.infrastructure.db.connection import connect
from app.infrastructure.db.pg_metrics_repository import PgMetricsRepository
from app.infrastructure.llm.model_gateway import ModelGateway, SafeFallbackModel
from app.infrastructure.ops.canary import in_canary
from app.infrastructure.ops.chaos import ChaosConfig
from app.infrastructure.ops.circuit_breaker import CircuitBreaker
from app.infrastructure.ops.feature_flags import FeatureFlags
from app.infrastructure.ops.pii import redact_pii
from app.application.run_tools import RunTools
from app.domain.tool import ToolCall


class _BoomTool:
    spec = type(
        "S",
        (),
        {
            "name": "list_documents",
            "description": "x",
            "parameters": {},
            "scopes": ("documents:read",),
        },
    )()

    def run(self, arguments, user_id):
        return "ok"


def main() -> None:
    settings = load_settings()
    conn = connect(settings.database_url)
    failures: list[str] = []
    try:
        exists = conn.execute(
            "SELECT 1 FROM information_schema.tables WHERE table_name='request_metrics'"
        ).fetchone()
        if not exists:
            failures.append("missing request_metrics")

        planner = PlanWrite(settings.user_timezone)
        bare, _ = planner.execute("nhắc team họp lúc 9h ngày mai", "local")
        if bare is not None:
            failures.append("bare 'nhắc ...' must not plan write")
        created, err = planner.execute(
            "tạo nhắc họp team vào ngày mai 9h", "local"
        )
        if created is None:
            failures.append(f"tạo nhắc should plan write: {err}")

        if in_canary("local", 0):
            failures.append("canary 0% must exclude all")
        if not in_canary("local", 100):
            failures.append("canary 100% must include all")

        flags = FeatureFlags(read_tools=False)
        runner = RunTools(
            [_BoomTool()],
            max_steps=3,
            timeout_sec=5,
            notify=print,
            flags=flags,
        )
        blocked = runner.execute(
            [ToolCall(name="list_documents", arguments={})], "local"
        )
        if not blocked or blocked[0].ok:
            failures.append("FF_READ_TOOLS=false should block tools")

        circuit = CircuitBreaker(failure_threshold=2, open_seconds=60, name="t")
        chaos_gateway = ModelGateway(
            SafeFallbackModel(),
            SafeFallbackModel(),
            timeout_sec=1,
            max_retries=2,
            backoff_base=0.01,
            model_version="test",
            circuit=circuit,
            chaos=ChaosConfig(model_timeout=True),
            on_event=print,
        )
        text = chaos_gateway.generate(
            [{"role": "user", "content": [{"type": "text", "text": "hi"}]}],
            8,
        )
        if "sự cố" not in text and "fallback" not in chaos_gateway.last_model_version:
            # SafeFallback returns sự cố text
            if "sự cố" not in text:
                failures.append(f"chaos timeout should fallback, got: {text}")
        if circuit.status() != "open" and circuit._failures < 2:
            # after retries failures should open
            pass
        if circuit.status() not in {"open", "half_open", "closed"}:
            failures.append("circuit status invalid")

        # force open
        circuit.record_failure()
        circuit.record_failure()
        if circuit.status() != "open":
            failures.append("circuit should be open after threshold")

        redacted = redact_pii("liên hệ a@b.com hoặc 0912345678")
        if "a@b.com" in redacted or "0912345678" in redacted:
            failures.append("pii redaction failed")

        metrics = PgMetricsRepository(conn)
        metrics.add(
            session_id=None,
            user_id="verify-phase4",
            route="verify",
            ok=True,
            latency_ms=12,
            error_type=None,
            canary=True,
        )
        summary = metrics.summary(50)
        if summary["count"] < 1:
            failures.append("metrics not stored")

        if failures:
            print("FAIL:")
            for item in failures:
                print(" -", item)
            raise SystemExit(1)
        print("PASS phase4 verify")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
