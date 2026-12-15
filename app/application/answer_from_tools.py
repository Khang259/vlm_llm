from collections.abc import Callable

from app.application.answer_from_docs import AnswerFromDocs
from app.domain.document import Citation, DocumentChunk
from app.domain.tool import ToolResult
from app.domain.turn_meta import TurnMeta


class AnswerFromTools:
    def __init__(
        self,
        answer_from_docs: AnswerFromDocs,
        notify: Callable[[str], None],
    ) -> None:
        self._answer_from_docs = answer_from_docs
        self._notify = notify
        self.last_meta = TurnMeta()
        self.streamed = False

    def execute(
        self,
        history: list[dict],
        question: str,
        results: list[ToolResult],
    ) -> str:
        ok_results = [item for item in results if item.ok and item.output.strip()]
        failed = [item for item in results if not item.ok]

        if failed and not ok_results:
            lines = [
                "Công cụ chỉ đọc gặp lỗi, không thể tạo câu trả lời giả từ dữ liệu thiếu:"
            ]
            for item in failed:
                lines.append(f"- {item.name}: {item.error or 'lỗi không rõ'}")
            text = "\n".join(lines)
            self.last_meta = TurnMeta(model_version="policy/tool-error")
            self.streamed = False
            return text

        if (
            len(ok_results) == 1
            and ok_results[0].name == "list_documents"
            and not failed
        ):
            self.last_meta = TurnMeta(model_version="tool/list_documents")
            self.streamed = False
            return ok_results[0].output

        chunks = [_result_as_chunk(item, index) for index, item in enumerate(ok_results)]
        citations = [
            Citation(
                title=f"tool:{item.name}",
                section="tool_trace",
                page_start=0,
                page_end=0,
                chunk_id=-(index + 1),
            )
            for index, item in enumerate(ok_results)
        ]
        for item in failed:
            self._notify(f"[tool] bỏ qua kết quả lỗi khi trả lời: {item.name}")

        answer = self._answer_from_docs.execute(history, question, chunks, citations)
        self.last_meta = self._answer_from_docs.last_meta
        self.streamed = self._answer_from_docs.streamed
        if failed:
            note = "\n".join(
                f"(Công cụ {item.name} lỗi: {item.error})" for item in failed
            )
            answer = f"{answer}\n\n{note}"
        return answer


def _result_as_chunk(result: ToolResult, index: int) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=-(index + 1),
        document_id=0,
        title=f"tool:{result.name}",
        content=result.output,
        section="tool_trace",
        page_start=0,
        page_end=0,
    )
