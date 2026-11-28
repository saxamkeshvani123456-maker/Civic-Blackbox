from enum import Enum
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field

class IncidentCategory(str, Enum):
    NATURAL_DISASTER_FLOODING = "NATURAL_DISASTER_FLOODING"
    ROAD_BRIDGE_DAMAGE = "ROAD_BRIDGE_DAMAGE"
    WATER_DRAINAGE_FAILURE = "WATER_DRAINAGE_FAILURE"
    ENVIRONMENTAL_POLLUTION = "ENVIRONMENTAL_POLLUTION"
    PUBLIC_INFRASTRUCTURE_FAILURE = "PUBLIC_INFRASTRUCTURE_FAILURE"
    PROJECT_DELAY = "PROJECT_DELAY"
    PUBLIC_SERVICE_ISSUE = "PUBLIC_SERVICE_ISSUE"

class SourceType(str, Enum):
    # Refined Forensic Evidence Taxonomy (Phase 8)
    DIRECT_SENSOR_MEASUREMENT = "DIRECT_SENSOR_MEASUREMENT"
    MODELLED_REANALYSIS = "MODELLED_REANALYSIS"
    MODELLED_HYDROLOGICAL_ESTIMATE = "MODELLED_HYDROLOGICAL_ESTIMATE"
    MAPPED_GEOSPATIAL_BASELINE = "MAPPED_GEOSPATIAL_BASELINE"
    PUBLIC_NEWS_REPORT = "PUBLIC_NEWS_REPORT"
    ARCHIVED_DOCUMENT = "ARCHIVED_DOCUMENT"
    CITIZEN_SUBMISSION = "CITIZEN_SUBMISSION"

    # Backwards-compatible aliases
    PHYSICAL_SENSOR = "PHYSICAL_SENSOR"
    OFFICIAL_GOVERNMENT_RECORD = "OFFICIAL_GOVERNMENT_RECORD"
    SENSOR_INSTRUMENT_DATA = "SENSOR_INSTRUMENT_DATA"
    PUBLIC_NEWS_MEDIA = "PUBLIC_NEWS_MEDIA"
    CITIZEN_OR_COMMUNITY_SUBMISSION = "CITIZEN_OR_COMMUNITY_SUBMISSION"
    ACADEMIC_OR_NGO_REPORT = "ACADEMIC_OR_NGO_REPORT"

class EpistemicClaimStatus(str, Enum):
    SOURCE_ATTRIBUTED = "SOURCE_ATTRIBUTED"
    CORROBORATED = "CORROBORATED"
    ALLEGATION_UNVERIFIED = "ALLEGATION_UNVERIFIED"
    CITIZEN_SUBMISSION_UNVERIFIED = "CITIZEN_SUBMISSION_UNVERIFIED"
    CONFLICTING = "CONFLICTING"
    NOT_FOUND_IN_SEARCHED_SOURCES = "NOT_FOUND_IN_SEARCHED_SOURCES"
    INSUFFICIENT_RELEVANT_EVIDENCE = "INSUFFICIENT_RELEVANT_EVIDENCE"
    NOT_ASSESSABLE = "NOT_ASSESSABLE"

class IncidentCreateRequest(BaseModel):
    query: str = Field(..., min_length=5, description="Natural language civic incident inquiry")
    location_hint: Optional[str] = Field(None, description="Optional city, region, or landmark hint")
    start_date: Optional[str] = Field(None, description="ISO-format start date (YYYY-MM-DD)")
    end_date: Optional[str] = Field(None, description="ISO-format end date (YYYY-MM-DD)")

class IncidentSummary(BaseModel):
    incident_id: str
    query: str
    category: IncidentCategory
    status: str
    created_at_utc: datetime
    location_name: Optional[str] = None
    coordinates: Optional[List[float]] = None

class EvidenceRecord(BaseModel):
    evidence_id: str
    incident_id: str
    source_url: str
    source_type: SourceType
    publisher_name: str
    specific_license: str
    attribution_text: str
    retrieval_timestamp_utc: datetime
    sha256_content_hash: str
    http_status_code: int
    cache_status: str  # "HIT" or "MISS"
    raw_snippet: str

class Claim(BaseModel):
    claim_id: str
    incident_id: str
    statement: str
    verbatim_quote: str
    source_type: SourceType
    claim_status: EpistemicClaimStatus
    primary_evidence_id: str
    corroborating_evidence_ids: List[str] = Field(default_factory=list)
    conflicting_evidence_ids: List[str] = Field(default_factory=list)
    methodology_notes: Optional[Dict[str, Any]] = None

class DataGap(BaseModel):
    gap_id: str
    incident_id: str
    missing_information: str
    responsible_authority: Optional[str] = None
    search_channels_attempted: List[str]
    epistemic_status: str = EpistemicClaimStatus.NOT_FOUND_IN_SEARCHED_SOURCES.value
    notes: Optional[str] = None
