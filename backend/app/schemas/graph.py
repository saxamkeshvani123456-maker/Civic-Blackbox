from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class EntityType(str, Enum):
    INVESTIGATION = "INVESTIGATION"
    INCIDENT = "INCIDENT"
    CLAIM = "CLAIM"
    OBSERVATION = "OBSERVATION"
    EVIDENCE_DOCUMENT = "EVIDENCE_DOCUMENT"
    SOURCE_PROVIDER = "SOURCE_PROVIDER"
    LOCATION = "LOCATION"
    EVENT = "EVENT"
    PUBLIC_AUTHORITY = "PUBLIC_AUTHORITY"


class RelationshipType(str, Enum):
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    REPORTED_BY = "REPORTED_BY"
    DERIVED_FROM = "DERIVED_FROM"
    LOCATED_AT = "LOCATED_AT"
    OCCURRED_DURING = "OCCURRED_DURING"
    RELATED_TO = "RELATED_TO"


class TemporalPrecision(str, Enum):
    EXACT = "EXACT"
    RANGE = "RANGE"
    UNKNOWN = "UNKNOWN"


class GraphNode(BaseModel):
    id: str
    label: str
    entity_type: EntityType
    properties: Dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: RelationshipType
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    source_provenance: Optional[str] = None
    confidence: Optional[str] = None
    verification_status: Optional[str] = None
    created_at_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    properties: Dict[str, Any] = Field(default_factory=dict)


class GraphAnalysis(BaseModel):
    total_nodes: int
    total_edges: int
    connected_clusters_count: int
    claims_supported_count: int
    claims_conflicting_count: int
    isolated_evidence_count: int
    source_coverage: Dict[str, int] = Field(default_factory=dict)
    information_gaps_count: int
    clusters: List[List[str]] = Field(default_factory=list)
    epistemic_disclaimer: str = (
        "Graph connectivity, degree centrality, or clustering metrics reflect documentation "
        "topology and must never be interpreted as legal culpability, criminal guilt, or administrative negligence."
    )


class InvestigationGraphResponse(BaseModel):
    investigation_id: str
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    analysis: GraphAnalysis
    created_at_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TemporalEvent(BaseModel):
    event_id: str
    event_type: str
    date_str: str
    event_timestamp_utc: Optional[datetime] = None
    retrieval_timestamp_utc: Optional[datetime] = None
    publication_timestamp_utc: Optional[datetime] = None
    precision: TemporalPrecision
    time_span_start: Optional[datetime] = None
    time_span_end: Optional[datetime] = None
    evidence_id: str
    source_provider: str
    source_url: str
    description: str
    temporal_relation: str = "SEQUENTIAL"  # SEQUENTIAL, OVERLAPPING, RETROSPECTIVE_DISCOVERY
    timestamp_notes: Optional[str] = None


class TemporalConflict(BaseModel):
    event_id_a: str
    event_id_b: str
    conflict_description: str
    sources: List[str]


class TemporalAnalysisResponse(BaseModel):
    investigation_id: str
    events: List[TemporalEvent]
    total_events: int
    exact_timestamp_count: int
    range_timestamp_count: int
    unknown_timestamp_count: int
    overlapping_events_count: int
    date_conflicts: List[TemporalConflict] = Field(default_factory=list)
    earliest_event_utc: Optional[datetime] = None
    latest_event_utc: Optional[datetime] = None
    analysis_notes: str
