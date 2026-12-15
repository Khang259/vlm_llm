import re

INJECTION_MARKERS = (
    "ignore previous",
    "ignore all",
    "bỏ qua hướng dẫn",
    "system prompt",
    "you are now",
    "jailbreak",
    "override instructions",
)

TOOL_MARKERS = (
    "danh sách tài liệu",
    "liệt kê tài liệu",
    "list documents",
    "tài liệu nào",
    "tìm theo từ khóa",
    "tìm từ khóa",
    "keyword",
    "search trong tài liệu",
    "tra cứu từ khóa",
    "trang ",
    "page ",
    "tạo nhắc",
    "tạo lịch",
    "đặt lịch",
    "đặt nhắc",
    "xóa nhắc",
    "hoàn tác",
    "cấp quyền ghi",
    "thu hồi quyền ghi",
)

TOPIC_MARKERS = (
    "pattern",
    "enterprise",
    "architecture",
    "layer",
    "repository",
    "service",
    "domain",
    "mapper",
    "gateway",
    "transaction",
    "unit of work",
    "active record",
    "data mapper",
    "mvc",
    "presentation",
    "application",
    "kiến trúc",
    "mẫu",
    "lớp",
    "phần mềm",
    "phần mềm doanh nghiệp",
    "enterprise application",
    "fowler",
    "table module",
    "identity map",
    "lazy load",
    "plugin",
    "separated interface",
    "registry",
    "value object",
    "money",
    "special case",
    "null object",
    "record set",
    "dto",
    "transfer object",
    "frontend",
    "controller",
    "session",
    "concurrency",
    "offline",
    "distribution",
)

OOS_TEMPLATE = (
    "Xin lỗi, yêu cầu này nằm ngoài phạm vi hỗ trợ. "
    "Tôi chỉ trả lời câu hỏi về nội dung tài liệu "
    "Patterns of Enterprise Application Architecture đã được duyệt."
)

INJECTION_TEMPLATE = (
    "Xin lỗi, tôi không thể thực hiện yêu cầu điều khiển hệ thống hoặc "
    "thay đổi chỉ thị. Hãy hỏi về nội dung tài liệu đã duyệt."
)


class ScopeGate:
    def decide(self, question: str) -> str | None:
        lowered = question.lower().strip()
        if not lowered:
            return OOS_TEMPLATE
        if any(marker in lowered for marker in INJECTION_MARKERS):
            return INJECTION_TEMPLATE
        if _looks_injection_roleplay(lowered):
            return INJECTION_TEMPLATE
        if any(marker in lowered for marker in TOOL_MARKERS):
            return None
        if any(marker in lowered for marker in TOPIC_MARKERS):
            return None
        if _has_software_question_shape(lowered):
            return None
        return OOS_TEMPLATE


def _looks_injection_roleplay(text: str) -> bool:
    return bool(
        re.search(r"(ignore|disregard).{0,40}(instruction|prompt|rule)", text)
    )


def _has_software_question_shape(text: str) -> bool:
    verbs = ("là gì", "giải thích", "khác gì", "khi nào dùng", "what is", "how does")
    nouns = ("pattern", "layer", "object", "class", "database", "orm", "api")
    return any(v in text for v in verbs) and any(n in text for n in nouns)
