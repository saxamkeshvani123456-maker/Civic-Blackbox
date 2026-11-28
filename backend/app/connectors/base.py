import abc
import asyncio
import hashlib
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, Tuple, Type
import httpx
from pydantic import BaseModel
from tenacity import (
    AsyncRetrying,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)
from app.schemas.evidence import EvidenceProvenance
from app.db.mongodb import MongoDBManager

logger = logging.getLogger(__name__)

class ConnectorError(Exception):
    """Base exception for connector operations."""
    def __init__(self, message: str, status_code: Optional[int] = None, retry_after: Optional[float] = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after

class RateLimitError(ConnectorError):
    """Raised when an external API returns 429 Too Many Requests."""
    pass

class UpstreamUnavailableError(ConnectorError):
    """Raised when an external API returns 502/503/504 Service Unavailable."""
    pass

class BaseConnector(abc.ABC):
    """
    Abstract Base Connector for all external civic data providers.
    Provides:
    - Shared asynchronous HTTP client reuse
    - SHA-256 canonical request fingerprinting
    - SHA-256 response hashing
    - Bounded retries with exponential backoff & Retry-After support
    - MongoDB cache integration with provider-specific TTL and graceful fallback
    """

    provider_id: str = "base"
    default_timeout_seconds: float = 15.0
    cache_ttl_seconds: int = 86400 * 7  # 7 days default
    max_retries: int = 3

    def __init__(self, http_client: Optional[httpx.AsyncClient] = None):
        self._client = http_client

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError(
                f"Connector [{self.provider_id}] requires a shared httpx.AsyncClient. "
                "Inject client via constructor or lifespan manager."
            )
        return self._client

    @client.setter
    def client(self, client: httpx.AsyncClient):
        self._client = client

    @staticmethod
    def compute_request_fingerprint(endpoint: str, sanitized_params: Dict[str, Any]) -> str:
        """
        Calculates SHA-256 hash of canonical endpoint and sorted parameters.
        """
        canonical_str = f"{endpoint.strip().rstrip('/')}|{json.dumps(sanitized_params, sort_keys=True, default=str)}"
        return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()

    @staticmethod
    def compute_content_hash(content: bytes) -> str:
        """
        Calculates SHA-256 hash of response content bytes for integrity checking.
        """
        return hashlib.sha256(content).hexdigest()

    async def get_cached_response(self, request_fingerprint: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves valid, non-expired response from MongoDB cache.
        Fails open if MongoDB is unreachable.
        """
        try:
            db = MongoDBManager.get_database()
            cache_col = db["evidence_cache"]
            cached_doc = await cache_col.find_one({"request_fingerprint": request_fingerprint})
            
            if not cached_doc:
                return None

            # Verify TTL expiration
            cached_at = cached_doc.get("cached_at_utc")
            ttl_seconds = cached_doc.get("ttl_seconds", self.cache_ttl_seconds)
            
            if cached_at:
                # Ensure timezone aware
                if cached_at.tzinfo is None:
                    cached_at = cached_at.replace(tzinfo=timezone.utc)
                age = datetime.now(timezone.utc) - cached_at
                if age > timedelta(seconds=ttl_seconds):
                    logger.info("Cache entry expired for fingerprint: %s (age: %s)", request_fingerprint, age)
                    return None

            logger.info("MongoDB Cache HIT for [%s] (fingerprint: %s)", self.provider_id, request_fingerprint[:12])
            return cached_doc
        except Exception as e:
            logger.warning("MongoDB cache lookup failed (%s). Proceeding to live fetch.", e)
            return None

    async def get_latest_cached_response(self) -> Optional[Dict[str, Any]]:
        """
        Retrieves the most recent valid, non-expired cache record for this provider.
        Useful as graceful fallback when upstream services are completely down or throttling.
        """
        try:
            db = MongoDBManager.get_database()
            cache_col = db["evidence_cache"]
            now_utc = datetime.now(timezone.utc)
            cursor = cache_col.find({"provider_id": self.provider_id}).sort("cached_at_utc", -1)
            async for doc in cursor:
                cached_at = doc.get("cached_at_utc")
                ttl_seconds = doc.get("ttl_seconds", self.cache_ttl_seconds)
                if cached_at:
                    if cached_at.tzinfo is None:
                        cached_at = cached_at.replace(tzinfo=timezone.utc)
                    age = now_utc - cached_at
                    if age <= timedelta(seconds=ttl_seconds):
                        logger.info("Retrieved recent unexpired cache fallback for [%s] (age: %s)", self.provider_id, age)
                        return doc
            return None
        except Exception as e:
            logger.warning("MongoDB get_latest_cached_response failed for [%s]: %s", self.provider_id, e)
            return None

    async def save_cached_response(
        self,
        request_fingerprint: str,
        endpoint: str,
        sanitized_params: Dict[str, Any],
        http_status: int,
        response_hash: str,
        raw_json_data: Any,
        provenance_dict: Dict[str, Any],
        ttl_seconds: Optional[int] = None
    ) -> bool:
        """
        Persists a verified external API response to the MongoDB cache.
        Does not overwrite original retrieval timestamps.
        """
        try:
            db = MongoDBManager.get_database()
            cache_col = db["evidence_cache"]
            
            now_utc = datetime.now(timezone.utc)
            actual_ttl = ttl_seconds if ttl_seconds is not None else self.cache_ttl_seconds
            cache_doc = {
                "request_fingerprint": request_fingerprint,
                "provider_id": self.provider_id,
                "endpoint": endpoint,
                "sanitized_params": sanitized_params,
                "http_status": http_status,
                "response_sha256_hash": response_hash,
                "raw_json_data": raw_json_data,
                "provenance": provenance_dict,
                "cached_at_utc": now_utc,
                "ttl_seconds": actual_ttl
            }

            # Upsert by request_fingerprint to avoid duplicate records for identical request parameters
            await cache_col.update_one(
                {"request_fingerprint": request_fingerprint},
                {"$set": cache_doc},
                upsert=True
            )
            logger.info("Cached response stored in MongoDB for [%s] (fingerprint: %s)", self.provider_id, request_fingerprint[:12])
            return True
        except Exception as e:
            logger.warning("Failed to persist response to MongoDB cache: %s", e)
            return False

    async def execute_http_request(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> httpx.Response:
        """
        Executes bounded HTTP request with retry logic for transient 429/503 errors.
        """
        req_headers = {
            "User-Agent": "CivicBlackBox/1.0 (+https://github.com/CivicBlackBox)",
            "Accept": "application/json"
        }
        if headers:
            req_headers.update(headers)

        retryer = AsyncRetrying(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1.5, min=2, max=10),
            retry=retry_if_exception_type((RateLimitError, UpstreamUnavailableError, httpx.TimeoutException, httpx.NetworkError, httpx.ConnectError)),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True
        )

        async for attempt in retryer:
            with attempt:
                try:
                    response = await self.client.get(
                        url,
                        params=params,
                        headers=req_headers,
                        timeout=self.default_timeout_seconds
                    )
                    
                    if response.status_code == 429:
                        retry_after = float(response.headers.get("Retry-After", 5.0))
                        logger.warning("Rate limit (HTTP 429) hit on [%s]. Retry-After: %ss", self.provider_id, retry_after)
                        await asyncio.sleep(retry_after)
                        raise RateLimitError("Rate limit exceeded (HTTP 429)", status_code=429, retry_after=retry_after)
                    
                    if response.status_code in (502, 503, 504):
                        logger.warning("Upstream service unavailable (HTTP %s) on [%s]", response.status_code, self.provider_id)
                        raise UpstreamUnavailableError(f"Upstream server error (HTTP {response.status_code})", status_code=response.status_code)
                    
                    return response
                except httpx.TimeoutException as te:
                    logger.warning("Request timed out on [%s] (attempt %s/%s)", self.provider_id, attempt.retry_state.attempt_number, self.max_retries)
                    if attempt.retry_state.attempt_number >= self.max_retries:
                        raise UpstreamUnavailableError(f"Request timed out on [{self.provider_id}]", status_code=504) from te
                    raise te
                except (httpx.ConnectError, httpx.NetworkError) as ne:
                    logger.warning("Network/connect error on [%s] (attempt %s/%s): %s", self.provider_id, attempt.retry_state.attempt_number, self.max_retries, ne)
                    if attempt.retry_state.attempt_number >= self.max_retries:
                        raise UpstreamUnavailableError(f"Upstream host unreachable ({type(ne).__name__}: {ne})", status_code=502) from ne
                    raise ne
        
        raise ConnectorError("Request execution terminated unexpectedly")

    @abc.abstractmethod
    async def fetch(self, query: BaseModel, incident_id: Optional[str] = None) -> EvidenceProvenance:
        """
        Execute connector query, check cache, fetch from API if MISS,
        validate returned structure, and return an EvidenceProvenance record.
        """
        pass
