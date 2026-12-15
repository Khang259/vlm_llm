import hashlib
import json
import re
from typing import Any

from app.application.parse_relative_time import parse_relative_time
from app.domain.write_action import WriteProposal

CREATE_MARKERS = (
    "tạo nhắc",
    "tao nhac",
    "tạo lịch",
    "tao lich",
    "đặt lịch",
    "dat lich",
    "đặt nhắc",
    "dat nhac",
    "create reminder",
)

DELETE_MARKERS = (
    "xóa nhắc",
    "xoa nhac",
    "xóa reminder",
    "xoa reminder",
    "delete reminder",
)

UNDO_MARKERS = (
    "hoàn tác",
    "hoan tac",
    "undo",
)


class PlanWrite:
    def __init__(self, timezone: str) -> None:
        self._timezone = timezone

    def execute(
        self, question: str, user_id: str
    ) -> tuple[WriteProposal | None, str | None]:
        lowered = question.lower().strip()
        if any(marker in lowered for marker in UNDO_MARKERS):
            return self._plan_undo(question, user_id)
        if any(marker in lowered for marker in DELETE_MARKERS):
            return self._plan_delete(question, user_id)
        if any(marker in lowered for marker in CREATE_MARKERS):
            return self._plan_create(question, user_id)
        if _looks_like_reminder_without_create_verb(lowered):
            return None, (
                "Câu này giống muốn tạo nhắc nhưng thiếu marker bắt buộc "
                "('tạo nhắc' / 'đặt lịch' / 'create reminder'). "
                "Ví dụ: tạo nhắc họp team vào ngày mai 9h"
            )
        return None, None

    def _plan_create(
        self, question: str, user_id: str
    ) -> tuple[WriteProposal | None, str | None]:
        title = _extract_title(question)
        due_at = parse_relative_time(question, self._timezone)
        if not title:
            return None, (
                "Thiếu tiêu đề nhắc việc. "
                "Ví dụ: tạo nhắc họp team vào ngày mai 9h"
            )
        if due_at is None:
            return None, (
                "Thiếu hoặc chưa rõ thời gian. "
                "Hãy nêu rõ: hôm nay / ngày mai / tuần sau / 15/3 kèm giờ."
            )
        args = {
            "title": title,
            "due_at": due_at.isoformat(),
        }
        summary = (
            f"Tạo nhắc việc '{title}' vào {due_at.strftime('%Y-%m-%d %H:%M %Z')}"
        )
        return (
            WriteProposal(
                tool_name="create_reminder",
                arguments=args,
                summary=summary,
                idempotency_key=_idem_key(user_id, "create_reminder", args),
            ),
            None,
        )

    def _plan_delete(
        self, question: str, user_id: str
    ) -> tuple[WriteProposal | None, str | None]:
        reminder_id = _extract_id(question)
        if reminder_id is None:
            return None, (
                "Thiếu mã nhắc việc cần xóa. "
                "Ví dụ: xóa nhắc 12"
            )
        args = {"reminder_id": reminder_id}
        summary = f"Xóa mềm nhắc việc #{reminder_id} (có thể hoàn tác trong 24 giờ)"
        return (
            WriteProposal(
                tool_name="delete_reminder",
                arguments=args,
                summary=summary,
                idempotency_key=_idem_key(user_id, "delete_reminder", args),
            ),
            None,
        )

    def _plan_undo(
        self, question: str, user_id: str
    ) -> tuple[WriteProposal | None, str | None]:
        action_id = _extract_id(question)
        if action_id is None:
            return None, (
                "Thiếu mã hành động ghi cần hoàn tác. "
                "Ví dụ: hoàn tác 5"
            )
        args = {"action_id": action_id}
        summary = f"Hoàn tác hành động ghi #{action_id} nếu còn trong hạn 24 giờ"
        return (
            WriteProposal(
                tool_name="undo_write_action",
                arguments=args,
                summary=summary,
                idempotency_key=_idem_key(user_id, "undo_write_action", args),
            ),
            None,
        )


def _looks_like_reminder_without_create_verb(lowered: str) -> bool:
    soft = ("nhắc", "nhac", "reminder", "họp", "hop", "lịch", "lich")
    has_soft = any(token in lowered for token in soft)
    has_time = bool(
        re.search(r"ngày mai|ngay mai|\bmai\b|hôm nay|hom nay|\d{1,2}\s*h|\d{1,2}:\d{2}", lowered)
    )
    return has_soft and has_time


def _idem_key(user_id: str, tool_name: str, arguments: dict[str, Any]) -> str:
    payload = (
        f"{user_id}|{tool_name}|"
        + json.dumps(arguments, sort_keys=True, ensure_ascii=False)
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


_TIME_PREFIXES = {
    "vào",
    "vao",
    "ngày",
    "ngay",
    "mai",
    "hôm",
    "hom",
    "lúc",
    "luc",
    "tuần",
    "tuan",
    "at",
    "on",
}


def _extract_title(question: str) -> str | None:
    patterns = [
        r"(?:tạo nhắc|tao nhac|tạo lịch|tao lich|đặt lịch|dat lich|đặt nhắc|dat nhac)\s+(.+?)(?:\s+vào|\s+vao|\s+lúc|\s+luc|\s+ngày|\s+ngay|\s+mai|\s+hôm|\s+hom|\s+tuần|\s+tuan|\d{1,2}/|$)",
        r"create reminder\s+(.+?)(?:\s+at|\s+on|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, question, flags=re.IGNORECASE)
        if match:
            title = match.group(1).strip(" :.-")
            if not title:
                continue
            first = title.split()[0].lower()
            if first in _TIME_PREFIXES:
                continue
            return title
    return None


def _extract_id(question: str) -> int | None:
    match = re.search(r"#?\b(\d+)\b", question)
    if not match:
        return None
    return int(match.group(1))
