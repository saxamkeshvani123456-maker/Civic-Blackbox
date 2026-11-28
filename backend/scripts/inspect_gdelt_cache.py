import asyncio
import os
import sys

# Safe UTF-8 output
sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.db.mongodb import MongoDBManager

async def main():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    
    print("=== GDELT CACHED RECORDS ===")
    cursor = db["evidence_cache"].find({"endpoint": "https://api.gdeltproject.org/api/v2/doc/doc"})
    docs = await cursor.to_list(10)
    print("Found GDELT docs:", len(docs))
    for i, d in enumerate(docs):
        prov = d.get("provenance", {})
        norm = prov.get("normalized_data", {})
        articles = norm.get("articles", [])
        print(f"\nCache Doc #{i+1} - Query: {norm.get('search_query')} - Articles ({len(articles)}):")
        for art in articles:
            print("  * Title:", art.get("title"))
            print("    URL:", art.get("url"))
            print("    Domain:", art.get("domain"))
            print("    SeenDate:", art.get("seendate_raw"))

    await MongoDBManager.close()

if __name__ == "__main__":
    asyncio.run(main())
