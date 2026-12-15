from datetime import datetime
from uuid import UUID

from app.domain.turn_meta import TurnMeta
from app.domain.write_action import WriteProposal
from app.infrastructure.db.pg_reminder_repository import PgReminderRepository
from app.infrastructure.db.pg_write_action_repository import PgWriteActionRepository
from app.infrastructure.db.pg_write_grant_repository import PgWriteGrantRepository

CONFIRM = {"đồng ý", "dong y", "confirm", "yes", "y"}
CANCEL = {"hủy", "huy", "cancel", "no", "n"}
GRANT = {"cấp quyền ghi", "cap quyen ghi", "grant write"}
REVOKE = {"thu hồi quyền ghi", "thu hoi quyen ghi", "revoke write"}


class WriteHarness:
    def __init__(
        self,
        grants: PgWriteGrantRepository,
        actions: PgWriteActionRepository,
        reminders: PgReminderRepository,
    ) -> None:
        self._grants = grants
        self._actions = actions
        self._reminders = reminders
        self.last_meta = TurnMeta(model_version="write-harness")

    def ensure_session(self, session_id: UUID, user_id: str) -> None:
        self._grants.ensure(session_id, user_id)

    def handle_control(
        self, session_id: UUID, user_id: str, question: str
    ) -> str | None:
        lowered = question.lower().strip()
        if lowered in GRANT:
            self._grants.grant(session_id, user_id)
            self.last_meta = TurnMeta(model_version="write/grant")
            return (
                "Đã cấp quyền ghi cho phiên này. "
                "Quyền đọc tài liệu không đổi. Có thể thu hồi bằng: thu hồi quyền ghi"
            )
        if lowered in REVOKE:
            self._grants.revoke(session_id)
            self.last_meta = TurnMeta(model_version="write/revoke")
            return "Đã thu hồi quyền ghi của phiên này."

        pending = self._actions.latest_pending(session_id)
        if pending is None:
            if lowered in CONFIRM or lowered in CANCEL:
                self.last_meta = TurnMeta(model_version="write/no-pending")
                return "Không có đề xuất ghi nào đang chờ xác nhận."
            return None
        if lowered in CONFIRM:
            return self._execute(pending)
        if lowered in CANCEL:
            self._actions.mark_cancelled(pending.action_id)
            self.last_meta = TurnMeta(model_version="write/cancelled")
            return f"Đã hủy đề xuất ghi #{pending.action_id}."
        return None

    def propose(
        self, session_id: UUID, user_id: str, proposal: WriteProposal
    ) -> str:
        if not self._grants.can_write(session_id):
            self.last_meta = TurnMeta(model_version="write/denied")
            return (
                "Phiên này chưa có quyền ghi (tách khỏi quyền đọc). "
                "Gõ 'cấp quyền ghi' rồi thử lại."
            )

        existing = self._actions.find_by_idempotency(proposal.idempotency_key)
        if (
            existing
            and existing.status == "executed"
            and existing.user_id == user_id
            and self._result_still_active(existing)
        ):
            self.last_meta = TurnMeta(model_version="write/idempotent-hit")
            return (
                "Thao tác trùng idempotency key đã được thực thi trước đó "
                f"bởi user '{user_id}', không tạo bản ghi mới. "
                f"action_id={existing.action_id}, result={existing.result_ref}"
            )
        if (
            existing
            and existing.status == "pending"
            and existing.user_id == user_id
        ):
            self.last_meta = TurnMeta(model_version="write/pending")
            return (
                "[PHÊ DUYỆT GHI]\n"
                f"Tóm tắt: {existing.summary}\n"
                f"Tool: {existing.tool_name}\n"
                f"action_id: {existing.action_id}\n"
                f"idempotency: {existing.idempotency_key}\n"
                "Đề xuất trùng đang chờ. Gõ 'đồng ý' hoặc 'hủy'."
            )

        previous = self._actions.latest_pending(session_id)
        if previous is not None:
            self._actions.mark_cancelled(previous.action_id)

        action = self._actions.create_pending(
            session_id,
            user_id,
            proposal.tool_name,
            proposal.arguments,
            proposal.idempotency_key,
            proposal.summary,
        )
        self.last_meta = TurnMeta(model_version="write/pending")
        return (
            "[PHÊ DUYỆT GHI]\n"
            f"Tóm tắt: {action.summary}\n"
            f"Tool: {action.tool_name}\n"
            f"action_id: {action.action_id}\n"
            f"idempotency: {action.idempotency_key}\n"
            "Model không gọi ghi trực tiếp. "
            "Gõ 'đồng ý' để thực thi hoặc 'hủy' để bỏ."
        )

    def _result_still_active(self, action) -> bool:
        if action.tool_name != "create_reminder" or not action.result_ref:
            return True
        try:
            reminder_id = int(str(action.result_ref).split("=")[1])
        except (IndexError, ValueError):
            return True
        row = self._reminders.get(reminder_id, action.user_id)
        return row is not None and row[3] == "active"

    def _execute(self, action) -> str:
        if action.status == "executed":
            self.last_meta = TurnMeta(model_version="write/idempotent-hit")
            return (
                f"Đã thực thi trước đó (idempotent). "
                f"action_id={action.action_id}, result={action.result_ref}"
            )
        try:
            result_ref = self._dispatch(action)
        except Exception as exc:
            self.last_meta = TurnMeta(model_version="write/error")
            return f"Thực thi ghi thất bại, không tạo kết quả giả: {exc}"

        saved = self._actions.mark_executed(action.action_id, result_ref)
        self.last_meta = TurnMeta(model_version="write/executed")
        undo = (
            saved.undo_until.isoformat()
            if saved.undo_until is not None
            else "không hỗ trợ"
        )
        return (
            f"Đã thực thi action #{saved.action_id}.\n"
            f"Kết quả: {result_ref}\n"
            f"Hoàn tác được đến: {undo}\n"
            f"(Hoàn tác: hoàn tác {saved.action_id})"
        )

    def _dispatch(self, action) -> str:
        name = action.tool_name
        args = action.arguments
        if name == "create_reminder":
            due_at = datetime.fromisoformat(args["due_at"])
            reminder_id = self._reminders.create(
                action.user_id, args["title"], due_at, action.action_id
            )
            return f"reminder_id={reminder_id}"
        if name == "delete_reminder":
            reminder_id = int(args["reminder_id"])
            ok = self._reminders.soft_delete(
                reminder_id, action.user_id, action.action_id
            )
            if not ok:
                raise LookupError(f"Không tìm thấy nhắc active #{reminder_id}")
            return f"deleted_reminder_id={reminder_id}"
        if name == "undo_write_action":
            return self._undo(int(args["action_id"]), action.user_id)
        raise ValueError(f"Công cụ ghi không hỗ trợ: {name}")

    def _undo(self, target_action_id: int, user_id: str) -> str:
        target = self._actions.get(target_action_id)
        if target is None or target.user_id != user_id:
            raise LookupError(f"Không tìm thấy action #{target_action_id}")
        if target.status != "executed":
            raise ValueError(f"Action #{target_action_id} không ở trạng thái executed")
        if target.undo_until is None:
            raise ValueError("Action này không hỗ trợ hoàn tác")
        now = datetime.now(target.undo_until.tzinfo)
        if now > target.undo_until:
            raise ValueError("Đã quá hạn hoàn tác 24 giờ")

        if target.tool_name == "create_reminder":
            reminder_id = int(str(target.result_ref).split("=")[1])
            self._reminders.soft_delete(reminder_id, user_id, target_action_id)
        elif target.tool_name == "delete_reminder":
            reminder_id = int(str(target.result_ref).split("=")[1])
            ok = self._reminders.restore(reminder_id, user_id)
            if not ok:
                raise ValueError("Không khôi phục được reminder")
        else:
            raise ValueError(f"Chưa hỗ trợ hoàn tác cho {target.tool_name}")

        self._actions.mark_undone(target_action_id)
        return f"undone_action_id={target_action_id}"
