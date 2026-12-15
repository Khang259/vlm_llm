import re

from app.domain.tool import ToolCall

LIST_MARKERS = (
    "danh sách tài liệu",
    "liệt kê tài liệu",
    "list documents",
    "tài liệu nào",
    "có những tài liệu",
)

KEYWORD_MARKERS = (
    "tìm theo từ khóa",
    "tìm từ khóa",
    "keyword",
    "search trong tài liệu",
    "tra cứu từ khóa",
)

PAGE_PATTERN = re.compile(
    r"(?:trang|page)\s*(\d+)(?:\s*[-–]\s*(\d+))?",
    flags=re.IGNORECASE,
)


class PlanTools:
    def execute(self, question: str) -> list[ToolCall]:
        lowered = question.lower().strip()
        calls: list[ToolCall] = []

        if any(marker in lowered for marker in LIST_MARKERS):
            calls.append(ToolCall(name="list_documents", arguments={}))

        page_match = PAGE_PATTERN.search(question)
        if page_match:
            start = int(page_match.group(1))
            end = int(page_match.group(2) or start)
            calls.append(
                ToolCall(
                    name="get_document_pages",
                    arguments={"page_start": start, "page_end": end},
                )
            )

        if any(marker in lowered for marker in KEYWORD_MARKERS):
            query = _extract_keyword_query(question)
            if query:
                calls.append(
                    ToolCall(
                        name="search_documents_keyword",
                        arguments={"query": query, "limit": 5},
                    )
                )

        return calls[:5]


def _extract_keyword_query(question: str) -> str:
    for marker in KEYWORD_MARKERS:
        idx = question.lower().find(marker)
        if idx >= 0:
            tail = question[idx + len(marker) :].strip(" :.-")
            if tail:
                return tail
    cleaned = re.sub(
        r"(tìm theo từ khóa|tìm từ khóa|keyword|search trong tài liệu|tra cứu từ khóa)",
        "",
        question,
        flags=re.IGNORECASE,
    ).strip(" :.-")
    return cleaned
