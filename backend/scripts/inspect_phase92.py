import asyncio
import os
import sys

# Ensure backend path is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.mongodb import MongoDBManager

async def main():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    
    print("=== EVIDENCE CACHE SNAPSHOTS ===")
    cursor = db["evidence_cache"].find({"endpoint": "https://web.archive.org/snapshot"})
    docs = await cursor.to_list(10)
    print("Found snapshots:", len(docs))
    for d in docs:
        rj = d.get("raw_json_data", {})
        print(" - Original URL:", rj.get("original_url"))
        print(" - Extracted Title:", rj.get("extracted_title"))
        print(" - Capture Date:", rj.get("capture_timestamp"))

    print("\n=== RECENT INVESTIGATIONS ===")
    inv_cursor = db["investigations"].find().sort("created_at_utc", -1).limit(3)
    invs = await inv_cursor.to_list(3)
    for inv in invs:
        print("ID:", inv.get("investigation_id"), "Query:", inv.get("query"), "Coverage:", inv.get("coverage_status"))
        report = inv.get("report") or {}
        print(" - Source citations count:", len(report.get("source_citations", [])))
        for cit in report.get("source_citations", []):
            print("   *", cit.get("provider"), "hash:", cit.get("sha256_hash"))
        print(" - Claims count:", len(report.get("claims_analysis", [])))
        for cl in report.get("claims_analysis", []):
            print("   *", cl.get("claim_type"), "|", cl.get("claim_status"), "|", cl.get("statement")[:60])
        print(" - Timeline count:", len(report.get("timeline", [])))
        for ev in report.get("timeline", [])[:5]:
            print("   *", ev.get("date_str"), "|", ev.get("event_type"), "|", ev.get("event_description")[:60])
        print(" - Connector audits:")
        for k, v in report.get("connector_audits", {}).items():
            print("   *", k, "outcome:", v.get("outcome"), "cached:", v.get("is_cached"))
        print(" - Geographic findings:", report.get("geographic_findings"))

    await MongoDBManager.close()

if __name__ == "__main__":
    asyncio.run(main())
