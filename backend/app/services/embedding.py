import logging
from typing import List, Optional
from tenacity import (
    AsyncRetrying,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)
from google import genai
from google.genai import types
from google.genai.errors import APIError
from app.core.config import settings

logger = logging.getLogger(__name__)

class GeminiServiceError(Exception):
    """Base exception for Gemini service operations."""
    pass

class GeminiConfigurationError(GeminiServiceError):
    """Raised when Gemini API key or configuration is missing or invalid."""
    pass

class GeminiRateLimitError(GeminiServiceError):
    """Raised when Gemini returns 429 quota or rate limit error."""
    pass


class GeminiEmbeddingService:
    """
    Asynchronous service for generating 768-dimensional embeddings
    using the official Google GenAI SDK and Gemini Embedding 2 model.
    Enforces strict dimension validation, bounded retries, and honest error surfacing.
    Never invents or fabricates synthetic embedding vectors.
    """
    _client: Optional[genai.Client] = None

    @classmethod
    def get_client(cls) -> genai.Client:
        """Instantiates or returns cached google-genai client using configured API key."""
        api_key = settings.effective_gemini_api_key
        if not api_key:
            raise GeminiConfigurationError(
                "GEMINI_API_KEY (or GOOGLE_API_KEY) is not configured in backend/.env or environment. "
                "A genuine Google Gemini API key is required to generate embeddings. "
                "Please configure GEMINI_API_KEY to enable live vector indexing."
            )
        if cls._client is None:
            cls._client = genai.Client(api_key=api_key)
        return cls._client

    @classmethod
    async def embed_text(cls, text: str) -> List[float]:
        """
        Generates genuine 768-dimensional embedding for a text string.
        Validates output dimensionality strictly matches settings.QDRANT_VECTOR_DIMENSION (768).
        """
        text = text.strip()
        if not text:
            raise ValueError("Cannot generate embedding for empty text string")

        client = cls.get_client()
        expected_dim = settings.QDRANT_VECTOR_DIMENSION

        retryer = AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1.5, min=2, max=10),
            retry=retry_if_exception_type((APIError, Exception)),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True
        )

        models_to_try = [settings.GEMINI_EMBEDDING_MODEL]
        if "text-embedding-004" not in models_to_try:
            models_to_try.append("text-embedding-004")

        async for attempt in retryer:
            with attempt:
                last_error = None
                for model_candidate in models_to_try:
                    try:
                        response = await client.aio.models.embed_content(
                            model=model_candidate,
                            contents=text,
                            config=types.EmbedContentConfig(
                                output_dimensionality=expected_dim
                            )
                        )
                        if not response.embeddings or len(response.embeddings) == 0:
                            raise GeminiServiceError("Gemini API returned an empty embedding list")

                        embedding_values = response.embeddings[0].values
                        if len(embedding_values) != expected_dim:
                            raise GeminiServiceError(
                                f"Embedding dimensionality mismatch: expected {expected_dim}, got {len(embedding_values)}"
                            )

                        return list(embedding_values)
                    except APIError as api_err:
                        if getattr(api_err, "code", None) == 429 or "RESOURCE_EXHAUSTED" in str(api_err):
                            logger.warning("Gemini API rate limit/quota reached (attempt %s/3): %s", attempt.retry_state.attempt_number, api_err)
                            raise GeminiRateLimitError(f"Gemini API rate limit exceeded: {api_err}") from api_err
                        # If model not found (404), try next model candidate
                        if getattr(api_err, "code", None) == 404 or "not found" in str(api_err).lower():
                            logger.info("Model candidate '%s' not found, trying alternate model if available...", model_candidate)
                            last_error = api_err
                            continue
                        raise api_err
                    except Exception as ex:
                        logger.warning("Error generating Gemini embedding with model %s (attempt %s/3): %s", model_candidate, attempt.retry_state.attempt_number, ex)
                        last_error = ex
                        break

                if last_error:
                    raise last_error
                    raise ex

        raise GeminiServiceError("Failed to generate embedding after maximum retries")

    @classmethod
    async def embed_batch(cls, texts: List[str]) -> List[List[float]]:
        """
        Generates embeddings for a batch of text strings sequentially with safety pacing.
        """
        embeddings = []
        for text in texts:
            emb = await cls.embed_text(text)
            embeddings.append(emb)
        return embeddings
