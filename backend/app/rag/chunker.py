from dataclasses import dataclass

from app.rag.document_loader import DocumentPage


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    source: str
    page: int
    chunk: int


def chunk_documents(
    pages: list[DocumentPage], *, chunk_size: int = 1000, overlap: int = 150
) -> list[DocumentChunk]:
    if chunk_size < 1 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("chunk_size must be positive and overlap must be smaller than chunk_size")

    chunks: list[DocumentChunk] = []
    for document in pages:
        start = 0
        chunk_number = 0
        while start < len(document.text):
            end = min(start + chunk_size, len(document.text))
            if end < len(document.text):
                boundary = document.text.rfind(" ", start, end)
                if boundary > start:
                    end = boundary
            text = document.text[start:end].strip()
            if text:
                chunks.append(
                    DocumentChunk(
                        text=text,
                        source=document.source,
                        page=document.page,
                        chunk=chunk_number,
                    )
                )
                chunk_number += 1
            next_start = end - overlap
            start = next_start if next_start > start else end
    return chunks