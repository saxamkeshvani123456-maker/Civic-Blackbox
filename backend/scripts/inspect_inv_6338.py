import json
import pymongo

client = pymongo.MongoClient("mongodb://localhost:27017")
db = client["civic_black_box"]

inv = db.investigations.find_one({"investigation_id": "inv-6338f4627c85"})
if inv:
    inv.pop("_id", None)
    # Print key fields
    print("Investigation ID:", inv.get("investigation_id"))
    print("Status:", inv.get("status"))
    print("Plan:", inv.get("plan"))
    print("Evidence IDs:", inv.get("evidence_ids"))
    print("Report Geographic Findings:", inv.get("report", {}).get("geographic_findings") if inv.get("report") else None)
    print("Report Supporting Evidence count:", len(inv.get("report", {}).get("supporting_evidence", [])) if inv.get("report") else 0)
    for ev in inv.get("report", {}).get("supporting_evidence", []):
        print("  - Evidence:", ev.get("evidence_id"), ev.get("provider"), ev.get("summary")[:100])
