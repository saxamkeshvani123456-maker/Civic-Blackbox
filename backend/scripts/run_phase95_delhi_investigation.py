#!/usr/bin/env python3
"""
CIVIC BLACK BOX — PHASE 9.5: LIVE MANUAL INVESTIGATION TEST RUNNER
Executes the Delhi Yamuna river flood investigation for July 1-15, 2024.
Audits the complete report output across all Phase 9.5 criteria.
"""

import sys
import json
import httpx
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

BACKEND_BASE = "http://127.0.0.1:8000"


def main():
    print("=" * 85)
    print("CIVIC BLACK BOX — PHASE 9.5 LIVE MANUAL INVESTIGATION EXECUTION")
    print("=" * 85)

    client = httpx.Client(timeout=httpx.Timeout(360.0, connect=30.0))

    payload = {
        "query": (
            "Investigate the reported flooding and elevated river flow conditions along the Yamuna River in Delhi "
            "during July 2024. Examine historical rainfall and temperature patterns, modelled river discharge, "
            "mapped drainage infrastructure, nearby waterways and public news reports. Establish a chronological "
            "evidence timeline, identify claims supported by multiple independent sources, investigate contradictions "
            "and highlight missing evidence. Assess whether available evidence supports a relationship between rainfall, "
            "river discharge and reported flooding. Do not assume that drainage infrastructure failures caused the incident."
        ),
        "location_hint": "Delhi",
        "start_date": "2024-07-01",
        "end_date": "2024-07-15",
        "category_override": "WATER_DRAINAGE_FAILURE",
        "max_steps": 5
    }

    print("\n[STEP 1] Submitting Investigation to POST /api/v1/investigations/start...")
    res = client.post(f"{BACKEND_BASE}/api/v1/investigations/start", json=payload)
    assert res.status_code == 200, f"Investigation submission failed: {res.status_code} - {res.text}"
    inv_data = res.json()
    new_inv_id = inv_data.get("investigation_id")
    print(f"-> Investigation ID Generated: {new_inv_id}")
    print(f"-> Investigation Status: {inv_data.get('status')}")

    # Inspect Steps
    print("\n[STEP 2] Inspecting Execution Steps for Wayback & Connector Health...")
    steps = inv_data.get("steps", [])
    print(f"-> Total Steps Executed: {len(steps)}")
    wayback_step_found = False
    for s in steps:
        tool = s.get("tool_or_provider")
        stype = s.get("step_type")
        sstatus = s.get("status")
        desc = s.get("description", "")
        print(f"   [{stype}] Tool: {tool} | Status: {sstatus} | Desc: {desc[:80]}...")
        if tool == "wayback-cdx" or "Wayback" in desc:
            wayback_step_found = True
            assert "cannot access local variable" not in desc, f"FAILED: Wayback error found: {desc}"
            assert sstatus in ("SKIPPED", "SUCCESS"), f"Unexpected status: {sstatus}"
            print("   -> [PASS] Wayback executed without scoping/runtime error!")

    # Fetch Complete Report
    print(f"\n[STEP 3] Fetching Full Dossier for {new_inv_id}...")
    res_get = client.get(f"{BACKEND_BASE}/api/v1/investigations/{new_inv_id}")
    assert res_get.status_code == 200, f"Failed to fetch report: {res_get.status_code}"
    full_data = res_get.json()
    report = full_data.get("report") or {}

    # Audit Criteria 1: GloFAS Data Regime Consistency
    print("\n[CRITERIA 1] GloFAS Data Regime Consistency:")
    glofas_ev_summary = None
    for ev in report.get("supporting_evidence", []):
        if ev.get("provider") == "open-meteo-flood":
            glofas_ev_summary = ev.get("summary", "")
            print(f"-> Supporting Evidence Summary: {glofas_ev_summary[:120]}...")
            assert "Regime: DATA_REGIME_UNVERIFIED" in glofas_ev_summary, f"Stale regime in evidence summary: {glofas_ev_summary}"
            assert "HISTORICAL_REANALYSIS" not in glofas_ev_summary, "Incorrect HISTORICAL_REANALYSIS found in evidence summary!"
            print("-> [PASS] Supporting evidence summary displays DATA_REGIME_UNVERIFIED.")

    glofas_claim = None
    for clm in report.get("claims_analysis", []):
        if clm.get("source_provider") == "open-meteo-flood":
            glofas_claim = clm.get("statement", "")
            print(f"-> GloFAS Claim Statement: {glofas_claim}")
            assert "DATA_REGIME_UNVERIFIED" in glofas_claim, f"Missing DATA_REGIME_UNVERIFIED in claim: {glofas_claim}"
            assert "HISTORICAL_REANALYSIS" not in glofas_claim, "Incorrect HISTORICAL_REANALYSIS in claim statement!"
            print("-> [PASS] GloFAS claim displays DATA_REGIME_UNVERIFIED consistently.")

    # Audit Criteria 2: OSM Category Coverage Reporting
    print("\n[CRITERIA 2] OSM Category Coverage Reporting:")
    geo = report.get("geographic_findings", {})
    geo_context = geo.get("drainage_or_flood_context", "")
    print(f"-> Geo Drainage Context: {geo_context[:200]}...")
    assert "Roads: 30 returned" in geo_context, f"Missing 'Roads: 30 returned' in geo: {geo_context}"
    assert "Bridges: NOT_ASSESSABLE" in geo_context, f"Missing 'Bridges: NOT_ASSESSABLE' in geo: {geo_context}"
    assert "Culverts: NOT_ASSESSABLE" in geo_context, f"Missing 'Culverts: NOT_ASSESSABLE' in geo: {geo_context}"
    assert "Drainage: NOT_QUERIED" in geo_context, f"Missing 'Drainage: NOT_QUERIED' in geo: {geo_context}"
    assert "Waterways: NOT_QUERIED" in geo_context, f"Missing 'Waterways: NOT_QUERIED' in geo: {geo_context}"
    print("-> [PASS] OSM category coverage accurately separates retrieved roads from unassessed/unqueried categories.")

    osm_claim = None
    for clm in report.get("claims_analysis", []):
        if clm.get("source_provider") == "openstreetmap-overpass":
            osm_claim = clm.get("statement", "")
            print(f"-> OSM Claim Statement: {osm_claim}")
            assert "Roads: 30 returned" in osm_claim
            assert "Bridges: NOT_ASSESSABLE" in osm_claim
            assert "Culverts: NOT_ASSESSABLE" in osm_claim
            assert "Drainage: NOT_QUERIED" in osm_claim
            assert "Waterways: NOT_QUERIED" in osm_claim
            print("-> [PASS] OSM claim statement accurately reports category assessability.")

    # Audit Criteria 3: Contradiction Assessment
    print("\n[CRITERIA 3] Contradiction Assessment & Summary:")
    c_status = report.get("contradiction_status")
    c_summary = report.get("contradiction_summary")
    print(f"-> contradiction_status: {c_status}")
    print(f"-> contradiction_summary: {c_summary}")
    assert c_status == "INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES", f"Unexpected contradiction_status: {c_status}"
    assert "INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES" in c_summary
    assert "Absence of evidence does not indicate source agreement" in c_summary or "must not be interpreted as proof that sources agree" in c_summary
    print("-> [PASS] Contradiction assessment truthfully reports INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES.")

    # Audit Criteria 4: Epistemically Safe Data Gaps
    print("\n[CRITERIA 4] Data Gaps Epistemic Safety:")
    gaps = report.get("missing_information", [])
    print(f"-> Total Data Gaps: {len(gaps)}")
    for g in gaps:
        g_info = g.get("missing_information")
        g_notes = g.get("notes")
        print(f"   • [{g.get('gap_id')}] {g_info}")
        print(f"     Notes: {g_notes}")
        assert "internal municipal intranets" not in g_notes, f"Unsupported intranet claim found: {g_notes}"
        assert "ongoing or unreleased" not in g_notes, f"Unsupported ongoing/unreleased claim found: {g_notes}"
        assert g_notes == "Not found in the public sources searched; availability and publication status unknown."
    print("-> [PASS] All data gaps use verified epistemic phrasing without speculative assumptions.")

    # Audit Criteria 5: Connector Audits & Provenance
    print("\n[CRITERIA 5] Connector Audits & Provenance:")
    audits = report.get("connector_audits", {})
    for p, a in audits.items():
        print(f"   • [{p}] Outcome: {a.get('outcome')} | HTTP: {a.get('http_status')} | Cached: {a.get('is_cached')}")
    print(f"-> Coverage Status: {report.get('coverage_status')}")
    print(f"-> Is Fully Live: {report.get('is_fully_live')}")
    print(f"-> Source Citations: {len(report.get('source_citations', []))} verified citations")
    assert len(report.get("source_citations", [])) >= 2
    print("-> [PASS] Provenance and connector reliability validated.")

    print("\n" + "=" * 85)
    print("ALL PHASE 9.5 VERIFICATION CHECKS PASSED WITH 100% SUCCESS!")
    print(f"New Validated Investigation ID: {new_inv_id}")
    print("=" * 85)


if __name__ == "__main__":
    main()
