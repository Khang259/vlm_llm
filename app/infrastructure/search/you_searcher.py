from app.infrastructure.search import web_search


class YouSearcher:
    def needs_search(self, question: str) -> bool:
        return web_search.needs_search(question)

    def looks_insufficient(self, answer: str) -> bool:
        return web_search.looks_insufficient(answer)

    def search(self, question: str) -> list[dict]:
        return web_search.web_search(question)

    def build_prompt(self, question: str, results: list[dict]) -> str:
        context = web_search.format_search_context(results)
        return web_search.build_prompt_with_search(question, context)
