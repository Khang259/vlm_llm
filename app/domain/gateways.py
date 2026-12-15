from collections.abc import Iterator
from typing import Protocol


class ChatModel(Protocol):
    def generate(self, messages: list[dict], max_new_tokens: int) -> str: ...

    def generate_stream(
        self, messages: list[dict], max_new_tokens: int
    ) -> Iterator[str]: ...


class TokenCounter(Protocol):
    def count(self, text: str) -> int: ...


class Embedder(Protocol):
    model_name: str

    def embed_query(self, text: str) -> list[float]: ...

    def embed_passage(self, text: str) -> list[float]: ...


class WebSearcher(Protocol):
    def needs_search(self, question: str) -> bool: ...

    def looks_insufficient(self, answer: str) -> bool: ...

    def search(self, question: str) -> list[dict]: ...

    def build_prompt(self, question: str, results: list[dict]) -> str: ...


class PdfLoader(Protocol):
    def load_pages(self, path: str) -> list[tuple[int, str]]: ...
