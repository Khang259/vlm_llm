from uuid import UUID

from app.application.answer_question import AnswerQuestion
from app.application.load_recent import LoadRecent
from app.application.save_message import SaveMessage
from app.domain.message import Role, Status


class ChatTurn:
    def __init__(
        self,
        load_recent: LoadRecent,
        save_message: SaveMessage,
        answer_question: AnswerQuestion,
        history_size: int,
    ) -> None:
        self._load_recent = load_recent
        self._save_message = save_message
        self._answer_question = answer_question
        self._history_size = history_size

    def execute(self, session_id: UUID, question: str) -> str:
        history = self._load_recent.execute(session_id, self._history_size)
        self._save_message.execute(session_id, Role.USER, question)
        try:
            answer = self._answer_question.execute(history, question)
        except Exception as exc:
            error_text = f"Lỗi: {exc}"
            self._save_message.execute(session_id, Role.ASSISTANT, error_text, Status.ERROR)
            return error_text
        self._save_message.execute(session_id, Role.ASSISTANT, answer)
        return answer
