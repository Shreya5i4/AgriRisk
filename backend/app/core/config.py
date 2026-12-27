from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AgriRisk API"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    apy_dataset_path: Path = PROJECT_ROOT / "datasets" / "APY.csv"
    model_artifact_path: Path = PROJECT_ROOT / "models" / "apy_production_model.joblib"
    vector_index_path: Path = BACKEND_ROOT / "storage" / "vector_index"
    auth_database_path: Path = BACKEND_ROOT / "storage" / "auth.sqlite3"
    auth_session_days: int = 7
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-120b"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
