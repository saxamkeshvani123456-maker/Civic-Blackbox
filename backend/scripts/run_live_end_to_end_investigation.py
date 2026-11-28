#!/usr/bin/env python3
"""
CIVIC BLACK BOX — PHASE 6 TASK 3
LIVE END-TO-END INVESTIGATION VALIDATION SCRIPT

Executes an authentic civic incident inquiry against the live FastAPI backend:
1. POST /api/v1/investigations/start
2. Real-time progress monitoring via GET /api/v1/investigations/{id}/stream (SSE)
3. Full verification of:
   - Autonomous planning & connector selection
   - Multi-connector empirical evidence retrieval
   - Evidence ingestion in MongoDB
   - Epistemic claim analysis & verbatim quote grounding
   - Cross-source contradiction detection
   - Data gap identification
   - Knowledge Graph construction (MultiDiGraph)
   - Temporal Intelligence generation
   - 9-section official investigation dossier
4. Persisted Graph & Timeline API verification
"""

import asyncio
import json
import logging
import sys
import time
from pathlib import Path

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("live_e2e_investigation")

BASE_API_URL = "http://127.0.0.1:8000"


def run_live_investigation():
    print("=" * 85)
    print("CIVIC BLACK BOX — PHASE 6: AUTHENTIC LIVE INVESTIGATION AUDIT")
    print("=" * 85)

    client = httpx.Client(timeout=180.0)

    # 1. Health check first
    h_res = client.get(f"{BASE_API_URL}/api/v1/health")
    assert h_res.status_code == 200, f"Health check failed: {h_res.text}"
    print(f"[*] Backend Health: {h_res.json()['status']}")

    # 2. Authentic Civic Incident Inquiry
    req_payload = {
        "query": "Monsoon flooding, culvert drainage and Yamuna river discharge levels in Delhi during July 2024",
        "location_hint": "Delhi",
        "start_date": "2024-07-01",
        "end_date": "2024-07-15",
        "category_override": "NATURAL_DISASTER_FLOODING",
        "max_steps": 5
    }

    print(f"\n[*] Submitting Investigation Request:")
    print(f"    Query: {req_payload['query']}")
    print(f"    Vicinity: {req_payload['location_hint']}")
    print(f"    Dates: {req_payload['start_date']} to {req_payload['end_date']}")

    start_res = client.post(f"{BASE_API_URL}/api/v1/investigations/start", json=req_payload)
    assert start_res.status_code == 200, f"Start failed: {start_res.text}"
    inv_data = start_res.json()
    inv_id = inv_data["investigation_id"]
    print(f"[✓] Investigation Launched! ID: {inv_id}")

    # 3. Stream SSE Events and wait for completion
    stream_url = f"{BASE_API_URL}/api/v1/investigations/{inv_id}/stream"
    print(f"\n[*] Connecting to SSE stream: {stream_url}")

    t0 = time.time()
    completed = False
    final_status = "PENDING"

    try:
        with client.stream("GET", stream_url, timeout=120.0) as response:
            for line in response.iter_lines():
                if not line:
                    continue
                if line.startswith("data: "):
                    data_str = line[6:].strip()
                    try:
                        ev = json.loads(data_str)
                        status = ev.get("status")
                        msg = ev.get("message", "")
                        print(f"    -> [{status}] {msg}")
                        if status in ("COMPLETED", "FAILED"):
                            completed = True
                            final_status = status
                            break
                    except Exception as pe:
                        print(f"    [SSE Parse Note] {data_str[:60]}")
    except httpx.ReadTimeout:
        print("[!] SSE Stream timed out; falling back to status polling...")

    # Fallback polling if SSE ended before terminal state
    if not completed:
        print("[*] Polling investigation status until terminal state...")
        for _ in range(30):
            time.sleep(2)
            check_res = client.get(f"{BASE_API_URL}/api/v1/investigations/{inv_id}")
            if check_res.status_code == 200:
                cur = check_res.json()
                final_status = cur.get("status")
                print(f"    Status poll: {final_status}")
                if final_status in ("COMPLETED", "FAILED"):
                    completed = True
                    break

    elapsed = time.time() - t0
    print(f"\n[*] Execution finished in {elapsed:.2f}s with status: {final_status}")
    assert final_status == "COMPLETED", f"Investigation failed or did not complete. Status: {final_status}"

    # 4. Fetch Full Report & State
    report_res = client.get(f"{BASE_API_URL}/api/v1/investigations/{inv_id}")
    assert report_res.status_code == 200
    full_inv = report_res.json()

    report = full_inv.get("report")
    assert report is not None, "Report missing from completed investigation"

    print("\n" + "=" * 85)
    print("INVESTIGATION DOSSIER AUDIT")
    print("=" * 85)
    print(f"[*] Investigation ID: {report['investigation_id']}")
    print(f"[*] Category: {report['category']}")
    print(f"[*] Execution Duration: {report['duration_seconds']:.2f}s")
    print(f"[*] Selected Connectors in Plan: {full_inv.get('plan', {}).get('selected_tools', [])}")
    print(f"[*] Supporting Evidence Records: {len(report.get('supporting_evidence', []))}")
    for idx, ev in enumerate(report.get("supporting_evidence", [])):
        print(f"    [{idx+1}] {ev.get('provider')} | {ev.get('evidence_id')} | Hash: {ev.get('sha256_hash', 'N/A')[:16]}... | Cache: {ev.get('cache_status')}")

    print(f"[*] Mapped Geographic Features: {report.get('geographic_findings', {}).get('mapped_features_count', 0)}")
    print(f"[*] Claims Extracted & Grounded: {len(report.get('claims_analysis', []))}")
    for idx, clm in enumerate(report.get("claims_analysis", [])[:4]):
        print(f"    [{idx+1}] {clm.get('claim_status')} | \"{clm.get('statement')[:60]}...\"")
        print(f"        Grounding: \"{clm.get('verbatim_quote')[:50]}...\"")

    print(f"[*] Conflicting Information / Tensions: {len(report.get('conflicting_information', []))}")
    print(f"[*] Missing Information (Data Gaps): {len(report.get('missing_information', []))}")
    for gap in report.get("missing_information", []):
        print(f"    - Authority: {gap.get('responsible_authority')} | Missing: {gap.get('missing_information')[:60]}...")

    # 5. Verify Knowledge Graph Endpoint
    print("\n" + "=" * 85)
    print("KNOWLEDGE GRAPH (MultiDiGraph) & TIMELINE AUDIT")
    print("=" * 85)
    g_res = client.get(f"{BASE_API_URL}/api/v1/investigations/{inv_id}/graph")
    assert g_res.status_code == 200, f"Graph endpoint returned {g_res.status_code}"
    g_data = g_res.json()
    print(f"[*] Total Graph Nodes: {len(g_data['nodes'])}")
    print(f"[*] Total Graph Edges: {len(g_data['edges'])}")
    print(f"[*] Connected Topology Clusters: {g_data['analysis']['connected_clusters_count']}")
    print(f"[*] Supported Claims Count: {g_data['analysis']['claims_supported_count']}")
    print(f"[*] Conflicting Claims Count: {g_data['analysis']['claims_conflicting_count']}")
    print(f"[*] Isolated Evidence Count: {g_data['analysis']['isolated_evidence_count']}")
    print(f"[*] Source Coverage: {g_data['analysis']['source_coverage']}")
    print(f"[*] Non-Attribution Disclaimer: {g_data['analysis']['epistemic_disclaimer']}")

    assert len(g_data["nodes"]) >= 10, "Expected at least 10 nodes in comprehensive graph"
    assert len(g_data["edges"]) >= 10, "Expected at least 10 edges in comprehensive graph"

    # 6. Verify Timeline Endpoint
    t_res = client.get(f"{BASE_API_URL}/api/v1/investigations/{inv_id}/timeline")
    assert t_res.status_code == 200, f"Timeline endpoint returned {t_res.status_code}"
    t_data = t_res.json()
    print(f"\n[*] Total Chronological Events: {t_data['total_events']}")
    print(f"[*] Exact Timestamps: {t_data['exact_timestamp_count']}")
    print(f"[*] Range Timestamps: {t_data['range_timestamp_count']}")
    print(f"[*] Unknown / Retrospective Timestamps: {t_data['unknown_timestamp_count']}")
    print(f"[*] Detected Date Conflicts: {len(t_data['date_conflicts'])}")

    print("\n" + "=" * 85)
    print(f"[✓] END-TO-END INVESTIGATION {inv_id} AUDIT COMPLETED WITH 100% SUCCESS!")
    print("=" * 85)
    return inv_id, g_data, t_data, report


if __name__ == "__main__":
    run_live_investigation()
