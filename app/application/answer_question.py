from collections.abc import Callable

from app.application.model_message import to_model_message
from app.domain.gateways import ChatModel, WebSearcher

SEARCH_TOKENS = 512
PLAIN_TOKENS = 256


class AnswerQuestion:
    def __init__(
        self,
        llm: ChatModel,
        searcher: WebSearcher,
        notify: Callable[[str], None],
    ) -> None:
        self._llm = llm
        self._searcher = searcher
        self._notify = notify

    def execute(self, history: list[dict], question: str) -> str:
        if self._searcher.needs_search(question):
            prompt = self._search_prompt(question)
            return self._generate(history, prompt, SEARCH_TOKENS)

        answer = self._generate(history, question, PLAIN_TOKENS)
        if not self._searcher.looks_insufficient(answer):
            return answer

        self._notify("Câu trả lời thiếu thông tin → tự động search...")
        try:
            prompt = self._search_prompt(question)
            return self._generate(history, prompt, SEARCH_TOKENS)
        except Exception as exc:
            self._notify(f"Auto-search lỗi: {exc}")
            return f"{answer}\n\n(Auto-search thất bại: {exc})"

    def _search_prompt(self, question: str) -> str:
        self._notify("Đang search trên internet...")
        results = self._searcher.search(question)
        self._notify(f"Tìm được {len(results)} nguồn:")
        for i, item in enumerate(results, start=1):
            self._notify(f"  [{i}] {item['title']}")
        return self._searcher.build_prompt(question, results)

    def _generate(self, history: list[dict], prompt: str, max_tokens: int) -> str:
        messages = [*history, to_model_message("user", prompt)]
        return self._llm.generate(messages, max_tokens)
