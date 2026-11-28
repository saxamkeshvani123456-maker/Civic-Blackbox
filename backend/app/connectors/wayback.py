import asyncio
import hashlib
import json
import logging
import time
import urllib.parse
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple
import httpx
from bs4 import BeautifulSoup
try:
    import pymupdf
except ImportError:
    import fitz as pymupdf
from pydantic import BaseModel
from app.connectors.base import BaseConnector, ConnectorError, RateLimitError, UpstreamUnavailableError
from app.core.ssrf import SSRFValidator, SSRFSecurityViolation
from app.schemas.evidence import EvidenceProvenance
from app.schemas.incident import SourceType
from app.schemas.wayback import (
    WaybackCDXQuery,
    WaybackCaptureRecord,
    WaybackSearchResponse,
    WaybackMatchType,
    WaybackSnapshotRequest,
    WaybackSnapshotResponse,
    generate_capture_evidence_id,
)

logger = logging.getLogger(__name__)

WAYBACK_CDX_ENDPOINT = "https://web.archive.org/cdx/search/cdx"
WAYBACK_MIN_REQUEST_INTERVAL_SECONDS = 1.5
WAYBACK_CDX_CACHE_TTL_SECONDS = 86400 * 7  # 7 days for CDX index search
WAYBACK_SNAPSHOT_CACHE_TTL_SECONDS = 7776000  # 90 days for snapshot content

ALLOWED_ARCHIVE_HOST = "web.archive.org"
MAX_REDIRECT_HOPS = 3
MAX_HTML_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_PDF_BYTES = 15 * 1024 * 1024   # 15 MB
MAX_EXTRACTED_CHARS = 50000
MAX_PDF_PAGES = 100
CHUNK_SIZE = 65536  # 64 KB

REQUIRED_CDX_FIELDS = ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"]


class WaybackRateLimiter:
    """
    Process-local asynchronous rate limiter for Internet Archive requests.
    Enforces a conservative application pacing policy of at least 1.5 seconds
    between consecutive requests, with active backoff on HTTP 429/503.

    NOTE ON APPLICATION RATE LIMITING:
    This in-memory rate limiter enforces a conservative application self-governance policy
    of at least 1.5 seconds between consecutive requests to web.archive.org to avoid imposing
    unneeded load on public non-profit Internet Archive infrastructure. This is an application
    safety policy, not an official published Internet Archive API quota. In clustered multi-worker
    deployments, an external distributed token bucket (e.g. Redis) should be used.
    """
    _lock = asyncio.Lock()
    _last_request_time: float = 0.0

    @classmethod
    async def acquire(cls):
        async with cls._lock:
            now = time.monotonic()
            elapsed = now - cls._last_request_time
            if elapsed < WAYBACK_MIN_REQUEST_INTERVAL_SECONDS:
                wait_time = WAYBACK_MIN_REQUEST_INTERVAL_SECONDS - elapsed
                logger.debug("Wayback rate limiter: pausing %.2fs to maintain safe interval", wait_time)
                await asyncio.sleep(wait_time)
            cls._last_request_time = time.monotonic()

    @classmethod
    def record_retry_after(cls, cooldown_seconds: float = 15.0):
        """Pushes forward next permitted request time upon receiving HTTP 429 or 503."""
        cls._last_request_time = time.monotonic() + cooldown_seconds

    @classmethod
    def reset(cls):
        """Resets timer state for test isolation."""
        cls._last_request_time = 0.0


def parse_cdx_response(raw_data: Any) -> Tuple[List[WaybackCaptureRecord], List[str]]:
    """
    Dynamically parses CDX JSON array output into structured WaybackCaptureRecord objects.
    
    Requirements satisfied:
    - Detects first header row.
    - Dynamically maps columns by name, never assuming fixed order.
    - Handles empty responses `[]` and header-only responses `[headers]`.
    - Handles malformed rows by recording a warning and skipping rather than crashing.
    - Calendar-validates exact 14-digit timestamps (YYYYMMDDhhmmss). Does not pad malformed capture dates.
    - Generates deterministic evidence IDs per capture.
    """
    warnings: List[str] = []
    if not raw_data or not isinstance(raw_data, list):
        return [], warnings

    if len(raw_data) <= 1:
        # Empty array or header-only
        return [], warnings

    # Dynamically extract header row
    header_row = [str(col).strip().lower() for col in raw_data[0]]
    col_map = {name: idx for idx, name in enumerate(header_row)}

    # Verify that all required columns are present in headers
    missing_fields = [f for f in REQUIRED_CDX_FIELDS if f not in col_map]
    if missing_fields:
        warnings.append(f"CDX response is missing expected columns: {missing_fields}")
        return [], warnings

    captures: List[WaybackCaptureRecord] = []

    for row_idx, row in enumerate(raw_data[1:], start=2):
        if not isinstance(row, list) or len(row) != len(header_row):
            warnings.append(f"Skipping malformed CDX row {row_idx}: expected {len(header_row)} items, got {len(row) if isinstance(row, list) else 0}")
            continue

        urlkey = str(row[col_map["urlkey"]]).strip()
        timestamp_str = str(row[col_map["timestamp"]]).strip()
        original = str(row[col_map["original"]]).strip()
        mimetype = str(row[col_map["mimetype"]]).strip()
        statuscode = str(row[col_map["statuscode"]]).strip()
        digest = str(row[col_map["digest"]]).strip()
        length = str(row[col_map["length"]]).strip()

        # Strict 14-digit calendar date validation (YYYYMMDDhhmmss)
        if len(timestamp_str) != 14 or not timestamp_str.isdigit():
            warnings.append(f"Skipping row {row_idx}: capture timestamp '{timestamp_str}' is not exactly 14 numeric digits")
            continue

        try:
            capture_dt = datetime.strptime(timestamp_str, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
        except ValueError as ve:
            warnings.append(f"Skipping row {row_idx}: capture timestamp '{timestamp_str}' is invalid calendar datetime: {ve}")
            continue

        evidence_id = generate_capture_evidence_id(original, timestamp_str, digest)
        snapshot_url = f"https://web.archive.org/web/{timestamp_str}/{original}"
        raw_snapshot_url = f"https://web.archive.org/web/{timestamp_str}id_/{original}"

        captures.append(
            WaybackCaptureRecord(
                evidence_id=evidence_id,
                original_url=original,
                timestamp=timestamp_str,
                capture_time_utc=capture_dt,
                mimetype=mimetype,
                origin_statuscode=statuscode,
                digest=digest,
                length=length,
                snapshot_url=snapshot_url,
                raw_snapshot_url=raw_snapshot_url,
                urlkey=urlkey,
                archive_provider="Internet Archive Wayback Machine"
            )
        )

    return captures, warnings


def validate_redirect_url(current_url: str, location_header: str) -> str:
    """
    Validates a redirect Location header for Wayback snapshot requests.
    Enforces that the redirect remains strictly on web.archive.org,
    without credentials, on standard ports (80/443), with valid scheme,
    and without SSRF/private IP targets.
    """
    if not location_header or not location_header.strip():
        raise ConnectorError("Redirect received with empty Location header")

    # Resolve relative URLs against current_url
    resolved_url = urllib.parse.urljoin(current_url, location_header.strip())

    # Parse URL
    parsed = urllib.parse.urlparse(resolved_url)

    # Scheme check: must be http or https
    if parsed.scheme.lower() not in ("http", "https"):
        raise ConnectorError(f"Disallowed redirect scheme '{parsed.scheme}': must be http or https")

    # Hostname check: strictly web.archive.org
    host = (parsed.hostname or "").lower()
    if host != ALLOWED_ARCHIVE_HOST:
        raise ConnectorError(f"Redirect destination host '{host}' is forbidden; only '{ALLOWED_ARCHIVE_HOST}' is allowed")

    # Credentials check: credentials forbidden
    if parsed.username is not None or parsed.password is not None:
        raise ConnectorError("Redirect URL contains forbidden user credentials")

    # Port check: standard ports only (None, 80, 443)
    if parsed.port not in (None, 80, 443):
        raise ConnectorError(f"Redirect URL contains non-standard port '{parsed.port}'")

    # SSRF Validator check
    try:
        validated_url = SSRFValidator.validate_and_normalize(resolved_url)
    except SSRFSecurityViolation as sv:
        raise ConnectorError(f"Redirect destination failed SSRF policy: {sv}")
    except ValueError as ve:
        raise ConnectorError(f"Redirect destination URL is malformed: {ve}")

    return validated_url


def extract_text_from_html(
    content_bytes: bytes,
    encoding: Optional[str] = "utf-8"
) -> Tuple[Optional[str], str, bool, List[str]]:
    """
    Extracts title and readable bounded text from HTML bytes using BeautifulSoup.
    Enforces null-byte check, tag decomposition, whitespace normalization, and 50,000 char ceiling.
    """
    warnings: List[str] = []

    # Null-byte check for binary masquerading as HTML
    if b"\x00" in content_bytes[:1024]:
        raise ValueError("Null byte detected in initial 1024 bytes; binary masquerading as HTML rejected.")

    try:
        decoded_html = content_bytes.decode(encoding or "utf-8", errors="replace")
    except Exception:
        decoded_html = content_bytes.decode("latin-1", errors="replace")
        warnings.append("HTML encoding decoding fallback to latin-1")

    soup = BeautifulSoup(decoded_html, "html.parser")

    # Title extraction
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else None
    if title and not title.strip():
        title = None

    # Tag decomposition (strip non-content elements)
    decomposed_tags = ["script", "style", "noscript", "svg", "nav", "header", "footer", "form", "iframe", "aside"]
    for tag in soup.find_all(decomposed_tags):
        tag.decompose()

    # Extract text with newlines
    raw_text = soup.get_text(separator="\n", strip=True)

    # Clean whitespace and multiple blank lines
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    cleaned_text = "\n".join(lines)

    is_truncated = len(cleaned_text) > MAX_EXTRACTED_CHARS
    if is_truncated:
        cleaned_text = cleaned_text[:MAX_EXTRACTED_CHARS]
        warnings.append(f"Extracted HTML text exceeded {MAX_EXTRACTED_CHARS} character limit and was truncated.")

    return title, cleaned_text, is_truncated, warnings


def extract_text_from_pdf(
    content_bytes: bytes
) -> Tuple[Optional[str], str, bool, List[str]]:
    """
    Extracts title and readable bounded text from PDF bytes using PyMuPDF.
    Enforces %PDF- magic bytes check, max 100 pages, and 50,000 char ceiling.
    """
    warnings: List[str] = []

    # Magic bytes check
    if not content_bytes.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF magic bytes: file does not start with '%PDF-'")

    try:
        doc = pymupdf.open(stream=content_bytes, filetype="pdf")
    except Exception as e:
        raise ValueError(f"Failed to open PDF stream: {e}")

    try:
        meta = doc.metadata or {}
        title = meta.get("title")
        if title and not title.strip():
            title = None

        page_count = len(doc)
        pages_to_process = min(page_count, MAX_PDF_PAGES)

        is_truncated = False
        if page_count > MAX_PDF_PAGES:
            warnings.append(f"PDF page count ({page_count}) exceeded limit ({MAX_PDF_PAGES}); processed first {MAX_PDF_PAGES} pages.")
            is_truncated = True

        text_parts = []
        total_chars = 0

        for page_idx in range(pages_to_process):
            page = doc[page_idx]
            page_text = page.get_text().strip()
            if page_text:
                text_parts.append(page_text)
                total_chars += len(page_text)
                if total_chars >= MAX_EXTRACTED_CHARS:
                    is_truncated = True
                    break

        full_text = "\n\n".join(text_parts)
        if len(full_text) > MAX_EXTRACTED_CHARS:
            full_text = full_text[:MAX_EXTRACTED_CHARS]
            is_truncated = True
            warnings.append(f"Extracted PDF text exceeded {MAX_EXTRACTED_CHARS} character limit and was truncated.")

        if not full_text.strip():
            warnings.append("PDF contains no extractable text layer (possible image-only scan or encrypted).")
            full_text = ""

        return title, full_text, is_truncated, warnings
    finally:
        doc.close()


class WaybackConnector(BaseConnector):
    """
    Internet Archive Wayback Machine CDX Connector.
    Discovers historical captures of web resources without contacting the target domain directly.
    """
    provider_id: str = "wayback-cdx"
    default_timeout_seconds: float = 20.0
    cache_ttl_seconds: int = WAYBACK_CDX_CACHE_TTL_SECONDS
    max_retries: int = 3

    async def search(self, query: WaybackCDXQuery, incident_id: Optional[str] = None) -> WaybackSearchResponse:
        """
        Executes historical capture discovery via Wayback CDX API.
        Checks MongoDB cache first; performs rate-limited query on cache MISS.
        """
        sanitized_params = {
            "url": query.url,
            "matchType": query.match_type.value,
            "from": query.from_timestamp or "",
            "to": query.to_timestamp or "",
            "filter": sorted(query.filter_rules) if query.filter_rules else [],
            "collapse": query.collapse or "",
            "limit": query.limit,
            "fl": sorted(query.fl) if query.fl else []
        }
        request_fingerprint = self.compute_request_fingerprint(WAYBACK_CDX_ENDPOINT, sanitized_params)

        # 1. Check MongoDB Cache
        cached_doc = await self.get_cached_response(request_fingerprint)
        if cached_doc:
            prov_data = cached_doc.get("provenance", {})
            prov_data["cache_status"] = "HIT"
            search_provenance = EvidenceProvenance(**prov_data)

            # Reconstruct captures from cached raw_json_data or normalized_data
            raw_json = cached_doc.get("raw_json_data", [])
            cached_captures, _ = parse_cdx_response(raw_json)

            results_truncated = len(cached_captures) >= query.limit

            return WaybackSearchResponse(
                search_provenance=search_provenance,
                query_url=query.url,
                match_type=query.match_type.value,
                captures=cached_captures,
                returned_capture_count=len(cached_captures),
                result_limit=query.limit,
                results_truncated=results_truncated,
                warnings=search_provenance.warnings
            )

        # 2. Rate-limited live CDX query
        await WaybackRateLimiter.acquire()

        # Build CDX parameters
        api_params: Dict[str, Any] = {
            "url": query.url,
            "matchType": query.match_type.value,
            "output": "json",
            "limit": query.limit
        }
        if query.from_timestamp:
            api_params["from"] = query.from_timestamp
        if query.to_timestamp:
            api_params["to"] = query.to_timestamp
        if query.collapse:
            api_params["collapse"] = query.collapse
        if query.filter_rules:
            api_params["filter"] = query.filter_rules

        # Ensure required fields are always requested
        if query.fl:
            merged_fl = list(dict.fromkeys(query.fl + REQUIRED_CDX_FIELDS))
            api_params["fl"] = ",".join(merged_fl)

        try:
            response = await self.execute_http_request(
                url=WAYBACK_CDX_ENDPOINT,
                params=api_params,
                headers={"Accept": "application/json"}
            )
        except (RateLimitError, UpstreamUnavailableError, httpx.NetworkError, httpx.TimeoutException) as err:
            # Check for recent unexpired cached response as offline fallback
            fallback_doc = await self.get_latest_cached_response()
            if fallback_doc:
                logger.info("Wayback CDX upstream unreachable/error (%s); falling back to recent verified cache.", err)
                raw_cached_data = fallback_doc.get("raw_json_data", [])
                cached_captures, fallback_warnings = parse_cdx_response(raw_cached_data)
                cached_prov_dict = fallback_doc.get("provenance", {})
                cached_prov_dict["cache_status"] = "FALLBACK_CACHE"
                fb_notice = (
                    "OFFLINE FALLBACK NOTICE: Upstream Wayback CDX was unreachable. "
                    "This discovery record was served from a verified cache snapshot."
                )
                if fb_notice not in fallback_warnings:
                    fallback_warnings.append(fb_notice)
                fallback_prov = EvidenceProvenance(**cached_prov_dict, warnings=fallback_warnings)
                return WaybackSearchResponse(
                    search_provenance=fallback_prov,
                    query_url=query.url,
                    match_type=query.match_type.value,
                    captures=cached_captures,
                    returned_capture_count=len(cached_captures),
                    result_limit=query.limit,
                    results_truncated=len(cached_captures) >= query.limit,
                    warnings=fallback_warnings
                )
            if isinstance(err, RateLimitError):
                WaybackRateLimiter.record_retry_after(err.retry_after or 15.0)
                raise err
            if isinstance(err, UpstreamUnavailableError):
                WaybackRateLimiter.record_retry_after(10.0)
                raise err
            raise UpstreamUnavailableError(f"Wayback CDX upstream unreachable: {err}", status_code=502) from err

        response_bytes = response.content
        response_hash = self.compute_content_hash(response_bytes)

        # Parse JSON output
        raw_text = response.text.strip()
        if not raw_text:
            raw_json_data = []
        else:
            try:
                raw_json_data = response.json()
            except Exception as je:
                logger.warning("CDX response is not valid JSON (%s): %s", je, raw_text[:200])
                raw_json_data = []

        captures, parse_warnings = parse_cdx_response(raw_json_data)
        results_truncated = len(captures) >= query.limit

        # Formulate Epistemic & Licensing Warnings
        warnings: List[str] = [
            "Data from the Internet Archive Wayback Machine: https://web.archive.org/",
            "EPISTEMIC NOTICE: A historical capture proves only what content was publicly retrievable at the recorded capture timestamp. It does NOT verify that claims within that webpage are factually accurate or true.",
            "RIGHTS SEPARATION: Internet Archive preservation does not grant redistribution rights. Intellectual property and copyright in the original content remain with respective publishers or authors.",
            "TIMESTAMP DISTINCTION: capture_time_utc indicates when the Wayback crawler captured the resource. It is distinct from the retrieval timestamp and the original document publication timestamp.",
            "CRAWL COMPLETENESS: Absence of a capture in the CDX index does not prove the website or document did not exist at that time."
        ]
        if results_truncated:
            warnings.append(
                f"POTENTIAL TRUNCATION: Returned capture count reached the query limit ({query.limit}). Additional historical captures may exist within this search range."
            )
        warnings.extend(parse_warnings)

        # Source classification for Wayback permanent web archives
        source_type = SourceType.ARCHIVED_DOCUMENT

        now_utc = datetime.now(timezone.utc)
        latest_capture_time = captures[-1].capture_time_utc if captures else None

        search_provenance = EvidenceProvenance(
            incident_id=incident_id,
            source_provider=self.provider_id,
            source_type=source_type,
            original_source_url=str(response.url),
            sanitized_request_parameters=sanitized_params,
            publisher="Internet Archive",
            applicable_licence="Internet Archive Terms of Use: https://archive.org/about/terms.php",
            attribution_text="Data from the Internet Archive Wayback Machine (https://web.archive.org/)",
            retrieval_timestamp_utc=now_utc,
            event_timestamp_utc=latest_capture_time,
            http_status=response.status_code,
            request_fingerprint=request_fingerprint,
            response_sha256_hash=response_hash,
            cache_status="MISS",
            normalized_data={
                "capture_count": len(captures),
                "captures": [c.model_dump(mode="json") for c in captures],
                "results_truncated": results_truncated
            },
            validation_status="VALIDATED",
            warnings=warnings
        )

        # 3. Persist to MongoDB Cache
        await self.save_cached_response(
            request_fingerprint=request_fingerprint,
            endpoint=WAYBACK_CDX_ENDPOINT,
            sanitized_params=sanitized_params,
            http_status=response.status_code,
            response_hash=response_hash,
            raw_json_data=raw_json_data,
            provenance_dict=search_provenance.model_dump(mode="json")
        )

        return WaybackSearchResponse(
            search_provenance=search_provenance,
            query_url=query.url,
            match_type=query.match_type.value,
            captures=captures,
            returned_capture_count=len(captures),
            result_limit=query.limit,
            results_truncated=results_truncated,
            warnings=warnings
        )

    async def fetch(self, query: BaseModel, incident_id: Optional[str] = None) -> EvidenceProvenance:
        """
        Implements BaseConnector.fetch() interface.
        Delegates to search() and returns the search EvidenceProvenance.
        """
        if not isinstance(query, WaybackCDXQuery):
            if isinstance(query, dict):
                query = WaybackCDXQuery(**query)
            else:
                query = WaybackCDXQuery.model_validate(query)
        response = await self.search(query=query, incident_id=incident_id)
        return response.search_provenance

    async def extract_snapshot(
        self,
        request: WaybackSnapshotRequest,
        incident_id: Optional[str] = None
    ) -> WaybackSnapshotResponse:
        """
        Safely retrieves and extracts text from an archived snapshot on web.archive.org.

        Enforces:
        - Outbound requests only to web.archive.org using raw id_ endpoint.
        - Automatic redirects disabled (follow_redirects=False).
        - Manual redirect validation (max 3 hops, strict host check, no credentials/private IPs).
        - Streaming bounded chunk downloads (64 KB).
        - Upfront and cumulative size limits (5 MB HTML, 15 MB PDF).
        - Magic bytes and null-byte validation.
        - Structured text extraction (BeautifulSoup for HTML, PyMuPDF for PDF, max 50k chars).
        - MongoDB evidence caching with 90-day TTL.
        """
        raw_snapshot_url = f"https://{ALLOWED_ARCHIVE_HOST}/web/{request.timestamp}id_/{request.original_url}"
        snapshot_url = f"https://{ALLOWED_ARCHIVE_HOST}/web/{request.timestamp}/{request.original_url}"
        evidence_id = generate_capture_evidence_id(request.original_url, request.timestamp, request.digest or "")

        cache_fingerprint = f"snapshot|{request.timestamp}|{request.original_url}|{request.digest or ''}"

        # 1. Check MongoDB Cache
        cached_doc = await self.get_cached_response(cache_fingerprint)
        if cached_doc:
            raw_data = cached_doc.get("raw_json_data", {})
            if isinstance(raw_data, dict) and "extraction_status" in raw_data:
                raw_data["cache_status"] = "HIT"
                raw_data["retrieval_timestamp_utc"] = datetime.now(timezone.utc)
                return WaybackSnapshotResponse(**raw_data)

        # 2. Setup Limits
        is_pdf_expected = (
            (request.expected_mimetype and "pdf" in request.expected_mimetype.lower())
            or request.original_url.lower().endswith(".pdf")
        )
        base_limit = MAX_PDF_BYTES if is_pdf_expected else MAX_HTML_BYTES
        max_bytes = min(request.max_bytes, base_limit) if request.max_bytes else base_limit

        parsed_orig = urllib.parse.urlparse(request.original_url)
        publisher = parsed_orig.hostname or "UNKNOWN"
        capture_dt = datetime.strptime(request.timestamp, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)

        base_warnings = [
            "Data from the Internet Archive Wayback Machine: https://web.archive.org/",
            "EPISTEMIC NOTICE: A historical capture proves only what content was publicly retrievable at the recorded capture timestamp. It does NOT verify that claims within that webpage are factually accurate or true.",
            "RIGHTS SEPARATION: Original copyright and intellectual property remain with respective publishers or authors.",
            "SNAPSHOT URL: Content retrieved via raw snapshot endpoint 'id_' to avoid archive replay wrappers."
        ]

        current_url = raw_snapshot_url
        redirect_hops = 0
        final_response_headers: Dict[str, str] = {}
        downloaded_bytes = bytearray()
        extraction_status = "SUCCESS"
        status_code = 200
        detected_mimetype = "text/html"

        # 3. Stream Fetch with Manual Redirect Validation Loop
        while True:
            # Respect rate limiter before making request
            await WaybackRateLimiter.acquire()

            try:
                req = self.client.build_request(
                    "GET",
                    current_url,
                    headers={
                        "User-Agent": "CivicBlackBox/1.0 (+https://github.com/CivicBlackBox)",
                        "Accept": "*/*"
                    }
                )
                resp = await self.client.send(req, stream=True, follow_redirects=False)
            except Exception as e:
                logger.error("HTTP connection failed for %s: %s", current_url, e)
                return WaybackSnapshotResponse(
                    evidence_id=evidence_id,
                    original_url=request.original_url,
                    archive_timestamp=request.timestamp,
                    capture_time_utc=capture_dt,
                    snapshot_url=snapshot_url,
                    raw_snapshot_url=raw_snapshot_url,
                    extraction_status="ACCESS_FAILED",
                    detected_mimetype="unknown",
                    extracted_title=None,
                    extracted_text="",
                    content_length_bytes=0,
                    content_sha256=hashlib.sha256(b"").hexdigest(),
                    cdx_digest=request.digest,
                    is_truncated=False,
                    cache_status="MISS",
                    publisher=publisher,
                    applicable_licence="UNKNOWN",
                    retrieval_timestamp_utc=datetime.now(timezone.utc),
                    warnings=base_warnings + [f"Upstream request failure: {e}"]
                )

            status_code = resp.status_code
            final_response_headers = {k.lower(): v for k, v in resp.headers.items()}

            if status_code == 429:
                retry_after = float(resp.headers.get("Retry-After", 15.0))
                WaybackRateLimiter.record_retry_after(retry_after)
                await resp.aclose()
                return WaybackSnapshotResponse(
                    evidence_id=evidence_id,
                    original_url=request.original_url,
                    archive_timestamp=request.timestamp,
                    capture_time_utc=capture_dt,
                    snapshot_url=snapshot_url,
                    raw_snapshot_url=raw_snapshot_url,
                    extraction_status="ACCESS_FAILED",
                    detected_mimetype="unknown",
                    extracted_title=None,
                    extracted_text="",
                    content_length_bytes=0,
                    content_sha256=hashlib.sha256(b"").hexdigest(),
                    cdx_digest=request.digest,
                    is_truncated=False,
                    cache_status="MISS",
                    publisher=publisher,
                    applicable_licence="UNKNOWN",
                    retrieval_timestamp_utc=datetime.now(timezone.utc),
                    warnings=base_warnings + [f"Wayback rate limit hit (HTTP 429). Retry-After: {retry_after}s"]
                )

            if status_code in (502, 503, 504):
                WaybackRateLimiter.record_retry_after(10.0)
                await resp.aclose()
                return WaybackSnapshotResponse(
                    evidence_id=evidence_id,
                    original_url=request.original_url,
                    archive_timestamp=request.timestamp,
                    capture_time_utc=capture_dt,
                    snapshot_url=snapshot_url,
                    raw_snapshot_url=raw_snapshot_url,
                    extraction_status="ACCESS_FAILED",
                    detected_mimetype="unknown",
                    extracted_title=None,
                    extracted_text="",
                    content_length_bytes=0,
                    content_sha256=hashlib.sha256(b"").hexdigest(),
                    cdx_digest=request.digest,
                    is_truncated=False,
                    cache_status="MISS",
                    publisher=publisher,
                    applicable_licence="UNKNOWN",
                    retrieval_timestamp_utc=datetime.now(timezone.utc),
                    warnings=base_warnings + [f"Wayback upstream server error (HTTP {status_code})."]
                )

            # Redirect Handling (301, 302, 303, 307, 308)
            if status_code in (301, 302, 303, 307, 308):
                await resp.aclose()
                redirect_hops += 1
                if redirect_hops > MAX_REDIRECT_HOPS:
                    return WaybackSnapshotResponse(
                        evidence_id=evidence_id,
                        original_url=request.original_url,
                        archive_timestamp=request.timestamp,
                        capture_time_utc=capture_dt,
                        snapshot_url=snapshot_url,
                        raw_snapshot_url=raw_snapshot_url,
                        extraction_status="ACCESS_FAILED",
                        detected_mimetype="unknown",
                        extracted_title=None,
                        extracted_text="",
                        content_length_bytes=0,
                        content_sha256=hashlib.sha256(b"").hexdigest(),
                        cdx_digest=request.digest,
                        is_truncated=False,
                        cache_status="MISS",
                        publisher=publisher,
                        applicable_licence="UNKNOWN",
                        retrieval_timestamp_utc=datetime.now(timezone.utc),
                        warnings=base_warnings + [f"Exceeded maximum {MAX_REDIRECT_HOPS} redirect hops."]
                    )

                loc = final_response_headers.get("location")
                if not loc:
                    return WaybackSnapshotResponse(
                        evidence_id=evidence_id,
                        original_url=request.original_url,
                        archive_timestamp=request.timestamp,
                        capture_time_utc=capture_dt,
                        snapshot_url=snapshot_url,
                        raw_snapshot_url=raw_snapshot_url,
                        extraction_status="ACCESS_FAILED",
                        detected_mimetype="unknown",
                        extracted_title=None,
                        extracted_text="",
                        content_length_bytes=0,
                        content_sha256=hashlib.sha256(b"").hexdigest(),
                        cdx_digest=request.digest,
                        is_truncated=False,
                        cache_status="MISS",
                        publisher=publisher,
                        applicable_licence="UNKNOWN",
                        retrieval_timestamp_utc=datetime.now(timezone.utc),
                        warnings=base_warnings + ["Redirect response missing Location header."]
                    )

                try:
                    next_url = validate_redirect_url(current_url, loc)
                except Exception as ve:
                    return WaybackSnapshotResponse(
                        evidence_id=evidence_id,
                        original_url=request.original_url,
                        archive_timestamp=request.timestamp,
                        capture_time_utc=capture_dt,
                        snapshot_url=snapshot_url,
                        raw_snapshot_url=raw_snapshot_url,
                        extraction_status="ACCESS_FAILED",
                        detected_mimetype="unknown",
                        extracted_title=None,
                        extracted_text="",
                        content_length_bytes=0,
                        content_sha256=hashlib.sha256(b"").hexdigest(),
                        cdx_digest=request.digest,
                        is_truncated=False,
                        cache_status="MISS",
                        publisher=publisher,
                        applicable_licence="UNKNOWN",
                        retrieval_timestamp_utc=datetime.now(timezone.utc),
                        warnings=base_warnings + [f"Redirect security policy rejection: {ve}"]
                    )

                current_url = next_url
                continue

            # Non-redirect, non-200 check
            if status_code != 200:
                await resp.aclose()
                return WaybackSnapshotResponse(
                    evidence_id=evidence_id,
                    original_url=request.original_url,
                    archive_timestamp=request.timestamp,
                    capture_time_utc=capture_dt,
                    snapshot_url=snapshot_url,
                    raw_snapshot_url=raw_snapshot_url,
                    extraction_status="ACCESS_FAILED",
                    detected_mimetype="unknown",
                    extracted_title=None,
                    extracted_text="",
                    content_length_bytes=0,
                    content_sha256=hashlib.sha256(b"").hexdigest(),
                    cdx_digest=request.digest,
                    is_truncated=False,
                    cache_status="MISS",
                    publisher=publisher,
                    applicable_licence="UNKNOWN",
                    retrieval_timestamp_utc=datetime.now(timezone.utc),
                    warnings=base_warnings + [f"Wayback snapshot returned HTTP status {status_code}."]
                )

            # We have HTTP 200: Check Content-Length header upfront
            cl_header = final_response_headers.get("content-length")
            if cl_header and cl_header.strip().isdigit():
                cl_val = int(cl_header.strip())
                if cl_val > max_bytes:
                    await resp.aclose()
                    return WaybackSnapshotResponse(
                        evidence_id=evidence_id,
                        original_url=request.original_url,
                        archive_timestamp=request.timestamp,
                        capture_time_utc=capture_dt,
                        snapshot_url=snapshot_url,
                        raw_snapshot_url=raw_snapshot_url,
                        extraction_status="PAYLOAD_TOO_LARGE",
                        detected_mimetype="unknown",
                        extracted_title=None,
                        extracted_text="",
                        content_length_bytes=cl_val,
                        content_sha256=hashlib.sha256(b"").hexdigest(),
                        cdx_digest=request.digest,
                        is_truncated=False,
                        cache_status="MISS",
                        publisher=publisher,
                        applicable_licence="UNKNOWN",
                        retrieval_timestamp_utc=datetime.now(timezone.utc),
                        warnings=base_warnings + [f"Declared Content-Length ({cl_val} bytes) exceeds maximum limit ({max_bytes} bytes)."]
                    )

            # Stream response in bounded chunks
            try:
                async for chunk in resp.aiter_bytes(chunk_size=CHUNK_SIZE):
                    downloaded_bytes.extend(chunk)
                    if len(downloaded_bytes) > max_bytes:
                        await resp.aclose()
                        return WaybackSnapshotResponse(
                            evidence_id=evidence_id,
                            original_url=request.original_url,
                            archive_timestamp=request.timestamp,
                            capture_time_utc=capture_dt,
                            snapshot_url=snapshot_url,
                            raw_snapshot_url=raw_snapshot_url,
                            extraction_status="PAYLOAD_TOO_LARGE",
                            detected_mimetype="unknown",
                            extracted_title=None,
                            extracted_text="",
                            content_length_bytes=len(downloaded_bytes),
                            content_sha256=hashlib.sha256(downloaded_bytes).hexdigest(),
                            cdx_digest=request.digest,
                            is_truncated=False,
                            cache_status="MISS",
                            publisher=publisher,
                            applicable_licence="UNKNOWN",
                            retrieval_timestamp_utc=datetime.now(timezone.utc),
                            warnings=base_warnings + [f"Downloaded payload ({len(downloaded_bytes)} bytes) exceeded maximum limit ({max_bytes} bytes)."]
                        )
            finally:
                await resp.aclose()

            # Successfully completed streaming download
            break

        # Process downloaded content
        content_bytes = bytes(downloaded_bytes)
        content_sha256 = hashlib.sha256(content_bytes).hexdigest()
        raw_content_type = final_response_headers.get("content-type", "").lower()

        # Content classification
        if content_bytes.startswith(b"%PDF-"):
            detected_mimetype = "application/pdf"
        elif "application/pdf" in raw_content_type:
            # Header claims PDF but magic bytes are missing
            return WaybackSnapshotResponse(
                evidence_id=evidence_id,
                original_url=request.original_url,
                archive_timestamp=request.timestamp,
                capture_time_utc=capture_dt,
                snapshot_url=snapshot_url,
                raw_snapshot_url=raw_snapshot_url,
                extraction_status="UNSUPPORTED_MIME",
                detected_mimetype="application/pdf",
                extracted_title=None,
                extracted_text="",
                content_length_bytes=len(content_bytes),
                content_sha256=content_sha256,
                cdx_digest=request.digest,
                is_truncated=False,
                cache_status="MISS",
                publisher=publisher,
                applicable_licence="UNKNOWN",
                retrieval_timestamp_utc=datetime.now(timezone.utc),
                warnings=base_warnings + ["Payload declared as application/pdf lacks valid %PDF- magic bytes header."]
            )
        elif "html" in raw_content_type:
            detected_mimetype = "text/html"
        elif "text/plain" in raw_content_type:
            detected_mimetype = "text/plain"
        else:
            detected_mimetype = "text/html" if not content_bytes.startswith(b"%PDF-") else "application/octet-stream"

        # Perform extraction
        extracted_title: Optional[str] = None
        extracted_text: str = ""
        is_truncated: bool = False
        extraction_warnings: List[str] = []

        if detected_mimetype == "application/pdf":
            try:
                extracted_title, extracted_text, is_truncated, extraction_warnings = extract_text_from_pdf(content_bytes)
                extraction_status = "SUCCESS"
            except Exception as pe:
                extraction_status = "EXTRACTION_FAILED"
                extraction_warnings = [f"PDF text extraction failed: {pe}"]
        else:
            # Check for null bytes in initial 1024 bytes
            if b"\x00" in content_bytes[:1024]:
                return WaybackSnapshotResponse(
                    evidence_id=evidence_id,
                    original_url=request.original_url,
                    archive_timestamp=request.timestamp,
                    capture_time_utc=capture_dt,
                    snapshot_url=snapshot_url,
                    raw_snapshot_url=raw_snapshot_url,
                    extraction_status="UNSUPPORTED_MIME",
                    detected_mimetype="application/octet-stream",
                    extracted_title=None,
                    extracted_text="",
                    content_length_bytes=len(content_bytes),
                    content_sha256=content_sha256,
                    cdx_digest=request.digest,
                    is_truncated=False,
                    cache_status="MISS",
                    publisher=publisher,
                    applicable_licence="UNKNOWN",
                    retrieval_timestamp_utc=datetime.now(timezone.utc),
                    warnings=base_warnings + ["Null byte detected in initial 1024 bytes; binary payload masquerading as text rejected."]
                )

            try:
                extracted_title, extracted_text, is_truncated, extraction_warnings = extract_text_from_html(content_bytes)
                extraction_status = "SUCCESS"
            except Exception as he:
                extraction_status = "EXTRACTION_FAILED"
                extraction_warnings = [f"HTML text extraction failed: {he}"]

        now_utc = datetime.now(timezone.utc)
        all_warnings = base_warnings + extraction_warnings

        snapshot_response = WaybackSnapshotResponse(
            evidence_id=evidence_id,
            original_url=request.original_url,
            archive_timestamp=request.timestamp,
            capture_time_utc=capture_dt,
            snapshot_url=snapshot_url,
            raw_snapshot_url=raw_snapshot_url,
            extraction_status=extraction_status,
            detected_mimetype=detected_mimetype,
            extracted_title=extracted_title,
            extracted_text=extracted_text,
            content_length_bytes=len(content_bytes),
            content_sha256=content_sha256,
            cdx_digest=request.digest,
            is_truncated=is_truncated,
            cache_status="MISS",
            publisher=publisher,
            applicable_licence="UNKNOWN",
            retrieval_timestamp_utc=now_utc,
            warnings=all_warnings
        )

        # 4. Save to MongoDB Cache if successful or deterministic non-transient status
        if extraction_status in ("SUCCESS", "PAYLOAD_TOO_LARGE", "UNSUPPORTED_MIME"):
            await self.save_cached_response(
                request_fingerprint=cache_fingerprint,
                endpoint="https://web.archive.org/snapshot",
                sanitized_params={
                    "original_url": request.original_url,
                    "timestamp": request.timestamp,
                    "digest": request.digest or ""
                },
                http_status=status_code,
                response_hash=content_sha256,
                raw_json_data=snapshot_response.model_dump(mode="json"),
                provenance_dict={
                    "evidence_id": evidence_id,
                    "source_provider": self.provider_id,
                    "cache_status": "MISS",
                    "retrieval_timestamp_utc": now_utc.isoformat(),
                    "archive_timestamp": request.timestamp,
                    "content_sha256": content_sha256,
                    "cdx_digest": request.digest or ""
                },
                ttl_seconds=WAYBACK_SNAPSHOT_CACHE_TTL_SECONDS
            )

        return snapshot_response
