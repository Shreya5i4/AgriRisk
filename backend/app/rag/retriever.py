from app.core.config import get_settings
from app.rag.embeddings import TextEmbedder
from app.rag.vector_store import FaissVectorStore


class DocumentRetriever:
    def __init__(self) -> None:
        settings = get_settings()
        self.embedder = TextEmbedder(settings.embedding_model)
        self.vector_store = FaissVectorStore(settings.vector_index_path)

    def retrieve(self, query: str, top_k: int = 4) -> list[dict[str, object]]:
        vector = self.embedder.encode([query])[0]
        return self.vector_store.search(vector, top_k, query)
