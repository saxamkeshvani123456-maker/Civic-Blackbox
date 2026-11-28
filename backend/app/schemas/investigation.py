import hashlib
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any, Tuple
from pydantic import BaseModel, Field
from app.schemas.incident import IncidentCategory, SourceType, EpistemicClaimStatus, DataGap


class InvestigationStatus(str, Enum):
    PENDING = "PENDING"
    PLANNING = "PLANNING"
    COLLECTING_EVIDENCE = "COLLECTING_EVIDENCE"
    ANALYZING_CLAIMS = "ANALYZING_CLAIMS"
    IDENTIFYING_GAPS = "IDENTIFYING_GAPS"
    GENERATING_REPORT = "GENERATING_REPORT"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class InvestigationStepType(str, Enum):
    QUERY_PARSING = "QUERY_PARSING"
    CONNECTOR_SELECTION = "CONNECTOR_SELECTION"
    CONNECTOR_QUERY = "CONNECTOR_QUERY"
    EVIDENCE_INGESTION = "EVIDENCE_INGESTION"
    RAG_RETRIEVAL = "RAG_RETRIEVAL"
    CLAIM_EXTRACTION = "CLAIM_EXTRACTION"
    CONTRADICTION_DETECTION = "CONTRADICTION_DETECTION"
    GAP_IDENTIFICATION = "GAP_IDENTIFICATION"
    FOLLOW_UP_QUERY = "FOLLOW_UP_QUERY"
    REPORT_SYNTHESIS = "REPORT_SYNTHESIS"


class ClaimType(str, Enum):
    # Distinct Epistemic Taxonomy Classifications (Phase 9.2)
    DIRECT_SENSOR_MEASUREMENT = "DIRECT_SENSOR_MEASUREMENT"
    MODELLED_REANALYSIS = "MODELLED_REANALYSIS"
    MODELLED_HYDROLOGICAL_ESTIMATE = "MODELLED_HYDROLOGICAL_ESTIMATE"
    MAPPED_GEOSPATIAL_BASELINE = "MAPPED_GEOSPATIAL_BASELINE"
    REPORTED_MEDIA_ASSERTION = "REPORTED_MEDIA_ASSERTION"
    ARCHIVED_DOCUMENT = "ARCHIVED_DOCUMENT"
    CITIZEN_SUBMISSION = "CITIZEN_SUBMISSION"
    HYPOTHESIS = "HYPOTHESIS"
    UNKNOWN = "UNKNOWN"

    # Backwards-compatible aliases
    OBSERVATION = "OBSERVATION"          # Empirical sensor/physical measurements
    REPORTED_CLAIM = "REPORTED_CLAIM"    # Published news media assertions
    ALLEGATION = "ALLEGATION"            # Accusations of fault/negligence/corruption


class ConnectorOutcome(str, Enum):
    LIVE_SUCCESS = "LIVE_SUCCESS"        # Genuine live upstream response (Cache: MISS)
    CACHE_HIT = "CACHE_HIT"              # Unexpired fresh cached record (Cache: HIT)
    FALLBACK_CACHE = "FALLBACK_CACHE"    # Offline fallback cached record used due to upstream error/downtime
    FAILED = "FAILED"                    # Provider query failed (e.g. rate limit, network timeout)
    NOT_SELECTED = "NOT_SELECTED"        # Not selected based on inquiry scope/intent


class ConnectorAuditEntry(BaseModel):
    provider: str
    outcome: ConnectorOutcome
    http_status: Optional[int] = None
    retrieval_timestamp_utc: Optional[datetime] = None
    is_cached: bool = False
    error_message: Optional[str] = None
    notes: str = ""
    evidence_id: Optional[str] = None
    source_url: Optional[str] = None


class InvestigationStep(BaseModel):
    step_number: int
    step_type: InvestigationStepType
    tool_or_provider: Optional[str] = None
    status: str = "SUCCESS"  # SUCCESS, FAILED, SKIPPED, RUNNING
    description: str
    details: Dict[str, Any] = Field(default_factory=dict)
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    duration_ms: Optional[float] = None


class InvestigationPlan(BaseModel):
    inquiry: str
    category: IncidentCategory
    location_name: Optional[str] = None
    coordinates: Optional[Dict[str, float]] = None  # {"latitude": ..., "longitude": ...}
    bounding_box: Optional[Dict[str, float]] = None  # {"south": ..., "west": ..., "north": ..., "east": ...}
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    selected_tools: List[str]
    selection_reasoning: str
    target_questions: List[str] = Field(default_factory=list)
    user_entered_location: Optional[str] = None
    resolved_place_name: Optional[str] = None
    resolved_admin_area: Optional[str] = None
    geographic_feature_type: Optional[str] = None
    requested_coordinates: Optional[Dict[str, float]] = None
    resolved_coordinates: Optional[Dict[str, float]] = None
    geocoding_provider: Optional[str] = None
    resolution_confidence: Optional[float] = None
    geographic_match_status: Optional[str] = None


class AnalyzedClaim(BaseModel):
    claim_id: str
    statement: str
    verbatim_quote: str
    claim_type: ClaimType
    claim_status: EpistemicClaimStatus
    source_provider: str
    source_url: str
    primary_evidence_id: str
    corroborating_evidence_ids: List[str] = Field(default_factory=list)
    conflicting_evidence_ids: List[str] = Field(default_factory=list)
    contradiction_notes: Optional[str] = None
    confidence_explanation: str
    evidence_grounding_verified: bool = False


class TimelineEvent(BaseModel):
    timestamp_utc: Optional[datetime] = None
    date_str: str
    event_description: str
    event_type: str  # WEATHER_OBSERVATION, STREAMFLOW_OBSERVATION, MAPPED_INFRASTRUCTURE, NEWS_REPORT, HISTORICAL_CAPTURE
    evidence_id: str
    source_provider: str
    source_url: str


class GeographicFinding(BaseModel):
    location_name: Optional[str] = None
    coordinates: Optional[Dict[str, float]] = None
    bounding_box: Optional[Dict[str, float]] = None
    mapped_features_count: int = 0
    feature_types_observed: List[str] = Field(default_factory=list)
    drainage_or_flood_context: Optional[str] = None
    is_truncated: bool = False
    retrieval_limit: int = 30
    category_breakdown: Dict[str, int] = Field(default_factory=dict)
    drainage_infrastructure_verified: bool = False
    user_entered_location: Optional[str] = None
    resolved_place_name: Optional[str] = None
    resolved_admin_area: Optional[str] = None
    geographic_feature_type: Optional[str] = None
    requested_coordinates: Optional[Dict[str, float]] = None
    resolved_coordinates: Optional[Dict[str, float]] = None
    geocoding_provider: Optional[str] = None
    resolution_confidence: Optional[float] = None
    geographic_match_status: Optional[str] = None
    spatial_evidence_audits: Dict[str, Any] = Field(default_factory=dict)
    category_query_audits: Dict[str, Any] = Field(default_factory=dict)


class InvestigationReport(BaseModel):
    investigation_id: str
    query: str
    category: IncidentCategory
    executive_summary: str
    methodology: str
    timeline: List[TimelineEvent] = Field(default_factory=list)
    supporting_evidence: List[Dict[str, Any]] = Field(default_factory=list)
    conflicting_information: List[Dict[str, Any]] = Field(default_factory=list)
    contradiction_status: str = "INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES"
    contradiction_summary: str = "INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES: No suitable independent media evidence was discovered to perform cross-source contradiction cross-examination. Under Civic Black Box epistemic standards, an empty search result or absence of independent reporting must not be interpreted as proof that sources agree."
    geographic_findings: GeographicFinding
    missing_information: List[DataGap] = Field(default_factory=list)
    claims_analysis: List[AnalyzedClaim] = Field(default_factory=list)
    source_citations: List[Dict[str, Any]] = Field(default_factory=list)
    limitations_and_warnings: List[str] = Field(default_factory=list)
    connector_audits: Dict[str, ConnectorAuditEntry] = Field(default_factory=dict)
    coverage_status: str = "PARTIAL_COVERAGE"
    is_fully_live: bool = False
    rag_status: str = "UNCONFIGURED"
    synthesis_mode: str = "DETERMINISTIC_GROUNDED_SYNTHESIS"
    reasoning_model: Optional[str] = "gemini-3.8-flash"
    embedding_model: Optional[str] = "gemini-embedding-2"
    created_at_utc: datetime
    completed_at_utc: Optional[datetime] = None
    duration_seconds: float = 0.0


class InvestigationStartRequest(BaseModel):
    query: str = Field(..., min_length=5, description="Natural language civic incident inquiry")
    location_hint: Optional[str] = Field(None, description="Optional city, region, or landmark hint")
    start_date: Optional[str] = Field(None, description="ISO-format start date (YYYY-MM-DD)")
    end_date: Optional[str] = Field(None, description="ISO-format end date (YYYY-MM-DD)")
    category_override: Optional[IncidentCategory] = Field(None, description="Explicit incident category override")
    max_steps: int = Field(default=5, ge=1, le=10, description="Maximum execution step budget")


class InvestigationProgressEvent(BaseModel):
    investigation_id: str
    status: InvestigationStatus
    step: Optional[InvestigationStep] = None
    message: str
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class InvestigationResponse(BaseModel):
    investigation_id: str
    query: str
    status: InvestigationStatus
    category: IncidentCategory
    plan: Optional[InvestigationPlan] = None
    steps: List[InvestigationStep] = Field(default_factory=list)
    evidence_ids: List[str] = Field(default_factory=list)
    report: Optional[InvestigationReport] = None
    created_at_utc: datetime
    updated_at_utc: datetime
