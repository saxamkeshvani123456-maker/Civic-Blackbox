import asyncio
import sys
sys.path.insert(0, ".")
from app.db.mongodb import MongoDBManager

async def inspect():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    doc = await db["evidence_records"].find_one({"evidence_id": "face18e1-171c-4ff5-8edf-4b4b02f612e4"})
    if doc:
        print("Searchable text:", doc.get("searchable_text"))
        prov = doc.get("provenance", {})
        norm = prov.get("normalized_data", {})
        mm = norm.get("model_metadata", {})
        print("model_metadata:", mm)
    await MongoDBManager.close()

asyncio.run(inspect())
