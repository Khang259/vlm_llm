from collections.abc import Callable

from app.domain.gateways import Embedder
from app.domain.message import Status
from app.domain.repositories import EmbeddingRepository


class IndexMessage:
    def __init__(
        self,
        embeddings: EmbeddingRepository,
        embedder: Embedder,
        notify: Callable[[str], None],
    ) -> None:
        self._embeddings = embeddings
        self._embedder = embedder
        self._notify = notify

    def execute(self, message_id: int, content: str, status: Status) -> None:
        if status != Status.OK:
            return
        try:
            vector = self._embedder.embed_passage(content)
            self._embeddings.save(message_id, vector, self._embedder.model_name)
        except Exception as exc:
            self._notify(f"[retrieval] Không lưu embedding: {exc}")
