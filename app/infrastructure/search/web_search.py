"""Web search qua You.com SDK (youdotcom)."""

from __future__ import annotations

import os
import re

from youdotcom import You
from youdotcom.models import Extraction, ExtractionMode

SEARCH_KEYWORDS = (
    "tìm",
    "tim",
    "tra cứu",
    "tra cuu",
    "search",
    "google",
    "tra giúp",
    "tìm giúp",
)

INSUFFICIENT_PATTERNS = (
    r"không (đủ|có) thông tin",
    r"khong (du|co) thong tin",
    r"không (thể|nên) xác định",
    r"khong (the|nen) xac dinh",
    r"(tôi|toi) không (biết|chắc)",
    r"(toi|tôi) khong (biet|chac)",
    r"không biết",
    r"khong biet",
    r"xin lỗi[, ]? tôi không",
    r"xin loi[, ]? toi khong",
    r"không thể trả lời",
    r"khong the tra loi",
    r"i don't know",
    r"i do not know",
    r"not enough information",
    r"cannot determine",
    r"unable to (answer|determine)",
)


def needs_search(question: str) -> bool:
    q = question.lower()
    return any(keyword in q for keyword in SEARCH_KEYWORDS)


def looks_insufficient(answer: str) -> bool:
    text = answer.lower()
    return any(re.search(pattern, text) for pattern in INSUFFICIENT_PATTERNS)


def clean_search_query(question: str) -> str:
    """Bỏ cụm 'tìm/search...' để query sạch hơn."""
    query = question.strip()
    prefixes = (
        "tìm kiếm giúp",
        "tìm giúp",
        "tra cứu giúp",
        "tra giúp",
        "tìm kiếm",
        "tra cứu",
        "search for",
        "search",
        "google",
        "tìm",
        "tim",
    )
    lower = query.lower()
    for prefix in prefixes:
        if lower.startswith(prefix):
            query = query[len(prefix) :].strip(" :,-")
            break
    return query or question.strip()


def _clip(text: str, max_chars: int = 400) -> str:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."


def web_search(query: str, count: int = 5) -> list[dict]:
    """Gọi You.com Search API, trả list {title, url, snippet}."""
    api_key = os.getenv("YDC_API_KEY")
    if not api_key or not api_key.strip():
        raise RuntimeError("Thiếu YDC_API_KEY trong .env")

    search_query = clean_search_query(query)
    with You(api_key_auth=api_key, timeout_ms=30_000) as you:
        res = you.search(
            query=search_query,
            count=count,
            extraction=Extraction(extraction_mode=ExtractionMode.HIGHLIGHTS),
        )

    results: list[dict] = []
    web = (res.results.web or []) if res.results else []
    for item in web:
        snippet_parts: list[str] = []
        if item.contents and item.contents.highlights:
            snippet_parts.extend(item.contents.highlights)
        elif item.snippets:
            snippet_parts.extend(item.snippets)
        elif item.description:
            snippet_parts.append(item.description)

        results.append(
            {
                "title": item.title or "Untitled",
                "url": item.url or "",
                "snippet": _clip(" ".join(snippet_parts).strip()),
            }
        )
    return results


def format_search_context(results: list[dict]) -> str:
    if not results:
        return "Không tìm thấy kết quả trên internet."

    blocks = []
    for i, item in enumerate(results, start=1):
        blocks.append(
            f"[{i}] {item['title']}\n"
            f"{item['snippet']}\n"
            f"URL: {item['url']}"
        )
    return "\n\n".join(blocks)


def build_prompt_with_search(question: str, context: str) -> str:
    return (
        "Bạn là trợ lý trả lời dựa trên kết quả tìm kiếm.\n"
        "Hãy đọc các nguồn [1], [2], ... rồi trả lời ngắn gọn bằng tiếng Việt.\n"
        "Bắt buộc nêu số nguồn khi dùng thông tin, ví dụ [1].\n"
        "Nếu nguồn không có dữ liệu đủ (ví dụ thiếu dự báo ngày mai), hãy nói rõ.\n"
        "Không nhắc lại nguyên văn mục 'Câu hỏi'.\n\n"
        f"Nguồn:\n{context}\n\n"
        f"Hãy trả lời: {question}"
    )
