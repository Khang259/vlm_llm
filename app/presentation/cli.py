from uuid import UUID

from app.application.chat_turn import ChatTurn

EXIT_COMMANDS = {"exit", "quit", "q"}
HELP_TEXT = """
Lệnh:
  help             Hiện hướng dẫn
  exit / quit / q  Thoát

Hỏi thường → trả lời text.
Có từ khóa tìm/tra cứu/search → search web.
Nếu câu trả lời thiếu thông tin → tự động search thêm 1 lần.
""".strip()


def run_cli(chat_turn: ChatTurn, session_id: UUID) -> None:
    print(HELP_TEXT)
    print()
    while True:
        raw = input("Bạn: ").strip()
        if not raw:
            continue
        if raw.lower() in EXIT_COMMANDS:
            print("Tạm biệt.")
            break
        if raw.lower() == "help":
            print(HELP_TEXT)
            print()
            continue
        print(f"Bot: {chat_turn.execute(session_id, raw)}\n")
