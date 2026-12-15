from collections.abc import Callable
from collections import Counter
import math

from app.application.hybrid_search import B, K1, RRF_K, tokenize
from app.domain.document import Citation, DocumentChunk
from app.domain.gateways import Embedder
from app.domain.repositories import ChunkRepository

CANDIDATES = 10
TOP_K = 5
GENERIC_TERMS = {
    "pattern",
    "patterns",
    "architecture",
    "enterprise",
    "application",
    "applications",
    "software",
    "system",
    "systems",
    "design",
    "book",
    "chapter",
    "page",
    "trang",
    "mục",
    "sach",
    "tài",
    "lieu",
    "liệu",
    "theo",
    "trong",
    "này",
    "nay",
    "what",
    "how",
    "does",
    "about",
    "explain",
    "giải",
    "thích",
}


class RetrieveChunks:
    def __init__(
        self,
        chunks: ChunkRepository,
        embedder: Embedder,
        notify: Callable[[str], None],
    ) -> None:
        self._chunks = chunks
        self._embedder = embedder
        self._notify = notify

    def execute(self, user_id: str, question: str) -> list[DocumentChunk]:
        stored = self._chunks.list_for_user(user_id)
        if not stored:
            self._notify("[rag] Không có chunk nào user được đọc.")
            return []

        keywords = _keyword_rank(question, stored, CANDIDATES)
        query_vec = self._embedder.embed_query(question)
        terms = _meaningful_terms(question)
        max_distance = 0.45 if terms else 0.28
        vectors = self._chunks.search_vector(
            user_id, query_vec, CANDIDATES, max_distance=max_distance
        )
        found = _fuse([keywords, vectors], TOP_K)
        found = _require_term_overlap(found, terms)
        # Tạm tắt log debug retrieval
        # if not found:
        #     self._notify("[rag] Không đủ căn cứ trong tài liệu (F3).")
        # self._notify(f"[rag] keyword={_brief(keywords)}")
        # self._notify(f"[rag] vector={_brief(vectors)}")
        # self._notify(f"[rag] hybrid={_brief(found)}")
        return found

    def citations(self, chunks: list[DocumentChunk]) -> list[Citation]:
        return [
            Citation(
                title=chunk.title,
                section=chunk.section,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                chunk_id=chunk.chunk_id,
            )
            for chunk in chunks
        ]


def _brief(chunks: list[DocumentChunk]) -> str:
    if not chunks:
        return "[]"
    return "[" + ", ".join(
        f"id={c.chunk_id}:p{c.page_start}" for c in chunks
    ) + "]"


def _meaningful_terms(question: str) -> list[str]:
    return [term for term in tokenize(question) if term not in GENERIC_TERMS]


def _require_term_overlap(
    chunks: list[DocumentChunk], terms: list[str]
) -> list[DocumentChunk]:
    if not chunks or not terms:
        return []
    anchor = max(terms, key=len)
    required = [anchor] if len(anchor) >= 6 else terms
    kept: list[DocumentChunk] = []
    for chunk in chunks:
        haystack = chunk.content.lower()
        if all(term in haystack for term in required):
            kept.append(chunk)
    return kept


def _keyword_rank(
    question: str, chunks: list[DocumentChunk], limit: int
) -> list[DocumentChunk]:
    query = _meaningful_terms(question)
    if not query or not chunks:
        return []
    docs = [tokenize(chunk.content) for chunk in chunks]
    avgdl = sum(len(doc) for doc in docs) / len(docs)
    df: Counter[str] = Counter()
    for doc in docs:
        df.update(set(doc))
    scored: list[tuple[float, DocumentChunk]] = []
    total = len(docs)
    for chunk, doc in zip(chunks, docs):
        score = _bm25(query, doc, df, total, avgdl)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [chunk for _, chunk in scored[:limit]]


def _fuse(
    rankings: list[list[DocumentChunk]], limit: int
) -> list[DocumentChunk]:
    scores: dict[int, float] = {}
    by_id: dict[int, DocumentChunk] = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, start=1):
            scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0) + 1 / (RRF_K + rank)
            by_id[chunk.chunk_id] = chunk
    ordered = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)
    return [by_id[chunk_id] for chunk_id in ordered[:limit]]


def _bm25(
    query: list[str],
    doc: list[str],
    df: Counter[str],
    total: int,
    avgdl: float,
) -> float:
    if not doc or avgdl == 0:
        return 0
    counts = Counter(doc)
    score = 0.0
    length = len(doc)
    for term in query:
        freq = counts.get(term, 0)
        if freq == 0:
            continue
        idf = math.log(1 + (total - df[term] + 0.5) / (df[term] + 0.5))
        denom = freq + K1 * (1 - B + B * length / avgdl)
        score += idf * (freq * (K1 + 1)) / denom
    return score
