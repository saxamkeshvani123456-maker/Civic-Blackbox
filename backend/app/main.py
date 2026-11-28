import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.http_client import HTTPClientManager
from app.db.mongodb import MongoDBManager
from app.db.qdrant import QdrantManager
from app.api.v1.router import api_v1_router

# Configure logging
logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan context manager:
    Initializes async connections on startup and tears down on shutdown.
    """
    logger.info("Initializing %s (v%s)...", settings.APP_NAME, settings.APP_VERSION)
    # Initialize shared HTTP client
    await HTTPClientManager.initialize()
    app.state.http_client = HTTPClientManager.get_client()
    # Connect to MongoDB asynchronously
    await MongoDBManager.connect()
    # Connect to Qdrant asynchronously (non-destructive collection check)
    await QdrantManager.connect()
    logger.info("Startup complete. System ready for requests.")

    yield

    logger.info("Shutting down %s...", settings.APP_NAME)
    await HTTPClientManager.close()
    await MongoDBManager.close()
    await QdrantManager.close()
    logger.info("Shutdown complete.")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Autonomous AI Civic Investigation Engine API",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(api_v1_router)

@app.get("/", tags=["Root"])
async def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "health_check": "/api/v1/health",
        "docs": "/docs"
    }
