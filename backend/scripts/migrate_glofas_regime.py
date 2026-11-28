import asyncio
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.db.mongodb import MongoDBManager
from app.db.qdrant import QdrantManager
from app.core.config import settings


async def migrate():
    print("=" * 80)
    print("MIGRATING GLOFAS DATA REGIME TO DATA_REGIME_UNVERIFIED")
    print("=" * 80)

    # 1. MongoDB Migration
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()

    doc = await db["evidence_records"].find_one({"evidence_id": "face18e1-171c-4ff5-8edf-4b4b02f612e4"})
    if doc:
        old_text = doc.get("searchable_text", "")
        new_text = old_text.replace("Regime: HISTORICAL_REANALYSIS", "Regime: DATA_REGIME_UNVERIFIED")
        print("Updated searchable_text in MongoDB:")
        print(" -> Old snippet:", old_text[:100])
        print(" -> New snippet:", new_text[:100])

        await db["evidence_records"].update_one(
            {"evidence_id": "face18e1-171c-4ff5-8edf-4b4b02f612e4"},
            {
                "$set": {
                    "searchable_text": new_text,
                    "provenance.normalized_data.model_metadata.primary_data_regime": "DATA_REGIME_UNVERIFIED",
                    "provenance.normalized_data.period_data_regime": "DATA_REGIME_UNVERIFIED"
                }
            }
        )
        print("Successfully updated MongoDB evidence_records doc.")

    # Update persisted investigations
    cursor = db["investigations"].find({})
    inv_count = 0
    async for inv in cursor:
        updated = False
        rep = inv.get("report") or {}
        sups = rep.get("supporting_evidence", [])
        for s in sups:
            if s.get("evidence_id") == "face18e1-171c-4ff5-8edf-4b4b02f612e4":
                sum_text = s.get("summary", "")
                if "Regime: HISTORICAL_REANALYSIS" in sum_text:
                    s["summary"] = sum_text.replace("Regime: HISTORICAL_REANALYSIS", "Regime: DATA_REGIME_UNVERIFIED")
                    updated = True
        if updated:
            await db["investigations"].update_one(
                {"_id": inv["_id"]},
                {"$set": {"report.supporting_evidence": sups}}
            )
            inv_count += 1
    print(f"Updated {inv_count} persisted investigation report(s) in MongoDB.")

    # 2. Qdrant Migration
    await QdrantManager.connect()
    qdrant = QdrantManager.get_client()
    col_name = settings.QDRANT_COLLECTION_NAME

    point_uuid = doc.get("point_uuid") if doc else None
    if point_uuid:
        points = await qdrant.retrieve(collection_name=col_name, ids=[point_uuid])
        if points:
            payload = points[0].payload or {}
            c_text = payload.get("content_text", "")
            if "Regime: HISTORICAL_REANALYSIS" in c_text:
                new_c_text = c_text.replace("Regime: HISTORICAL_REANALYSIS", "Regime: DATA_REGIME_UNVERIFIED")
                await qdrant.set_payload(
                    collection_name=col_name,
                    payload={"content_text": new_c_text},
                    points=[point_uuid]
                )
                print(f"Successfully updated Qdrant payload for point {point_uuid} to DATA_REGIME_UNVERIFIED.")
            else:
                print("Qdrant point content_text already consistent.")

    await QdrantManager.close()
    await MongoDBManager.close()
    print("Migration complete.")


if __name__ == "__main__":
    asyncio.run(migrate())
