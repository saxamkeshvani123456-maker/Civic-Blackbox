import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Union
from pydantic import BaseModel, Field, HttpUrl
from app.schemas.incident import SourceType

class EvidenceProvenance(BaseModel):
    """
    Reusable Evidence Provenance Model.
    Tracks complete audit trail, data integrity, and provenance
    for every piece of evidence retrieved from external APIs or official records.
    """
    evidence_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique UUID record identifier, distinct from request fingerprint and response hash"
    )
    incident_id: Optional[str] = Field(
        default=None,
        description="Optional incident ID associating evidence with an investigation"
    )
    source_provider: str = Field(
        ...,
        description="Identifier of data provider service (e.g., 'open-meteo')"
    )
    source_type: SourceType = Field(
        ...,
        description="Origin classification of data (e.g., SENSOR_INSTRUMENT_DATA, OFFICIAL_GOVERNMENT_RECORD)"
    )
    original_source_url: str = Field(
        ...,
        description="Exact public endpoint URL queried (without sensitive credentials)"
    )
    sanitized_request_parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Sanitized parameters used for request (credentials stripped)"
    )
    publisher: str = Field(
        ...,
        description="Publishing authority or organization"
    )
    applicable_licence: str = Field(
        default="UNKNOWN_OR_UNAVAILABLE",
        description="Applicable license (e.g., 'CC BY 4.0', 'ODbL'). Allows unknown or unavailable values."
    )
    attribution_text: str = Field(
        ...,
        description="Mandatory citation/attribution notice required by provider license"
    )
    retrieval_timestamp_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Exact UTC timestamp when this record was retrieved from API or cache"
    )
    event_timestamp_utc: Optional[datetime] = Field(
        default=None,
        description="Original event, observation, or publication timestamp, distinct from retrieval timestamp"
    )
    http_status: int = Field(
        ...,
        description="HTTP response status code returned by server (e.g., 200)"
    )
    request_fingerprint: str = Field(
        ...,
        description="SHA-256 hash of canonical endpoint and canonical sanitized parameters"
    )
    response_sha256_hash: str = Field(
        ...,
        description="SHA-256 hash of raw response content for integrity verification (not a tamper-proof guarantee)"
    )
    cache_status: str = Field(
        ...,
        description="Indicates whether record was freshly retrieved ('MISS') or served from cache ('HIT')"
    )
    raw_payload_reference: Optional[str] = Field(
        default=None,
        description="Reference or storage pointer to raw response"
    )
    normalized_data: Union[Dict[str, Any], List[Any], str, int, float, bool, None] = Field(
        default=None,
        description="Parsed and normalized data payload (can be object, array, or primitive JSON value)"
    )
    validation_status: str = Field(
        default="VALIDATED",
        description="Status of data validation (e.g., 'VALIDATED', 'UNVALIDATED', 'SUSPECT')"
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Methodological, physical, or scientific caveats and warnings"
    )
