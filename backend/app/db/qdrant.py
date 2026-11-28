import logging
from pathlib import Path
from typing import Optional
from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models
from app.core.config import settings, BACKEND_DIR

logger = logging.getLogger(__name__)

class QdrantManager:
    client: Optional[AsyncQdrantClient] = None

    @classmethod
    async def connect(cls):
        """
        Establish asynchronous connection to Qdrant Vector DB.
        Supports:
        - Persistent local disk storage (survives restarts, ideal for local development)
        - In-memory mode (:memory:)
        - External HTTP/gRPC server (http://localhost:6333)
        """
        try:
            q_url = (settings.QDRANT_URL or "").strip()
            if q_url == ":memory:":
                logger.info("Initializing in-memory volatile Qdrant client...")
                cls.client = AsyncQdrantClient(location=":memory:")
            elif q_url.lower() in ("local", "disk", "persistent") or not q_url.startswith("http"):
                # Persistent local disk storage
                storage_path = Path(settings.QDRANT_STORAGE_PATH)
                if not storage_path.is_absolute():
                    storage_path = BACKEND_DIR / storage_path
                storage_path.mkdir(parents=True, exist_ok=True)
                logger.info("Connecting to persistent local Qdrant storage at %s...", storage_path)
                cls.client = AsyncQdrantClient(path=str(storage_path))
            else:
                logger.info("Connecting to remote Qdrant server at %s...", q_url)
                cls.client = AsyncQdrantClient(
                    url=q_url,
                    api_key=settings.QDRANT_API_KEY if settings.QDRANT_API_KEY else None,
                    timeout=5.0
                )

            # Ensure collection exists NON-DESTRUCTIVELY
            await cls._ensure_collection_exists()
            logger.info("Successfully connected to Qdrant collection: %s", settings.QDRANT_COLLECTION_NAME)
        except Exception as e:
            logger.warning(
                "Qdrant connection failed: %s. Application will start, but vector searches may fail until Qdrant is available.",
                e
            )

    @classmethod
    async def ensure_collection(cls, collection_name: str, dimension: Optional[int] = None):
        """Creates an isolated collection if it does not exist (useful for test isolation)."""
        if cls.client is None:
            raise RuntimeError("Qdrant client not initialized.")
        dim = dimension or settings.QDRANT_VECTOR_DIMENSION
        exists = await cls.client.collection_exists(collection_name=collection_name)
        if not exists:
            logger.info("Creating isolated collection '%s'...", collection_name)
            await cls.client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=dim,
                    distance=models.Distance.COSINE
                )
            )
            await cls.client.create_payload_index(
                collection_name=collection_name,
                field_name="incident_id",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            await cls.client.create_payload_index(
                collection_name=collection_name,
                field_name="evidence_id",
                field_schema=models.PayloadSchemaType.KEYWORD
            )

    @classmethod
    async def _ensure_collection_exists(cls):
        """Check if collection exists before creating. NEVER recreate or drop during startup."""
        if cls.client is None:
            return

        collection_name = settings.QDRANT_COLLECTION_NAME
        exists = await cls.client.collection_exists(collection_name=collection_name)
        if not exists:
            logger.info("Collection '%s' does not exist. Creating non-destructively...", collection_name)
            await cls.client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=settings.QDRANT_VECTOR_DIMENSION,
                    distance=models.Distance.COSINE
                )
            )
            # Create payload indexes for query filtering
            await cls.client.create_payload_index(
                collection_name=collection_name,
                field_name="incident_id",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            await cls.client.create_payload_index(
                collection_name=collection_name,
                field_name="source_type",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            await cls.client.create_payload_index(
                collection_name=collection_name,
                field_name="source_provider",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            await cls.client.create_payload_index(
                collection_name=collection_name,
                field_name="evidence_id",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            await cls.client.create_payload_index(
                collection_name=collection_name,
                field_name="content_sha256",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            logger.info("Collection '%s' created with dimension %d.", collection_name, settings.QDRANT_VECTOR_DIMENSION)
        else:
            logger.info("Collection '%s' already exists. Preserved existing vector indexes.", collection_name)

    @classmethod
    async def close(cls):
        """Close asynchronous Qdrant client."""
        if cls.client:
            logger.info("Closing Qdrant connection...")
            await cls.client.close()
            cls.client = None
            logger.info("Qdrant connection closed.")

    @classmethod
    def get_client(cls) -> AsyncQdrantClient:
        """Return the active AsyncQdrantClient."""
        if cls.client is None:
            raise RuntimeError("AsyncQdrantClient is not initialized. Call connect() first.")
        return cls.client

    @classmethod
    async def is_healthy(cls) -> bool:
        """Check whether Qdrant server is responsive."""
        if cls.client is None:
            return False
        try:
            await cls.client.get_collections()
            return True
        except Exception:
            return False
