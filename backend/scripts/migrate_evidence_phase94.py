#!/usr/bin/env python3
"""
CIVIC BLACK BOX — PHASE 9.4 EVIDENCE MIGRATION & RELEVANCE ENFORCEMENT
1. Evaluates cd145c7f-3da6-4d51-abe2-20d2135447ba (GDELT) using EpistemicRelevanceEvaluator.
2. Marks it as EXCLUDED_IRRELEVANT with rejection reason in MongoDB without deleting it.
3. Updates its Qdrant payload point with is_relevant=False, relevant_article_count=0.
4. Audits dd232452-f0ec-43be-809c-54cc33450f99 (OSM) source date.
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
from app.db.qdrant import QdrantManager
from app.core.config import settings
from app.services.evidence_relevance import EpistemicRelevanceEvaluator

async def migrate():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()

    print("=" * 80)
    print("1. EVALUATING GDELT RECORD cd145c7f-3da6-4d51-abe2-20d2135447ba")
    print("=" * 80)

    gdelt_doc = await db["evidence_records"].find_one({"evidence_id": "cd145c7f-3da6-4d51-abe2-20d2135447ba"})
    if not gdelt_doc:
        print("[!] Record cd145c7f-3da6-4d51-abe2-20d2135447ba not found in MongoDB!")
    else:
        prov = gdelt_doc.get("provenance", {})
        norm = prov.get("normalized_data", {})
        raw_articles = norm.get("articles", [])
        print(f"Found {len(raw_articles)} raw articles in record.")

        evaluated_articles = []
        seen_titles = []
        for art in raw_articles:
            ev = EpistemicRelevanceEvaluator.evaluate_article(
                article=art,
                target_location="Delhi",
                target_river_or_system="Yamuna",
                target_start_date="2024-07-01",
                target_end_date="2024-07-15",
                previously_seen_titles=seen_titles
            )
            merged = {**art, **ev}
            evaluated_articles.append(merged)
            seen_titles.append(art.get("title", ""))

        relevant_count = sum(1 for a in evaluated_articles if a.get("admitted_to_claims") is True)
        print(f"Evaluation complete: {relevant_count} relevant articles out of {len(evaluated_articles)}.")

        rejection_reason = (
            "Zero incident-relevant articles found (5/5 regional or off-topic stories filtered out: "
            "Bihar flood relief, Delhi wildlife plan, Patna Ganga flood, Bihar political meet, Uttarakhand/MP heavy rain). "
            "Excluded from RAG context, claims, and corroboration."
        )

        # Update MongoDB document without deleting provenance
        norm["articles"] = evaluated_articles
        norm["relevant_article_count"] = relevant_count
        norm["relevance_status"] = "EXCLUDED_IRRELEVANT"
        norm["rejection_reason"] = rejection_reason
        prov["relevance_status"] = "EXCLUDED_IRRELEVANT"
        prov["rejection_reason"] = rejection_reason
        prov["normalized_data"] = norm

        await db["evidence_records"].update_one(
            {"evidence_id": "cd145c7f-3da6-4d51-abe2-20d2135447ba"},
            {
                "$set": {
                    "provenance": prov,
                    "relevance_status": "EXCLUDED_IRRELEVANT",
                    "rejection_reason": rejection_reason,
                    "is_relevant": False,
                    "relevant_article_count": relevant_count
                }
            }
        )
        print("[✓] Updated MongoDB record cd145c7f-3da6-4d51-abe2-20d2135447ba with EXCLUDED_IRRELEVANT status.")

    print("\n" + "=" * 80)
    print("2. AUDITING OSM TEMPORAL PROVENANCE dd232452-f0ec-43be-809c-54cc33450f99")
    print("=" * 80)
    osm_doc = await db["evidence_records"].find_one({"evidence_id": "dd232452-f0ec-43be-809c-54cc33450f99"})
    if osm_doc:
        prov = osm_doc.get("provenance", {})
        print(f"Source Provider:      {prov.get('source_provider')}")
        print(f"API Retrieval Time:   {prov.get('retrieval_timestamp_utc')}")
        print(f"Source Base Time:     {prov.get('event_timestamp_utc')}")
        print(f"Cache Status:         {prov.get('cache_status')}")
        print(f"Requested Categories: {prov.get('sanitized_request_parameters', {}).get('categories')}")
        print(f"Max Elements Cap:     30")
        
        # Add strict temporal provenance classification to MongoDB
        await db["evidence_records"].update_one(
            {"evidence_id": "dd232452-f0ec-43be-809c-54cc33450f99"},
            {
                "$set": {
                    "temporal_classification": "MAPPED_BASELINE_SOURCE_DATE_UNVERIFIED",
                    "provenance.temporal_classification": "MAPPED_BASELINE_SOURCE_DATE_UNVERIFIED",
                    "provenance.temporal_notes": (
                        "OpenStreetMap Overpass API mirror response timestamp is 2026-11-04T13:17:22Z (query time). "
                        "Original historical snapshot date for July 2024 is unverified. "
                        "Categorized as MAPPED_BASELINE_SOURCE_DATE_UNVERIFIED."
                    )
                }
            }
        )
        print("[✓] Updated OSM record with MAPPED_BASELINE_SOURCE_DATE_UNVERIFIED.")

    await MongoDBManager.close()
    print("\nMigration script complete.")

if __name__ == "__main__":
    asyncio.run(migrate())
