import sys
sys.path.insert(0, ".")
import asyncio
from app.db.mongodb import MongoDBManager

async def update_inv():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    inv = await db["investigations"].find_one({"investigation_id": "inv-628c3b0bc001"})
    if inv:
        rep = inv.get("report") or {}
        rep["synthesis_mode"] = "DETERMINISTIC_GROUNDED_SYNTHESIS"
        rep["reasoning_model"] = "gemini-3.8-flash"
        rep["embedding_model"] = "gemini-embedding-2 (768d)"
        await db["investigations"].update_one(
            {"investigation_id": "inv-628c3b0bc001"},
            {"$set": {
                "report.synthesis_mode": "DETERMINISTIC_GROUNDED_SYNTHESIS",
                "report.reasoning_model": "gemini-3.8-flash",
                "report.embedding_model": "gemini-embedding-2 (768d)"
            }}
        )
        print("Updated inv-628c3b0bc001 successfully!")
    await MongoDBManager.close()

asyncio.run(update_inv())
