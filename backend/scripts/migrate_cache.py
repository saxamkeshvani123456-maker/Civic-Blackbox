import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.db.mongodb import MongoDBManager
from app.connectors.gdelt import parse_gdelt_seendate, GdeltArticleRecord, subtract_calendar_months, GDELT_CALENDAR_WINDOW_MONTHS

async def migrate():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    cursor = db["evidence_cache"].find({"provider_id": "gdelt-news"})
    docs = await cursor.to_list(10)
    print(f"Migrating {len(docs)} GDELT cache documents...")
    for doc in docs:
        raw_articles = doc.get("raw_json_data", {}).get("articles", [])
        parsed = []
        earliest_seen = None
        for a in raw_articles:
            raw_seen = str(a.get("seendate") or "").strip() or None
            dt_seen = parse_gdelt_seendate(raw_seen)
            if dt_seen and (earliest_seen is None or dt_seen < earliest_seen):
                earliest_seen = dt_seen
            rec = GdeltArticleRecord(
                title=a.get("title") or "",
                url=a.get("url") or "",
                url_mobile=a.get("url_mobile") or None,
                seendate_raw=raw_seen,
                seendate_utc=dt_seen,
                domain=a.get("domain") or None,
                language=a.get("language") or None,
                source_country=a.get("sourcecountry") or None,
                social_image_url=a.get("socialimage") or None,
                discovery_classification="NEWS_DISCOVERY"
            )
            parsed.append(rec.model_dump(mode="json"))

        now_utc = datetime.now(timezone.utc)
        earliest_allowed_utc = subtract_calendar_months(now_utc, GDELT_CALENDAR_WINDOW_MONTHS)
        prov_dict = doc.get("provenance", {})
        norm = prov_dict.get("normalized_data", {})
        norm["articles"] = parsed
        norm["rights_separation"] = {
            "gdelt_metadata_attribution": "Data from the GDELT Project: https://www.gdeltproject.org/",
            "gdelt_license": "Open Research Access",
            "article_text_rights": "Copyright and reproduction rights remain exclusively with original publisher",
            "social_image_rights": "Image rights remain with original publisher / creator"
        }
        norm["earliest_crawler_seen_utc"] = earliest_seen.isoformat() if earliest_seen else None
        norm["incident_occurrence_timestamp_utc"] = None
        norm["search_window"] = {
            "calendar_window_months": GDELT_CALENDAR_WINDOW_MONTHS,
            "earliest_allowed_utc": earliest_allowed_utc.isoformat(),
            "start_datetime_utc": doc.get("sanitized_params", {}).get("startdatetime"),
            "end_datetime_utc": doc.get("sanitized_params", {}).get("enddatetime"),
            "query_executed_utc": now_utc.isoformat()
        }

        warnings = [
            "Data from the GDELT Project: https://www.gdeltproject.org/",
            "GDELT provides news discovery metadata. The existence of an indexed article does not independently establish the accuracy of its claims or prove that an incident occurred.",
            "TIMESTAMP SEMANTICS: GDELT 'seendate' indicates when GDELT's web crawler first indexed the URL. It is strictly a crawler indexing timestamp and must NOT be interpreted as the incident occurrence time or author publication time.",
            "RIGHTS SEPARATION: GDELT open research data terms apply strictly to the index metadata. Copyright and distribution rights for article text and lead imagery remain exclusively with their respective publishers.",
            "EPISTEMIC NOTICE: Media discovery records represent reported claims (NEWS_DISCOVERY / PUBLIC_NEWS_MEDIA) and do not constitute independent factual verification of physical damage or government culpability.",
            "NON-COMPREHENSIVE COVERAGE: GDELT indexes automated web crawlers. The absence of an article does not prove an incident did not occur, and publication volume does not prove severity."
        ]

        prov_dict["applicable_licence"] = "Open Research Access (GDELT Project metadata index only; underlying article text and media remain under publisher copyright)"
        prov_dict["attribution_text"] = "Data from the GDELT Project: https://www.gdeltproject.org/"
        prov_dict["event_timestamp_utc"] = None
        prov_dict["normalized_data"] = norm
        prov_dict["warnings"] = warnings

        await db["evidence_cache"].update_one(
            {"_id": doc["_id"]},
            {"$set": {"provenance": prov_dict}}
        )
        print(f"Updated cache doc {doc['_id']} with new schema.")

if __name__ == "__main__":
    asyncio.run(migrate())
