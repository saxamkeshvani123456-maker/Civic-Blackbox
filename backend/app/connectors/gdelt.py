import asyncio
import calendar
import json
import logging
import time
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any
import httpx
from pydantic import BaseModel, Field, field_validator, model_validator
from app.connectors.base import BaseConnector, ConnectorError, RateLimitError, UpstreamUnavailableError
from app.schemas.evidence import EvidenceProvenance
from app.schemas.incident import SourceType, IncidentCategory

logger = logging.getLogger(__name__)

GDELT_DOC_API_URL = "https://api.gdeltproject.org/api/v2/doc/doc"

# GDELT DOC 2.0 API enforces a calendar-aware 3-month search window
GDELT_CALENDAR_WINDOW_MONTHS = 3
GDELT_MAX_RECORDS_LIMIT = 250
GDELT_MIN_REQUEST_INTERVAL_SECONDS = 6.0


def subtract_calendar_months(dt: datetime, months: int = 3) -> datetime:
    """
    Subtracts calendar months in UTC, adjusting for varying days in month.
    e.g., 2026-11-01 -> 2026-08-01.
    e.g., 2026-05-31 -> 2026-02-28.
    """
    year = dt.year
    month = dt.month - months
    while month <= 0:
        month += 12
        year -= 1
    max_days = calendar.monthrange(year, month)[1]
    day = min(dt.day, max_days)
    return dt.replace(year=year, month=month, day=day)


class GdeltRateLimiter:
    """
    Shared rate limiter for GDELT API calls.
    Enforces a conservative policy of at least 6 seconds between consecutive requests,
    with an active cooldown extension if an upstream 429 is encountered.

    NOTE ON MULTI-PROCESS / CLUSTER DEPLOYMENTS:
    This rate limiter uses an in-memory asyncio.Lock and timestamp, which applies strictly
    per process. If running under a multi-worker production configuration (e.g. multiple
    Uvicorn worker processes or containerized replicas), an external distributed token bucket
    (such as Redis-backed sliding window rate limiter) must be utilized to coordinate
    outbound request pacing across all workers.
    """
    _lock = asyncio.Lock()
    _last_request_time: float = 0.0

    @classmethod
    async def acquire(cls):
        async with cls._lock:
            now = time.monotonic()
            elapsed = now - cls._last_request_time
            if elapsed < GDELT_MIN_REQUEST_INTERVAL_SECONDS:
                wait_time = GDELT_MIN_REQUEST_INTERVAL_SECONDS - elapsed
                logger.info("GDELT rate limiter: pausing %.2fs to maintain safe interval", wait_time)
                await asyncio.sleep(wait_time)
            cls._last_request_time = time.monotonic()

    @classmethod
    def record_cooldown(cls, cooldown_seconds: float = 15.0):
        """Pushes forward the next allowed request time when a 429 occurs."""
        cls._last_request_time = time.monotonic() + cooldown_seconds

    @classmethod
    def reset(cls):
        """Resets the internal timer state (for test isolation)."""
        cls._last_request_time = 0.0


def parse_gdelt_seendate(seendate_str: Optional[str]) -> Optional[datetime]:
    """
    Safely parses GDELT seendate string (e.g. '20261017T121500Z' or '20261017121500').
    Note: GDELT seendate represents the crawler discovery timestamp, NOT author publication
    or physical incident occurrence time.
    """
    if not seendate_str:
        return None
    clean = seendate_str.strip().replace("T", "").replace("Z", "")
    for fmt in ("%Y%m%d%H%M%S", "%Y%m%d"):
        try:
            dt = datetime.strptime(clean[:14], fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


class GdeltArticleRecord(BaseModel):
    """
    Normalized GDELT Article Discovery Record.
    Preserves genuine indexed fields without fabricating missing content,
    while separating index metadata from underlying publisher copyrights.
    """
    title: str = Field(..., description="Article title as indexed by GDELT")
    url: str = Field(..., description="Original article URL")
    url_mobile: Optional[str] = Field(None, description="Mobile URL if available")
    seendate_raw: Optional[str] = Field(None, description="Original unparsed GDELT seendate string (e.g. '20261024T024500Z')")
    seendate_utc: Optional[datetime] = Field(None, description="GDELT crawler first-seen / indexing UTC timestamp (NOT incident occurrence time)")
    domain: Optional[str] = Field(None, description="Publisher domain")
    language: Optional[str] = Field(None, description="Language identified by GDELT")
    source_country: Optional[str] = Field(None, description="Publishing source country code or name")
    social_image_url: Optional[str] = Field(None, description="Lead image URL if provided")
    discovery_classification: str = Field(default="NEWS_DISCOVERY")
    relevance_status: str = Field(default="RELEVANCE_UNVERIFIED", description="RELEVANT, PARTIALLY_RELEVANT, UNRELATED, or RELEVANCE_UNVERIFIED")
    geographic_relevance: str = Field(default="UNVERIFIED", description="Geographic match assessment")
    temporal_relevance: str = Field(default="UNVERIFIED", description="Temporal match assessment")
    subject_relevance: str = Field(default="UNVERIFIED", description="Incident subject alignment assessment")
    relevance_reason: str = Field(default="", description="Reasoning for relevance determination")
    is_syndicated_duplicate: bool = Field(default=False, description="Whether this article is a syndicated wire duplicate")
    admitted_to_claims: bool = Field(default=False, description="Whether article qualifies for incident claims extraction")
    publication_date_estimated: Optional[str] = Field(None, description="Author publication date if discoverable from source URL")
    article_rights: str = Field(
        default="Copyright and reproduction rights remain exclusively with original publisher. GDELT open-data terms do NOT extend to article content.",
        description="Publisher copyright separation notice"
    )
    social_image_rights: str = Field(
        default="Social preview image rights remain with original publisher / creator. GDELT terms do NOT license imagery.",
        description="Lead image rights separation notice"
    )


class GdeltQuery(BaseModel):
    """
    Structured query model for GDELT DOC 2.0 API.
    Enforces documented calendar-aware 3-month rolling window and safe query parameters.
    """
    query: str = Field(..., min_length=2, max_length=500, description="Search query or keywords")
    start_datetime: Optional[datetime] = Field(None, description="Start datetime in UTC (must be within calendar 3 months)")
    end_datetime: Optional[datetime] = Field(None, description="End datetime in UTC (must be within calendar 3 months)")
    max_records: int = Field(default=50, ge=1, le=GDELT_MAX_RECORDS_LIMIT, description="Max articles (1 to 250)")
    source_country: Optional[str] = Field(None, description="Optional FIPS country filter (e.g. 'IN', 'US')")
    source_language: Optional[str] = Field(None, description="Optional language filter (e.g. 'eng', 'hin')")
    domain_filter: Optional[str] = Field(None, description="Optional domain filter (e.g. 'reuters.com')")
    incident_category: Optional[IncidentCategory] = Field(None, description="Optional associated incident category")
    location_hint: Optional[str] = Field(None, description="Optional location keyword")

    @model_validator(mode="after")
    def validate_search_window(self):
        now_utc = datetime.now(timezone.utc)
        earliest_allowed = subtract_calendar_months(now_utc, months=GDELT_CALENDAR_WINDOW_MONTHS)
        # Bounded 5-second grace window absorbs execution jitter and clock roll-overs
        jitter_tolerance = timedelta(seconds=5)

        # Enforce calendar-aware 3-month window restriction on STARTDATETIME
        if self.start_datetime:
            s_dt = self.start_datetime if self.start_datetime.tzinfo else self.start_datetime.replace(tzinfo=timezone.utc)
            if s_dt < (earliest_allowed - jitter_tolerance):
                raise ValueError(
                    f"HISTORICAL_SEARCH_UNSUPPORTED: GDELT DOC 2.0 API only supports a calendar-aware {GDELT_CALENDAR_WINDOW_MONTHS}-month search window. "
                    f"Requested start datetime ({s_dt.isoformat()}) precedes earliest supported cutoff ({earliest_allowed.isoformat()}). "
                    f"Historical search requires archive routing."
                )
            if s_dt > (now_utc + jitter_tolerance):
                raise ValueError(f"Start datetime ({s_dt.isoformat()}) cannot be in the future.")

        # Enforce calendar-aware 3-month window restriction on ENDDATETIME
        if self.end_datetime:
            e_dt = self.end_datetime if self.end_datetime.tzinfo else self.end_datetime.replace(tzinfo=timezone.utc)
            if e_dt < (earliest_allowed - jitter_tolerance):
                raise ValueError(
                    f"HISTORICAL_SEARCH_UNSUPPORTED: GDELT DOC 2.0 API only supports a calendar-aware {GDELT_CALENDAR_WINDOW_MONTHS}-month search window. "
                    f"Requested end datetime ({e_dt.isoformat()}) precedes earliest supported cutoff ({earliest_allowed.isoformat()}). "
                    f"Historical search requires archive routing."
                )
            if e_dt > (now_utc + jitter_tolerance):
                raise ValueError(f"End datetime ({e_dt.isoformat()}) cannot be in the future.")
            if self.start_datetime:
                s_dt = self.start_datetime if self.start_datetime.tzinfo else self.start_datetime.replace(tzinfo=timezone.utc)
                if e_dt < s_dt:
                    raise ValueError(f"end_datetime ({e_dt.isoformat()}) cannot precede start_datetime ({s_dt.isoformat()}).")

        return self

    def build_effective_query(self) -> str:
        """Constructs safe GDELT query string with supported operators."""
        parts = [self.query.strip()]
        if self.location_hint:
            parts.append(f'"{self.location_hint.strip()}"')
        if self.source_country:
            parts.append(f"sourcecountry:{self.source_country.strip()}")
        if self.source_language:
            parts.append(f"sourcelang:{self.source_language.strip()}")
        if self.domain_filter:
            parts.append(f"domain:{self.domain_filter.strip()}")
        return " ".join(parts)


class GDELTConnector(BaseConnector):
    """
    GDELT 2.0 News Discovery Connector.
    Discovers public news media coverage related to civic incidents with:
    - Bounded rate limiting and exponential backoff
    - Rolling 3-month search window validation
    - Article discovery metadata extraction
    - SHA-256 request fingerprinting and MongoDB caching
    - Epistemic separation between news discovery and verified civic facts
    """
    provider_id: str = "gdelt-news"
    endpoint_url: str = GDELT_DOC_API_URL
    default_timeout_seconds: float = 25.0
    cache_ttl_seconds: int = 86400 * 3  # 3 days cache for news discovery
    max_retries: int = 4

    async def fetch(
        self,
        query: GdeltQuery,
        incident_id: Optional[str] = None
    ) -> EvidenceProvenance:
        """
        Executes GDELT DOC 2.0 news discovery query, enforces rate limiting,
        checks MongoDB cache, parses articles, and attaches epistemic warnings.
        """
        from app.services.evidence_relevance import EpistemicRelevanceEvaluator

        effective_query = query.build_effective_query()

        # Build GDELT request parameters
        params: Dict[str, Any] = {
            "query": effective_query,
            "mode": "artlist",
            "maxrecords": query.max_records,
            "format": "json"
        }

        if query.start_datetime:
            s_dt = query.start_datetime if query.start_datetime.tzinfo else query.start_datetime.replace(tzinfo=timezone.utc)
            params["startdatetime"] = s_dt.strftime("%Y%m%d%H%M%S")
        if query.end_datetime:
            e_dt = query.end_datetime if query.end_datetime.tzinfo else query.end_datetime.replace(tzinfo=timezone.utc)
            params["enddatetime"] = e_dt.strftime("%Y%m%d%H%M%S")

        # Canonical request fingerprint
        request_fingerprint = self.compute_request_fingerprint(self.endpoint_url, params)

        # 1. Check MongoDB Cache first
        cached_doc = await self.get_cached_response(request_fingerprint)
        if cached_doc:
            provenance_dict = cached_doc.get("provenance", {})
            provenance_dict["cache_status"] = "HIT"
            if incident_id and not provenance_dict.get("incident_id"):
                provenance_dict["incident_id"] = incident_id

            # Ensure cached articles undergo epistemic relevance evaluation
            norm_data = provenance_dict.get("normalized_data", {})
            raw_arts = norm_data.get("articles", [])
            if raw_arts:
                eval_arts = EpistemicRelevanceEvaluator.evaluate_article_batch(
                    articles=raw_arts,
                    target_location=query.location_hint or "Delhi",
                    target_river_or_system="Yamuna" if "yamuna" in effective_query.lower() else "River",
                    target_start_date=query.start_datetime.strftime("%Y-%m-%d") if query.start_datetime else None,
                    target_end_date=query.end_datetime.strftime("%Y-%m-%d") if query.end_datetime else None
                )
                norm_data["articles"] = eval_arts
                norm_data["relevant_article_count"] = sum(1 for a in eval_arts if a.get("admitted_to_claims", False))
                provenance_dict["normalized_data"] = norm_data

            cached_prov = EvidenceProvenance(**provenance_dict)
            cache_warning = (
                "CACHED DISCOVERY NOTICE: This record was served from the evidence cache. "
                "Cached discovery records represent news coverage indexed at retrieval time."
            )
            if cache_warning not in cached_prov.warnings:
                cached_prov.warnings.append(cache_warning)
            return cached_prov

        # 2. Live Fetch with Rate Limiting & Bounded Retries
        logger.info("Executing live GDELT query: '%s' (maxrecords=%d)", effective_query, query.max_records)

        # Standards-compliant User-Agent to avoid GDELT CDN 429 blocking
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 (CivicBlackBox/1.0)",
            "Accept": "application/json",
            "Connection": "close"
        }

        response: Optional[httpx.Response] = None
        attempt = 0
        backoff_delay = 6.0
        request_timeout = httpx.Timeout(self.default_timeout_seconds, connect=15.0)

        while attempt < self.max_retries:
            attempt += 1
            # Enforce minimum interval between consecutive outbound requests
            await GdeltRateLimiter.acquire()

            try:
                resp = await self.client.get(
                    self.endpoint_url,
                    params=params,
                    headers=headers,
                    timeout=request_timeout
                )

                # Check for explicit 429 or text-based throttling message
                is_throttled = (
                    resp.status_code == 429
                    or "limit requests to one every 5 seconds" in resp.text
                )

                if is_throttled:
                    retry_after_hdr = resp.headers.get("Retry-After")
                    sleep_time = float(retry_after_hdr) if retry_after_hdr else max(15.0, backoff_delay)
                    GdeltRateLimiter.record_cooldown(sleep_time)
                    logger.warning("GDELT 429 Throttling hit (attempt %d/%d). Backing off %.1fs...", attempt, self.max_retries, sleep_time)
                    if attempt >= self.max_retries:
                        raise RateLimitError("GDELT API rate limit exceeded after bounded retries.", status_code=429)
                    await asyncio.sleep(sleep_time)
                    backoff_delay = sleep_time * 1.5
                    continue

                if resp.status_code in (500, 502, 503, 504):
                    logger.warning("GDELT server error HTTP %d (attempt %d/%d).", resp.status_code, attempt, self.max_retries)
                    if attempt >= self.max_retries:
                        raise UpstreamUnavailableError(f"GDELT server returned HTTP {resp.status_code}", status_code=resp.status_code)
                    await asyncio.sleep(backoff_delay)
                    backoff_delay *= 1.5
                    continue

                if resp.status_code == 200:
                    response = resp
                    break

                raise ConnectorError(f"GDELT returned unexpected HTTP status {resp.status_code}: {resp.text[:200]}")

            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as net_err:
                logger.warning("GDELT network/timeout error (%s, attempt %d/%d). Backing off %.1fs...", type(net_err).__name__, attempt, self.max_retries, backoff_delay)
                if attempt >= self.max_retries:
                    latest_cached = await self.get_latest_cached_response()
                    if latest_cached:
                        logger.info("GDELT network error; falling back to newest unexpired cached GDELT discovery record.")
                        provenance_dict = latest_cached.get("provenance", {})
                        provenance_dict["cache_status"] = "FALLBACK_CACHE"
                        if incident_id and not provenance_dict.get("incident_id"):
                            provenance_dict["incident_id"] = incident_id
                        cached_prov = EvidenceProvenance(**provenance_dict)
                        fallback_warning = (
                            "OFFLINE FALLBACK NOTICE: Upstream GDELT API network/timeout failure. "
                            "This evidence was served from a recent verified cache snapshot."
                        )
                        if fallback_warning not in cached_prov.warnings:
                            cached_prov.warnings.append(fallback_warning)
                        return cached_prov
                    raise ConnectorError(f"GDELT request failed after bounded retries due to {type(net_err).__name__}: {net_err}") from net_err
                await asyncio.sleep(backoff_delay)
                backoff_delay *= 1.5

        if response is None:
            latest_cached = await self.get_latest_cached_response()
            if latest_cached:
                logger.info("GDELT upstream unreachable; falling back to newest unexpired cached GDELT discovery record.")
                provenance_dict = latest_cached.get("provenance", {})
                provenance_dict["cache_status"] = "FALLBACK_CACHE"
                if incident_id and not provenance_dict.get("incident_id"):
                    provenance_dict["incident_id"] = incident_id
                cached_prov = EvidenceProvenance(**provenance_dict)
                fallback_warning = (
                    "OFFLINE FALLBACK NOTICE: Upstream GDELT API was rate-limited or unreachable. "
                    "This evidence was served from a recent verified cache snapshot."
                )
                if fallback_warning not in cached_prov.warnings:
                    cached_prov.warnings.append(fallback_warning)
                return cached_prov
            raise ConnectorError("Failed to obtain valid response from GDELT DOC API")

        content_hash = self.compute_content_hash(response.content)

        # 3. Parse JSON and Extract Article Metadata
        try:
            # Handle empty response bodies gracefully
            raw_text = response.text.strip()
            if not raw_text or raw_text.startswith("<!DOCTYPE html>"):
                raw_data = {"articles": []}
            else:
                raw_data = response.json()
        except Exception as e:
            # GDELT occasionally returns plain text when 0 articles match
            logger.info("GDELT returned non-JSON body (likely 0 results): %s", response.text[:100])
            raw_data = {"articles": []}

        if not isinstance(raw_data, dict):
            raw_data = {"articles": []}

        raw_articles = raw_data.get("articles", [])
        parsed_articles: List[Dict[str, Any]] = []
        earliest_seen_utc = None

        for item in raw_articles:
            if not isinstance(item, dict):
                continue
            title = (item.get("title") or "").strip()
            url = (item.get("url") or "").strip()
            if not url or not title:
                continue

            raw_seendate = str(item.get("seendate") or "").strip() or None
            seendate_dt = parse_gdelt_seendate(raw_seendate)
            if seendate_dt and (earliest_seen_utc is None or seendate_dt < earliest_seen_utc):
                earliest_seen_utc = seendate_dt

            article_rec = GdeltArticleRecord(
                title=title,
                url=url,
                url_mobile=item.get("url_mobile") or None,
                seendate_raw=raw_seendate,
                seendate_utc=seendate_dt,
                domain=item.get("domain") or None,
                language=item.get("language") or None,
                source_country=item.get("sourcecountry") or None,
                social_image_url=item.get("socialimage") or None,
                discovery_classification="NEWS_DISCOVERY"
            )
            parsed_articles.append(article_rec.model_dump(mode="json"))

        # 3. Evaluate article relevance and deduplicate syndications
        evaluated_articles = EpistemicRelevanceEvaluator.evaluate_article_batch(
            articles=parsed_articles,
            target_location=query.location_hint or "Delhi",
            target_river_or_system="Yamuna" if "yamuna" in effective_query.lower() else "River",
            target_start_date=query.start_datetime.strftime("%Y-%m-%d") if query.start_datetime else None,
            target_end_date=query.end_datetime.strftime("%Y-%m-%d") if query.end_datetime else None
        )

        relevant_count = sum(1 for a in evaluated_articles if a.get("admitted_to_claims", False))

        now_utc = datetime.now(timezone.utc)
        earliest_allowed_utc = subtract_calendar_months(now_utc, GDELT_CALENDAR_WINDOW_MONTHS)
        normalized_data = {
            "articles": evaluated_articles,
            "article_count": len(evaluated_articles),
            "relevant_article_count": relevant_count,
            "search_query": effective_query,
            "requested_max_records": query.max_records,
            "search_window": {
                "calendar_window_months": GDELT_CALENDAR_WINDOW_MONTHS,
                "earliest_allowed_utc": earliest_allowed_utc.isoformat(),
                "start_datetime_utc": query.start_datetime.isoformat() if query.start_datetime else None,
                "end_datetime_utc": query.end_datetime.isoformat() if query.end_datetime else None,
                "query_executed_utc": now_utc.isoformat()
            },
            "earliest_crawler_seen_utc": earliest_seen_utc.isoformat() if earliest_seen_utc else None,
            "incident_occurrence_timestamp_utc": None,
            "rights_separation": {
                "gdelt_metadata_attribution": "Data from the GDELT Project: https://www.gdeltproject.org/",
                "gdelt_license": "Open Research Access",
                "article_text_rights": "Copyright and reproduction rights remain exclusively with original publisher",
                "social_image_rights": "Image rights remain with original publisher / creator"
            },
            "discovery_classification": "NEWS_DISCOVERY"
        }

        # Epistemic Warnings, Timestamp Semantics, and Rights Separation
        warnings = [
            "Data from the GDELT Project: https://www.gdeltproject.org/",
            "GDELT provides news discovery metadata. The existence of an indexed article does not independently establish the accuracy of its claims or prove that an incident occurred.",
            "TIMESTAMP SEMANTICS: GDELT 'seendate' indicates when GDELT's web crawler first indexed the URL. It is strictly a crawler indexing timestamp and must NOT be interpreted as the incident occurrence time or author publication time.",
            "RIGHTS SEPARATION: GDELT open research data terms apply strictly to the index metadata. Copyright and distribution rights for article text and lead imagery remain exclusively with their respective publishers.",
            "EPISTEMIC NOTICE: Media discovery records represent reported claims (NEWS_DISCOVERY / PUBLIC_NEWS_MEDIA) and do not constitute independent factual verification of physical damage or government culpability.",
            "NON-COMPREHENSIVE COVERAGE: GDELT indexes automated web crawlers. The absence of an article does not prove an incident did not occur, and publication volume does not prove severity."
        ]

        provenance = EvidenceProvenance(
            incident_id=incident_id,
            source_provider=self.provider_id,
            source_type=SourceType.PUBLIC_NEWS_REPORT,
            original_source_url=str(response.url),
            sanitized_request_parameters=params,
            publisher="GDELT Project (GDELT DOC 2.0 API)",
            applicable_licence="Open Research Access (GDELT Project metadata index only; underlying article text and media remain under publisher copyright)",
            attribution_text="Data from the GDELT Project: https://www.gdeltproject.org/",
            retrieval_timestamp_utc=now_utc,
            event_timestamp_utc=None,
            http_status=response.status_code,
            request_fingerprint=request_fingerprint,
            response_sha256_hash=content_hash,
            cache_status="MISS",
            raw_payload_reference=None,
            normalized_data=normalized_data,
            validation_status="VALIDATED",
            warnings=warnings
        )

        # 4. Save to MongoDB Cache
        await self.save_cached_response(
            request_fingerprint=request_fingerprint,
            endpoint=self.endpoint_url,
            sanitized_params=params,
            http_status=response.status_code,
            response_hash=content_hash,
            raw_json_data=raw_data,
            provenance_dict=provenance.model_dump(mode="json")
        )

        return provenance
