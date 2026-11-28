import pymongo
from datetime import datetime, timezone

client = pymongo.MongoClient("mongodb://localhost:27017")
db = client["civic_black_box"]

inv_id = "inv-6338f4627c85"
doc = db.investigations.find_one({"investigation_id": inv_id})
rep = db.investigation_reports.find_one({"investigation_id": inv_id})

warning_msg = (
    "LOCATION_MISMATCH (PHASE 10 AUDIT): User requested 'Bellandur, Bengaluru, Karnataka.', "
    "but legacy query parsing resolved to Central Bengaluru centroid (12.9716, 77.5946), "
    "approximately 9.2 km away from Bellandur Lake (12.9371, 77.6720). "
    "All physical observations in this run represent Central Bengaluru (Vidhana Soudha area) "
    "and must NOT be used as Bellandur-specific evidence. "
    "A corrected investigation with verified Bellandur coordinates has been generated."
)

if doc:
    report = doc.get("report") or {}
    report["coverage_status"] = "LOCATION_MISMATCH"
    report["status"] = "COMPLETED_WITH_LOCATION_MISMATCH"
    
    # Add warning to limitations
    limits = report.get("limitations_and_warnings", [])
    if warning_msg not in limits:
        limits.insert(0, warning_msg)
    report["limitations_and_warnings"] = limits
    
    # Mark in geographic findings
    geo = report.get("geographic_findings", {})
    geo["geographic_match_status"] = "LOCATION_MISMATCH"
    geo["drainage_or_flood_context"] = f"[LOCATION_MISMATCH: Resolved to Central Bengaluru, 9.2 km from Bellandur] {geo.get('drainage_or_flood_context', '')}"
    report["geographic_findings"] = geo

    db.investigations.update_one(
        {"investigation_id": inv_id},
        {"$set": {
            "report": report,
            "coverage_status": "LOCATION_MISMATCH",
            "location_mismatch_audit": {
                "detected": True,
                "requested_location": "Bellandur, Bengaluru, Karnataka.",
                "resolved_coords": {"latitude": 12.9716, "longitude": 77.5946},
                "true_bellandur_lake_coords": {"latitude": 12.937145, "longitude": 77.672023},
                "distance_km": 9.21,
                "notes": warning_msg,
                "audited_at_utc": datetime.now(timezone.utc).isoformat()
            }
        }}
    )
    print(f"Updated investigations collection for {inv_id}")

if rep:
    rep["coverage_status"] = "LOCATION_MISMATCH"
    limits = rep.get("limitations_and_warnings", [])
    if warning_msg not in limits:
        limits.insert(0, warning_msg)
    rep["limitations_and_warnings"] = limits
    
    geo = rep.get("geographic_findings", {})
    geo["geographic_match_status"] = "LOCATION_MISMATCH"
    rep["geographic_findings"] = geo
    
    db.investigation_reports.update_one(
        {"investigation_id": inv_id},
        {"$set": rep}
    )
    print(f"Updated investigation_reports collection for {inv_id}")
else:
    # Also save the updated report into investigation_reports if missing
    if doc and doc.get("report"):
        db.investigation_reports.update_one(
            {"investigation_id": inv_id},
            {"$set": doc["report"]},
            upsert=True
        )
        print(f"Saved updated report into investigation_reports for {inv_id}")

print("Migration of inv-6338f4627c85 complete!")
