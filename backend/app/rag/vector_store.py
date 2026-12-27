import json
import math
from pathlib import Path
import re
from typing import Any

from app.services.errors import AppServiceError


_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_RRF_CONSTANT = 60


def _tokens(value: str) -> list[str]:
    return _TOKEN_PATTERN.findall(value.casefold())


def _lexical_scores(query: str, chunks: list[dict[str, Any]]) -> dict[int, float]:
    """Score chunks with BM25 so exact policy terms complement dense retrieval."""
    query_terms = set(_tokens(query))
    if not query_terms or not chunks:
        return {}

    tokenized = [_tokens(str(chunk.get("text", ""))) for chunk in chunks]
    document_frequency: dict[str, int] = {term: 0 for term in query_terms}
    for terms in tokenized:
        present = set(terms)
        for term in query_terms & present:
            document_frequency[term] += 1

    average_length = sum(map(len, tokenized)) / len(tokenized) or 1.0
    scores: dict[int, float] = {}
    for position, terms in enumerate(tokenized):
        length = len(terms)
        if not length:
            continue
        frequencies = {term: terms.count(term) for term in query_terms}
        score = 0.0
        for term, frequency in frequencies.items():
            if not frequency:
                continue
            df = document_frequency[term]
            inverse_document_frequency = math.log(1 + (len(chunks) - df + 0.5) / (df + 0.5))
            saturation = frequency * 2.2 / (frequency + 1.2 * (0.25 + 0.75 * length / average_length))
            score += inverse_document_frequency * saturation
        if score > 0:
            scores[position] = score
    return scores


class FaissVectorStore:
    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)
        self.index_file = self.directory / "index.faiss"
        self.metadata_file = self.directory / "chunks.json"

    def save(self, vectors: Any, chunks: list[dict[str, Any]]) -> None:
        if len(chunks) == 0:
            raise ValueError("Cannot save an empty vector index")
        try:
            import faiss
            import numpy as np
        except ImportError as exc:
            raise AppServiceError("FAISS is not installed for this environment.", code="vector_store_unavailable") from exc

        matrix = np.asarray(vectors, dtype="float32")
        if matrix.ndim != 2 or matrix.shape[0] != len(chunks):
            raise ValueError("Embedding rows must match the number of document chunks")
        faiss.normalize_L2(matrix)
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)

        self.directory.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index, str(self.index_file))
        self.metadata_file.write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")

    def search(self, vector: Any, top_k: int, query: str) -> list[dict[str, Any]]:
        if not self.index_file.is_file() or not self.metadata_file.is_file():
            raise AppServiceError(
                "The document index is not built. Index the source PDFs before searching.",
                code="document_index_unavailable",
            )
        try:
            import faiss
            import numpy as np

            index = faiss.read_index(str(self.index_file))
            chunks = json.loads(self.metadata_file.read_text(encoding="utf-8"))
        except AppServiceError:
            raise
        except Exception as exc:
            raise AppServiceError("The document index could not be read.", code="document_index_invalid") from exc

        query_vector = np.asarray(vector, dtype="float32").reshape(1, -1)
        if query_vector.shape[1] != index.d:
            raise AppServiceError("Query embeddings do not match the stored index.", code="embedding_dimension_mismatch")
        faiss.normalize_L2(query_vector)
        candidate_count = min(max(top_k * 4, top_k), index.ntotal)
        scores, positions = index.search(query_vector, candidate_count)

        dense_rank: dict[int, int] = {}
        for rank, position in enumerate(positions[0], start=1):
            if 0 <= position < len(chunks):
                dense_rank[int(position)] = rank
        lexical_order = sorted(
            _lexical_scores(query, chunks).items(),
            key=lambda item: item[1],
            reverse=True,
        )
        lexical_rank = {position: rank for rank, (position, _) in enumerate(lexical_order, start=1)}
        candidates = set(dense_rank) | set(lexical_rank)
        fused = []
        for position in sorted(candidates):
            fused_score = (
                (1 / (_RRF_CONSTANT + dense_rank[position]) if position in dense_rank else 0)
                + (1 / (_RRF_CONSTANT + lexical_rank[position]) if position in lexical_rank else 0)
            )
            fused.append((position, fused_score))
        fused.sort(key=lambda item: item[1], reverse=True)
        return [{**chunks[position], "score": float(score)} for position, score in fused[:top_k]]
