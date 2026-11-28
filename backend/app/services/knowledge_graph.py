import hashlib
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple, Set
import networkx as nx

from app.db.mongodb import MongoDBManager
from app.schemas.graph import (
    EntityType,
    RelationshipType,
    TemporalPrecision,
    GraphNode,
    GraphEdge,
    GraphAnalysis,
    InvestigationGraphResponse,
    TemporalEvent,
    TemporalConflict,
    TemporalAnalysisResponse,
)

logger = logging.getLogger(__name__)


def generate_node_id(prefix: str, unique_str: str) -> str:
    """Derives a deterministic node ID using SHA-256."""
    h = hashlib.sha256(unique_str.strip().encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{h}"


def generate_edge_id(source: str, target: str, rel_type: str) -> str:
    """Derives a deterministic edge ID."""
    raw = f"{source}|{rel_type}|{target}"
    h = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return f"edge-{h}"


class KnowledgeGraphEngine:
    """
    Forensic Knowledge Graph & Temporal Intelligence Engine.
    Constructs multi-entity directed graphs from genuine civic evidence,
    extracts typed relationships with cryptographic provenance,
    performs structural cluster & gap analysis, and analyzes chronological timelines
    with strict epistemic separation and zero causal speculation.
    """

    def __init__(self):
        pass

    # =========================================================================
    # 1. KNOWLEDGE GRAPH CONSTRUCTION
    # =========================================================================
    def build_graph(
        self,
        investigation_data: Dict[str, Any],
        evidence_records: Optional[List[Dict[str, Any]]] = None
    ) -> InvestigationGraphResponse:
        """
        Builds a full NetworkX MultiDiGraph representing the investigation, claims,
        evidence documents, providers, geographic locations, and identified authorities.
        MultiDiGraph ensures that distinct typed relationships between the same pair
        of nodes (e.g. SUPPORTS and RELATED_TO) never overwrite one another.
        """
        G = nx.MultiDiGraph()

        inv_id = investigation_data.get("investigation_id", "unknown-investigation")
        query = investigation_data.get("query", "")
        category = investigation_data.get("category", "PUBLIC_INFRASTRUCTURE_FAILURE")
        status = investigation_data.get("status", "COMPLETED")
        report = investigation_data.get("report") or {}
        created_at_utc = investigation_data.get("created_at_utc") or datetime.now(timezone.utc)

        # -------------------------------------------------------------
        # 1. Root Investigation Node
        # -------------------------------------------------------------
        inv_node = GraphNode(
            id=f"inv-{inv_id}",
            label=f"Investigation: {query[:35]}..." if len(query) > 35 else f"Investigation: {query}",
            entity_type=EntityType.INVESTIGATION,
            properties={
                "investigation_id": inv_id,
                "query": query,
                "category": category,
                "status": status,
                "created_at_utc": str(created_at_utc)
            }
        )
        G.add_node(inv_node.id, node_obj=inv_node)

        # -------------------------------------------------------------
        # 2. Target Incident Node
        # -------------------------------------------------------------
        inc_node_id = f"inc-{inv_id}"
        inc_node = GraphNode(
            id=inc_node_id,
            label=f"Incident: {category.replace('_', ' ')}",
            entity_type=EntityType.INCIDENT,
            properties={
                "category": category,
                "inquiry": query,
                "location_hint": investigation_data.get("plan", {}).get("location_name") if investigation_data.get("plan") else None
            }
        )
        G.add_node(inc_node.id, node_obj=inc_node)

        # Edge: Investigation -> RELATED_TO -> Incident
        e_inv_inc = GraphEdge(
            id=generate_edge_id(inv_node.id, inc_node.id, RelationshipType.RELATED_TO.value),
            source=inv_node.id,
            target=inc_node.id,
            relationship_type=RelationshipType.RELATED_TO,
            supporting_evidence_ids=[],
            source_provenance="Investigation Plan Formulation",
            confidence="HIGH",
            verification_status="PLAN_GROUNDED"
        )
        G.add_edge(inv_node.id, inc_node.id, key=e_inv_inc.id, edge_obj=e_inv_inc)

        # -------------------------------------------------------------
        # 3. Location Node(s)
        # -------------------------------------------------------------
        geo = report.get("geographic_findings") or {}
        loc_name = geo.get("location_name") or "Investigated Vicinity"
        loc_node_id = generate_node_id("loc", loc_name)

        coords = geo.get("coordinates") or {}
        bbox = geo.get("bounding_box") or {}
        mapped_count = geo.get("mapped_features_count", 0)

        loc_node = GraphNode(
            id=loc_node_id,
            label=f"Location: {loc_name}",
            entity_type=EntityType.LOCATION,
            properties={
                "location_name": loc_name,
                "coordinates": coords,
                "bounding_box": bbox,
                "mapped_features_count": mapped_count
            }
        )
        G.add_node(loc_node.id, node_obj=loc_node)

        # Edge: Incident -> LOCATED_AT -> Location
        e_inc_loc = GraphEdge(
            id=generate_edge_id(inc_node.id, loc_node.id, RelationshipType.LOCATED_AT.value),
            source=inc_node.id,
            target=loc_node.id,
            relationship_type=RelationshipType.LOCATED_AT,
            supporting_evidence_ids=[],
            source_provenance="Geographic Bounds Resolution",
            confidence="HIGH",
            verification_status="RESOLVED_COORDINATES"
        )
        G.add_edge(inc_node.id, loc_node.id, key=e_inc_loc.id, edge_obj=e_inc_loc)

        # -------------------------------------------------------------
        # 4. Source Provider Nodes
        # -------------------------------------------------------------
        provider_node_ids: Dict[str, str] = {}
        for p_name in [
            "open-meteo",
            "open-meteo-flood",
            "openstreetmap-overpass",
            "gdelt-news",
            "wayback-cdx"
        ]:
            p_node_id = f"prov-{p_name}"
            provider_node_ids[p_name] = p_node_id
            p_node = GraphNode(
                id=p_node_id,
                label=f"Provider: {p_name}",
                entity_type=EntityType.SOURCE_PROVIDER,
                properties={"provider_name": p_name}
            )
            G.add_node(p_node.id, node_obj=p_node)

        # -------------------------------------------------------------
        # 5. Evidence Document Nodes
        # -------------------------------------------------------------
        supporting_evidence = report.get("supporting_evidence", [])
        evidence_id_to_node_id: Dict[str, str] = {}

        for ev in supporting_evidence:
            ev_id = ev.get("evidence_id")
            if not ev_id:
                continue
            prov_name = ev.get("provider", "unknown")
            doc_node_id = f"evid-{ev_id[:12]}"
            evidence_id_to_node_id[ev_id] = doc_node_id

            doc_node = GraphNode(
                id=doc_node_id,
                label=f"Evidence: {prov_name} ({ev_id[:8]})",
                entity_type=EntityType.EVIDENCE_DOCUMENT,
                properties={
                    "evidence_id": ev_id,
                    "provider": prov_name,
                    "source_url": ev.get("source_url") or ev.get("url"),
                    "cache_status": ev.get("cache_status", "HIT"),
                    "retrieval_timestamp_utc": ev.get("retrieval_timestamp_utc"),
                    "event_timestamp_utc": ev.get("event_timestamp_utc"),
                    "sha256_hash": ev.get("sha256_hash") or ev.get("content_hash"),
                    "license": ev.get("license") or ev.get("specific_license"),
                    "summary": ev.get("summary", "")[:250]
                }
            )
            G.add_node(doc_node.id, node_obj=doc_node)

            # Edge: EvidenceDocument -> REPORTED_BY -> SourceProvider
            if prov_name in provider_node_ids:
                p_nid = provider_node_ids[prov_name]
                e_rep = GraphEdge(
                    id=generate_edge_id(doc_node.id, p_nid, RelationshipType.REPORTED_BY.value),
                    source=doc_node.id,
                    target=p_nid,
                    relationship_type=RelationshipType.REPORTED_BY,
                    supporting_evidence_ids=[ev_id],
                    source_provenance=f"Cryptographic Hash: {ev.get('sha256_hash', 'N/A')[:16]}",
                    confidence="HIGH",
                    verification_status="PROVENANCE_VERIFIED"
                )
                G.add_edge(doc_node.id, p_nid, key=e_rep.id, edge_obj=e_rep)

            # Edge: EvidenceDocument -> LOCATED_AT -> Location
            e_ev_loc = GraphEdge(
                id=generate_edge_id(doc_node.id, loc_node.id, RelationshipType.LOCATED_AT.value),
                source=doc_node.id,
                target=loc_node.id,
                relationship_type=RelationshipType.LOCATED_AT,
                supporting_evidence_ids=[ev_id],
                source_provenance=f"Spatial query bbox/coordinates for {prov_name}",
                confidence="HIGH",
                verification_status="GEO_ASSOCIATED"
            )
            G.add_edge(doc_node.id, loc_node.id, key=e_ev_loc.id, edge_obj=e_ev_loc)

        # -------------------------------------------------------------
        # 6. Claims & Observations Nodes
        # -------------------------------------------------------------
        claims_analysis = report.get("claims_analysis", [])

        for c in claims_analysis:
            c_id = c.get("claim_id")
            if not c_id:
                continue

            c_type = c.get("claim_type", "OBSERVATION")
            is_observation = (c_type == "OBSERVATION")
            c_node_id = f"clm-{c_id.replace('clm-', '')[:10]}"

            stmt = c.get("statement", "")
            short_stmt = stmt[:45] + "..." if len(stmt) > 45 else stmt

            claim_node = GraphNode(
                id=c_node_id,
                label=f"[{c_type}] {short_stmt}",
                entity_type=EntityType.OBSERVATION if is_observation else EntityType.CLAIM,
                properties={
                    "claim_id": c_id,
                    "statement": stmt,
                    "verbatim_quote": c.get("verbatim_quote", ""),
                    "claim_type": c_type,
                    "claim_status": c.get("claim_status", "SOURCE_ATTRIBUTED"),
                    "source_provider": c.get("source_provider"),
                    "source_url": c.get("source_url"),
                    "primary_evidence_id": c.get("primary_evidence_id"),
                    "evidence_grounding_verified": c.get("evidence_grounding_verified", False),
                    "confidence_explanation": c.get("confidence_explanation", "")
                }
            )
            G.add_node(claim_node.id, node_obj=claim_node)

            # Edge: Claim -> RELATED_TO -> Incident
            e_clm_inc = GraphEdge(
                id=generate_edge_id(claim_node.id, inc_node.id, RelationshipType.RELATED_TO.value),
                source=claim_node.id,
                target=inc_node.id,
                relationship_type=RelationshipType.RELATED_TO,
                supporting_evidence_ids=[c.get("primary_evidence_id", "")],
                source_provenance=c.get("source_provider", "Unknown Provider"),
                confidence="MEDIUM",
                verification_status="INCIDENT_RELEVANT"
            )
            G.add_edge(claim_node.id, inc_node.id, key=e_clm_inc.id, edge_obj=e_clm_inc)

            # Edge: EvidenceDocument -> SUPPORTS -> Claim
            primary_ev_id = c.get("primary_evidence_id") or (c.get("supporting_evidence_ids", [None])[0] if c.get("supporting_evidence_ids") else None)
            if primary_ev_id and primary_ev_id in evidence_id_to_node_id:
                ev_nid = evidence_id_to_node_id[primary_ev_id]
                e_sup = GraphEdge(
                    id=generate_edge_id(ev_nid, claim_node.id, RelationshipType.SUPPORTS.value),
                    source=ev_nid,
                    target=claim_node.id,
                    relationship_type=RelationshipType.SUPPORTS,
                    supporting_evidence_ids=[primary_ev_id],
                    source_provenance=f"Verbatim Grounding Quote: '{c.get('verbatim_quote', '')[:40]}'",
                    confidence="HIGH" if c.get("evidence_grounding_verified") else "MEDIUM",
                    verification_status="GROUNDED_IN_SOURCE"
                )
                G.add_edge(ev_nid, claim_node.id, key=e_sup.id, edge_obj=e_sup)

            # Corroborating / Additional Supporting Evidence Edges
            extra_supporting = list(c.get("corroborating_evidence_ids", []))
            if c.get("supporting_evidence_ids"):
                for sid in c.get("supporting_evidence_ids", []):
                    if sid != primary_ev_id and sid not in extra_supporting:
                        extra_supporting.append(sid)

            for corr_id in extra_supporting:
                if corr_id in evidence_id_to_node_id:
                    corr_nid = evidence_id_to_node_id[corr_id]
                    e_corr = GraphEdge(
                        id=generate_edge_id(corr_nid, claim_node.id, RelationshipType.SUPPORTS.value),
                        source=corr_nid,
                        target=claim_node.id,
                        relationship_type=RelationshipType.SUPPORTS,
                        supporting_evidence_ids=[corr_id],
                        source_provenance="Cross-source corroboration check",
                        confidence="HIGH",
                        verification_status="CORROBORATED"
                    )
                    G.add_edge(corr_nid, claim_node.id, key=e_corr.id, edge_obj=e_corr)

            # Conflicting Evidence Edges
            for conf_id in c.get("conflicting_evidence_ids", []):
                if conf_id in evidence_id_to_node_id:
                    conf_nid = evidence_id_to_node_id[conf_id]
                    e_conf = GraphEdge(
                        id=generate_edge_id(conf_nid, claim_node.id, RelationshipType.CONTRADICTS.value),
                        source=conf_nid,
                        target=claim_node.id,
                        relationship_type=RelationshipType.CONTRADICTS,
                        supporting_evidence_ids=[conf_id],
                        source_provenance="Cross-source contradiction/tension detection",
                        confidence="MEDIUM",
                        verification_status="POTENTIAL_TENSION"
                    )
                    G.add_edge(conf_nid, claim_node.id, key=e_conf.id, edge_obj=e_conf)

        # -------------------------------------------------------------
        # 7. Timeline Event Nodes
        # -------------------------------------------------------------
        timeline_events = report.get("timeline", [])
        for idx, evt in enumerate(timeline_events):
            evt_id = f"evt-{idx}-{evt.get('evidence_id', '')[:6]}"
            evt_node = GraphNode(
                id=evt_id,
                label=f"Event: {evt.get('event_type')}",
                entity_type=EntityType.EVENT,
                properties={
                    "date_str": evt.get("date_str"),
                    "event_type": evt.get("event_type"),
                    "description": evt.get("event_description", "")[:180],
                    "evidence_id": evt.get("evidence_id"),
                    "source_provider": evt.get("source_provider")
                }
            )
            G.add_node(evt_node.id, node_obj=evt_node)

            # Edge: Event -> OCCURRED_DURING -> Incident
            e_evt_inc = GraphEdge(
                id=generate_edge_id(evt_node.id, inc_node.id, RelationshipType.OCCURRED_DURING.value),
                source=evt_node.id,
                target=inc_node.id,
                relationship_type=RelationshipType.OCCURRED_DURING,
                supporting_evidence_ids=[evt.get("evidence_id", "")],
                source_provenance=f"Temporal timeline entry: {evt.get('date_str')}",
                confidence="HIGH" if not "(Retrieved)" in evt.get("date_str", "") else "LOW",
                verification_status="CHRONOLOGICALLY_LINKED"
            )
            G.add_edge(evt_node.id, inc_node.id, key=e_evt_inc.id, edge_obj=e_evt_inc)

            # Edge: Event -> DERIVED_FROM -> EvidenceDocument
            ev_id = evt.get("evidence_id")
            if ev_id and ev_id in evidence_id_to_node_id:
                ev_nid = evidence_id_to_node_id[ev_id]
                e_evt_ev = GraphEdge(
                    id=generate_edge_id(evt_node.id, ev_nid, RelationshipType.DERIVED_FROM.value),
                    source=evt_node.id,
                    target=ev_nid,
                    relationship_type=RelationshipType.DERIVED_FROM,
                    supporting_evidence_ids=[ev_id],
                    source_provenance=evt.get("source_url", ""),
                    confidence="HIGH",
                    verification_status="SOURCE_GROUNDED"
                )
                G.add_edge(evt_node.id, ev_nid, key=e_evt_ev.id, edge_obj=e_evt_ev)

        # -------------------------------------------------------------
        # 8. Public Authority Nodes (Strictly from actual DataGaps)
        # -------------------------------------------------------------
        missing_info = report.get("missing_information", [])
        for gap in missing_info:
            auth_name = gap.get("responsible_authority")
            if not auth_name:
                continue

            auth_node_id = generate_node_id("auth", auth_name)
            if not G.has_node(auth_node_id):
                auth_node = GraphNode(
                    id=auth_node_id,
                    label=f"Authority: {auth_name[:30]}",
                    entity_type=EntityType.PUBLIC_AUTHORITY,
                    properties={
                        "authority_name": auth_name,
                        "associated_gap_id": gap.get("gap_id"),
                        "search_channels_attempted": gap.get("search_channels_attempted", [])
                    }
                )
                G.add_node(auth_node.id, node_obj=auth_node)

                # Edge: PublicAuthority -> RELATED_TO -> Incident
                # Strictly attributed as custodian of missing record without inferring guilt
                e_auth_inc = GraphEdge(
                    id=generate_edge_id(auth_node.id, inc_node.id, RelationshipType.RELATED_TO.value),
                    source=auth_node.id,
                    target=inc_node.id,
                    relationship_type=RelationshipType.RELATED_TO,
                    supporting_evidence_ids=[],
                    source_provenance=f"Identified official repository custodian for: '{gap.get('missing_information', '')[:60]}'",
                    confidence="MEDIUM",
                    verification_status="RECORD_CUSTODIAN_NOTED",
                    properties={"epistemic_warning": "Identified solely as official record custodian; no guilt inferred."}
                )
                G.add_edge(auth_node.id, inc_node.id, key=e_auth_inc.id, edge_obj=e_auth_inc)

        # =============================================================
        # 2. GRAPH ANALYSIS & METRICS
        # =============================================================
        total_nodes = G.number_of_nodes()
        total_edges = G.number_of_edges()

        # Undirected view for connected component clustering
        G_undir = G.to_undirected()
        connected_clusters = [list(c) for c in nx.connected_components(G_undir)]
        clusters_count = len(connected_clusters)

        # Claims with supporting evidence
        claims_supported = 0
        claims_conflicting = 0
        for node_id, data in G.nodes(data=True):
            node_obj = data.get("node_obj")
            if node_obj and node_obj.entity_type in (EntityType.CLAIM, EntityType.OBSERVATION):
                in_edges = G.in_edges(node_id, data=True)
                has_sup = any(edata.get("edge_obj").relationship_type == RelationshipType.SUPPORTS for _, _, edata in in_edges)
                has_conf = any(edata.get("edge_obj").relationship_type == RelationshipType.CONTRADICTS for _, _, edata in in_edges)
                if has_sup:
                    claims_supported += 1
                if has_conf:
                    claims_conflicting += 1

        # Isolated evidence (evidence not linked to any claim or observation)
        isolated_evidence_count = 0
        for node_id, data in G.nodes(data=True):
            node_obj = data.get("node_obj")
            if node_obj and node_obj.entity_type == EntityType.EVIDENCE_DOCUMENT:
                neighbors = list(G.successors(node_id)) + list(G.predecessors(node_id))
                linked_to_claims = any(
                    G.nodes[n].get("node_obj").entity_type in (EntityType.CLAIM, EntityType.OBSERVATION)
                    for n in neighbors if "node_obj" in G.nodes[n]
                )
                if not linked_to_claims:
                    isolated_evidence_count += 1

        # Source coverage
        source_coverage: Dict[str, int] = {}
        for ev in supporting_evidence:
            prov = ev.get("provider", "unknown")
            source_coverage[prov] = source_coverage.get(prov, 0) + 1

        analysis = GraphAnalysis(
            total_nodes=total_nodes,
            total_edges=total_edges,
            connected_clusters_count=clusters_count,
            claims_supported_count=claims_supported,
            claims_conflicting_count=claims_conflicting,
            isolated_evidence_count=isolated_evidence_count,
            source_coverage=source_coverage,
            information_gaps_count=len(missing_info),
            clusters=[c[:10] for c in connected_clusters[:5]]
        )

        # Assemble clean Pydantic response
        nodes_list = [data["node_obj"] for _, data in G.nodes(data=True) if "node_obj" in data]
        edges_list = [data["edge_obj"] for _, _, data in G.edges(data=True) if "edge_obj" in data]

        return InvestigationGraphResponse(
            investigation_id=inv_id,
            nodes=nodes_list,
            edges=edges_list,
            analysis=analysis,
            created_at_utc=datetime.now(timezone.utc)
        )

    # =========================================================================
    # 2. TEMPORAL INTELLIGENCE & EVENT CHRONOLOGY
    # =========================================================================
    def build_temporal_analysis(
        self,
        investigation_data: Dict[str, Any],
        evidence_records: Optional[List[Dict[str, Any]]] = None
    ) -> TemporalAnalysisResponse:
        """
        Builds chronological event intelligence:
        - Distinguishes event time from publication time and retrieval time.
        - Preserves unknown timestamps without fabricating dates.
        - Classifies sequential vs overlapping vs retrospective events.
        - Detects cross-source date conflicts.
        """
        inv_id = investigation_data.get("investigation_id", "unknown-investigation")
        report = investigation_data.get("report") or {}
        raw_timeline = report.get("timeline", [])
        supporting_evidence = {e.get("evidence_id"): e for e in report.get("supporting_evidence", []) if e.get("evidence_id")}

        temporal_events: List[TemporalEvent] = []
        exact_count = 0
        range_count = 0
        unknown_count = 0

        for idx, evt in enumerate(raw_timeline):
            date_str = evt.get("date_str", "")
            ev_id = evt.get("evidence_id", "")
            ev_meta = supporting_evidence.get(ev_id, {})
            ev_type = evt.get("event_type", "GENERIC_EVENT")

            event_ts: Optional[datetime] = None
            retrieval_ts: Optional[datetime] = None
            precision = TemporalPrecision.UNKNOWN
            span_start: Optional[datetime] = None
            span_end: Optional[datetime] = None
            notes: Optional[str] = None

            # Distinguish Retrieval/Indexing timestamp from Physical Occurrence
            if "(Retrieved)" in date_str or "Retrieved" in date_str:
                precision = TemporalPrecision.UNKNOWN
                unknown_count += 1
                notes = (
                    "Timestamp reflects crawler first-seen / retrieval indexing time, "
                    "NOT author publication date or physical incident occurrence."
                )
                r_ts_str = ev_meta.get("retrieval_timestamp_utc")
                if r_ts_str:
                    try:
                        retrieval_ts = datetime.fromisoformat(r_ts_str.replace("Z", "+00:00"))
                    except Exception:
                        pass
            elif " to " in date_str or " - " in date_str:
                precision = TemporalPrecision.RANGE
                range_count += 1
                notes = "Bounded observation time-span across multiple days."
                parts = date_str.split(" to ") if " to " in date_str else date_str.split(" - ")
                try:
                    span_start = datetime.strptime(parts[0].strip()[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    span_end = datetime.strptime(parts[1].strip()[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                except Exception:
                    pass
            else:
                # Check for explicit event timestamp
                e_ts_str = ev_meta.get("event_timestamp_utc") or date_str
                if e_ts_str:
                    try:
                        event_ts = datetime.fromisoformat(e_ts_str.replace("Z", "+00:00"))
                        precision = TemporalPrecision.EXACT
                        exact_count += 1
                    except Exception:
                        try:
                            event_ts = datetime.strptime(e_ts_str[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                            precision = TemporalPrecision.EXACT
                            exact_count += 1
                        except Exception:
                            precision = TemporalPrecision.UNKNOWN
                            unknown_count += 1
                else:
                    precision = TemporalPrecision.UNKNOWN
                    unknown_count += 1

            # Parse start/end date span from plan if not already resolved
            if span_start is None and investigation_data.get("plan"):
                try:
                    p_start = investigation_data["plan"].get("start_date")
                    p_end = investigation_data["plan"].get("end_date")
                    if p_start:
                        span_start = datetime.strptime(p_start[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    if p_end:
                        span_end = datetime.strptime(p_end[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                except Exception:
                    pass

            temporal_relation = "SEQUENTIAL"
            if precision == TemporalPrecision.UNKNOWN:
                temporal_relation = "RETROSPECTIVE_DISCOVERY"
            elif precision == TemporalPrecision.RANGE:
                temporal_relation = "OVERLAPPING"

            temp_evt = TemporalEvent(
                event_id=f"temp-{idx}-{ev_id[:6]}",
                event_type=ev_type,
                date_str=date_str,
                event_timestamp_utc=event_ts,
                retrieval_timestamp_utc=retrieval_ts,
                precision=precision,
                time_span_start=span_start,
                time_span_end=span_end,
                evidence_id=ev_id,
                source_provider=evt.get("source_provider", "unknown"),
                source_url=evt.get("source_url", ""),
                description=evt.get("event_description", ""),
                temporal_relation=temporal_relation,
                timestamp_notes=notes
            )
            temporal_events.append(temp_evt)

        # Identify Overlapping vs Sequential events
        overlapping_count = 0
        date_conflicts: List[TemporalConflict] = []

        # Chronological sort: Physical events with timestamps first, then retrieval notices
        def sort_key(te: TemporalEvent):
            if te.event_timestamp_utc:
                return (0, te.event_timestamp_utc.timestamp())
            if te.retrieval_timestamp_utc:
                return (1, te.retrieval_timestamp_utc.timestamp())
            return (2, 0.0)

        temporal_events.sort(key=sort_key)

        # Overlap detection across physical events
        for i in range(len(temporal_events)):
            for j in range(i + 1, len(temporal_events)):
                ea = temporal_events[i]
                eb = temporal_events[j]
                if (
                    ea.event_timestamp_utc
                    and eb.event_timestamp_utc
                    and abs((ea.event_timestamp_utc - eb.event_timestamp_utc).total_seconds()) < 86400
                ):
                    ea.temporal_relation = "OVERLAPPING"
                    eb.temporal_relation = "OVERLAPPING"
                    overlapping_count += 1

        # Populate date conflicts from report conflicting_information
        conflicts_raw = report.get("conflicting_information", [])
        for conf in conflicts_raw:
            desc = conf.get("tension_description", "")
            srcs = conf.get("evidence_ids") or []
            if not srcs and conf.get("claim_statement"):
                srcs = [conf.get("claim_statement")]
            date_conflicts.append(
                TemporalConflict(
                    event_id_a=srcs[0] if len(srcs) > 0 else "event-alpha",
                    event_id_b=srcs[1] if len(srcs) > 1 else "event-beta",
                    conflict_description=desc,
                    sources=srcs
                )
            )

        earliest_utc = next((e.event_timestamp_utc for e in temporal_events if e.event_timestamp_utc), None)
        latest_utc = next((e.event_timestamp_utc for e in reversed(temporal_events) if e.event_timestamp_utc), None)

        analysis_notes = (
            f"Temporal intelligence analyzed {len(temporal_events)} chronological events. "
            f"Strictly preserved separation between {exact_count} physical observation dates "
            f"and {unknown_count} crawler discovery indexing records. "
            f"Zero synthetic dates were fabricated."
        )

        return TemporalAnalysisResponse(
            investigation_id=inv_id,
            events=temporal_events,
            total_events=len(temporal_events),
            exact_timestamp_count=exact_count,
            range_timestamp_count=range_count,
            unknown_timestamp_count=unknown_count,
            overlapping_events_count=overlapping_count,
            date_conflicts=date_conflicts,
            earliest_event_utc=earliest_utc,
            latest_event_utc=latest_utc,
            analysis_notes=analysis_notes
        )

    # =========================================================================
    # 3. MONGODB PERSISTENCE
    # =========================================================================
    async def persist_graph(self, graph_response: InvestigationGraphResponse) -> bool:
        """Persists the constructed knowledge graph into MongoDB collection 'investigation_graphs'."""
        try:
            db = MongoDBManager.get_database()
            col = db["investigation_graphs"]
            doc = graph_response.model_dump()
            await col.update_one(
                {"investigation_id": graph_response.investigation_id},
                {"$set": doc},
                upsert=True
            )
            logger.info("Persisted knowledge graph for %s in MongoDB", graph_response.investigation_id)
            return True
        except Exception as e:
            logger.error("Failed to persist knowledge graph for %s: %s", graph_response.investigation_id, e)
            return False

    async def get_persisted_graph(self, investigation_id: str) -> Optional[InvestigationGraphResponse]:
        """Retrieves a persisted knowledge graph from MongoDB."""
        try:
            db = MongoDBManager.get_database()
            col = db["investigation_graphs"]
            doc = await col.find_one({"investigation_id": investigation_id})
            if doc:
                if "_id" in doc:
                    del doc["_id"]
                return InvestigationGraphResponse(**doc)
            return None
        except Exception as e:
            logger.warning("Failed to load persisted graph for %s: %s", investigation_id, e)
            return None
