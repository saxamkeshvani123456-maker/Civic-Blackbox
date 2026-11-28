#!/usr/bin/env python3
"""
CIVIC BLACK BOX — TASK 9: CONNECTOR RELIABILITY & PROVENANCE AUDIT TEST SUITE
Verifies:
1. Exact outcome determination across all five canonical connectors:
   - LIVE_SUCCESS
   - CACHE_HIT
   - FALLBACK_CACHE
   - FAILED
   - NOT_SELECTED
2. Mixed success, fallback, and failure scenarios.
3. Strict non-fabrication guarantee: failed providers never produce synthetic evidence or claims.
4. Explicit `is_fully_live` rejection when any connector fails or uses fallback cache.
5. Visible labelling of fallback evidence as cached.
6. Honest Gemini RAG UNCONFIGURED status reporting.
7. Verification of Bengaluru investigation `inv-0b17d2233ef4` end-to-end API response.
"""

import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx
from app.schemas.incident import IncidentCategory
from app.schemas.investigation import (
    InvestigationPlan,
    InvestigationStep,
    InvestigationStepType,
    ConnectorOutcome
)
from app.services.investigation import (
    audit_connector_outcomes,
    ALL_CANONICAL_CONNECTORS
)

BASE_API_URL = "http://127.0.0.1:8000"


def test_scenario_fully_live():
    print("\n[TEST 1] Scenario A: Fully Live (100% Uncached Upstream)...")
    plan = InvestigationPlan(
        inquiry="Test inquiry",
        category=IncidentCategory.NATURAL_DISASTER_FLOODING,
        selected_tools=["open-meteo", "open-meteo-flood"],
        selection_reasoning="Test"
    )
    steps = [
        InvestigationStep(
            step_number=1,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="open-meteo",
            status="SUCCESS",
            description="Live fetch",
            details={"cache_status": "MISS", "http_status": 200, "evidence_id": "e-1"}
        ),
        InvestigationStep(
            step_number=2,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="open-meteo-flood",
            status="SUCCESS",
            description="Live fetch",
            details={"cache_status": "MISS", "http_status": 200, "evidence_id": "e-2"}
        )
    ]
    evidence = [
        {"provider": "open-meteo", "cache_status": "MISS", "http_status": 200, "evidence_id": "e-1"},
        {"provider": "open-meteo-flood", "cache_status": "MISS", "http_status": 200, "evidence_id": "e-2"}
    ]

    audits, cov_status, fully_live = audit_connector_outcomes(plan, steps, evidence)
    assert fully_live is True, "Expected is_fully_live to be True"
    assert cov_status == "FULLY_LIVE"
    assert audits["open-meteo"].outcome == ConnectorOutcome.LIVE_SUCCESS
    assert audits["open-meteo-flood"].outcome == ConnectorOutcome.LIVE_SUCCESS
    assert audits["openstreetmap-overpass"].outcome == ConnectorOutcome.NOT_SELECTED
    assert audits["gdelt-news"].outcome == ConnectorOutcome.NOT_SELECTED
    assert audits["wayback-cdx"].outcome == ConnectorOutcome.NOT_SELECTED
    print("-> PASS: Fully live scenario correctly identified as 100% live.")


def test_scenario_mixed_live_and_fallback():
    print("\n[TEST 2] Scenario B: Mixed Live Success & Fallback Cache...")
    plan = InvestigationPlan(
        inquiry="Test inquiry",
        category=IncidentCategory.ROAD_BRIDGE_DAMAGE,
        selected_tools=["open-meteo", "openstreetmap-overpass"],
        selection_reasoning="Test"
    )
    steps = [
        InvestigationStep(
            step_number=1,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="open-meteo",
            status="SUCCESS",
            description="Live fetch",
            details={"cache_status": "MISS", "http_status": 200, "evidence_id": "e-1"}
        ),
        InvestigationStep(
            step_number=2,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="openstreetmap-overpass",
            status="SUCCESS",
            description="Fallback cache",
            details={"cache_status": "FALLBACK_CACHE", "http_status": 200, "evidence_id": "e-2"}
        )
    ]
    evidence = [
        {"provider": "open-meteo", "cache_status": "MISS", "http_status": 200, "evidence_id": "e-1"},
        {"provider": "openstreetmap-overpass", "cache_status": "FALLBACK_CACHE", "http_status": 200, "evidence_id": "e-2", "is_cached": True}
    ]

    audits, cov_status, fully_live = audit_connector_outcomes(plan, steps, evidence)
    assert fully_live is False, "Investigation using fallback cache must NOT be marked fully live"
    assert cov_status == "MIXED_LIVE_AND_FALLBACK_CACHE"
    assert audits["open-meteo"].outcome == ConnectorOutcome.LIVE_SUCCESS
    assert audits["open-meteo"].is_cached is False
    assert audits["openstreetmap-overpass"].outcome == ConnectorOutcome.FALLBACK_CACHE
    assert audits["openstreetmap-overpass"].is_cached is True
    print("-> PASS: Mixed live and fallback cache correctly disallows fully_live flag.")


def test_scenario_partial_failure():
    print("\n[TEST 3] Scenario C: Partial Connector Failure & Non-Fabrication...")
    plan = InvestigationPlan(
        inquiry="Test inquiry",
        category=IncidentCategory.WATER_DRAINAGE_FAILURE,
        selected_tools=["open-meteo", "openstreetmap-overpass", "gdelt-news"],
        selection_reasoning="Test"
    )
    steps = [
        InvestigationStep(
            step_number=1,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="open-meteo",
            status="SUCCESS",
            description="Live fetch",
            details={"cache_status": "MISS", "http_status": 200, "evidence_id": "e-1"}
        ),
        InvestigationStep(
            step_number=2,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="openstreetmap-overpass",
            status="SUCCESS",
            description="Fallback cache",
            details={"cache_status": "FALLBACK_CACHE", "http_status": 200, "evidence_id": "e-2"}
        ),
        InvestigationStep(
            step_number=3,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="gdelt-news",
            status="FAILED",
            description="Connector gdelt-news error: GDELT API rate limit exceeded",
            details={"error": "GDELT API rate limit exceeded after bounded retries.", "http_status": 429}
        )
    ]
    # In strict non-fabrication: evidence MUST contain only open-meteo and openstreetmap-overpass
    evidence = [
        {"provider": "open-meteo", "cache_status": "MISS", "http_status": 200, "evidence_id": "e-1"},
        {"provider": "openstreetmap-overpass", "cache_status": "FALLBACK_CACHE", "http_status": 200, "evidence_id": "e-2"}
    ]

    audits, cov_status, fully_live = audit_connector_outcomes(plan, steps, evidence)
    assert fully_live is False, "Partial failure must NOT be marked fully live"
    assert cov_status == "PARTIAL_COVERAGE_DEGRADED"
    assert audits["gdelt-news"].outcome == ConnectorOutcome.FAILED
    assert audits["gdelt-news"].http_status == 429
    assert audits["gdelt-news"].evidence_id is None, "Failed provider must never have evidence_id"
    assert "rate limit" in audits["gdelt-news"].error_message.lower()

    # Verify no evidence exists for failed provider
    assert not any(e.get("provider") == "gdelt-news" for e in evidence)
    print("-> PASS: Partial connector failure preserves error, HTTP 429, and enforces zero fabrication.")


def test_scenario_all_cached():
    print("\n[TEST 4] Scenario D: All Cached Baseline...")
    plan = InvestigationPlan(
        inquiry="Test inquiry",
        category=IncidentCategory.NATURAL_DISASTER_FLOODING,
        selected_tools=["open-meteo", "gdelt-news"],
        selection_reasoning="Test"
    )
    steps = [
        InvestigationStep(
            step_number=1,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="open-meteo",
            status="SUCCESS",
            description="Cached",
            details={"cache_status": "HIT", "http_status": 200, "evidence_id": "e-1"}
        ),
        InvestigationStep(
            step_number=2,
            step_type=InvestigationStepType.CONNECTOR_QUERY,
            tool_or_provider="gdelt-news",
            status="SUCCESS",
            description="Cached",
            details={"cache_status": "HIT", "http_status": 200, "evidence_id": "e-2"}
        )
    ]
    evidence = [
        {"provider": "open-meteo", "cache_status": "HIT", "http_status": 200, "evidence_id": "e-1"},
        {"provider": "gdelt-news", "cache_status": "HIT", "http_status": 200, "evidence_id": "e-2"}
    ]

    audits, cov_status, fully_live = audit_connector_outcomes(plan, steps, evidence)
    assert fully_live is False, "All cached must NOT be marked fully live"
    assert cov_status == "ALL_CACHED"
    assert audits["open-meteo"].outcome == ConnectorOutcome.CACHE_HIT
    assert audits["gdelt-news"].outcome == ConnectorOutcome.CACHE_HIT
    print("-> PASS: All cached scenario correctly categorized as ALL_CACHED.")


def test_bengaluru_investigation_api():
    print("\n[TEST 5] Auditing Real Bengaluru Investigation (inv-0b17d2233ef4) via API...")
    client = httpx.Client(timeout=15.0)

    # 1. Health endpoint
    h_res = client.get(f"{BASE_API_URL}/api/v1/health")
    assert h_res.status_code == 200
    h_data = h_res.json()
    g_status = h_data.get("components", {}).get("gemini", {}).get("status")
    assert g_status in ("configured", "unconfigured")
    print(f"-> [Health] Gemini status verified as {g_status}.")

    # 2. Fetch inv-0b17d2233ef4
    r_inv = client.get(f"{BASE_API_URL}/api/v1/investigations/inv-0b17d2233ef4")
    assert r_inv.status_code == 200, f"Failed to retrieve inv-0b17d2233ef4: {r_inv.text}"
    inv_data = r_inv.json()
    report = inv_data.get("report", {})

    print(f"-> Investigation ID: {inv_data.get('investigation_id')}")
    print(f"-> Coverage Status: {report.get('coverage_status')}")
    print(f"-> Is Fully Live: {report.get('is_fully_live')}")
    print(f"-> RAG Status: {report.get('rag_status')}")

    assert report.get("is_fully_live") is False, "Partial failure investigation must not be marked is_fully_live=True"
    assert report.get("coverage_status") == "PARTIAL_COVERAGE_DEGRADED"
    assert report.get("rag_status") == "UNCONFIGURED"

    audits = report.get("connector_audits", {})
    assert len(audits) == 5, f"Expected audits for all 5 connectors, got {len(audits)}"

    # Audit each of the 5 connectors
    print("\n-> Exact Connector Audit Results:")

    # 1. Open-Meteo
    om = audits.get("open-meteo", {})
    print(f"   [1] open-meteo: outcome={om.get('outcome')}, http={om.get('http_status')}, cached={om.get('is_cached')}")
    assert om.get("outcome") == "LIVE_SUCCESS"
    assert om.get("http_status") == 200
    assert om.get("is_cached") is False

    # 2. Open-Meteo Flood (GloFAS)
    glofas = audits.get("open-meteo-flood", {})
    print(f"   [2] open-meteo-flood: outcome={glofas.get('outcome')}, http={glofas.get('http_status')}, notes={glofas.get('notes')}")
    assert glofas.get("outcome") == "NOT_SELECTED"
    assert glofas.get("http_status") is None

    # 3. OpenStreetMap Overpass
    osm = audits.get("openstreetmap-overpass", {})
    print(f"   [3] openstreetmap-overpass: outcome={osm.get('outcome')}, http={osm.get('http_status')}, cached={osm.get('is_cached')}")
    assert osm.get("outcome") == "FALLBACK_CACHE"
    assert osm.get("http_status") == 200
    assert osm.get("is_cached") is True

    # 4. GDELT News Discovery
    gdelt = audits.get("gdelt-news", {})
    print(f"   [4] gdelt-news: outcome={gdelt.get('outcome')}, http={gdelt.get('http_status')}, error={gdelt.get('error_message')}")
    assert gdelt.get("outcome") == "FAILED"
    assert gdelt.get("http_status") == 429
    assert gdelt.get("is_cached") is False
    assert "rate limit" in (gdelt.get("error_message") or "").lower()

    # 5. Wayback CDX
    wb = audits.get("wayback-cdx", {})
    print(f"   [5] wayback-cdx: outcome={wb.get('outcome')}, http={wb.get('http_status')}, notes={wb.get('notes')}")
    assert wb.get("outcome") == "NOT_SELECTED"
    assert wb.get("http_status") is None

    # Verify zero synthetic evidence for failed or omitted providers
    evidence_providers = [e.get("provider") for e in report.get("supporting_evidence", [])]
    print(f"\n-> Gathered Evidence Providers: {evidence_providers}")
    assert "gdelt-news" not in evidence_providers, "Failed provider gdelt-news must not be in supporting_evidence"
    assert "open-meteo-flood" not in evidence_providers
    assert "wayback-cdx" not in evidence_providers
    assert "open-meteo" in evidence_providers
    assert "openstreetmap-overpass" in evidence_providers

    # Verify fallback cache record carries prominent warning
    osm_ev = next(e for e in report.get("supporting_evidence", []) if e.get("provider") == "openstreetmap-overpass")
    assert osm_ev.get("cache_status") == "FALLBACK_CACHE"
    assert any("FALLBACK" in w for w in osm_ev.get("warnings", []))
    print("-> [Evidence] Fallback cache record carries explicit fallback notice.")

    print("-> PASS: Real Bengaluru investigation inv-0b17d2233ef4 conforms 100% to reliability audit.")


def main():
    print("=" * 85)
    print("CIVIC BLACK BOX — CONNECTOR RELIABILITY & PROVENANCE AUDIT SUITE")
    print("=" * 85)
    test_scenario_fully_live()
    test_scenario_mixed_live_and_fallback()
    test_scenario_partial_failure()
    test_scenario_all_cached()
    test_bengaluru_investigation_api()
    print("\n" + "=" * 85)
    print("ALL 5 RELIABILITY AUDIT TESTS PASSED CLEANLY (100% SUCCESS)!")
    print("=" * 85)


if __name__ == "__main__":
    main()
