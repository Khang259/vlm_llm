from collections.abc import Callable
from pathlib import Path

from app.domain.gateways import Embedder, PdfLoader
from app.domain.repositories import (
    AclRepository,
    ChunkEmbeddingRepository,
    ChunkRepository,
    DocumentRepository,
)
from app.infrastructure.docs.pdf_loader import default_title

MIN_CHARS = 80
MAX_CHARS = 1200


class IngestPdf:
    def __init__(
        self,
        documents: DocumentRepository,
        chunks: ChunkRepository,
        embeddings: ChunkEmbeddingRepository,
        acl: AclRepository,
        loader: PdfLoader,
        embedder: Embedder,
        notify: Callable[[str], None],
    ) -> None:
        self._documents = documents
        self._chunks = chunks
        self._embeddings = embeddings
        self._acl = acl
        self._loader = loader
        self._embedder = embedder
        self._notify = notify

    def execute(self, path: str, acl_owner: str, title: str | None = None) -> int:
        resolved = str(Path(path).resolve())
        doc_title = title or default_title(resolved)
        existing = self._documents.find_by_path(resolved)
        if existing is not None:
            self._acl.grant_read(acl_owner, existing)
            self._notify(
                f"[ingest] Tài liệu đã có document_id={existing}, "
                f"ACL owner={acl_owner}."
            )
            return existing

        self._notify(f"[ingest] Đang đọc PDF: {resolved}")
        pages = self._loader.load_pages(resolved)
        prepared = _chunk_pages(pages)
        self._notify(f"[ingest] {len(pages)} trang → {len(prepared)} chunk")

        document_id = self._documents.create(doc_title, resolved, status="approved")
        chunk_ids = self._chunks.replace_all(document_id, prepared)
        for chunk_id, (content, _, _, _) in zip(chunk_ids, prepared):
            vector = self._embedder.embed_passage(content)
            self._embeddings.save(chunk_id, vector, self._embedder.model_name)

        self._acl.grant_read(acl_owner, document_id)
        self._notify(
            f"[ingest] Xong document_id={document_id}, "
            f"chunks={len(chunk_ids)}, ACL owner={acl_owner}"
        )
        return document_id


def _chunk_pages(pages: list[tuple[int, str]]) -> list[tuple[str, str, int, int]]:
    result: list[tuple[str, str, int, int]] = []
    buffer = ""
    buf_start = 0
    buf_end = 0
    section = ""

    def flush() -> None:
        nonlocal buffer, buf_start, buf_end, section
        text = buffer.strip()
        if not text:
            buffer = ""
            return
        label = section or f"Trang {buf_start}"
        result.append((text, label, buf_start, buf_end))
        buffer = ""

    for page_no, text in pages:
        heading = _guess_heading(text)
        if heading:
            section = heading
        page_section = section or f"Trang {page_no}"
        if len(text) <= MAX_CHARS:
            if buffer and len(buffer) + len(text) + 1 > MAX_CHARS:
                flush()
            if not buffer:
                buf_start = page_no
                section = page_section
            buffer = f"{buffer}\n\n{text}".strip() if buffer else text
            buf_end = page_no
            if len(buffer) >= MIN_CHARS:
                flush()
            continue

        flush()
        for part in _split_long(text, MAX_CHARS):
            result.append((part, page_section, page_no, page_no))

    flush()
    return result


def _split_long(text: str, limit: int) -> list[str]:
    parts: list[str] = []
    start = 0
    while start < len(text):
        parts.append(text[start : start + limit].strip())
        start += limit
    return [part for part in parts if part]


def _guess_heading(text: str) -> str | None:
    for line in text.splitlines()[:8]:
        cleaned = line.strip()
        if 8 <= len(cleaned) <= 80 and cleaned[0].isupper():
            words = cleaned.split()
            if 2 <= len(words) <= 12:
                return cleaned
    return None
