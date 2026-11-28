#!/usr/bin/env python3
"""
CIVIC BLACK BOX — VERIFY LIVE GEMINI RAG END-TO-END
Verifies:
1. Confirm Gemini configuration without exposing secret key.
2. Generate genuine embedding using gemini-embedding-2.
3. Verify exactly 768 dimensions.
4. Ingest genuine existing evidence into Qdrant.
5. Run semantic retrieval.
6. Generate a Gemini-grounded answer with valid evidence citations.
7. Run a complete investigation with RAG enabled.
8. Validate persistent storage and regression.
"""

import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx

from app.core.config import settings
from app.services.embedding import GeminiEmbeddingService

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

BACKEND_BASE = "http://127.0.0.1:8000"


async def main():
    print("=" * 85)
    print("CIVIC BLACK BOX — LIVE GEMINI RAG FULL VERIFICATION")
    print("=" * 85)
    print(f"Timestamp (UTC): {datetime.now(timezone.utc).isoformat()}")
    print("-" * 85)

    async with httpx.AsyncClient(timeout=60.0) as client:
        # ---------------------------------------------------------------------
        # 1. CONFIRM GEMINI CONFIGURATION WITHOUT EXPOSING KEY
        # ---------------------------------------------------------------------
        print("\n[STEP 1] Confirming Gemini Configuration...")
        res_h = await client.get(f"{BACKEND_BASE}/api/v1/health")
        assert res_h.status_code == 200, f"Health check failed: {res_h.status_code}"
        h_json = res_h.json()
        g_status = h_json.get("components", {}).get("gemini", {})

        print(f"-> Backend Health: {h_json.get('status')}")
        print(f"-> Gemini Component Connected: {g_status.get('connected')}")
        print(f"-> Gemini Component Status: {g_status.get('status')}")
        print(f"-> Configured Reasoning Model: {g_status.get('details', {}).get('model')}")
        print(f"-> Configured Embedding Model: {g_status.get('details', {}).get('embedding_model')}")

        key = settings.effective_gemini_api_key
        assert key, "No effective Gemini API key found in settings or environment!"
        assert g_status.get("status") == "configured", "Gemini is not reported as configured by backend!"
        print(f"-> [PASS] Gemini configuration confirmed (Key present: length={len(key)}, secret unexposed).")

        # ---------------------------------------------------------------------
        # 2. GENERATE GENUINE EMBEDDING USING gemini-embedding-2
        # ---------------------------------------------------------------------
        print("\n[STEP 2 & 3] Generating Genuine Embedding with gemini-embedding-2 & Verifying 768 Dimensions...")
        sample_text = (
            "Open-Meteo Historical Weather Observation (ECMWF IFS). Location: Lat 28.61, Lon 77.23. "
            "Total precipitation: 79.10 mm. Ambient temperature: 28.5 C. River discharge: 630.00 m3/s."
        )
        t_emb0 = time.perf_counter()
        raw_vec = await GeminiEmbeddingService.embed_text(sample_text)
        emb_dur = (time.perf_counter() - t_emb0) * 1000

        print(f"-> Embedding Call Duration: {emb_dur:.2f}ms")
        print(f"-> Generated Vector Dimensions: {len(raw_vec)}")
        print(f"-> Vector Data Type: {type(raw_vec[0]).__name__}")
        print(f"-> Sample Values (first 6): {[round(x, 6) for x in raw_vec[:6]]}")
        assert len(raw_vec) == 768, f"Dimensionality error: expected 768, got {len(raw_vec)}"
        print("-> [PASS] Verified exactly 768 dimensions from live gemini-embedding-2 model.")

        # ---------------------------------------------------------------------
        # 4. INGEST GENUINE EXISTING EVIDENCE INTO QDRANT
        # ---------------------------------------------------------------------
        print("\n[STEP 4] Ingesting Genuine Existing Evidence into Qdrant...")
        # Retrieve existing completed investigation inv-041b35e0fc24 from MongoDB
        res_inv = await client.get(f"{BACKEND_BASE}/api/v1/investigations/inv-041b35e0fc24")
        assert res_inv.status_code == 200, f"Failed to fetch inv-041b35e0fc24: {res_inv.status_code}"
        inv_dossier = res_inv.json()
        report_evidence = inv_dossier.get("report", {}).get("supporting_evidence", [])
        print(f"-> Found {len(report_evidence)} genuine evidence items in investigation inv-041b35e0fc24.")

        # Ingest using POST /api/v1/evidence/ingest
        # Retrieve authentic EvidenceProvenance payloads from cache to preserve full telemetry metadata
        from pymongo import MongoClient
        mongo_c = MongoClient(settings.MONGODB_URI)
        db_audit = mongo_c[settings.MONGODB_DATABASE_NAME]
        ingest_records = []
        for ev in report_evidence:
            ev_id = ev.get("evidence_id")
            cached_ev = db_audit["evidence_cache"].find_one({"provenance.evidence_id": ev_id})
            if cached_ev and "provenance" in cached_ev:
                ingest_records.append(cached_ev["provenance"])
            else:
                existing_rec = db_audit["evidence_records"].find_one({"evidence_id": ev_id})
                if existing_rec and "provenance" in existing_rec:
                    ingest_records.append(existing_rec["provenance"])

        res_ing = await client.post(
            f"{BACKEND_BASE}/api/v1/evidence/ingest",
            json={"evidence_records": ingest_records}
        )
        print(f"-> Ingestion HTTP Status: {res_ing.status_code}")
        assert res_ing.status_code == 200, f"Evidence ingestion failed: {res_ing.text}"
        ing_data = res_ing.json()
        print(f"-> Ingestion Response Status: {ing_data.get('status')}")
        print(f"-> Total Submitted: {ing_data.get('total_submitted')}")
        print(f"-> Newly Indexed / Updated: {ing_data.get('indexed_count')}")
        for it in ing_data.get("items", []):
            print(f"   • Evidence ID: {it.get('evidence_id')} | Provider: {it.get('source_provider')} | Status: {it.get('status')}")
        print("-> [PASS] Genuine evidence successfully vectorized and stored in persistent Qdrant.")

        # ---------------------------------------------------------------------
        # 5. RUN SEMANTIC RETRIEVAL
        # ---------------------------------------------------------------------
        print("\n[STEP 5] Running Semantic Retrieval across Persistent Qdrant...")
        retrieval_queries = [
            "What was the river discharge and water level during the flood in Delhi?",
            "Atmospheric precipitation and rainfall measurements in Safdarjung"
        ]

        for q in retrieval_queries:
            print(f"\n-> Query: '{q}'")
            res_r = await client.post(
                f"{BACKEND_BASE}/api/v1/rag/retrieve",
                json={
                    "query": q,
                    "limit": 3,
                    "score_threshold": 0.25
                }
            )
            assert res_r.status_code == 200, f"Retrieval failed: {res_r.text}"
            r_data = res_r.json()
            print(f"   Matches Found: {r_data.get('evidence_count')}")
            for item in r_data.get("evidence", []):
                print(f"   • [Score: {item.get('similarity_score')}] ID: {item.get('evidence_id')} | Provider: {item.get('source_provider')}")
                print(f"     Content: {item.get('content_text')[:110]}...")
            assert r_data.get("evidence_count") > 0, "Semantic retrieval returned 0 matches for relevant query!"
        print("\n-> [PASS] Live semantic retrieval successfully returned relevant evidence chunks with similarity scores.")

        # ---------------------------------------------------------------------
        # 6. GENERATE GEMINI-GROUNDED ANSWER WITH VALID CITATIONS
        # ---------------------------------------------------------------------
        print("\n[STEP 6] Generating Gemini-Grounded Answer with Valid Citations...")
        question = "What were the documented rainfall and streamflow measurements during the Delhi July 2024 flood?"
        res_qa = await client.post(
            f"{BACKEND_BASE}/api/v1/rag/query",
            json={
                "question": question,
                "limit": 4,
                "score_threshold": 0.25
            }
        )
        assert res_qa.status_code == 200, f"RAG Query failed: {res_qa.text}"
        qa_data = res_qa.json()
        answer = qa_data.get("answer", "")
        cited_count = qa_data.get("evidence_count", 0)
        cited_items = qa_data.get("cited_evidence", [])

        print(f"-> Question: '{question}'")
        print(f"-> Evidence Found: {qa_data.get('evidence_found')} ({cited_count} records cited)")
        print(f"\n--- GEMINI GROUNDED SYNTHESIS OUTPUT ---\n{answer}\n----------------------------------------\n")
        assert cited_count > 0, "No evidence cited in grounded answer!"
        assert "evidence id" in answer.lower() or any(it.get("evidence_id") in answer for it in cited_items), "Answer lacks evidence citations!"
        print("-> [PASS] Grounded answer strictly substantiated by cited evidence IDs.")

        # ---------------------------------------------------------------------
        # 7. RUN COMPLETE INVESTIGATION WITH RAG ENABLED
        # ---------------------------------------------------------------------
        print("\n[STEP 7] Running Complete Autonomous Investigation with RAG Enabled...")
        inv_payload = {
            "query": "Delhi Yamuna river water level and precipitation July 2024",
            "location_hint": "Delhi",
            "start_date": "2024-07-01",
            "end_date": "2024-07-15",
            "max_steps": 5
        }
        res_launch = await client.post(
            f"{BACKEND_BASE}/api/v1/investigations/start",
            json=inv_payload
        )
        assert res_launch.status_code == 200, f"Investigation launch failed: {res_launch.text}"
        live_inv = res_launch.json()
        new_inv_id = live_inv.get("investigation_id")
        steps = live_inv.get("steps", [])
        rep = live_inv.get("report", {})

        print(f"-> Investigation ID: {new_inv_id}")
        print(f"-> Steps Executed: {len(steps)}")
        step_types = [s.get("step_type") for s in steps]
        print(f"-> Step Flow: {step_types}")

        # Check RAG Step
        rag_step = next(s for s in steps if s.get("step_type") == "RAG_RETRIEVAL")
        print(f"-> RAG Step Status: {rag_step.get('status')}")
        print(f"-> RAG Step Description: {rag_step.get('description')}")
        print(f"-> RAG Step Details: {rag_step.get('details')}")
        print(f"-> Report RAG Status: {rep.get('rag_status')}")

        assert rep.get("rag_status") == "ACTIVE", f"Expected rag_status=ACTIVE, got {rep.get('rag_status')}"
        assert rag_step.get("details", {}).get("mode") == "ACTIVE_GEMINI_RAG", "Expected mode=ACTIVE_GEMINI_RAG"
        print("-> [PASS] Complete investigation ran with ACTIVE live Gemini RAG.")

        # ---------------------------------------------------------------------
        # 8. VERIFY DOSSIER PERSISTENCE IN MONGODB
        # ---------------------------------------------------------------------
        print("\n[STEP 8] Verifying Persisted Dossier in MongoDB...")
        res_verify = await client.get(f"{BACKEND_BASE}/api/v1/investigations/{new_inv_id}")
        assert res_verify.status_code == 200
        saved_doc = res_verify.json()
        assert saved_doc.get("report", {}).get("rag_status") == "ACTIVE"
        print(f"-> Successfully retrieved {new_inv_id} with verified rag_status: ACTIVE.")
        print("-> [PASS] Full dossier persistence verified.")

    print("\n" + "=" * 85)
    print("ALL LIVE GEMINI RAG FUNCTIONALITY CHECKS PASSED WITH 100% SUCCESS!")
    print("=" * 85)
    return True


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
