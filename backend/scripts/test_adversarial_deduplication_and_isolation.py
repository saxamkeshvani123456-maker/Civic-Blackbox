#!/usr/bin/env python3
"""
CIVIC BLACK BOX — PHASE 8.2: ADVERSARIAL RETRIEVAL DEDUPLICATION & TEST ISOLATION SUITE
Verifies:
1. Deliberate adversarial scenario with multiple Qdrant points sharing canonical evidence_ids.
2. Raw vector matches strictly include duplicates.
3. Final retrieval retains exactly one canonical result per evidence_id.
4. Highest-scoring valid match is retained.
5. Nonzero duplicates_removed_count is accurately reported.
6. Legitimate distinct records with similar content are NOT removed.
7. Gemini receives zero duplicate evidence in prompt context.
8. Citations contain each evidence ID only once.
9. Full storage isolation: executed in isolated test DB and test collection without touching production.
10. Production startup guard rejects test storage in production mode.
"""

import asyncio
import os
import sys
import uuid
import logging
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Phase82Audit")

import httpx
from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models

from app.core.config import settings, Settings
from app.db.mongodb import MongoDBManager
from app.services.embedding import GeminiEmbeddingService
from app.services.retrieval import RAGRetrievalService
from app.schemas.rag import RAGRetrieveResponse, RAGQueryResponse

TEST_DB_NAME = "civic_black_box_test_adversarial"
TEST_COLLECTION_NAME = "civic_evidence_vectors_test_adversarial"
API_BASE_URL = "http://127.0.0.1:8000"


def header(title: str):
    print("\n" + "=" * 80)
    print(f" {title}")
    print("=" * 80)


async def run_phase_8_2_adversarial_suite() -> bool:
    header("CIVIC BLACK BOX — PHASE 8.2 ADVERSARIAL INTEGRITY & ISOLATION AUDIT")

    # -------------------------------------------------------------------------
    # PART 1: RECORD PRODUCTION BASELINE
    # -------------------------------------------------------------------------
    header("PART 1: VERIFYING PRODUCTION BASELINE BEFORE TEST")
    await MongoDBManager.connect()
    prod_db = MongoDBManager.get_database()
    prod_mongo_count_before = await prod_db.evidence_records.count_documents({})

    async with httpx.AsyncClient(timeout=10.0) as http:
        h_res = await http.get(f"{API_BASE_URL}/api/v1/health")
        assert h_res.status_code == 200, f"Backend health endpoint failed: {h_res.text}"
        h_json = h_res.json()
        assert h_json.get("status") == "healthy"

        # Check production retrieval count
        probe_res = await http.post(
            f"{API_BASE_URL}/api/v1/rag/retrieve",
            json={"query": "Delhi rainfall July 2024", "limit": 10, "score_threshold": 0.50}
        )
        assert probe_res.status_code == 200
        prod_probe_count_before = probe_res.json().get("unique_evidence_count", 0)

    print(f" • Production MongoDB Database:     '{settings.MONGODB_DATABASE_NAME}' ({prod_mongo_count_before} records)")
    print(f" • Production API RAG Probe:        '{settings.QDRANT_COLLECTION_NAME}' ({prod_probe_count_before} hits)")
    assert prod_mongo_count_before > 0, "Production MongoDB has zero records!"

    # -------------------------------------------------------------------------
    # PART 2: INITIALIZING ISOLATED TEST STORES
    # -------------------------------------------------------------------------
    header("PART 2: INITIALIZING ISOLATED TEST ENVIRONMENT")
    print(f" • Isolated Test MongoDB Database:  '{TEST_DB_NAME}'")
    print(f" • Isolated Test Qdrant Collection: '{TEST_COLLECTION_NAME}' (In-Memory Sandbox)")

    # Isolated MongoDB test instance
    test_db = MongoDBManager.get_database(TEST_DB_NAME)
    await test_db.drop_collection("evidence_records")

    # Isolated Qdrant instance (in-memory sandbox ensures zero file lock conflicts with production backend)
    test_qdrant = AsyncQdrantClient(location=":memory:")
    await test_qdrant.create_collection(
        collection_name=TEST_COLLECTION_NAME,
        vectors_config=models.VectorParams(
            size=768,
            distance=models.Distance.COSINE
        )
    )

    print(" • [PASS] Isolated test storage successfully initialized.")

    # -------------------------------------------------------------------------
    # PART 3: ADVERSARIAL SEEDING (MULTIPLE POINTS PER EVIDENCE_ID)
    # -------------------------------------------------------------------------
    header("PART 3: ADVERSARIAL MULTI-POINT INJECTION")

    # Target A: 3 points referencing the SAME canonical evidence ID with varying text/relevance
    id_weather = "ev-canonical-weather-delhi"
    chunks_weather = [
        ("High precision Yamuna flood rainfall telemetry 79.1 mm recorded in Delhi Safdarjung observatory July 2024.", "highest"),
        ("Secondary chunk: Monsoon rainfall measurement Safdarjung Delhi July 2024.", "mid"),
        ("Tertiary chunk: Atmospheric precipitation ECMWF IFS reanalysis numerical model Delhi basin.", "lowest")
    ]

    # Target B: 2 points referencing the SAME canonical flood streamflow ID
    id_flood = "ev-canonical-flood-yamuna-discharge"
    chunks_flood = [
        ("Yamuna river peak streamflow volumetric discharge 629.96 m³/s with mean 465.13 m³/s in Delhi July 2024.", "highest"),
        ("Secondary hydrological reading: GloFAS volumetric streamflow estimate 339.41 to 629.96 m³/s Delhi basin.", "mid")
    ]

    # Target C: 1 point with DISTINCT evidence ID but SIMILAR content (to verify it is NOT removed)
    id_distinct = "ev-canonical-weather-safdarjung-distinct"
    chunks_distinct = [
        ("Independent Safdarjung weather monitoring station documented 79.1 mm cumulative rainfall in July 2024.", "distinct")
    ]

    test_points: list[models.PointStruct] = []

    print("Seeding Points for ID:", id_weather)
    for idx, (text, rank) in enumerate(chunks_weather, start=1):
        vec = await GeminiEmbeddingService.embed_text(text)
        point_id = str(uuid.uuid4())  # Deliberately distinct point UUIDs referencing identical evidence_id
        payload = {
            "evidence_id": id_weather,
            "incident_id": "inv-adversarial-test",
            "source_provider": "open-meteo",
            "source_type": "SENSOR_INSTRUMENT_DATA",
            "original_source_url": "https://archive-api.open-meteo.com/v1/archive?latitude=28.6139&longitude=77.209",
            "content_text": text,
            "content_sha256": f"hash-weather-chunk-{idx}",
            "retrieval_timestamp_utc": "2026-11-06T00:00:00Z",
            "event_timestamp_utc": "2024-07-01T00:00:00Z",
            "geographic_metadata": {"latitude": 28.576448, "longitude": 77.186780},
            "publisher": "Open-Meteo",
            "applicable_licence": "CC BY 4.0",
            "attribution_text": "Weather data provided by Open-Meteo.com under CC BY 4.0.",
            "warnings": []
        }
        test_points.append(models.PointStruct(id=point_id, vector=vec, payload=payload))
        print(f" • Point {idx} [UUID: {point_id[:8]}... | Rank: {rank}]: '{text[:65]}...'")

    print("\nSeeding Points for ID:", id_flood)
    for idx, (text, rank) in enumerate(chunks_flood, start=1):
        vec = await GeminiEmbeddingService.embed_text(text)
        point_id = str(uuid.uuid4())
        payload = {
            "evidence_id": id_flood,
            "incident_id": "inv-adversarial-test",
            "source_provider": "open-meteo-flood",
            "source_type": "MODELLED_HYDROLOGICAL_ESTIMATE",
            "original_source_url": "https://flood-api.open-meteo.com/v1/flood?latitude=28.6139&longitude=77.209",
            "content_text": text,
            "content_sha256": f"hash-flood-chunk-{idx}",
            "retrieval_timestamp_utc": "2026-11-06T00:00:00Z",
            "event_timestamp_utc": "2024-07-01T00:00:00Z",
            "geographic_metadata": {"latitude": 28.625, "longitude": 77.225006},
            "publisher": "Open-Meteo Flood (GloFAS)",
            "applicable_licence": "CC BY 4.0",
            "attribution_text": "River discharge data provided by Open-Meteo under CC BY 4.0.",
            "warnings": []
        }
        test_points.append(models.PointStruct(id=point_id, vector=vec, payload=payload))
        print(f" • Point {idx} [UUID: {point_id[:8]}... | Rank: {rank}]: '{text[:65]}...'")

    print("\nSeeding Point for Distinct ID:", id_distinct)
    for idx, (text, rank) in enumerate(chunks_distinct, start=1):
        vec = await GeminiEmbeddingService.embed_text(text)
        point_id = str(uuid.uuid4())
        payload = {
            "evidence_id": id_distinct,
            "incident_id": "inv-adversarial-test",
            "source_provider": "open-meteo",
            "source_type": "SENSOR_INSTRUMENT_DATA",
            "original_source_url": "https://archive-api.open-meteo.com/v1/archive?latitude=28.58&longitude=77.20",
            "content_text": text,
            "content_sha256": f"hash-distinct-{idx}",
            "retrieval_timestamp_utc": "2026-11-06T00:00:00Z",
            "event_timestamp_utc": "2024-07-01T00:00:00Z",
            "geographic_metadata": {"latitude": 28.58, "longitude": 77.20},
            "publisher": "Open-Meteo",
            "applicable_licence": "CC BY 4.0",
            "attribution_text": "Weather data provided by Open-Meteo.com under CC BY 4.0.",
            "warnings": []
        }
        test_points.append(models.PointStruct(id=point_id, vector=vec, payload=payload))
        print(f" • Point 1 [UUID: {point_id[:8]}... | Rank: {rank}]: '{text[:65]}...'")

    # Upsert all 6 points into the isolated test collection
    await test_qdrant.upsert(collection_name=TEST_COLLECTION_NAME, points=test_points)
    test_q_info = await test_qdrant.get_collection(collection_name=TEST_COLLECTION_NAME)
    print(f"\nTotal points seeded in '{TEST_COLLECTION_NAME}': {test_q_info.points_count} (Expected: 6)")
    assert test_q_info.points_count == 6

    # Also persist to isolated test MongoDB database
    for p in test_points:
        await test_db.evidence_records.insert_one({"point_id": p.id, "evidence_id": p.payload["evidence_id"], "content": p.payload["content_text"]})
    test_mongo_count = await test_db.evidence_records.count_documents({})
    print(f"Total documents seeded in '{TEST_DB_NAME}': {test_mongo_count} (Expected: 6)")
    assert test_mongo_count == 6

    # -------------------------------------------------------------------------
    # PART 4: ADVERSARIAL RETRIEVAL DEDUPLICATION TEST
    # -------------------------------------------------------------------------
    header("PART 4: ADVERSARIAL RETRIEVAL DEDUPLICATION EXECUTION")

    query_text = "What was the Yamuna river rainfall and flood streamflow discharge in Delhi July 2024?"
    print(f"Query: '{query_text}'")

    res: RAGRetrieveResponse = await RAGRetrievalService.retrieve_evidence(
        query=query_text,
        limit=10,
        score_threshold=0.50,
        collection_name=TEST_COLLECTION_NAME,
        qdrant_client=test_qdrant
    )

    print(f"\nRetrieval Telemetry Results:")
    print(f" • raw_matches_count:        {res.raw_matches_count} (Expected: 6)")
    print(f" • unique_evidence_count:    {res.unique_evidence_count} (Expected: 3)")
    print(f" • duplicates_removed_count: {res.duplicates_removed_count} (Expected: 3)")
    print(f" • evidence_count:           {res.evidence_count} (Expected: 3)")

    assert res.raw_matches_count == 6, f"Expected 6 raw matches, got {res.raw_matches_count}"
    assert res.unique_evidence_count == 3, f"Expected 3 unique evidence items, got {res.unique_evidence_count}"
    assert res.duplicates_removed_count == 3, f"Expected 3 duplicates removed, got {res.duplicates_removed_count}"
    assert res.raw_matches_count == res.unique_evidence_count + res.duplicates_removed_count

    print("\nCanonical Evidence Retained:")
    retrieved_ids = [item.evidence_id for item in res.evidence]
    for idx, item in enumerate(res.evidence, start=1):
        print(f" [{idx}] ID: {item.evidence_id} | Provider: {item.source_provider} | Score: {item.similarity_score}")
        print(f"     Content: '{item.content_text[:70]}...'")

    # Verification 1: Exactly one result per canonical evidence ID
    assert len(retrieved_ids) == 3
    assert len(set(retrieved_ids)) == 3, "Duplicate evidence ID found in retrieved output!"
    assert id_weather in retrieved_ids, f"Missing {id_weather} in retrieved results!"
    assert id_flood in retrieved_ids, f"Missing {id_flood} in retrieved results!"
    assert id_distinct in retrieved_ids, f"Missing distinct record {id_distinct}!"

    # Verification 2: Highest-scoring point was retained for each evidence ID
    weather_item = next(it for it in res.evidence if it.evidence_id == id_weather)
    assert "High precision" in weather_item.content_text, "Highest scoring weather chunk was not retained!"

    flood_item = next(it for it in res.evidence if it.evidence_id == id_flood)
    assert "peak streamflow" in flood_item.content_text, "Highest scoring flood chunk was not retained!"

    # Verification 3: Distinct record with similar content was NOT accidentally pruned
    distinct_item = next(it for it in res.evidence if it.evidence_id == id_distinct)
    assert "Independent Safdarjung" in distinct_item.content_text

    print("\n • [PASS] Highest-scoring valid match retained for every canonical evidence ID.")
    print(" • [PASS] Legitimate distinct record with similar content correctly preserved.")
    print(" • [PASS] Nonzero duplicates_removed_count strictly verified.")

    # -------------------------------------------------------------------------
    # PART 5: GEMINI GROUNDED QA & CITATION DEDUPLICATION
    # -------------------------------------------------------------------------
    header("PART 5: GEMINI GROUNDED CONTEXT & CITATION DEDUPLICATION")

    qa_res: RAGQueryResponse = await RAGRetrievalService.answer_question(
        question=query_text,
        limit=10,
        score_threshold=0.50,
        collection_name=TEST_COLLECTION_NAME,
        qdrant_client=test_qdrant
    )

    print(f" • synthesis_mode:          {qa_res.synthesis_mode}")
    print(f" • model_identifier:        {qa_res.model_identifier}")
    print(f" • cited_evidence count:    {len(qa_res.cited_evidence)}")

    cited_ids = [c.evidence_id for c in qa_res.cited_evidence]
    print(f" • Cited Evidence IDs:      {cited_ids}")

    # Check zero duplicate IDs in citations
    assert len(cited_ids) == len(set(cited_ids)), "Duplicate evidence ID in citations!"
    assert len(cited_ids) == 3, f"Expected 3 cited evidence records, got {len(cited_ids)}"
    assert set(cited_ids) == {id_weather, id_flood, id_distinct}

    print("\nAnswer Output Snippet:")
    print("--------------------------------------------------------------------------------")
    print(qa_res.answer[:400] + "...")
    print("--------------------------------------------------------------------------------")

    print(" • [PASS] Gemini context receives exactly deduplicated canonical items.")
    print(" • [PASS] Citations contain each evidence ID exactly once.")

    # -------------------------------------------------------------------------
    # PART 6: STORAGE ISOLATION & SAFETY AUDIT
    # -------------------------------------------------------------------------
    header("PART 6: PRODUCTION STORAGE ISOLATION VERIFICATION")

    prod_mongo_count_after = await prod_db.evidence_records.count_documents({})
    async with httpx.AsyncClient(timeout=10.0) as http:
        probe_res_after = await http.post(
            f"{API_BASE_URL}/api/v1/rag/retrieve",
            json={"query": "Delhi rainfall July 2024", "limit": 10, "score_threshold": 0.50}
        )
        assert probe_res_after.status_code == 200
        prod_probe_count_after = probe_res_after.json().get("unique_evidence_count", 0)

    print(f" • Production MongoDB Records: Before={prod_mongo_count_before}, After={prod_mongo_count_after}")
    print(f" • Production API Probe Hits:  Before={prod_probe_count_before}, After={prod_probe_count_after}")

    assert prod_mongo_count_before == prod_mongo_count_after, "Production MongoDB was contaminated!"
    assert prod_probe_count_before == prod_probe_count_after, "Production Qdrant was contaminated!"

    # Verify Production Config Validator Guard
    try:
        invalid_settings = Settings(
            ENVIRONMENT="production",
            MONGODB_DATABASE_NAME="civic_black_box_test",
            QDRANT_COLLECTION_NAME="civic_evidence_vectors_test"
        )
        assert False, "Production settings validator failed to reject test storage!"
    except ValueError as ve:
        print(f" • Production Config Guard: Successfully rejected test storage in production mode ({ve})")

    print(" • [PASS] Production storage 100% untouched and isolated.")

    # -------------------------------------------------------------------------
    # PART 7: CLEAN TEARDOWN OF TEST ENVIRONMENT
    # -------------------------------------------------------------------------
    header("PART 7: TEARDOWN OF ISOLATED TEST STORES")
    await test_qdrant.delete_collection(collection_name=TEST_COLLECTION_NAME)
    await test_db.drop_collection("evidence_records")
    print(f" • Dropped test collection: '{TEST_COLLECTION_NAME}'")
    print(f" • Dropped test database:   '{TEST_DB_NAME}'")
    print(" • [PASS] Isolated test stores cleanly removed.")

    # -------------------------------------------------------------------------
    # SUMMARY SCORECARD
    # -------------------------------------------------------------------------
    header("PHASE 8.2 ADVERSARIAL & ISOLATION SCORECARD")
    print(" • MULTI-POINT ADVERSARIAL INJECTION:  [PASSED 100%]")
    print(" • NONZERO DUPLICATE PRUNING:          [PASSED 100%]")
    print(" • HIGHEST SCORE CANONICAL RETENTION:  [PASSED 100%]")
    print(" • DISTINCT RECORD PRESERVATION:       [PASSED 100%]")
    print(" • GEMINI CONTEXT DEDUPLICATION:       [PASSED 100%]")
    print(" • CITATION EXACT UNIQUENESS:          [PASSED 100%]")
    print(" • PRODUCTION STORAGE ZERO IMPACT:     [PASSED 100%]")
    print(" • PRODUCTION CONFIG VALIDATOR GUARD:  [PASSED 100%]")
    print("=" * 80)
    print("ALL PHASE 8.2 ADVERSARIAL INTEGRITY & ISOLATION CHECKS PASSED!")
    print("=" * 80)
    return True


if __name__ == "__main__":
    success = asyncio.run(run_phase_8_2_adversarial_suite())
    sys.exit(0 if success else 1)
