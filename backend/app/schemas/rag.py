from datetime import datetime
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field
from app.schemas.evidence import EvidenceProvenance

class IngestedEvidenceItem(BaseModel):
    """Status record for an ingested evidence item."""
    evidence_id: str
    source_provider: str
    point_id: str
    content_sha256: str
    status: Literal["INDEXED", "UPDATED", "SKIPPED_DUPLICATE"]

class IngestEvidenceRequest(BaseModel):
    """
    Request payload to ingest genuine evidence into persistent vector storage.
    Accepts single or multiple EvidenceProvenance objects.
    """
    evidence_records: List[EvidenceProvenance] = Field(
        ...,
        description="One or more verified EvidenceProvenance records from connectors or official documents"
    )

class IngestEvidenceResponse(BaseModel):
    """Summary of evidence ingestion operation."""
    status: str
    total_submitted: int
    indexed_count: int
    items: List[IngestedEvidenceItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

class RAGRetrieveRequest(BaseModel):
    """Request payload for semantic evidence retrieval."""
    query: str = Field(..., min_length=2, description="Natural language civic query or question to retrieve evidence for")
    limit: int = Field(default=5, ge=1, le=50, description="Maximum number of relevant evidence items to retrieve")
    score_threshold: float = Field(
        default=0.35,
        ge=0.0,
        le=1.0,
        description="Cosine similarity cutoff threshold (below this, matches are excluded)"
    )
    filter_provider: Optional[str] = Field(None, description="Optional filter by source provider (e.g. 'open-meteo', 'wayback-cdx')")
    filter_source_type: Optional[str] = Field(None, description="Optional filter by source type")
    filter_incident_id: Optional[str] = Field(None, description="Optional filter by incident UUID")
    filter_start_date: Optional[str] = Field(None, description="Optional ISO start date (YYYY-MM-DD) for temporal filtering")
    filter_end_date: Optional[str] = Field(None, description="Optional ISO end date (YYYY-MM-DD) for temporal filtering")
    filter_bbox: Optional[Dict[str, float]] = Field(None, description="Optional geographic bounding box filter {south, west, north, east}")

class RetrievedEvidenceItem(BaseModel):
    """Individual retrieved evidence record with similarity score and audit metadata."""
    evidence_id: str
    incident_id: Optional[str] = None
    source_provider: str
    source_type: str
    original_source_url: Optional[str] = None
    content_text: str
    similarity_score: float = Field(..., description="Cosine similarity score (0.0 to 1.0)")
    retrieval_timestamp_utc: str
    event_timestamp_utc: Optional[str] = None
    geographic_metadata: Dict[str, Any] = Field(default_factory=dict)
    publisher: str
    applicable_licence: str
    attribution_text: str
    content_sha256: str
    warnings: List[str] = Field(default_factory=list)

class RAGRetrieveResponse(BaseModel):
    """Complete semantic retrieval result with epistemic attribution."""
    query: str
    raw_matches_count: int = Field(default=0, description="Total raw vector matches returned by Qdrant prior to deduplication")
    unique_evidence_count: int = Field(default=0, description="Count of distinct canonical evidence records")
    duplicates_removed_count: int = Field(default=0, description="Count of duplicate vector hits removed")
    evidence_count: int = Field(default=0, description="Backwards-compatible alias for unique_evidence_count")
    evidence: List[RetrievedEvidenceItem] = Field(default_factory=list)
    epistemic_notice: str = Field(
        default="Retrieved evidence reflects archived observation records and reported data. Semantic similarity does not establish factual ground truth or legal verification of claims."
    )

class RAGQueryRequest(BaseModel):
    """Request payload for evidence-grounded question answering."""
    question: str = Field(..., min_length=3, description="Civic question to answer based strictly on verified evidence")
    limit: int = Field(default=5, ge=1, le=20, description="Maximum evidence items to retrieve for grounding")
    score_threshold: float = Field(default=0.35, ge=0.0, le=1.0)
    filter_incident_id: Optional[str] = None

class RAGQueryResponse(BaseModel):
    """Grounded question answering response with explicit evidence citations."""
    question: str
    answer: str
    evidence_found: bool
    synthesis_mode: Literal["GEMINI_LIVE_REASONING", "DETERMINISTIC_GROUNDED_FALLBACK"] = "DETERMINISTIC_GROUNDED_FALLBACK"
    model_identifier: str = "gemini-3.8-flash"
    raw_matches_count: int = Field(default=0, description="Total raw vector matches returned by Qdrant prior to deduplication")
    unique_evidence_count: int = Field(default=0, description="Count of distinct canonical evidence records")
    duplicates_removed_count: int = Field(default=0, description="Count of duplicate vector hits removed")
    evidence_count: int = Field(default=0, description="Backwards-compatible alias for unique_evidence_count")
    cited_evidence: List[RetrievedEvidenceItem] = Field(default_factory=list)
    epistemic_notice: str = Field(
        default="Generated explanations are strictly grounded in retrieved source documents. Citations reflect source availability, not absolute ground truth."
    )
