from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentChunk:
    chunk_id: int
    document_id: int
    title: str
    content: str
    section: str
    page_start: int
    page_end: int


@dataclass(frozen=True)
class Citation:
    title: str
    section: str
    page_start: int
    page_end: int
    chunk_id: int

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "section": self.section,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "chunk_id": self.chunk_id,
        }

    def label(self) -> str:
        page = (
            str(self.page_start)
            if self.page_start == self.page_end
            else f"{self.page_start}-{self.page_end}"
        )
        return f"{self.title} / {self.section} / trang {page}"
