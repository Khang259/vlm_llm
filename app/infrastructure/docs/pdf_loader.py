from pathlib import Path

from pypdf import PdfReader


class PypdfLoader:
    def load_pages(self, path: str) -> list[tuple[int, str]]:
        reader = PdfReader(path)
        pages: list[tuple[int, str]] = []
        for index, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            cleaned = "\n".join(line.strip() for line in text.splitlines() if line.strip())
            if cleaned:
                pages.append((index, cleaned))
        if not pages:
            raise RuntimeError(f"Không trích được chữ từ PDF: {path}")
        return pages


def default_title(path: str) -> str:
    return Path(path).stem
