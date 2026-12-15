from uuid import UUID

from app.application.chat_turn import ChatTurn

EXIT_COMMANDS = {"exit", "quit", "q"}
HELP_TEXT = """
Lệnh:
  help             Hiện hướng dẫn
  exit / quit / q  Thoát

Phase 1 RAG:
  Hỏi về Patterns of Enterprise Application Architecture.

Phase 2 công cụ chỉ đọc:
  - danh sách tài liệu
  - tìm theo từ khóa Repository
  - đọc trang 250

Phase 3 công cụ ghi (có phê duyệt, bắt buộc marker tạo/đặt):
  - cấp quyền ghi
  - tạo nhắc họp team vào ngày mai 9h
  - đồng ý   /   hủy
  - xóa nhắc <id>
  - hoàn tác <action_id>
  - thu hồi quyền ghi
  (Câu không có 'tạo'/'đặt' như 'nhắc team họp...' sẽ không ghi)

Phase 4 ops:
  - Feature flag / canary / circuit: xem RUNBOOK.md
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
        answer, streamed = chat_turn.execute(session_id, raw)
        if not streamed:
            print(f"Bot: {answer}\n")
        else:
            print()
