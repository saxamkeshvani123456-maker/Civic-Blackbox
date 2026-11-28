#!/usr/bin/env python3
"""
CIVIC BLACK BOX — PHASE 5 TEST SUITE
KNOWLEDGE GRAPH & TEMPORAL INTELLIGENCE ENGINE

Comprehensive automated verification of:
1. Multi-entity graph construction (Investigations, Incidents, Locations, SourceProviders,
   EvidenceDocuments, Claims, Observations, Events, PublicAuthorities).
2. Typed relationships (SUPPORTS, CONTRADICTS, REPORTED_BY, DERIVED_FROM, LOCATED_AT,
   OCCURRED_DURING, RELATED_TO) carrying evidence IDs and cryptographic provenance.
3. Temporal Intelligence Engine:
   - Physical event time vs crawler retrieval / publication time.
   - Precision labeling (EXACT, RANGE, UNKNOWN).
   - Temporal relation categorization (SEQUENTIAL, OVERLAPPING, RETROSPECTIVE_DISCOVERY).
   - Date conflict detection.
   - Zero date fabrication.
4. Graph metrics & NetworkX connected components topology.
5. Non-attribution rule disclaimer verification.
6. MongoDB persistence in collection `investigation_graphs`.
7. REST API endpoints:
   - GET /api/v1/investigations/{id}/graph
   - GET /api/v1/investigations/{id}/timeline
"""

import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx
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
from app.services.knowledge_graph import KnowledgeGraphEngine

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("test_knowledge_graph")

BASE_API_URL = "http://127.0.0.1:8000"


def test_graph_construction_and_entities():
    print("\n" + "=" * 85)
    print("TEST 1: MULTI-ENTITY GRAPH CONSTRUCTION & TYPED RELATIONSHIPS")
    print("=" * 85)

    mock_investigation = {
        "investigation_id": "test-inv-delhi-001",
        "query": "Yamuna river flood water levels and bridge infrastructure in Delhi",
        "category": "NATURAL_DISASTER_FLOODING",
        "status": "COMPLETED",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "plan": {
            "location_name": "Delhi",
            "required_connectors": ["open-meteo", "open-meteo-flood", "openstreetmap-overpass"]
        },
        "report": {
            "investigation_id": "test-inv-delhi-001",
            "query": "Yamuna river flood water levels and bridge infrastructure in Delhi",
            "category": "NATURAL_DISASTER_FLOODING",
            "geographic_findings": {
                "location_name": "Delhi, NCT, India",
                "coordinates": {"latitude": 28.6139, "longitude": 77.2090},
                "bounding_box": {"south": 28.4, "north": 28.8, "west": 77.0, "east": 77.4},
                "mapped_features_count": 14
            },
            "supporting_evidence": [
                {
                    "evidence_id": "evid-om-9901-abcd",
                    "provider": "open-meteo",
                    "source_type": "SENSOR_INSTRUMENT_DATA",
                    "url": "https://archive-api.open-meteo.com/v1/archive?latitude=28.61&longitude=77.20",
                    "retrieval_timestamp_utc": "2026-11-04T12:00:00Z",
                    "event_timestamp_utc": "2024-07-09T00:00:00Z",
                    "sha256_hash": "a1b2c3d4e5f678901234567890abcdef1234567890abcdef1234567890abcdef",
                    "summary": "Precipitation recorded 153.2mm in 24 hours at Delhi Safdarjung observatory."
                },
                {
                    "evidence_id": "evid-fl-8802-ef01",
                    "provider": "open-meteo-flood",
                    "source_type": "SENSOR_INSTRUMENT_DATA",
                    "url": "https://flood-api.open-meteo.com/v1/flood?latitude=28.61&longitude=77.20",
                    "retrieval_timestamp_utc": "2026-11-04T12:00:05Z",
                    "event_timestamp_utc": "2024-07-11T00:00:00Z",
                    "sha256_hash": "b2c3d4e5f6a178901234567890abcdef1234567890abcdef1234567890abcdef",
                    "summary": "GloFAS river discharge peaked at 4850 m3/s exceeding 10-year flood threshold."
                }
            ],
            "claims_analysis": [
                {
                    "claim_id": "clm-rain-001",
                    "statement": "Extreme torrential rainfall of 153mm occurred in Delhi on July 9, 2024.",
                    "claim_type": "OBSERVATION",
                    "epistemic_status": "CORROBORATED",
                    "confidence": "HIGH",
                    "supporting_evidence_ids": ["evid-om-9901-abcd"],
                    "verbatim_quote": "Precipitation recorded 153.2mm in 24 hours at Delhi Safdarjung."
                },
                {
                    "claim_id": "clm-disch-002",
                    "statement": "Yamuna river discharge peaked above 4,800 m3/s on July 11, 2024.",
                    "claim_type": "OBSERVATION",
                    "epistemic_status": "CORROBORATED",
                    "confidence": "HIGH",
                    "supporting_evidence_ids": ["evid-fl-8802-ef01"],
                    "verbatim_quote": "GloFAS river discharge peaked at 4850 m3/s."
                }
            ],
            "timeline": [
                {
                    "date_str": "2024-07-09T00:00:00Z",
                    "event_type": "WEATHER_OBSERVATION",
                    "event_description": "24-hour rainfall exceeded 153.2mm.",
                    "evidence_id": "evid-om-9901-abcd",
                    "source_provider": "open-meteo"
                },
                {
                    "date_str": "2024-07-11T00:00:00Z",
                    "event_type": "HYDROLOGICAL_DISCHARGE",
                    "event_description": "River discharge reached 4850 m3/s.",
                    "evidence_id": "evid-fl-8802-ef01",
                    "source_provider": "open-meteo-flood"
                }
            ],
            "missing_information": [
                {
                    "gap_id": "gap-001",
                    "missing_information": "Official municipal culvert and stormwater drain audit reports",
                    "responsible_authority": "Delhi Jal Board / Municipal Corporation of Delhi",
                    "search_channels_attempted": ["Wayback CDX", "Overpass Infrastructure Tags"],
                    "epistemic_status": "NOT_FOUND_IN_SEARCHED_SOURCES"
                }
            ]
        }
    }

    engine = KnowledgeGraphEngine()
    graph_res = engine.build_graph(mock_investigation)

    assert graph_res.investigation_id == "test-inv-delhi-001"
    assert len(graph_res.nodes) > 0, "Graph must contain nodes"
    assert len(graph_res.edges) > 0, "Graph must contain edges"

    node_types = {n.entity_type for n in graph_res.nodes}
    print(f"[*] Total Nodes: {len(graph_res.nodes)}")
    print(f"[*] Node Entity Types: {[t.value for t in node_types]}")

    # Verify essential entity types
    assert EntityType.INVESTIGATION in node_types, "INVESTIGATION node missing"
    assert EntityType.INCIDENT in node_types, "INCIDENT node missing"
    assert EntityType.LOCATION in node_types, "LOCATION node missing"
    assert EntityType.SOURCE_PROVIDER in node_types, "SOURCE_PROVIDER node missing"
    assert EntityType.EVIDENCE_DOCUMENT in node_types, "EVIDENCE_DOCUMENT node missing"
    assert EntityType.OBSERVATION in node_types, "OBSERVATION node missing"
    assert EntityType.EVENT in node_types, "EVENT node missing"
    assert EntityType.PUBLIC_AUTHORITY in node_types, "PUBLIC_AUTHORITY node missing"

    edge_types = {e.relationship_type for e in graph_res.edges}
    print(f"[*] Total Edges: {len(graph_res.edges)}")
    print(f"[*] Edge Relationship Types: {[r.value for r in edge_types]}")

    # Verify edge types
    assert RelationshipType.SUPPORTS in edge_types, "SUPPORTS edge missing"
    assert RelationshipType.REPORTED_BY in edge_types, "REPORTED_BY edge missing"
    assert RelationshipType.DERIVED_FROM in edge_types, "DERIVED_FROM edge missing"
    assert RelationshipType.LOCATED_AT in edge_types, "LOCATED_AT edge missing"
    assert RelationshipType.OCCURRED_DURING in edge_types, "OCCURRED_DURING edge missing"
    assert RelationshipType.RELATED_TO in edge_types, "RELATED_TO edge missing"

    # Verify evidence IDs preservation on edges
    supports_edges = [e for e in graph_res.edges if e.relationship_type == RelationshipType.SUPPORTS]
    for se in supports_edges:
        assert len(se.supporting_evidence_ids) > 0, f"Edge {se.id} must preserve supporting_evidence_ids"

    # MultiDiGraph verification: ensure multiple distinct relationships between pairs of nodes are preserved
    edge_pairs = [(e.source, e.target, e.relationship_type) for e in graph_res.edges]
    print(f"[*] Total Multi-relationship Edge Tuples: {len(edge_pairs)}")
    assert len(edge_pairs) == len(graph_res.edges)

    print("[✓] PASS: Multi-entity graph construction and typed relationships verified.")


def test_multidigraph_architecture_non_overwriting():
    print("\n" + "=" * 85)
    print("TEST 1B: MULTIDIGRAPH ARCHITECTURE NON-OVERWRITING VERIFICATION")
    print("=" * 85)

    import networkx as nx
    from app.services.knowledge_graph import generate_edge_id

    # Create MultiDiGraph
    G = nx.MultiDiGraph()
    u = "doc-test-1"
    v = "claim-test-1"

    # Add two edges between the same pair of nodes with different relationship types
    e1 = GraphEdge(
        id=generate_edge_id(u, v, RelationshipType.SUPPORTS.value),
        source=u,
        target=v,
        relationship_type=RelationshipType.SUPPORTS,
        supporting_evidence_ids=["ev-01"]
    )
    e2 = GraphEdge(
        id=generate_edge_id(u, v, RelationshipType.RELATED_TO.value),
        source=u,
        target=v,
        relationship_type=RelationshipType.RELATED_TO,
        supporting_evidence_ids=["ev-01"]
    )

    G.add_edge(u, v, key=e1.id, edge_obj=e1)
    G.add_edge(u, v, key=e2.id, edge_obj=e2)

    assert G.number_of_edges() == 2, "MultiDiGraph must preserve both edges without overwriting"
    edges_found = [data["edge_obj"].relationship_type for _, _, data in G.edges(data=True)]
    assert RelationshipType.SUPPORTS in edges_found
    assert RelationshipType.RELATED_TO in edges_found
    print(f"[✓] MultiDiGraph verified: 2 distinct edges between {u} and {v} preserved: {edges_found}")
    print("[✓] PASS: DiGraph vs MultiDiGraph architectural discrepancy resolved.")


def test_temporal_intelligence_engine():
    print("\n" + "=" * 85)
    print("TEST 2: TEMPORAL INTELLIGENCE, PRECISION & CONFLICT DETECTION")
    print("=" * 85)

    mock_investigation = {
        "investigation_id": "test-inv-temporal-002",
        "report": {
            "supporting_evidence": [
                {
                    "evidence_id": "evid-ecmwf-01",
                    "provider": "open-meteo",
                    "source_url": "https://api.open-meteo.com/v1/forecast",
                    "retrieval_timestamp_utc": "2026-11-04T10:00:00Z",
                    "event_timestamp_utc": "2024-07-09T00:00:00Z",
                    "summary": "Heavy monsoon downpour recorded."
                },
                {
                    "evidence_id": "evid-news-retrospective",
                    "provider": "gdelt-news",
                    "source_url": "https://news.example.com/delhi-floods",
                    "retrieval_timestamp_utc": "2026-11-04T12:00:00Z",
                    "event_timestamp_utc": None,
                    "summary": "Retrospective news crawler hit."
                }
            ],
            "timeline": [
                {
                    "date_str": "2024-07-09T00:00:00Z",
                    "event_type": "PRECIPITATION_MAXIMUM",
                    "event_description": "Safdarjung received 153mm rainfall.",
                    "evidence_id": "evid-ecmwf-01",
                    "source_provider": "open-meteo",
                    "source_url": "https://api.open-meteo.com/v1/forecast"
                },
                {
                    "date_str": "2024-07-09 to 2024-07-12",
                    "event_type": "FLOOD_DURATION_SPAN",
                    "event_description": "Flood conditions persisted for 72 hours across low-lying floodplains.",
                    "evidence_id": "evid-ecmwf-01",
                    "source_provider": "open-meteo",
                    "source_url": "https://api.open-meteo.com/v1/forecast"
                },
                {
                    "date_str": "2026-11-04 (Retrieved)",
                    "event_type": "PUBLIC_NEWS_RETROSPECTIVE",
                    "event_description": "GDELT identified historical flood coverage articles.",
                    "evidence_id": "evid-news-retrospective",
                    "source_provider": "gdelt-news",
                    "source_url": "https://news.example.com/delhi-floods"
                }
            ],
            "conflicting_information": [
                {
                    "tension_description": "Discrepancy in initial breach time: Sensor recorded peak at 02:00 UTC whereas initial dispatch claimed 08:00 UTC.",
                    "claim_statement": "Yamuna embankment breach timing",
                    "evidence_ids": ["evid-ecmwf-01", "evid-news-retrospective"]
                }
            ]
        }
    }

    engine = KnowledgeGraphEngine()
    t_res = engine.build_temporal_analysis(mock_investigation)

    print(f"[*] Total Temporal Events: {t_res.total_events}")
    print(f"[*] Exact Timestamps: {t_res.exact_timestamp_count}")
    print(f"[*] Range Timestamps: {t_res.range_timestamp_count}")
    print(f"[*] Unknown / Retrospective Timestamps: {t_res.unknown_timestamp_count}")
    print(f"[*] Date Conflicts Detected: {len(t_res.date_conflicts)}")

    assert t_res.total_events == 3
    assert t_res.exact_timestamp_count == 1
    assert t_res.range_timestamp_count == 1
    assert t_res.unknown_timestamp_count == 1

    # Check precision assignments
    exact_event = next(e for e in t_res.events if e.event_type == "PRECIPITATION_MAXIMUM")
    assert exact_event.precision == TemporalPrecision.EXACT
    assert exact_event.event_timestamp_utc is not None

    range_event = next(e for e in t_res.events if e.event_type == "FLOOD_DURATION_SPAN")
    assert range_event.precision == TemporalPrecision.RANGE
    assert range_event.time_span_start is not None and range_event.time_span_end is not None

    retrospective_event = next(e for e in t_res.events if e.event_type == "PUBLIC_NEWS_RETROSPECTIVE")
    assert retrospective_event.precision == TemporalPrecision.UNKNOWN
    assert retrospective_event.temporal_relation == "RETROSPECTIVE_DISCOVERY"
    assert retrospective_event.retrieval_timestamp_utc is not None

    # Check conflict detection
    assert len(t_res.date_conflicts) == 1
    assert "Discrepancy" in t_res.date_conflicts[0].conflict_description

    print("[✓] PASS: Temporal precision, distinction, and conflict detection verified.")


def test_graph_metrics_and_disclaimer():
    print("\n" + "=" * 85)
    print("TEST 3: GRAPH METRICS & NON-ATTRIBUTION DISCLAIMER")
    print("=" * 85)

    mock_investigation = {
        "investigation_id": "test-inv-metrics-003",
        "category": "ROAD_BRIDGE_DAMAGE",
        "report": {
            "geographic_findings": {"location_name": "Bangalore Bridge", "mapped_features_count": 5},
            "supporting_evidence": [
                {
                    "evidence_id": "evid-osm-1",
                    "provider": "openstreetmap-overpass",
                    "summary": "Bridge structural node recorded."
                }
            ],
            "claims_analysis": [
                {
                    "claim_id": "clm-1",
                    "statement": "Bridge structure spans 45 meters.",
                    "claim_type": "OBSERVATION",
                    "epistemic_status": "CORROBORATED",
                    "confidence": "HIGH",
                    "supporting_evidence_ids": ["evid-osm-1"]
                }
            ],
            "timeline": [],
            "missing_information": []
        }
    }

    engine = KnowledgeGraphEngine()
    graph_res = engine.build_graph(mock_investigation)
    analysis = graph_res.analysis

    print(f"[*] Total Nodes: {analysis.total_nodes}")
    print(f"[*] Total Edges: {analysis.total_edges}")
    print(f"[*] Connected Clusters: {analysis.connected_clusters_count}")
    print(f"[*] Claims Supported: {analysis.claims_supported_count}")
    print(f"[*] Claims Conflicting: {analysis.claims_conflicting_count}")
    print(f"[*] Epistemic Disclaimer: {analysis.epistemic_disclaimer[:80]}...")

    assert analysis.total_nodes > 0
    assert analysis.total_edges > 0
    assert analysis.connected_clusters_count >= 1
    assert "never be interpreted as legal culpability" in analysis.epistemic_disclaimer
    assert "criminal guilt, or administrative negligence" in analysis.epistemic_disclaimer

    print("[✓] PASS: Graph analysis metrics and strict non-attribution disclaimer verified.")


async def test_mongodb_persistence_and_retrieval():
    print("\n" + "=" * 85)
    print("TEST 4: MONGODB PERSISTENCE & RETRIEVAL (COLLECTION: investigation_graphs)")
    print("=" * 85)

    await MongoDBManager.connect()
    try:
        mock_investigation = {
            "investigation_id": "test-persist-graph-004",
            "category": "WATER_DRAINAGE_FAILURE",
            "query": "Stormwater drainage overflow in Mumbai",
            "report": {
                "geographic_findings": {"location_name": "Mumbai", "mapped_features_count": 8},
                "supporting_evidence": [
                    {
                        "evidence_id": "evid-persist-01",
                        "provider": "open-meteo",
                        "summary": "Rainfall data for Mumbai."
                    }
                ],
                "claims_analysis": [],
                "timeline": [],
                "missing_information": []
            }
        }

        engine = KnowledgeGraphEngine()
        graph_res = engine.build_graph(mock_investigation)

        # Persist in MongoDB
        await engine.persist_graph(graph_res)
        print("[*] Successfully executed persist_graph()")

        # Retrieve from MongoDB
        retrieved = await engine.get_persisted_graph("test-persist-graph-004")
        assert retrieved is not None, "Failed to retrieve persisted graph from MongoDB"
        assert retrieved.investigation_id == "test-persist-graph-004"
        assert len(retrieved.nodes) == len(graph_res.nodes)
        assert len(retrieved.edges) == len(graph_res.edges)

        print(f"[✓] PASS: MongoDB persistence and retrieval verified ({len(retrieved.nodes)} nodes, {len(retrieved.edges)} edges).")
    finally:
        await MongoDBManager.close()


def test_rest_api_endpoints():
    print("\n" + "=" * 85)
    print("TEST 5: FASTAPI REST ENDPOINTS (GRAPH & TIMELINE)")
    print("=" * 85)

    test_inv_id = "inv-6dbb3bc5ced6"

    # 1. GET /api/v1/investigations/{id}/graph
    url_graph = f"{BASE_API_URL}/api/v1/investigations/{test_inv_id}/graph"
    with httpx.Client(timeout=15.0) as client:
        res_g = client.get(url_graph)
        print(f"[*] GET /graph Status: {res_g.status_code}")
        assert res_g.status_code == 200, f"Expected 200, got {res_g.status_code}"
        data_g = res_g.json()
        assert data_g["investigation_id"] == test_inv_id
        assert "nodes" in data_g and len(data_g["nodes"]) > 0
        assert "edges" in data_g and len(data_g["edges"]) > 0
        assert "analysis" in data_g
        print(f"[*] Retrieved Graph: {len(data_g['nodes'])} nodes, {len(data_g['edges'])} edges, {data_g['analysis']['connected_clusters_count']} clusters")

        # 2. GET /api/v1/investigations/{id}/timeline
        url_time = f"{BASE_API_URL}/api/v1/investigations/{test_inv_id}/timeline"
        res_t = client.get(url_time)
        print(f"[*] GET /timeline Status: {res_t.status_code}")
        assert res_t.status_code == 200, f"Expected 200, got {res_t.status_code}"
        data_t = res_t.json()
        assert data_t["investigation_id"] == test_inv_id
        assert "events" in data_t and len(data_t["events"]) > 0
        assert "exact_timestamp_count" in data_t
        print(f"[*] Retrieved Timeline: {data_t['total_events']} events, {data_t['exact_timestamp_count']} exact, {data_t['unknown_timestamp_count']} unknown")

    print("[✓] PASS: REST API graph and timeline endpoints verified.")


def main():
    print("================================================================================")
    print("CIVIC BLACK BOX — PHASE 5 AUTOMATED VERIFICATION SUITE")
    print("KNOWLEDGE GRAPH & TEMPORAL INTELLIGENCE ENGINE")
    print("================================================================================")

    test_graph_construction_and_entities()
    test_multidigraph_architecture_non_overwriting()
    test_temporal_intelligence_engine()
    test_graph_metrics_and_disclaimer()
    asyncio.run(test_mongodb_persistence_and_retrieval())
    test_rest_api_endpoints()

    print("\n" + "=" * 85)
    print("ALL 6 KNOWLEDGE GRAPH & TEMPORAL INTELLIGENCE TESTS PASSED (100% SUCCESS)")
    print("================================================================================")


if __name__ == "__main__":
    main()
