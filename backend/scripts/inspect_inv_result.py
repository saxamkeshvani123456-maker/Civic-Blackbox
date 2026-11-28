#!/usr/bin/env python3
import sys
import json
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx

client = httpx.Client()
inv_id = "inv-78614e6eeb35"
res = client.get(f"http://127.0.0.1:8000/api/v1/investigations/{inv_id}")
data = res.json()
rep = data.get("report") or {}

print("=" * 85)
print(f"CIVIC BLACK BOX — INVESTIGATION {inv_id} AUDIT REPORT")
print("=" * 85)
print(f"Status: {data.get('status')}")
print(f"Query: {data.get('query')}")
print(f"Coverage Status: {rep.get('coverage_status')} | is_fully_live: {rep.get('is_fully_live')}")
print(f"Executive Summary:\n{rep.get('executive_summary')}")

print("\n" + "=" * 85)
print("1. CONNECTOR AUDITS:")
print("=" * 85)
for k, v in rep.get("connector_audits", {}).items():
    print(f"[{k}]")
    print(f"  Outcome: {v.get('outcome')} | HTTP: {v.get('http_status')} | Cached: {v.get('is_cached')}")
    print(f"  Notes: {v.get('notes')}")
    if v.get('source_url'):
        print(f"  URL: {v.get('source_url')}")
    if v.get('error_message'):
        print(f"  Error: {v.get('error_message')}")

print("\n" + "=" * 85)
print(f"2. SOURCE CITATIONS ({len(rep.get('source_citations', []))} records):")
print("=" * 85)
for idx, c in enumerate(rep.get("source_citations", []), 1):
    h = c.get("sha256_hash", "")
    print(f"[{idx}] Provider: {c.get('provider')} | Publisher: {c.get('publisher')}")
    print(f"    SHA-256: {h}")
    print(f"    License: {c.get('license')} | Status: {c.get('cache_status')}")
    print(f"    URL: {c.get('url')}")

print("\n" + "=" * 85)
print(f"3. INCIDENT TIMELINE ({len(rep.get('timeline', []))} events):")
print("=" * 85)
for idx, t in enumerate(rep.get("timeline", []), 1):
    print(f"[{idx}] Date/Timestamp: {t.get('date_str')} (UTC: {t.get('timestamp_utc')})")
    print(f"    Provider: {t.get('source_provider')} | Event Type: {t.get('event_type')}")
    print(f"    Description: {t.get('event_description')}")
    print(f"    Evidence ID: {t.get('evidence_id')}")

print("\n" + "=" * 85)
print(f"4. CLAIMS ANALYSIS ({len(rep.get('claims_analysis', []))} claims):")
print("=" * 85)
for idx, c in enumerate(rep.get("claims_analysis", []), 1):
    print(f"[{idx}] Claim Type: {c.get('claim_type')} | Status: {c.get('claim_status')}")
    print(f"    Statement: {c.get('statement')}")
    print(f"    Source Provider: {c.get('source_provider')}")
    print(f"    Primary Evidence ID: {c.get('primary_evidence_id')}")
    print(f"    Corroborated By: {c.get('corroborating_evidence_ids')}")
    print(f"    Conflicted By: {c.get('conflicting_evidence_ids')}")
    print(f"    Confidence: {c.get('confidence_explanation')}")

print("\n" + "=" * 85)
print("5. GEOGRAPHIC FINDINGS:")
print("=" * 85)
geo = rep.get("geographic_findings", {})
print(f"Coordinates: {geo.get('coordinates')} | Location: {geo.get('location_name')}")
print(f"Mapped Count: {geo.get('mapped_features_count')} | Truncated: {geo.get('is_truncated')} (Limit: {geo.get('retrieval_limit')})")
print(f"Category Breakdown: {geo.get('category_breakdown')}")
print(f"Drainage Verified: {geo.get('drainage_infrastructure_verified')}")
print(f"Context: {geo.get('drainage_or_flood_context')}")

print("\n" + "=" * 85)
print("6. LIMITATIONS AND WARNINGS (Sample):")
print("=" * 85)
for w in rep.get("limitations_and_warnings", [])[:6]:
    print(f"• {w}")

print("\n" + "=" * 85)
print("7. ZERO EXAMPLE.COM CHECK:")
print("=" * 85)
full_str = json.dumps(data)
ex_count = full_str.count("example.com")
print(f"Occurrences of 'example.com': {ex_count} (Must be 0)")
assert ex_count == 0, "Contaminated with example.com!"

print("ALL VERIFICATIONS COMPLETED!")
