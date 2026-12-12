from app.application.answer_question import AnswerQuestion
from app.application.chat_turn import ChatTurn
from app.application.create_session import CreateSession
from app.application.load_recent import LoadRecent
from app.application.save_message import SaveMessage
from app.infrastructure.config import load_settings
from app.infrastructure.db.connection import connect
from app.infrastructure.db.pg_message_repository import PgMessageRepository
from app.infrastructure.db.pg_session_repository import PgSessionRepository
from app.infrastructure.llm.qwen_vl import QwenVL
from app.infrastructure.search.you_searcher import YouSearcher
from app.presentation.cli import run_cli


def main() -> None:
    settings = load_settings()
    if not settings.ydc_api_key:
        print("Cảnh báo: thiếu YDC_API_KEY trong .env — search sẽ không chạy được.")

    conn = connect(settings.database_url)
    try:
        session_id = CreateSession(PgSessionRepository(conn)).execute(settings.user_id)
        print(f"Session: {session_id}")

        print("Đang load model (chỉ 1 lần)...")
        llm = QwenVL()
        print("Sẵn sàng.")

        messages = PgMessageRepository(conn)
        chat_turn = ChatTurn(
            LoadRecent(messages),
            SaveMessage(messages),
            AnswerQuestion(llm, YouSearcher(), print),
            settings.history_size,
        )
        run_cli(chat_turn, session_id)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
