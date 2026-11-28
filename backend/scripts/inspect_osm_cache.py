import asyncio
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.db.mongodb import MongoDBManager

async def main():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    
    print("=== OSM CACHED RECORD ===")
    d = await db["evidence_cache"].find_one({"endpoint": "https://overpass-api.de/api/interpreter"})
    if d:
        prov = d.get("provenance", {})
        norm = prov.get("normalized_data", {})
        fc = norm.get("feature_collection", {})
        features = fc.get("features", [])
        print("Features count in norm:", norm.get("features_count"), "Length:", len(features))
        categories = {}
        for f in features:
            props = f.get("properties", {})
            tags = props.get("tags", {})
            cat = props.get("category", "unknown")
            categories[cat] = categories.get(cat, 0) + 1
            print(" - Feature:", f.get("id"), "Category:", cat, "Tags:", {k: tags[k] for k in ('highway', 'bridge', 'waterway', 'culvert') if k in tags})
        print("\nCategory counts:", categories)
        print("Truncated?", norm.get("features_count") >= 30)

    await MongoDBManager.close()

if __name__ == "__main__":
    asyncio.run(main())
