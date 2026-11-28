import logging
from typing import Optional
from pymongo import AsyncMongoClient
from app.core.config import settings

logger = logging.getLogger(__name__)

class MongoDBManager:
    client: Optional[AsyncMongoClient] = None

    @classmethod
    async def connect(cls):
        """Establish asynchronous connection to MongoDB using PyMongo 4.13+ Async API."""
        try:
            logger.info("Connecting to MongoDB at %s...", settings.MONGODB_URI)
            cls.client = AsyncMongoClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=5000
            )
            # Ping database to confirm connectivity
            await cls.client.admin.command("ping")
            logger.info("Successfully connected to MongoDB database: %s", settings.MONGODB_DATABASE_NAME)
        except Exception as e:
            logger.warning(
                "MongoDB connection failed: %s. Application will start, but database operations may fail until MongoDB is available.",
                e
            )

    @classmethod
    async def close(cls):
        """Close asynchronous MongoDB connection."""
        if cls.client:
            logger.info("Closing MongoDB connection...")
            await cls.client.close()
            cls.client = None
            logger.info("MongoDB connection closed.")

    @classmethod
    def get_database(cls, database_name: Optional[str] = None):
        """Return the active asynchronous MongoDB database instance."""
        if cls.client is None:
            raise RuntimeError("MongoDB client is not initialized. Call connect() first.")
        name = database_name or settings.MONGODB_DATABASE_NAME
        return cls.client[name]

    @classmethod
    async def is_healthy(cls) -> bool:
        """Check whether MongoDB is responsive."""
        if cls.client is None:
            return False
        try:
            await cls.client.admin.command("ping")
            return True
        except Exception:
            return False
