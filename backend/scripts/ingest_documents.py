"""Build the persistent dense index used by hybrid PMFBY document retrieval."""

import json
from pathlib import Path

from pypdf import PdfReader

from app.core.config import get_settings
from app.rag.chunker import chunk_documents
from app.rag.document_loader import load_pdf
from app.rag.embeddings import TextEmbedder
from app.rag.vector_store import FaissVectorStore


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCUMENT_PATHS = (
    PROJECT_ROOT / "documents" / "operational_guidelines_pmfby.pdf",
    PROJECT_ROOT / "documents" / "PMFBY_WINDS_Manual.pdf",
)
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150


def main() -> None:
    settings = get_settings()
    pages_by_document = {}
    page_counts: dict[str, int] = {}

    for document_path in DOCUMENT_PATHS:
        if not document_path.is_file():
            raise FileNotFoundError(f"Required PMFBY PDF not found: {document_path}")
        page_counts[document_path.name] = len(PdfReader(str(document_path)).pages)
        pages_by_document[document_path.name] = load_pdf(document_path)

    pages = [page for document_pages in pages_by_document.values() for page in document_pages]
    chunks = chunk_documents(pages, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    if not chunks:
        raise ValueError("The requested PDFs produced no text chunks")

    chunk_metadata = [
        {
            "source": chunk.source,
            "page": chunk.page,
            "chunk": chunk.chunk,
            "chunk_id": f"{chunk.source}:p{chunk.page:04d}:c{chunk.chunk:04d}",
            "text": chunk.text,
        }
        for chunk in chunks
    ]
    embedder = TextEmbedder(settings.embedding_model)
    vectors = embedder.encode([chunk.text for chunk in chunks])
    vector_store = FaissVectorStore(settings.vector_index_path)
    vector_store.save(vectors, chunk_metadata)

    manifest = {
        "documents": [path.name for path in DOCUMENT_PATHS],
        "pages_processed": page_counts,
        "text_pages_extracted": {
            name: len(document_pages) for name, document_pages in pages_by_document.items()
        },
        "total_chunks": len(chunks),
        "chunk_size_characters": CHUNK_SIZE,
        "chunk_overlap_characters": CHUNK_OVERLAP,
        "embedding_model": embedder.model_name,
        "embedding_dimension": int(vectors.shape[1]),
        "faiss_index_type": "IndexFlatIP",
        "index_file": vector_store.index_file.name,
        "chunk_metadata_file": vector_store.metadata_file.name,
    }
    manifest_path = vector_store.directory / "index_metadata.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                **manifest,
                "index_path": str(vector_store.index_file),
                "metadata_path": str(vector_store.metadata_file),
                "manifest_path": str(manifest_path),
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
