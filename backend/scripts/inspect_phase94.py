#!/usr/bin/env python3
"""
CIVIC BLACK BOX — PHASE 9.4 DEEP INSPECTION SCRIPT
Inspects MongoDB records for:
1. inv-628c3b0bc001
2. cd145c7f-3da6-4d51-abe2-20d2135447ba (GDELT)
3. dd232452-f0ec-43be-809c-54cc33450f99 (OSM)
4. Qdrant point payloads
"""

import sys
import json
from pathlib import Path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import asyncio
from app.db.mongodb import MongoDBManager

async def inspect():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()

    print("=" * 80)
    print("1. INSPECTING INVESTIGATION inv-628c3b0bc001")
    print("=" * 80)
    inv = await db["investigations"].find_one({"investigation_id": "inv-628c3b0bc001"})
    if not inv:
        print("[!] inv-628c3b0bc001 not found!")
    else:
        print(f"Status: {inv.get('status')}")
        print(f"Evidence IDs in doc: {inv.get('evidence_ids')}")
        rep = inv.get("report") or {}
        print(f"Report Coverage Status: {rep.get('coverage_status')}")
        print(f"Report is_fully_live: {rep.get('is_fully_live')}")
        print(f"Report RAG Status: {rep.get('rag_status')}")
        print(f"Report Supporting Evidence count: {len(rep.get('supporting_evidence', []))}")
        for idx, ev in enumerate(rep.get("supporting_evidence", [])):
            print(f"  Ev {idx+1}: {ev.get('evidence_id')} | Provider: {ev.get('provider')} | Title: {ev.get('title')}")
        
        print(f"\nReport Source Citations count: {len(rep.get('source_citations', []))}")
        for idx, cit in enumerate(rep.get("source_citations", [])):
            print(f"  Cit {idx+1}: {cit.get('evidence_id')} | Provider: {cit.get('provider')} | Pub: {cit.get('publisher')}")
        
        print(f"\nReport Claims count: {len(rep.get('claims_analysis', []))}")
        for idx, clm in enumerate(rep.get("claims_analysis", [])):
            print(f"  Claim {idx+1}: [{clm.get('claim_type')}] {clm.get('statement')}")
            print(f"    Primary Ev: {clm.get('primary_evidence_id')} | Corroborating: {clm.get('corroborating_evidence_ids')}")

        print(f"\nConnector Audits:")
        for k, v in rep.get("connector_audits", {}).items():
            print(f"  [{k}] outcome: {v.get('outcome')} | HTTP: {v.get('http_status')} | is_cached: {v.get('is_cached')}")
            print(f"     evidence_id: {v.get('evidence_id')}")

    print("\n" + "=" * 80)
    print("2. INSPECTING GDELT RECORD cd145c7f-3da6-4d51-abe2-20d2135447ba")
    print("=" * 80)
    gdelt_rec = await db["evidence_records"].find_one({"evidence_id": "cd145c7f-3da6-4d51-abe2-20d2135447ba"})
    if gdelt_rec:
        print(f"Found in evidence_records! Keys: {list(gdelt_rec.keys())}")
        prov = gdelt_rec.get("provenance", {})
        print(f"  source_provider: {prov.get('source_provider')}")
        print(f"  retrieval_timestamp_utc: {prov.get('retrieval_timestamp_utc')}")
        print(f"  event_timestamp_utc: {prov.get('event_timestamp_utc')}")
        print(f"  cache_status: {prov.get('cache_status')}")
        print(f"  searchable_text: {gdelt_rec.get('searchable_text')[:120]}")
        norm = prov.get("normalized_data", {})
        if isinstance(norm, dict):
            print(f"  articles count: {len(norm.get('articles', []))}")
            print(f"  relevant_article_count: {norm.get('relevant_article_count')}")
            for art in norm.get("articles", []):
                print(f"    title: {art.get('title')}")
                print(f"    relevance_status: {art.get('relevance_status')} | admitted: {art.get('admitted_to_claims')}")
                print(f"    reason: {art.get('relevance_reason')}")

    print("\n" + "=" * 80)
    print("3. INSPECTING OSM RECORD dd232452-f0ec-43be-809c-54cc33450f99")
    print("=" * 80)
    osm_rec = await db["evidence_records"].find_one({"evidence_id": "dd232452-f0ec-43be-809c-54cc33450f99"})
    if osm_rec:
        print(f"Found in evidence_records! Keys: {list(osm_rec.keys())}")
        prov = osm_rec.get("provenance", {})
        print(f"  source_provider: {prov.get('source_provider')}")
        print(f"  retrieval_timestamp_utc: {prov.get('retrieval_timestamp_utc')}")
        print(f"  event_timestamp_utc: {prov.get('event_timestamp_utc')}")
        print(f"  cache_status: {prov.get('cache_status')}")
        print(f"  sanitized_request_parameters: {prov.get('sanitized_request_parameters')}")
        print(f"  searchable_text: {osm_rec.get('searchable_text')[:120]}")
        norm = prov.get("normalized_data", {})
        if isinstance(norm, dict):
            print(f"  osm3s: {norm.get('osm3s')}")
            print(f"  features_count: {norm.get('features_count')}")
        raw = prov.get("raw_response_payload")
        if isinstance(raw, dict):
            print(f"  raw osm3s: {raw.get('osm3s')}")

    # Check evidence_cache
    osm_cache = await db["evidence_cache"].find_one({"source_provider": "openstreetmap-overpass"})
    if not osm_cache:
        osm_cache = await db["evidence_cache"].find_one({"provider": "openstreetmap-overpass"})
    if osm_cache:
        print(f"\nFound in evidence_cache (openstreetmap-overpass): Keys: {list(osm_cache.keys())}")
        print(f"  created_at_utc: {osm_cache.get('created_at_utc')}")
        print(f"  retrieval_timestamp_utc: {osm_cache.get('retrieval_timestamp_utc')}")
        print(f"  fingerprint: {osm_cache.get('request_fingerprint')}")
        print(f"  metadata: {osm_cache.get('metadata')}")
        payload = osm_cache.get("payload") or osm_cache.get("raw_payload") or {}
        if isinstance(payload, dict):
            print(f"  payload keys: {list(payload.keys())}")
            print(f"  osm3s: {payload.get('osm3s')}")

    await MongoDBManager.close()

if __name__ == "__main__":
    asyncio.run(inspect())
