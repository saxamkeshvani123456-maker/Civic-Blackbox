import os
from typing import List
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ENV_PATH = BACKEND_DIR / ".env"

class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    APP_NAME: str = "Civic Black Box API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    # MongoDB
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DATABASE_NAME: str = "civic_black_box"

    # Qdrant
    QDRANT_URL: str = "local"
    QDRANT_STORAGE_PATH: str = "data/qdrant"
    QDRANT_API_KEY: str = ""
    QDRANT_COLLECTION_NAME: str = "civic_evidence_vectors"
    QDRANT_VECTOR_DIMENSION: int = 768

    @field_validator("MONGODB_DATABASE_NAME")
    @classmethod
    def validate_mongo_db_name(cls, v: str, info) -> str:
        env = (info.data.get("ENVIRONMENT") or "development").lower()
        if env in ("production", "prod") and "test" in v.lower():
            raise ValueError(f"Production environment cannot use test database: '{v}'")
        return v

    @field_validator("QDRANT_COLLECTION_NAME")
    @classmethod
    def validate_qdrant_col_name(cls, v: str, info) -> str:
        env = (info.data.get("ENVIRONMENT") or "development").lower()
        if env in ("production", "prod") and "test" in v.lower():
            raise ValueError(f"Production environment cannot use test vector collection: '{v}'")
        return v

    # Gemini
    GEMINI_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    GEMINI_REASONING_MODEL: str = "gemini-3.8-flash"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-2"

    @property
    def effective_gemini_api_key(self) -> str:
        """Returns the configured Gemini or Google API key if set, checking settings and OS environment."""
        key = (
            self.GEMINI_API_KEY
            or self.GOOGLE_API_KEY
            or os.environ.get("GEMINI_API_KEY", "")
            or os.environ.get("GOOGLE_API_KEY", "")
        )
        return key.strip()

    # External APIs
    OPENAQ_API_KEY: str = ""
    OGD_INDIA_API_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH) if ENV_PATH.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
