#!/usr/bin/env python3
import asyncio
from pathlib import Path
import sys
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.db.mongodb import MongoDBManager
from app.db.qdrant import QdrantManager
from app.services.retrieval import RAGRetrievalService

async def debug():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    doc = await db["evidence_records"].find_one({"evidence_id": "cd145c7f-3da6-4d51-abe2-20d2135447ba"})
    print("DOC is_relevant:", doc.get("is_relevant"))
    print("DOC relevance_status:", doc.get("relevance_status"))
    prov = doc.get("provenance", {})
    print("PROV relevance_status:", prov.get("relevance_status"))
    norm = prov.get("normalized_data", {})
    print("NORM relevant_article_count:", norm.get("relevant_article_count"))

    print("\nCalling RAGRetrievalService.retrieve_evidence directly:")
    res = await RAGRetrievalService.retrieve_evidence(
        query="What was the Yamuna river rainfall and flood streamflow discharge in Delhi July 2024?",
        limit=5,
        score_threshold=0.20
    )
    print("Retrieved count:", len(res.evidence))
    for itm in res.evidence:
        print("  Retrieved ID:", itm.evidence_id, "| Provider:", itm.source_provider)

    await MongoDBManager.close()

if __name__ == "__main__":
    asyncio.run(debug())
