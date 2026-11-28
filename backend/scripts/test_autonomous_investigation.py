#!/usr/bin/env python3
"""
CIVIC BLACK BOX — AUTONOMOUS INVESTIGATION ENGINE TEST SUITE
Comprehensive verification of:
1. Investigation planning and intelligent connector/tool selection (no indiscriminate queries).
2. End-to-end multi-connector execution loop (Open-Meteo, GloFAS, OSM, GDELT, Wayback).
3. Claim extraction and categorization (Observations vs Reported Claims vs Allegations).
4. Cross-source corroboration and contradiction/tension detection.
5. Structural empirical information gap identification (DataGaps).
6. Complete 9-section structured investigation report generation.
7. MongoDB state persistence and retrieval via GET /api/v1/investigations/{id}.
8. Server-Sent Events (SSE) streaming progress verification via GET /api/v1/investigations/{id}/stream.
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
from app.schemas.incident import IncidentCategory, EpistemicClaimStatus
from app.schemas.investigation import (
    InvestigationStartRequest,
    InvestigationResponse,
    InvestigationStatus,
    InvestigationReport,
    ClaimType
)
from app.services.investigation import InvestigationAgent

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("test_investigation")

BASE_API_URL = "http://127.0.0.1:8000"


def test_investigation_planning_and_tool_selection():
    print("\n" + "=" * 85)
    print("TEST SUITE 1: INVESTIGATION PLANNING & INTELLIGENT CONNECTOR SELECTION")
    print("=" * 85)

    agent = InvestigationAgent()

    # Case A: Weather and Flooding Inquiry
    req_flood = InvestigationStartRequest(
        query="Yamuna river flood water levels and heavy rainfall in Delhi",
        location_hint="Delhi",
        start_date="2024-07-01",
        end_date="2024-07-05"
    )
    plan_flood = agent.plan_investigation(req_flood)
    print(f"[Case A: Flood Inquiry] Category: {plan_flood.category.value}")
    print(f"  Selected Connectors: {plan_flood.selected_tools}")
    print(f"  Target Questions Count: {len(plan_flood.target_questions)}")
    assert plan_flood.category == IncidentCategory.NATURAL_DISASTER_FLOODING
    assert "open-meteo" in plan_flood.selected_tools
    assert "open-meteo-flood" in plan_flood.selected_tools
    assert "gdelt-news" in plan_flood.selected_tools
    print("[OK] Case A correctly selected atmospheric, hydrological, and news tools.")

    # Case B: Structural Bridge Damage Inquiry
    req_bridge = InvestigationStartRequest(
        query="Barapullah flyover structural bridge crack inspection and pothole damage",
        location_hint="Barapullah",
        start_date="2024-06-01",
        end_date="2024-06-15"
    )
    plan_bridge = agent.plan_investigation(req_bridge)
    print(f"\n[Case B: Bridge Damage Inquiry] Category: {plan_bridge.category.value}")
    print(f"  Selected Connectors: {plan_bridge.selected_tools}")
    assert plan_bridge.category == IncidentCategory.ROAD_BRIDGE_DAMAGE
    assert "openstreetmap-overpass" in plan_bridge.selected_tools
    assert "open-meteo-flood" not in plan_bridge.selected_tools  # Flood tool not needed for pothole/flyover
    print("[OK] Case B correctly prioritized physical infrastructure mapped baseline and omitted flood tool.")

    # Case C: Government Portal / Wayback Archive Inquiry
    req_archive = InvestigationStartRequest(
        query="Verify Delhi municipal portal notice on drainage master plan and archived gazette notifications",
        location_hint="Delhi"
    )
    plan_archive = agent.plan_investigation(req_archive)
    print(f"\n[Case C: Archive Inquiry] Selected Connectors: {plan_archive.selected_tools}")
    assert "wayback-cdx" in plan_archive.selected_tools
    print("[OK] Case C correctly included Wayback Machine archive discovery.")

    print("\n-> ALL PLANNING & TOOL SELECTION TESTS PASSED (100%).")
    return True


async def test_end_to_end_investigation_via_api():
    print("\n" + "=" * 85)
    print("TEST SUITE 2: END-TO-END AUTONOMOUS INVESTIGATION & REPORT GENERATION")
    print("=" * 85)

    inquiry_query = "Delhi Yamuna river flooding and municipal drainage overflow July 2024"
    start_payload = {
        "query": inquiry_query,
        "location_hint": "Delhi",
        "start_date": "2024-07-01",
        "end_date": "2024-07-05",
        "max_steps": 6
    }

    print(f"Launching autonomous investigation via POST /api/v1/investigations/start...")
    print(f"Inquiry: '{inquiry_query}'")

    async with httpx.AsyncClient(base_url=BASE_API_URL, timeout=180.0) as client:
        t0 = time.perf_counter()
        resp = await client.post("/api/v1/investigations/start", json=start_payload)
        elapsed_s = time.perf_counter() - t0

        print(f"-> HTTP Status: {resp.status_code} in {elapsed_s:.2f}s")
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

        data = resp.json()
        inv_id = data.get("investigation_id")
        status = data.get("status")
        print(f"-> Investigation ID: {inv_id}")
        print(f"-> Final Status:     {status}")
        assert status == "COMPLETED"

        steps = data.get("steps", [])
        print(f"-> Total Steps Executed: {len(steps)}")
        for s in steps:
            print(f"   Step {s.get('step_number')}: [{s.get('step_type'):<24}] {s.get('description')[:75]}...")

        evidence_ids = data.get("evidence_ids", [])
        print(f"-> Evidence Records Gathered: {len(evidence_ids)}")
        assert len(evidence_ids) >= 3

        report = data.get("report")
        assert report is not None, "InvestigationReport must be present in response"

        # Validate 9 Structured Report Sections
        print("\nVerifying 9 Required Report Sections:")
        # 1. Executive Summary
        exec_summary = report.get("executive_summary", "")
        print(f"  [1] Executive Summary: {exec_summary[:110]}...")
        assert len(exec_summary) > 50

        # 2. Methodology
        methodology = report.get("methodology", "")
        print(f"  [2] Methodology: {methodology[:110]}...")
        assert "Epistemic Separation" in methodology

        # 3. Timeline
        timeline = report.get("timeline", [])
        print(f"  [3] Discovered Timeline Events: {len(timeline)} event(s)")
        assert len(timeline) >= 2
        for t in timeline[:3]:
            print(f"      • {t.get('date_str')}: [{t.get('event_type')}] {t.get('event_description')[:60]}...")

        # 4. Supporting Evidence
        supporting = report.get("supporting_evidence", [])
        print(f"  [4] Supporting Evidence Records: {len(supporting)}")
        assert len(supporting) >= 3
        for sup in supporting[:2]:
            print(f"      - ID: {sup.get('evidence_id')[:16]}... | Provider: {sup.get('provider')}")

        # 5. Conflicting Information
        conflicts = report.get("conflicting_information", [])
        print(f"  [5] Conflicting Information Tensions Detected: {len(conflicts)}")

        # 6. Geographic Findings
        geo = report.get("geographic_findings", {})
        print(f"  [6] Geographic Findings: {geo.get('location_name')} | Mapped Features: {geo.get('mapped_features_count')}")
        assert geo.get("coordinates") is not None

        # 7. Missing Information (DataGaps)
        gaps = report.get("missing_information", [])
        print(f"  [7] Missing Information Gaps: {len(gaps)}")
        assert len(gaps) >= 2
        for g in gaps:
            print(f"      * {g.get('missing_information')} (Authority: {g.get('responsible_authority')})")

        # 8. Source Citations
        citations = report.get("source_citations", [])
        print(f"  [8] Source Citations: {len(citations)} citation(s)")
        assert len(citations) >= 3
        for c in citations[:3]:
            print(f"      • [{c.get('provider')}] URL: {c.get('url')[:45]}... | ID: {c.get('evidence_id')[:16]}...")

        # 9. Limitations & Warnings
        warnings = report.get("limitations_and_warnings", [])
        print(f"  [9] Limitations & Warnings: {len(warnings)} warning(s)")
        assert len(warnings) >= 3
        assert any("EPISTEMIC LIMITATION" in w for w in warnings)

        # Validate Claims Analysis
        claims = report.get("claims_analysis", [])
        print(f"\nExtracted Claims & Analysis: {len(claims)} claim(s)")
        assert len(claims) >= 3
        claim_types = {c.get("claim_type") for c in claims}
        print(f"-> Claim Types Present: {claim_types}")
        assert "OBSERVATION" in claim_types

        for c in claims[:3]:
            print(f"  [{c.get('claim_type')}] Status: {c.get('claim_status')}")
            print(f"    Statement: {c.get('statement')[:100]}...")
            print(f"    Grounding: quote='{c.get('verbatim_quote')[:50]}' (verified={c.get('evidence_grounding_verified')})")
            print(f"    Confidence: {c.get('confidence_explanation')[:90]}...")

        # -------------------------------------------------------------
        # STEP 3: State Persistence in MongoDB Verification
        # -------------------------------------------------------------
        print(f"\n[Step 3] Verifying MongoDB persistence via GET /api/v1/investigations/{inv_id}...")
        r_get = await client.get(f"/api/v1/investigations/{inv_id}")
        assert r_get.status_code == 200
        get_data = r_get.json()
        assert get_data.get("investigation_id") == inv_id
        assert get_data.get("status") == "COMPLETED"
        assert get_data.get("report", {}).get("investigation_id") == inv_id
        print(f"[OK] Investigation {inv_id} successfully persisted in MongoDB.")

        # -------------------------------------------------------------
        # STEP 4: Server-Sent Events (SSE) Streaming Progress
        # -------------------------------------------------------------
        print(f"\n[Step 4] Verifying SSE progress streaming via GET /api/v1/investigations/{inv_id}/stream...")
        r_stream = await client.get(f"/api/v1/investigations/{inv_id}/stream")
        assert r_stream.status_code == 200
        assert "text/event-stream" in r_stream.headers.get("content-type", "")
        stream_text = r_stream.text
        print(f"-> SSE Response received: {len(stream_text)} chars")
        print(f"-> Stream snippet:\n{stream_text[:160]}...")
        assert "data:" in stream_text
        assert "COMPLETED" in stream_text
        print("[OK] Server-Sent Events (SSE) endpoint verified.")

    print("\n-> ALL AUTONOMOUS INVESTIGATION TESTS PASSED (100%).")
    return True


async def main():
    print("=" * 85)
    print("CIVIC BLACK BOX: AUTONOMOUS INVESTIGATION ENGINE VERIFICATION SUITE")
    print("=" * 85)

    s1 = test_investigation_planning_and_tool_selection()
    s2 = await test_end_to_end_investigation_via_api()

    print("\n" + "=" * 85)
    if s1 and s2:
        print("ALL INVESTIGATION ENGINE TEST SUITES COMPLETED WITH 100% SUCCESS.")
    else:
        print("SOME TESTS FAILED.")
    print("=" * 85)


if __name__ == "__main__":
    asyncio.run(main())
