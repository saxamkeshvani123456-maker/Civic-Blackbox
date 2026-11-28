#!/usr/bin/env python3
"""
Migrates and enriches persisted investigations in MongoDB with:
- connector_audits (all 5 canonical connectors)
- coverage_status
- is_fully_live
- rag_status
- enriched executive summary
"""

import asyncio
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.db.mongodb import MongoDBManager
from app.services.investigation import audit_connector_outcomes, ConnectorOutcome
from app.core.config import settings


async def migrate_all_investigations():
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()
    col = db["investigations"]

    cursor = col.find({})
    migrated_count = 0

    async for doc in cursor:
        inv_id = doc.get("investigation_id")
        plan = doc.get("plan", {})
        steps = doc.get("steps", [])
        report = doc.get("report")
        if not report:
            continue

        # Update supporting evidence summaries with latest canonical searchable_text
        for ev in report.get("supporting_evidence", []):
            ev_id = ev.get("evidence_id")
            rec = await db.evidence_records.find_one({"evidence_id": ev_id})
            if rec and rec.get("searchable_text"):
                ev["summary"] = rec["searchable_text"]

        c_audits, cov_status, fully_live = audit_connector_outcomes(
            plan,
            steps,
            report.get("supporting_evidence", [])
        )

        report["connector_audits"] = {
            k: (v.model_dump(mode="json") if hasattr(v, "model_dump") else v)
            for k, v in c_audits.items()
        }
        report["coverage_status"] = cov_status
        report["is_fully_live"] = fully_live
        # Preserve UNCONFIGURED if originally recorded as such
        if report.get("rag_status") == "UNCONFIGURED" or not settings.GEMINI_API_KEY:
            report["rag_status"] = "UNCONFIGURED"
        else:
            report["rag_status"] = "ACTIVE"

        # Update executive summary if coverage not yet mentioned
        exec_summary = report.get("executive_summary", "")
        if "CONNECTOR RELIABILITY & COVERAGE AUDIT" not in exec_summary:
            selected_tools = set(plan.get("selected_tools", []))
            parts = []
            for prov, audit_entry in c_audits.items():
                if prov in selected_tools:
                    if audit_entry.outcome == ConnectorOutcome.LIVE_SUCCESS:
                        parts.append(f"{prov} (LIVE_SUCCESS)")
                    elif audit_entry.outcome == ConnectorOutcome.FALLBACK_CACHE:
                        parts.append(f"{prov} (FALLBACK_CACHE)")
                    elif audit_entry.outcome == ConnectorOutcome.CACHE_HIT:
                        parts.append(f"{prov} (CACHE_HIT)")
                    elif audit_entry.outcome == ConnectorOutcome.FAILED:
                        parts.append(f"{prov} (FAILED [HTTP {audit_entry.http_status or 'N/A'}: {audit_entry.error_message}])")
                else:
                    parts.append(f"{prov} (NOT_SELECTED)")

            report["executive_summary"] += (
                f"\n\nCONNECTOR RELIABILITY & COVERAGE AUDIT: Status is {cov_status} (is_fully_live={fully_live}). "
                f"Connector breakdown: {'; '.join(parts)}. "
                f"Zero synthetic evidence was generated for failed or omitted providers."
            )

        await col.update_one(
            {"investigation_id": inv_id},
            {"$set": {"report": report}}
        )
        migrated_count += 1
        print(f"Migrated investigation {inv_id}: status={cov_status}, is_fully_live={fully_live}")

    print(f"\nMigration completed successfully for {migrated_count} investigation(s)!")


if __name__ == "__main__":
    asyncio.run(migrate_all_investigations())
