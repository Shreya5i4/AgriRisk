from app.core.config import get_settings
from app.services.errors import AppServiceError


class TextEmbedder:
    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self._model = None

    def encode(self, texts: list[str]):
        if not texts:
            return []
        try:
            if self._model is None:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.model_name)
            return self._model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        except Exception as exc:
            raise AppServiceError(
                "The configured embedding model is unavailable.", code="embedding_unavailable"
            ) from exc