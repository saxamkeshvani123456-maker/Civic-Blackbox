#!/usr/bin/env python3
"""
CIVIC BLACK BOX — TASK 2: FRESH LIVE INVESTIGATION SCRIPT
Executes a completely un-cached investigation for Bengaluru:
- Inquiry: Bengaluru Bellandur lake overflow, stormwater drainage failure and road waterlogging May 2024
- Location: Bengaluru (12.9716, 77.5946)
- Evaluates genuine cache MISS status per provider
- Preserves genuine retrieval timestamps
- Audits claims, graph nodes, and temporal intelligence
"""

import asyncio
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("fresh_investigation")

BASE_API_URL = "http://127.0.0.1:8000"


def run_fresh_investigation(existing_id: str = None):
    print("=" * 85)
    print("CIVIC BLACK BOX — FRESH LIVE INVESTIGATION AUDIT (BENGALURU MAY 2024)")
    print("=" * 85)

    client = httpx.Client(timeout=httpx.Timeout(360.0, connect=30.0))

    # 1. Health check
    h_res = client.get(f"{BASE_API_URL}/api/v1/health")
    assert h_res.status_code == 200, f"Health check failed: {h_res.text}"
    print(f"[*] Backend Health: {h_res.json()['status']}")

    if existing_id:
        inv_id = existing_id
        print(f"\n[*] Auditing Existing Completed Investigation: {inv_id}")
        final_status = "COMPLETED"
    else:
        # 2. Fresh Inquiry Payload (Uncached location and dates)
        req_payload = {
            "query": "Bengaluru Bellandur lake overflow, stormwater drainage failure and road waterlogging during May 2024",
            "location_hint": "Bengaluru",
            "start_date": "2024-05-18",
            "end_date": "2024-05-24",
            "category_override": "WATER_DRAINAGE_FAILURE",
            "max_steps": 5
        }

        print(f"\n[*] Submitting Fresh Investigation Request:")
        print(f"    Query: {req_payload['query']}")
        print(f"    Location Hint: {req_payload['location_hint']}")
        print(f"    Dates: {req_payload['start_date']} to {req_payload['end_date']}")
        print(f"    Category: {req_payload['category_override']}")

        t_start = time.time()
        start_res = client.post(f"{BASE_API_URL}/api/v1/investigations/start", json=req_payload)
        assert start_res.status_code == 200, f"Start failed: {start_res.text}"
        inv_data = start_res.json()
        inv_id = inv_data["investigation_id"]
        print(f"[✓] Investigation Launched! ID: {inv_id}")

        # 3. Stream SSE Events
        stream_url = f"{BASE_API_URL}/api/v1/investigations/{inv_id}/stream"
        print(f"\n[*] Connecting to SSE stream: {stream_url}")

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
                        except Exception:
                            pass
        except httpx.ReadTimeout:
            print("[!] SSE Stream timed out; polling status...")

        if not completed:
            for _ in range(40):
                time.sleep(2)
                check_res = client.get(f"{BASE_API_URL}/api/v1/investigations/{inv_id}")
                if check_res.status_code == 200:
                    cur = check_res.json()
                    final_status = cur.get("status")
                    print(f"    Polling status: {final_status}")
                    if final_status in ("COMPLETED", "FAILED"):
                        completed = True
                        break

        elapsed = time.time() - t_start
        print(f"\n[*] Investigation execution finished in {elapsed:.2f}s with status: {final_status}")
    assert final_status == "COMPLETED", f"Investigation failed with status: {final_status}"

    # 4. Fetch Full Report & State
    report_res = client.get(f"{BASE_API_URL}/api/v1/investigations/{inv_id}")
    assert report_res.status_code == 200
    full_inv = report_res.json()
    report = full_inv.get("report")
    assert report is not None

    print("\n" + "=" * 85)
    print("FRESH INVESTIGATION EVIDENCE & CACHE STATUS BREAKDOWN")
    print("=" * 85)
    print(f"[*] Investigation ID: {report['investigation_id']}")
    print(f"[*] Category: {report['category']}")
    print(f"[*] Execution Duration: {report['duration_seconds']:.2f}s")

    evidence_list = report.get("supporting_evidence", [])
    print(f"\n[*] Total Supporting Evidence Gathered: {len(evidence_list)} records")

    cache_breakdown = {}
    for idx, ev in enumerate(evidence_list):
        prov = ev.get("provider")
        c_status = ev.get("cache_status", "UNKNOWN")
        cache_breakdown[prov] = c_status
        print(f"\n--- Provider [{idx + 1}]: {prov} ---")
        print(f"    Evidence ID: {ev.get('evidence_id')}")
        print(f"    Cache Status: {c_status}")
        print(f"    Original Source URL: {ev.get('url') or ev.get('source_url')}")
        print(f"    Content SHA-256: {ev.get('sha256_hash', 'N/A')}")
        print(f"    Retrieval Timestamp (UTC): {ev.get('retrieval_timestamp_utc')}")
        print(f"    Event Timestamp (UTC): {ev.get('event_timestamp_utc') or 'None (Retrospective / Metadata)'}")
        print(f"    License: {ev.get('license') or ev.get('specific_license')}")
        print(f"    Summary: {ev.get('summary')}")

    print("\n" + "-" * 85)
    print(f"[*] Provider Cache Summary: {cache_breakdown}")
    print("-" * 85)

    # 5. Geographic Findings
    geo = report.get("geographic_findings", {})
    coords = geo.get("coordinates") or {}
    print(f"\n[*] Geographic Findings:")
    print(f"    Vicinity Name: {geo.get('location_name')}")
    print(f"    Coordinates: Lat {coords.get('latitude')}, Lon {coords.get('longitude')}")
    print(f"    Mapped Features Count: {geo.get('mapped_features_count')}")

    # 6. Claims Analysis
    claims = report.get("claims_analysis", [])
    print(f"\n[*] Epistemic Claims Extracted: {len(claims)}")
    for idx, c in enumerate(claims):
        print(f"    [{idx+1}] [{c.get('claim_type')}] {c.get('claim_status')}: \"{c.get('statement')[:70]}...\"")
        print(f"        Verbatim Grounding Quote: \"{c.get('verbatim_quote')[:65]}...\"")

    # 7. Knowledge Graph (MultiDiGraph)
    print("\n" + "=" * 85)
    print("KNOWLEDGE GRAPH (MultiDiGraph) AUDIT")
    print("=" * 85)
    g_res = client.get(f"{BASE_API_URL}/api/v1/investigations/{inv_id}/graph")
    assert g_res.status_code == 200
    g_data = g_res.json()
    print(f"[*] Graph Nodes Count: {len(g_data['nodes'])}")
    print(f"[*] Graph Edges Count: {len(g_data['edges'])}")
    print(f"[*] Connected Topology Clusters: {g_data['analysis']['connected_clusters_count']}")
    print(f"[*] Supported Claims Count: {g_data['analysis']['claims_supported_count']}")
    print(f"[*] Epistemic Disclaimer: {g_data['analysis']['epistemic_disclaimer']}")

    # 8. Timeline
    print("\n" + "=" * 85)
    print("TEMPORAL INTELLIGENCE AUDIT")
    print("=" * 85)
    t_res = client.get(f"{BASE_API_URL}/api/v1/investigations/{inv_id}/timeline")
    assert t_res.status_code == 200
    t_data = t_res.json()
    print(f"[*] Total Timeline Events: {t_data['total_events']}")
    print(f"[*] Exact Timestamps: {t_data['exact_timestamp_count']}")
    print(f"[*] Range Timestamps: {t_data['range_timestamp_count']}")
    print(f"[*] Unknown / Retrospective Timestamps: {t_data['unknown_timestamp_count']}")
    print(f"[*] Date Conflicts Detected: {len(t_data['date_conflicts'])}")

    print("\n" + "=" * 85)
    print(f"[✓] FRESH INVESTIGATION {inv_id} AUDITED SUCCESSFULLY!")
    print("=" * 85)
    return inv_id, cache_breakdown, report


if __name__ == "__main__":
    target_id = sys.argv[1] if len(sys.argv) > 1 else None
    run_fresh_investigation(existing_id=target_id)
