import re
from collections.abc import Callable
from uuid import UUID

from app.application.hybrid_search import fuse, keyword_rank
from app.domain.gateways import Embedder
from app.domain.message import Message
from app.domain.repositories import EmbeddingRepository, MessageRepository

TOP_K = 5
CANDIDATES = 10

ORDINALS = {
    "nhất": 1,
    "một": 1,
    "hai": 2,
    "ba": 3,
    "tư": 4,
    "bốn": 4,
    "năm": 5,
    "sáu": 6,
    "bảy": 7,
    "tám": 8,
    "chín": 9,
    "mười": 10,
}


class RetrieveMessages:
    def __init__(
        self,
        messages: MessageRepository,
        embeddings: EmbeddingRepository,
        embedder: Embedder,
        notify: Callable[[str], None],
    ) -> None:
        self._messages = messages
        self._embeddings = embeddings
        self._embedder = embedder
        self._notify = notify

    def execute(self, session_id: UUID, question: str) -> list[Message]:
        index = question_index(question)
        if index is not None:
            return self._by_order(session_id, index)
        return self._by_hybrid(session_id, question)

    def note(self, session_id: UUID, question: str, found: list[Message]) -> str | None:
        index = question_index(question)
        if index is None:
            if not found:
                return None
            lines = ["Tin liên quan đã tìm lại:"]
            for message in found:
                lines.append(f"seq={message.seq} {message.role.value}: {message.content}")
            return "\n".join(lines)
        if not found:
            return f"Không có câu hỏi thứ {index} của người dùng trong phiên này."
        return f"Câu hỏi thứ {index} của người dùng là: {found[0].content}"

    def _by_order(self, session_id: UUID, index: int) -> list[Message]:
        message = self._messages.nth_user_ok(session_id, index)
        if message is None:
            self._notify(f"[retrieval] Không tìm thấy câu hỏi thứ {index}.")
            return []
        self._notify(
            f"[retrieval] câu thứ {index}: seq={message.seq} "
            f"{message.role.value}: {message.content}"
        )
        return [message]

    def _by_hybrid(self, session_id: UUID, question: str) -> list[Message]:
        stored = self._messages.list_ok(session_id)
        if not stored:
            return []

        keywords = keyword_rank(question, stored, CANDIDATES)
        vectors = self._by_meaning(session_id, question)
        found = fuse([keywords, vectors], TOP_K)
        # Tạm tắt log debug retrieval memory
        # self._print_rank("keyword", keywords)
        # self._print_rank("vector", vectors)
        # self._print_rank("hybrid", found)
        return found

    def _by_meaning(self, session_id: UUID, question: str) -> list[Message]:
        try:
            vector = self._embedder.embed_query(question)
            return self._embeddings.search(session_id, vector, CANDIDATES)
        except Exception as exc:
            self._notify(f"[retrieval] Tìm theo nghĩa lỗi: {exc}")
            return []

    def _print_rank(self, name: str, messages: list[Message]) -> None:
        self._notify(f"[retrieval] {name}: {len(messages)} tin")
        for message in messages:
            self._notify(
                f"  seq={message.seq} {message.role.value}: {message.content}"
            )


def question_index(question: str) -> int | None:
    text = question.lower()
    if "đầu tiên" in text and ("câu" in text or "hỏi" in text):
        return 1
    match = re.search(r"câu(?: hỏi)? thứ\s+(\d+)", text)
    if match:
        return int(match.group(1))
    match = re.search(r"câu(?: hỏi)? thứ\s+(\w+)", text)
    if match and match.group(1) in ORDINALS:
        return ORDINALS[match.group(1)]
    return None
