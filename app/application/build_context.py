from collections.abc import Callable
from uuid import UUID

from app.application.count_tokens import MODEL_ROLES, CountTokens
from app.application.model_message import to_model_message
from app.application.retrieve_messages import RetrieveMessages
from app.application.summarize_session import SummarizeSession
from app.domain.message import Message
from app.domain.repositories import MessageRepository, SummaryRepository
from app.domain.summary import SessionSummary

RESERVED_TOKENS = 512


class BuildContext:
    def __init__(
        self,
        messages: MessageRepository,
        summaries: SummaryRepository,
        count_tokens: CountTokens,
        summarize: SummarizeSession,
        retrieve: RetrieveMessages,
        notify: Callable[[str], None],
        budget: int,
        ratio: float,
        target_ratio: float,
        keep_recent: int,
    ) -> None:
        self._messages = messages
        self._summaries = summaries
        self._count_tokens = count_tokens
        self._summarize = summarize
        self._retrieve = retrieve
        self._notify = notify
        self._budget = budget
        self._ratio = ratio
        self._target_ratio = target_ratio
        self._keep_recent = keep_recent

    def execute(self, session_id: UUID, question: str) -> list[dict]:
        summary = self._summaries.latest(session_id)
        after = summary.covers_up_to_seq if summary else 0
        history = [
            m for m in self._messages.list_ok_after(session_id, after) if m.role in MODEL_ROLES
        ]
        used = self._used(summary, history, question)
        threshold = int(self._budget * self._ratio)
        # Tạm tắt log debug tokens
        # self._notify(
        #     f"[tokens] context={used} ngưỡng={threshold} "
        #     f"({int(self._ratio * 100)}% của budget {self._budget})"
        # )
        if used >= threshold:
            summary, history = self._compress(session_id, summary, history, question, used, threshold)
        found = self._retrieve.execute(session_id, question)
        note = self._retrieve.note(session_id, question, found)
        return self._to_model(summary, history, found, note)

    def _compress(
        self,
        session_id: UUID,
        summary: SessionSummary | None,
        history: list[Message],
        question: str,
        used: int,
        threshold: int,
    ) -> tuple[SessionSummary | None, list[Message]]:
        self._notify(
            f"[summarizer] Đạt ngưỡng: {used} >= {threshold}. Bắt đầu tóm tắt."
        )
        keep = max(self._keep_recent, 0)
        if len(history) <= keep:
            self._notify("[summarizer] Chưa đủ tin cũ để nén, giữ nguyên history.")
            return summary, history

        older = history[:-keep] if keep else history
        recent = history[-keep:] if keep else []
        target = int(self._budget * self._target_ratio)
        self._notify(
            f"[summarizer] Nén seq {older[0].seq}..{older[-1].seq}, "
            f"giữ {len(recent)} tin gần nhất, mục tiêu <= {target} token."
        )
        try:
            summary = self._summarize.execute(session_id, summary, older)
            history = recent
        except Exception as exc:
            self._notify(f"[summarizer] Lỗi: {exc}. Giữ history hiện tại.")
            return summary, history

        after = self._used(summary, history, question)
        self._notify(f"[summarizer] Token sau tóm tắt: {after}")
        return summary, history

    def _used(
        self,
        summary: SessionSummary | None,
        history: list[Message],
        question: str,
    ) -> int:
        total = self._count_tokens.of_messages(history)
        total += self._count_tokens.of_text(question) + RESERVED_TOKENS
        if summary:
            total += self._count_tokens.of_text(summary.content) + 4
        return total

    def _to_model(
        self,
        summary: SessionSummary | None,
        history: list[Message],
        found: list[Message],
        note: str | None,
    ) -> list[dict]:
        result: list[dict] = []
        if summary:
            result.append(
                to_model_message("system", "Tóm tắt hội thoại trước:\n" + summary.content)
            )
        if note:
            result.append(to_model_message("system", note))
        seen = {message.seq for message in history}
        extra = [message for message in found if message.seq not in seen]
        extra.sort(key=lambda message: message.seq)
        for message in extra:
            if message.role in MODEL_ROLES:
                result.append(to_model_message(message.role.value, message.content))
        for message in history:
            result.append(to_model_message(message.role.value, message.content))
        return result
