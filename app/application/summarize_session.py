from collections.abc import Callable
from uuid import UUID

from app.application.count_tokens import MODEL_ROLES, CountTokens
from app.application.model_message import to_model_message
from app.domain.gateways import ChatModel
from app.domain.message import Message
from app.domain.repositories import SummaryRepository
from app.domain.summary import SessionSummary

SUMMARY_INSTRUCTION = (
    "Tóm tắt hội thoại dưới đây bằng tiếng Việt, ngắn gọn.\n"
    "Giữ nguyên tên riêng, số liệu, câu hỏi và quyết định quan trọng.\n"
    "Không thêm thông tin không có trong hội thoại.\n"
    "Chỉ trả về bản tóm tắt."
)


class SummarizeSession:
    def __init__(
        self,
        summaries: SummaryRepository,
        llm: ChatModel,
        count_tokens: CountTokens,
        notify: Callable[[str], None],
        max_tokens: int,
    ) -> None:
        self._summaries = summaries
        self._llm = llm
        self._count_tokens = count_tokens
        self._notify = notify
        self._max_tokens = max_tokens

    def execute(
        self,
        session_id: UUID,
        previous: SessionSummary | None,
        older: list[Message],
    ) -> SessionSummary:
        usable = [m for m in older if m.role in MODEL_ROLES]
        content = self._write(previous, usable)
        covers = usable[-1].seq if usable else (previous.covers_up_to_seq if previous else 0)
        saved = self._summaries.add(session_id, covers, content)
        self._notify(
            f"[summarizer] Đã lưu version {saved.version}, "
            f"covers_up_to_seq={saved.covers_up_to_seq}, "
            f"tokens={self._count_tokens.of_text(saved.content)}"
        )
        self._notify("[summarizer] Nội dung:")
        self._notify(saved.content)
        return saved

    def _write(self, previous: SessionSummary | None, messages: list[Message]) -> str:
        parts: list[str] = []
        if previous:
            parts.append(f"Tóm tắt trước:\n{previous.content}")
        lines = [f"{m.role.value}: {m.content}" for m in messages]
        parts.append("Hội thoại:\n" + "\n".join(lines))
        prompt = SUMMARY_INSTRUCTION + "\n\n" + "\n\n".join(parts)
        return self._llm.generate(
            [to_model_message("user", prompt)], self._max_tokens
        ).strip()
