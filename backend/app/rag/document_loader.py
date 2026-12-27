from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DocumentPage:
    text: str
    source: str
    page: int


def load_pdf(path: str | Path) -> list[DocumentPage]:
    from pypdf import PdfReader

    pdf_path = Path(path)
    if not pdf_path.is_file() or pdf_path.suffix.lower() != ".pdf":
        raise FileNotFoundError(f"PDF document not found: {pdf_path}")

    reader = PdfReader(str(pdf_path))
    pages: list[DocumentPage] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(DocumentPage(text=text, source=pdf_path.name, page=page_number))
    return pages


def load_pdf_directory(directory: str | Path) -> list[DocumentPage]:
    source_directory = Path(directory)
    if not source_directory.is_dir():
        raise FileNotFoundError(f"Document directory not found: {source_directory}")
    pdf_paths = sorted(source_directory.glob("*.pdf"))
    if not pdf_paths:
        raise FileNotFoundError(f"No PDF documents found in: {source_directory}")
    return [page for pdf_path in pdf_paths for page in load_pdf(pdf_path)]