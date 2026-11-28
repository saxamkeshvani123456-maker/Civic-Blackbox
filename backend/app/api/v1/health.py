from datetime import datetime, timezone
from fastapi import APIRouter
from app.core.config import settings
from app.db.mongodb import MongoDBManager
from app.db.qdrant import QdrantManager
from app.schemas.health import HealthResponse, HealthComponentStatus

router = APIRouter(prefix="/health", tags=["System Health"])

@router.get("", response_model=HealthResponse)
async def check_system_health():
    """
    Health-check endpoint validating asynchronous connections
    to MongoDB and Qdrant Vector Engine.
    """
    mongo_ok = await MongoDBManager.is_healthy()
    qdrant_ok = await QdrantManager.is_healthy()
    gemini_configured = bool(settings.effective_gemini_api_key)

    overall_status = "healthy" if (mongo_ok and qdrant_ok) else "degraded"

    return HealthResponse(
        status=overall_status,
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        timestamp_utc=datetime.now(timezone.utc),
        components={
            "mongodb": HealthComponentStatus(
                connected=mongo_ok,
                status="connected" if mongo_ok else "disconnected",
                details={
                    "database": settings.MONGODB_DATABASE_NAME,
                    "driver": "pymongo_async"
                }
            ),
            "qdrant": HealthComponentStatus(
                connected=qdrant_ok,
                status="connected" if qdrant_ok else "disconnected",
                details={
                    "collection": settings.QDRANT_COLLECTION_NAME,
                    "dimension": settings.QDRANT_VECTOR_DIMENSION,
                    "client": "AsyncQdrantClient"
                }
            ),
            "gemini": HealthComponentStatus(
                connected=gemini_configured,
                status="configured" if gemini_configured else "unconfigured",
                details={
                    "model": settings.GEMINI_REASONING_MODEL,
                    "embedding_model": settings.GEMINI_EMBEDDING_MODEL,
                    "note": "API key required for live RAG embeddings; empirical connector investigations fully operational."
                }
            )
        }
    )
