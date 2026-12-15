"""Kiểm chứng Phase 3: phê duyệt ghi, idempotency, clarify, quyền ghi, undo."""

from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

from app.application.parse_relative_time import parse_relative_time
from app.application.plan_write import PlanWrite
from app.application.write_harness import WriteHarness
from app.infrastructure.config import load_settings
from app.infrastructure.db.connection import connect
from app.infrastructure.db.pg_reminder_repository import PgReminderRepository
from app.infrastructure.db.pg_write_action_repository import PgWriteActionRepository
from app.infrastructure.db.pg_write_grant_repository import PgWriteGrantRepository


def main() -> None:
    settings = load_settings()
    conn = connect(settings.database_url)
    failures: list[str] = []
    try:
        for table in ("session_write_grants", "write_actions", "reminders"):
            exists = conn.execute(
                """
                SELECT 1 FROM information_schema.tables
                WHERE table_name = %s
                """,
                (table,),
            ).fetchone()
            if not exists:
                failures.append(f"missing table {table}")

        due = parse_relative_time("ngày mai 9h", settings.user_timezone)
        if due is None or due.hour != 9:
            failures.append("relative time parse failed for ngày mai 9h")

        planner = PlanWrite(settings.user_timezone)
        clarify_title = planner.execute("tạo nhắc vào ngày mai 9h", "verify-phase3")
        if clarify_title[0] is not None or not clarify_title[1]:
            failures.append("should clarify missing title")
        clarify_time = planner.execute("tạo nhắc họp team", "verify-phase3")
        if clarify_time[0] is not None or not clarify_time[1]:
            failures.append("should clarify missing time")
        unique_title = f"hop team {uuid4().hex[:8]}"
        proposal, err = planner.execute(
            f"tạo nhắc {unique_title} vào ngày mai 9h",
            "verify-phase3",
        )
        if err or proposal is None or proposal.tool_name != "create_reminder":
            failures.append(f"create proposal failed: {err} {proposal}")

        session_id = conn.execute(
            "INSERT INTO sessions (user_id) VALUES (%s) RETURNING session_id",
            ("verify-phase3",),
        ).fetchone()[0]
        grants = PgWriteGrantRepository(conn)
        actions = PgWriteActionRepository(conn, settings.write_undo_hours)
        reminders = PgReminderRepository(conn)
        harness = WriteHarness(grants, actions, reminders)
        harness.ensure_session(session_id, "verify-phase3")

        denied = harness.propose(session_id, "verify-phase3", proposal)
        if "chưa có quyền ghi" not in denied:
            failures.append("write without grant should be denied")

        harness.handle_control(session_id, "verify-phase3", "cấp quyền ghi")
        pending_msg = harness.propose(session_id, "verify-phase3", proposal)
        if "[PHÊ DUYỆT GHI]" not in pending_msg:
            failures.append("expected approval prompt")

        executed = harness.handle_control(session_id, "verify-phase3", "đồng ý")
        if "Đã thực thi" not in executed:
            failures.append(f"execute failed: {executed}")

        again = harness.propose(session_id, "verify-phase3", proposal)
        if "idempotency" not in again.lower() and "idempotency key" not in again:
            if "đã được thực thi trước đó" not in again:
                failures.append(f"idempotency miss: {again}")

        action = actions.find_by_idempotency(proposal.idempotency_key)
        if action is None or action.status != "executed":
            failures.append("action not marked executed")
        reminder_id = int(str(action.result_ref).split("=")[1])
        row = reminders.get(reminder_id, "verify-phase3")
        if row is None or row[3] != "active":
            failures.append("reminder not created")

        del_prop, del_err = planner.execute(
            f"xóa nhắc {reminder_id}", "verify-phase3"
        )
        if del_err or del_prop is None:
            failures.append("delete proposal failed")
        else:
            harness.propose(session_id, "verify-phase3", del_prop)
            harness.handle_control(session_id, "verify-phase3", "đồng ý")
            row = reminders.get(reminder_id, "verify-phase3")
            if row is None or row[3] != "deleted":
                failures.append("reminder not soft-deleted")

        if failures:
            print("FAIL:")
            for item in failures:
                print(" -", item)
            raise SystemExit(1)
        print("PASS phase3 verify")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
