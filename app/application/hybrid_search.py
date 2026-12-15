import math
import re
from collections import Counter

from app.domain.message import Message

STOPWORDS = {
    "tôi",
    "là",
    "gì",
    "của",
    "bạn",
    "có",
    "không",
    "và",
    "cho",
    "một",
    "các",
    "những",
    "được",
    "này",
    "đó",
    "với",
    "thì",
    "mà",
    "ạ",
    "à",
    "ơi",
}

K1 = 1.5
B = 0.75
RRF_K = 60


def tokenize(text: str) -> list[str]:
    words = re.findall(r"\w+", text.lower(), flags=re.UNICODE)
    return [word for word in words if len(word) >= 2 and word not in STOPWORDS]


def keyword_rank(question: str, messages: list[Message], limit: int) -> list[Message]:
    query = tokenize(question)
    if not query or not messages:
        return []

    docs = [tokenize(message.content) for message in messages]
    avgdl = sum(len(doc) for doc in docs) / len(docs)
    df: Counter[str] = Counter()
    for doc in docs:
        df.update(set(doc))

    scored: list[tuple[float, Message]] = []
    total = len(docs)
    for message, doc in zip(messages, docs):
        score = _bm25(query, doc, df, total, avgdl)
        if score > 0:
            scored.append((score, message))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [message for _, message in scored[:limit]]


def fuse(rankings: list[list[Message]], limit: int) -> list[Message]:
    scores: dict[int, float] = {}
    by_seq: dict[int, Message] = {}
    for ranking in rankings:
        for rank, message in enumerate(ranking, start=1):
            scores[message.seq] = scores.get(message.seq, 0) + 1 / (RRF_K + rank)
            by_seq[message.seq] = message
    ordered = sorted(scores, key=lambda seq: scores[seq], reverse=True)
    return [by_seq[seq] for seq in ordered[:limit]]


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
