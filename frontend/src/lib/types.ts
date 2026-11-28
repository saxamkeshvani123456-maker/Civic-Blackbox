/**
 * CIVIC BLACK BOX — FRONTEND TYPE DEFINITIONS
 * Strictly synchronized with FastAPI Pydantic schemas.
 */

export type IncidentCategory =
  | "NATURAL_DISASTER_FLOODING"
  | "ROAD_BRIDGE_DAMAGE"
  | "WATER_DRAINAGE_FAILURE"
  | "ENVIRONMENTAL_POLLUTION"
  | "PUBLIC_INFRASTRUCTURE_FAILURE"
  | "PROJECT_DELAY"
  | "PUBLIC_SERVICE_ISSUE";

export type SourceType =
  | "DIRECT_SENSOR_MEASUREMENT"
  | "MODELLED_REANALYSIS"
  | "MODELLED_HYDROLOGICAL_ESTIMATE"
  | "MAPPED_GEOSPATIAL_BASELINE"
  | "PUBLIC_NEWS_REPORT"
  | "ARCHIVED_DOCUMENT"
  | "CITIZEN_SUBMISSION"
  | "OFFICIAL_GOVERNMENT_RECORD"
  | "SENSOR_INSTRUMENT_DATA"
  | "PUBLIC_NEWS_MEDIA"
  | "CITIZEN_OR_COMMUNITY_SUBMISSION"
  | "ACADEMIC_OR_NGO_REPORT";

export type EpistemicClaimStatus =
  | "SOURCE_ATTRIBUTED"
  | "CORROBORATED"
  | "ALLEGATION_UNVERIFIED"
  | "CITIZEN_SUBMISSION_UNVERIFIED"
  | "CONFLICTING"
  | "NOT_FOUND_IN_SEARCHED_SOURCES"
  | "INSUFFICIENT_RELEVANT_EVIDENCE"
  | "NOT_ASSESSABLE";

export type ClaimType =
  | "DIRECT_SENSOR_MEASUREMENT"
  | "MODELLED_REANALYSIS"
  | "MODELLED_HYDROLOGICAL_ESTIMATE"
  | "MAPPED_GEOSPATIAL_BASELINE"
  | "REPORTED_MEDIA_ASSERTION"
  | "ARCHIVED_DOCUMENT"
  | "CITIZEN_SUBMISSION"
  | "HYPOTHESIS"
  | "UNKNOWN"
  | "OBSERVATION"
  | "REPORTED_CLAIM"
  | "ALLEGATION";

export type InvestigationStatus =
  | "PENDING"
  | "PLANNING"
  | "COLLECTING_EVIDENCE"
  | "ANALYZING_CLAIMS"
  | "IDENTIFYING_GAPS"
  | "GENERATING_REPORT"
  | "COMPLETED"
  | "FAILED";

export type InvestigationStepType =
  | "QUERY_PARSING"
  | "CONNECTOR_SELECTION"
  | "CONNECTOR_QUERY"
  | "EVIDENCE_INGESTION"
  | "RAG_RETRIEVAL"
  | "CLAIM_EXTRACTION"
  | "CONTRADICTION_DETECTION"
  | "GAP_IDENTIFICATION"
  | "FOLLOW_UP_QUERY"
  | "REPORT_SYNTHESIS";

export interface InvestigationStep {
  step_number: number;
  step_type: InvestigationStepType;
  tool_or_provider?: string | null;
  status: "SUCCESS" | "FAILED" | "SKIPPED" | "RUNNING";
  description: string;
  details?: Record<string, unknown>;
  timestamp_utc: string;
  duration_ms?: number | null;
}

export interface InvestigationPlan {
  inquiry: string;
  category: IncidentCategory;
  location_name?: string | null;
  coordinates?: { latitude: number; longitude: number } | null;
  bounding_box?: { south: number; west: number; north: number; east: number } | null;
  start_date?: string | null;
  end_date?: string | null;
  selected_tools: string[];
  selection_reasoning: string;
  target_questions: string[];
}

export interface AnalyzedClaim {
  claim_id: string;
  statement: string;
  verbatim_quote: string;
  claim_type: ClaimType;
  claim_status: EpistemicClaimStatus;
  source_provider: string;
  source_url: string;
  primary_evidence_id: string;
  corroborating_evidence_ids: string[];
  conflicting_evidence_ids: string[];
  contradiction_notes?: string | null;
  confidence_explanation: string;
  evidence_grounding_verified: boolean;
}

export interface TimelineEvent {
  timestamp_utc?: string | null;
  date_str: string;
  event_description: string;
  event_type: string;
  evidence_id: string;
  source_provider: string;
  source_url: string;
}

export interface GeographicFinding {
  location_name?: string | null;
  coordinates?: { latitude: number; longitude: number } | null;
  bounding_box?: { south: number; west: number; north: number; east: number } | null;
  mapped_features_count: number;
  feature_types_observed: string[];
  drainage_or_flood_context?: string | null;
  is_truncated?: boolean;
  retrieval_limit?: number;
  category_breakdown?: Record<string, number>;
  drainage_infrastructure_verified?: boolean;
  user_entered_location?: string | null;
  resolved_place_name?: string | null;
  resolved_admin_area?: string | null;
  geographic_feature_type?: string | null;
  requested_coordinates?: { latitude: number; longitude: number } | null;
  resolved_coordinates?: { latitude: number; longitude: number } | null;
  geocoding_provider?: string | null;
  resolution_confidence?: number | null;
  geographic_match_status?: string | null;
  spatial_evidence_audits?: Record<string, any>;
  category_query_audits?: Record<string, any>;
}

export interface DataGap {
  gap_id: string;
  incident_id: string;
  missing_information: string;
  responsible_authority?: string | null;
  search_channels_attempted: string[];
  epistemic_status: string;
  notes?: string | null;
}

export interface SourceCitation {
  provider: string;
  evidence_id: string;
  url: string;
  retrieved_at_utc?: string | null;
  cache_status?: string | null;
  sha256_hash?: string | null;
  specific_license?: string | null;
}

export interface SupportingEvidenceItem {
  evidence_id: string;
  provider: string;
  source_url: string;
  retrieval_timestamp_utc?: string | null;
  event_timestamp_utc?: string | null;
  cache_status?: string | null;
  sha256_hash?: string | null;
  specific_license?: string | null;
  attribution_text?: string | null;
  warnings?: string[];
  summary?: string | null;
  normalized_data?: Record<string, unknown> | null;
  spatial_audit?: Record<string, any> | null;
}

export type ConnectorOutcome =
  | "LIVE_SUCCESS"
  | "CACHE_HIT"
  | "FALLBACK_CACHE"
  | "FAILED"
  | "NOT_SELECTED";

export interface ConnectorAuditEntry {
  provider: string;
  outcome: ConnectorOutcome;
  http_status?: number | null;
  retrieval_timestamp_utc?: string | null;
  is_cached: boolean;
  error_message?: string | null;
  notes?: string;
  evidence_id?: string | null;
  source_url?: string | null;
}

export interface InvestigationReport {
  investigation_id: string;
  query: string;
  category: IncidentCategory;
  executive_summary: string;
  methodology: string;
  timeline: TimelineEvent[];
  supporting_evidence: SupportingEvidenceItem[];
  conflicting_information: Array<{
    claim_statement?: string;
    conflicting_statement?: string;
    tension_description: string;
    claim_id?: string;
    conflicting_evidence_id?: string;
  }>;
  contradiction_status?: string;
  contradiction_summary?: string;
  geographic_findings: GeographicFinding;
  missing_information: DataGap[];
  claims_analysis: AnalyzedClaim[];
  source_citations: SourceCitation[];
  limitations_and_warnings: string[];
  connector_audits?: Record<string, ConnectorAuditEntry>;
  coverage_status?: string;
  is_fully_live?: boolean;
  rag_status?: string;
  synthesis_mode?: string;
  reasoning_model?: string;
  embedding_model?: string;
  created_at_utc: string;
  completed_at_utc?: string | null;
  duration_seconds: number;
}

export interface InvestigationStartRequest {
  query: string;
  location_hint?: string;
  start_date?: string;
  end_date?: string;
  category_override?: IncidentCategory;
  max_steps?: number;
}

export interface InvestigationProgressEvent {
  investigation_id: string;
  status: InvestigationStatus;
  step?: InvestigationStep | null;
  message: string;
  timestamp_utc: string;
}

export interface InvestigationResponse {
  investigation_id: string;
  query: string;
  status: InvestigationStatus;
  category: IncidentCategory;
  plan?: InvestigationPlan | null;
  steps: InvestigationStep[];
  evidence_ids: string[];
  report?: InvestigationReport | null;
  created_at_utc: string;
  updated_at_utc: string;
}

export interface ComponentStatus {
  connected: boolean;
  status: string;
  details: Record<string, unknown>;
}

export interface HealthData {
  status: "healthy" | "degraded";
  app_name: string;
  version: string;
  environment: string;
  timestamp_utc: string;
  components: {
    mongodb: ComponentStatus;
    qdrant: ComponentStatus;
    gemini?: ComponentStatus;
  };
}

// ==========================================
// Knowledge Graph & Temporal Intelligence Types
// ==========================================

export type EntityType =
  | "INVESTIGATION"
  | "INCIDENT"
  | "CLAIM"
  | "OBSERVATION"
  | "EVIDENCE_DOCUMENT"
  | "SOURCE_PROVIDER"
  | "LOCATION"
  | "EVENT"
  | "PUBLIC_AUTHORITY";

export type RelationshipType =
  | "SUPPORTS"
  | "CONTRADICTS"
  | "REPORTED_BY"
  | "DERIVED_FROM"
  | "LOCATED_AT"
  | "OCCURRED_DURING"
  | "RELATED_TO";

export type TemporalPrecision = "EXACT" | "RANGE" | "UNKNOWN";

export interface GraphNode {
  id: string;
  label: string;
  entity_type: EntityType;
  properties: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship_type: RelationshipType;
  supporting_evidence_ids: string[];
  source_provenance?: string | null;
  confidence?: string | null;
  verification_status?: string | null;
  created_at_utc: string;
  properties: Record<string, unknown>;
}

export interface GraphAnalysis {
  total_nodes: int_number;
  total_edges: int_number;
  connected_clusters_count: int_number;
  claims_supported_count: int_number;
  claims_conflicting_count: int_number;
  isolated_evidence_count: int_number;
  source_coverage: Record<string, number>;
  information_gaps_count: int_number;
  clusters: string[][];
  epistemic_disclaimer: string;
}

// helper alias
type int_number = number;

export interface InvestigationGraphResponse {
  investigation_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  analysis: GraphAnalysis;
  created_at_utc: string;
}

export interface TemporalEvent {
  event_id: string;
  event_type: string;
  date_str: string;
  event_timestamp_utc?: string | null;
  retrieval_timestamp_utc?: string | null;
  publication_timestamp_utc?: string | null;
  precision: TemporalPrecision;
  time_span_start?: string | null;
  time_span_end?: string | null;
  evidence_id: string;
  source_provider: string;
  source_url: string;
  description: string;
  temporal_relation: "SEQUENTIAL" | "OVERLAPPING" | "RETROSPECTIVE_DISCOVERY" | string;
  timestamp_notes?: string | null;
}

export interface TemporalConflict {
  event_id_a: string;
  event_id_b: string;
  conflict_description: string;
  sources: string[];
}

export interface TemporalAnalysisResponse {
  investigation_id: string;
  events: TemporalEvent[];
  total_events: number;
  exact_timestamp_count: number;
  range_timestamp_count: number;
  unknown_timestamp_count: number;
  overlapping_events_count: number;
  date_conflicts: TemporalConflict[];
  earliest_event_utc?: string | null;
  latest_event_utc?: string | null;
  analysis_notes: string;
}

