import asyncio
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.db.mongodb import MongoDBManager


async def update_delhi_inv():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()

    inv = await db["investigations"].find_one({"investigation_id": "inv-628c3b0bc001"})
    if inv:
        rep = inv.get("report") or {}
        rep["contradiction_status"] = "INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES"
        rep["contradiction_summary"] = (
            "INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES: No suitable independent media evidence was discovered to perform cross-source contradiction cross-examination. "
            "Under Civic Black Box epistemic standards, an empty search result or absence of independent reporting must not be interpreted as proof that sources agree."
        )

        # Update claims in rep
        claims = rep.get("claims_analysis", [])
        for c in claims:
            if c.get("source_provider") == "openstreetmap-overpass":
                cat_desc = "Roads: 30 returned; Bridges: NOT_ASSESSABLE due to result truncation; Culverts: NOT_ASSESSABLE due to result truncation; Drainage: NOT_QUERIED; Waterways: NOT_QUERIED"
                c["statement"] = (
                    "OpenStreetMap geospatial database records at least 30 baseline road/highway asset(s) (bounded query result; configured retrieval limit reached; not an exhaustive municipal inventory) "
                    "within bounding box (28.61, 77.2 to 28.63, 77.23), "
                    f"categorized as: {cat_desc} (temporal classification: MAPPED_BASELINE_SOURCE_DATE_UNVERIFIED)."
                )
                c["confidence_explanation"] = (
                    "Geographic presence confirmed in OpenStreetMap mapped baseline. Configured retrieval cap reached; "
                    "Confirms existence and geometry of physical assets; does not verify structural operational status. "
                    "Note: The query executed was a single bounded Overpass query requesting [ROADS, BRIDGES, CULVERTS] with a 30-element cap, fully saturated by 30 road features. "
                    "Bridges and culverts could not be assessed due to query limit truncation. DRAINAGE and WATERWAYS categories were NOT queried, and separate targeted queries were not executed. "
                    "Missing categories do not constitute proof of physical absence on the ground (source snapshot date: MAPPED_BASELINE_SOURCE_DATE_UNVERIFIED)."
                )

        # Update data gaps in rep
        gaps = rep.get("missing_information", [])
        for g in gaps:
            g["notes"] = "Not found in the public sources searched; availability and publication status unknown."

        # Update geo findings in rep
        geo = rep.get("geographic_findings") or {}
        geo["drainage_or_flood_context"] = (
            "Assessed within bounding perimeter (28.61, 77.2 to 28.63, 77.23). "
            "At least 30 mapped road/highway elements retrieved (bounded query result; configured retrieval limit reached; not an exhaustive municipal inventory). "
            "Feature category breakdown: Roads: 30 returned; Bridges: NOT_ASSESSABLE due to result truncation; Culverts: NOT_ASSESSABLE due to result truncation; Drainage: NOT_QUERIED; Waterways: NOT_QUERIED. "
            "Drainage infrastructure was NOT verified in this query perimeter. Note: The query executed was a single bounded Overpass query requesting [ROADS, BRIDGES, CULVERTS] with a 30-element cap, fully saturated by 30 road features. "
            "Bridges and culverts could not be assessed due to query limit truncation. DRAINAGE and WATERWAYS categories were NOT queried, and separate targeted queries were not executed. "
            "Missing categories do not constitute proof of physical absence on the ground (temporal status: MAPPED_BASELINE_SOURCE_DATE_UNVERIFIED)."
        )

        await db["investigations"].update_one(
            {"investigation_id": "inv-628c3b0bc001"},
            {"$set": {
                "report.contradiction_status": rep["contradiction_status"],
                "report.contradiction_summary": rep["contradiction_summary"],
                "report.claims_analysis": claims,
                "report.missing_information": gaps,
                "report.geographic_findings": geo
            }}
        )
        print("Updated inv-628c3b0bc001 successfully!")

    await MongoDBManager.close()

asyncio.run(update_delhi_inv())
