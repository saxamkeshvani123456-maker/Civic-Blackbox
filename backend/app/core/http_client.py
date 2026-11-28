import logging
from typing import Optional
import httpx

logger = logging.getLogger(__name__)

class HTTPClientManager:
    """
    Manages the application-wide shared httpx.AsyncClient.
    Enforces connection pooling, socket reuse, and standardized timeouts.
    """
    client: Optional[httpx.AsyncClient] = None

    @classmethod
    async def initialize(cls):
        if cls.client is None or cls.client.is_closed:
            logger.info("Initializing application-wide shared httpx.AsyncClient with connection pooling...")
            cls.client = httpx.AsyncClient(
                timeout=httpx.Timeout(15.0, connect=5.0),
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
                follow_redirects=True
            )

    @classmethod
    async def close(cls):
        if cls.client and not cls.client.is_closed:
            logger.info("Closing shared httpx.AsyncClient...")
            await cls.client.aclose()
            cls.client = None

    @classmethod
    def get_client(cls) -> httpx.AsyncClient:
        if cls.client is None or cls.client.is_closed:
            raise RuntimeError("Shared HTTPClientManager is not initialized. Ensure lifespan has started.")
        return cls.client
