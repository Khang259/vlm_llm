from typing import Any

from app.application.hybrid_search import tokenize
from app.domain.repositories import ChunkRepository
from app.domain.tool import ToolSpec


class ListDocumentsTool:
    spec = ToolSpec(
        name="list_documents",
        description="Liệt kê tài liệu đã duyệt mà user hiện tại được đọc.",
        parameters={
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        scopes=("documents:read",),
    )

    def __init__(self, chunks: ChunkRepository) -> None:
        self._chunks = chunks

    def run(self, arguments: dict[str, Any], user_id: str) -> str:
        docs = self._chunks.list_documents_for_user(user_id)
        if not docs:
            return "Không có tài liệu nào user được phép đọc."
        lines = [
            f"- id={doc_id} | {title} | {count} chunks"
            for doc_id, title, count in docs
        ]
        return "Tài liệu được phép đọc:\n" + "\n".join(lines)


class SearchDocumentsKeywordTool:
    spec = ToolSpec(
        name="search_documents_keyword",
        description=(
            "Tìm đoạn trong tài liệu đã duyệt theo từ khóa (chỉ đọc, có ACL)."
        ),
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Từ khóa hoặc cụm cần tìm",
                },
                "limit": {
                    "type": "integer",
                    "description": "Số kết quả tối đa (1-10)",
                    "minimum": 1,
                    "maximum": 10,
                    "default": 5,
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        scopes=("documents:read",),
    )

    def __init__(self, chunks: ChunkRepository) -> None:
        self._chunks = chunks

    def run(self, arguments: dict[str, Any], user_id: str) -> str:
        query = str(arguments.get("query", "")).strip()
        if not query:
            raise ValueError("Thiếu tham số query")
        limit = int(arguments.get("limit", 5))
        limit = max(1, min(limit, 10))
        terms = tokenize(query)
        if not terms:
            raise ValueError("Query không có từ khóa hợp lệ")
        stored = self._chunks.list_for_user(user_id)
        if not stored:
            return "Không có tài liệu nào user được phép đọc."
        scored: list[tuple[int, object]] = []
        for chunk in stored:
            hay = chunk.content.lower()
            hits = sum(1 for term in terms if term in hay)
            if hits:
                scored.append((hits, chunk))
        scored.sort(key=lambda item: item[0], reverse=True)
        top = [chunk for _, chunk in scored[:limit]]
        if not top:
            return f"Không tìm thấy đoạn nào khớp từ khóa: {query}"
        lines: list[str] = []
        for index, chunk in enumerate(top, start=1):
            snippet = chunk.content.replace("\n", " ")[:280]
            lines.append(
                f"[{index}] {chunk.title} / {chunk.section} / "
                f"trang {chunk.page_start}-{chunk.page_end}\n{snippet}"
            )
        return "\n\n".join(lines)


class GetDocumentPagesTool:
    spec = ToolSpec(
        name="get_document_pages",
        description="Đọc nội dung các trang cụ thể trong tài liệu user được phép xem.",
        parameters={
            "type": "object",
            "properties": {
                "page_start": {
                    "type": "integer",
                    "description": "Trang bắt đầu (1-based)",
                    "minimum": 1,
                },
                "page_end": {
                    "type": "integer",
                    "description": "Trang kết thúc (mặc định = page_start)",
                    "minimum": 1,
                },
            },
            "required": ["page_start"],
            "additionalProperties": False,
        },
        scopes=("documents:read",),
    )

    def __init__(self, chunks: ChunkRepository) -> None:
        self._chunks = chunks

    def run(self, arguments: dict[str, Any], user_id: str) -> str:
        page_start = int(arguments["page_start"])
        page_end = int(arguments.get("page_end", page_start))
        if page_start < 1 or page_end < page_start:
            raise ValueError("Khoảng trang không hợp lệ")
        if page_end - page_start > 5:
            raise ValueError("Chỉ được đọc tối đa 6 trang mỗi lần gọi")
        found = self._chunks.list_by_pages(user_id, page_start, page_end)
        if not found:
            return f"Không có nội dung ở trang {page_start}-{page_end} (hoặc không có quyền)."
        lines: list[str] = []
        for chunk in found:
            snippet = chunk.content.replace("\n", " ")[:400]
            lines.append(
                f"{chunk.title} / {chunk.section} / "
                f"trang {chunk.page_start}-{chunk.page_end}\n{snippet}"
            )
        return "\n\n".join(lines)
