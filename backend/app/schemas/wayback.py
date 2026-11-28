import hashlib
import re
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator
from app.core.ssrf import SSRFValidator, SSRFSecurityViolation
from app.schemas.evidence import EvidenceProvenance

class WaybackMatchType(str, Enum):
    EXACT = "exact"
    PREFIX = "prefix"
    HOST = "host"
    DOMAIN = "domain"

def generate_capture_evidence_id(original_url: str, timestamp: str, digest: str) -> str:
    """
    Generates a deterministic capture evidence ID derived from
    original URL, 14-digit capture timestamp, and CDX digest.
    """
    raw_key = f"{original_url.strip()}|{timestamp.strip()}|{digest.strip()}"
    return f"cdx-{hashlib.sha256(raw_key.encode('utf-8')).hexdigest()[:16]}"

class WaybackCDXQuery(BaseModel):
    """
    Validated query parameters for Internet Archive Wayback CDX API.
    Enforces SSRF prevention, flexible search timestamps, parameter boundaries,
    and CDX match types.
    """
    url: str = Field(
        ...,
        description="Public URL or domain to search (e.g. 'https://delhi.gov.in' or 'example.com')"
    )
    match_type: WaybackMatchType = Field(
        default=WaybackMatchType.EXACT,
        description="Search scope: exact (single URL), prefix (path prefix), host (entire host), domain (domain and subdomains)"
    )
    from_timestamp: Optional[str] = Field(
        default=None,
        description="Earliest capture boundary. Flexible 1 to 14 digits (YYYY, YYYYMM, YYYYMMDD, YYYYMMDDhhmmss)"
    )
    to_timestamp: Optional[str] = Field(
        default=None,
        description="Latest capture boundary. Flexible 1 to 14 digits (YYYY, YYYYMM, YYYYMMDD, YYYYMMDDhhmmss)"
    )
    filter_rules: Optional[List[str]] = Field(
        default_factory=list,
        description="CDX filter expressions, e.g. ['statuscode:200', 'mimetype:text/html']"
    )
    collapse: Optional[str] = Field(
        default=None,
        description="Field collapsing expression, e.g. 'timestamp:8' (one capture per day) or 'digest'"
    )
    limit: int = Field(
        default=50,
        ge=1,
        le=500,
        description="Maximum number of capture records to retrieve (1 to 500)"
    )
    fl: Optional[List[str]] = Field(
        default=None,
        description="Optional list of specific field names to return from CDX server"
    )

    @field_validator("url")
    def validate_url(cls, v: str) -> str:
        # Enforces comprehensive SSRF policy and returns normalized URL / punycode hostname
        return SSRFValidator.validate_and_normalize(v)

    @field_validator("from_timestamp", "to_timestamp")
    def validate_timestamp_format(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        if not re.match(r"^\d{1,14}$", v):
            raise ValueError(f"Timestamp must be between 1 and 14 numeric digits: '{v}'")
        return v

    @field_validator("filter_rules")
    def validate_filter_rules(cls, v: Optional[List[str]]) -> List[str]:
        if not v:
            return []
        if len(v) > 10:
            raise ValueError("A maximum of 10 CDX filter rules is permitted per query")
        cleaned = []
        for rule in v:
            r = rule.strip()
            if not r or len(r) > 100:
                raise ValueError("Filter rule must be non-empty and under 100 characters")
            if any(c in r for c in "\r\n\t\0"):
                raise ValueError("Filter rule contains illegal control characters")
            cleaned.append(r)
        return cleaned

    @field_validator("collapse")
    def validate_collapse(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        if not re.match(r"^[a-zA-Z0-9_\-:]+$", v) or len(v) > 50:
            raise ValueError(f"Invalid CDX collapse parameter: '{v}'")
        return v

    @model_validator(mode="after")
    def validate_date_ordering(self) -> "WaybackCDXQuery":
        if self.from_timestamp and self.to_timestamp:
            padded_from = self.from_timestamp.ljust(14, "0")
            padded_to = self.to_timestamp.ljust(14, "9")
            if padded_from > padded_to:
                raise ValueError(
                    f"from_timestamp ({self.from_timestamp}) must precede or equal to_timestamp ({self.to_timestamp})"
                )
        return self


class WaybackCaptureRecord(BaseModel):
    """
    Standardized, verifiable capture record returned from the Wayback CDX Server.
    Includes deterministic evidence IDs, calendar-validated capture timestamps,
    and distinct URLs for interactive viewer vs. raw payload.
    """
    evidence_id: str = Field(
        ...,
        description="Deterministic capture evidence ID derived from original URL, timestamp, and digest"
    )
    original_url: str = Field(..., description="Original crawled website URL")
    timestamp: str = Field(..., description="Exact 14-digit capture timestamp (YYYYMMDDhhmmss)")
    capture_time_utc: datetime = Field(..., description="Parsed and calendar-validated UTC capture datetime")
    mimetype: str = Field(..., description="MIME type of document recorded in CDX index")
    origin_statuscode: str = Field(..., description="HTTP status code returned by origin server at capture time")
    digest: str = Field(..., description="SHA-1/Base32 digest of WARC payload")
    length: str = Field(..., description="Compressed WARC record length in bytes")
    snapshot_url: str = Field(..., description="Interactive viewer URL on web.archive.org")
    raw_snapshot_url: str = Field(..., description="Direct raw document URL using the 'id_' raw flag")
    urlkey: str = Field(..., description="Canonical SURT/URL key assigned by Wayback index")
    archive_provider: str = Field(
        default="Internet Archive Wayback Machine",
        description="Archival service provider name"
    )


class WaybackSearchResponse(BaseModel):
    """
    Comprehensive structured response for a Wayback CDX historical search.
    Provides complete search-level provenance, typed capture records,
    truncation flags, and epistemic warnings.
    """
    search_provenance: EvidenceProvenance = Field(
        ...,
        description="Search-level provenance audit record for the CDX query"
    )
    query_url: str = Field(..., description="Sanitized and normalized query URL")
    match_type: str = Field(..., description="CDX matching mode applied")
    captures: List[WaybackCaptureRecord] = Field(
        default_factory=list,
        description="List of verified capture records discovered"
    )
    returned_capture_count: int = Field(..., description="Number of capture records returned")
    result_limit: int = Field(..., description="Configured maximum limit for this query")
    results_truncated: bool = Field(
        ...,
        description="True if results reached or exceeded query limit, indicating possible truncation"
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Epistemic, provenance, and completeness warnings"
    )


class WaybackSnapshotRequest(BaseModel):
    """
    Request model for retrieving and extracting text from an archived Wayback snapshot.
    Accepts capture metadata (either from a previous CDX query or directly specified).
    """
    original_url: str = Field(..., description="Original URL of the captured web resource")
    timestamp: str = Field(..., pattern=r"^\d{14}$", description="14-digit capture timestamp (YYYYMMDDhhmmss)")
    digest: Optional[str] = Field(None, description="WARC payload digest from CDX (for caching and evidence ID)")
    expected_mimetype: Optional[str] = Field(None, description="Expected MIME type from CDX index (e.g. 'text/html', 'application/pdf')")
    max_bytes: Optional[int] = Field(None, ge=1024, le=20*1024*1024, description="Optional override for maximum download size")

    @field_validator("original_url")
    def validate_url(cls, v: str) -> str:
        return SSRFValidator.validate_and_normalize(v)

    @field_validator("timestamp")
    def validate_timestamp_calendar(cls, v: str) -> str:
        v = v.strip()
        if len(v) != 14 or not v.isdigit():
            raise ValueError(f"Timestamp must be exactly 14 numeric digits: '{v}'")
        try:
            datetime.strptime(v, "%Y%m%d%H%M%S")
        except ValueError as e:
            raise ValueError(f"Invalid calendar datetime in timestamp '{v}': {e}")
        return v


class WaybackSnapshotResponse(BaseModel):
    """
    Structured response for an archived snapshot extraction.
    Preserves exact capture provenance, detected MIME type, content SHA-256,
    extracted title, readable text, and truncation indicators.
    """
    evidence_id: str = Field(..., description="Deterministic capture evidence ID")
    original_url: str = Field(..., description="Original crawled website URL")
    archive_timestamp: str = Field(..., description="14-digit capture timestamp")
    capture_time_utc: datetime = Field(..., description="Parsed UTC capture timestamp")
    snapshot_url: str = Field(..., description="Interactive viewer URL on web.archive.org")
    raw_snapshot_url: str = Field(..., description="Direct raw payload URL using id_ flag")
    extraction_status: Literal["SUCCESS", "PAYLOAD_TOO_LARGE", "UNSUPPORTED_MIME", "EXTRACTION_FAILED", "ACCESS_FAILED"] = Field(
        ..., description="Result status of document retrieval and extraction"
    )
    detected_mimetype: str = Field(..., description="Actual Content-Type detected from response bytes / headers")
    extracted_title: Optional[str] = Field(None, description="Extracted HTML title or PDF document title")
    extracted_text: str = Field(default="", description="Bounded extracted readable text (max 50,000 chars)")
    content_length_bytes: int = Field(default=0, description="Actual downloaded payload size in bytes")
    content_sha256: str = Field(..., description="Cryptographic SHA-256 hash of downloaded raw content bytes")
    cdx_digest: Optional[str] = Field(None, description="WARC record digest recorded in CDX index (distinct from content_sha256)")
    is_truncated: bool = Field(default=False, description="True if extracted text exceeded the 50,000 character ceiling")
    cache_status: str = Field(..., description="Indicates whether snapshot was retrieved live ('MISS') or from cache ('HIT')")
    source_attribution: str = Field(
        default="Data from the Internet Archive Wayback Machine (https://web.archive.org/)",
        description="Mandatory citation notice"
    )
    publisher: str = Field(default="UNKNOWN", description="Original publisher or domain authority")
    applicable_licence: str = Field(default="UNKNOWN", description="Original content licence if established")
    retrieval_timestamp_utc: datetime = Field(..., description="UTC timestamp when snapshot was fetched or retrieved from cache")
    warnings: List[str] = Field(default_factory=list, description="Epistemic and extraction caveats")

