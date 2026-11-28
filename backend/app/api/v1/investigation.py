import asyncio
import json
import logging
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Request, BackgroundTasks
from fastapi.responses import StreamingResponse

from app.db.mongodb import MongoDBManager
from app.schemas.investigation import (
    InvestigationStartRequest,
    InvestigationResponse,
    InvestigationProgressEvent,
    InvestigationReport,
    InvestigationStatus
)
from app.schemas.graph import (
    InvestigationGraphResponse,
    TemporalAnalysisResponse
)
from app.services.investigation import InvestigationAgent
from app.services.knowledge_graph import KnowledgeGraphEngine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/investigations", tags=["Autonomous Investigation Agent"])

# Global agent singleton
_agent_instance: Optional[InvestigationAgent] = None

def get_investigation_agent(request: Request) -> InvestigationAgent:
    global _agent_instance
    http_client = getattr(request.app.state, "http_client", None)
    if _agent_instance is None or _agent_instance.http_client != http_client:
        _agent_instance = InvestigationAgent(http_client=http_client)
    return _agent_instance


@router.post("/start", response_model=InvestigationResponse)
async def start_investigation(
    start_req: InvestigationStartRequest,
    request: Request,
    background_tasks: BackgroundTasks
):
    """
    Initiates an autonomous civic investigation.
    Plans tool selection, queries relevant data connectors, extracts claims,
    detects conflicts/gaps, and synthesizes a citation-grounded investigation report.
    """
    agent = get_investigation_agent(request)
    try:
        response, report = await agent.run_investigation(request=start_req)
        return response
    except Exception as e:
        logger.exception("Investigation execution failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Investigation failed: {str(e)}")


@router.get("/{investigation_id}", response_model=Dict[str, Any])
async def get_investigation(investigation_id: str):
    """
    Retrieves complete persisted state and report for an investigation by ID.
    Enriches with comprehensive connector reliability audit if not already present.
    """
    db = MongoDBManager.get_database()
    col = db["investigations"]
    doc = await col.find_one({"investigation_id": investigation_id})
    if not doc:
        raise HTTPException(status_code=404, detail=f"Investigation '{investigation_id}' not found")

    # Serialize MongoDB ObjectId if present
    if "_id" in doc:
        del doc["_id"]

    # Ensure connector audits are populated even for older records
    report = doc.get("report")
    if report and (not report.get("connector_audits") or not report.get("coverage_status") or "is_fully_live" not in report):
        from app.services.investigation import audit_connector_outcomes
        from app.core.config import settings
        c_audits, cov_status, fully_live = audit_connector_outcomes(
            doc.get("plan", {}),
            doc.get("steps", []),
            report.get("supporting_evidence", [])
        )
        report["connector_audits"] = {
            k: (v.model_dump(mode="json") if hasattr(v, "model_dump") else v)
            for k, v in c_audits.items()
        }
        report["coverage_status"] = cov_status
        report["is_fully_live"] = fully_live
        report["rag_status"] = "ACTIVE" if settings.effective_gemini_api_key else "UNCONFIGURED"

    return doc


@router.get("/{investigation_id}/stream")
async def stream_investigation_progress(investigation_id: str, request: Request):
    """
    Server-Sent Events (SSE) endpoint streaming real-time investigation progress events.
    """
    agent = get_investigation_agent(request)
    queue = agent.get_progress_queue(investigation_id)

    async def event_generator():
        # Check if already completed in DB
        db = MongoDBManager.get_database()
        doc = await db["investigations"].find_one({"investigation_id": investigation_id})
        if doc and doc.get("status") == InvestigationStatus.COMPLETED.value:
            completed_event = InvestigationProgressEvent(
                investigation_id=investigation_id,
                status=InvestigationStatus.COMPLETED,
                message="Investigation already completed. Full report available.",
                step=None
            )
            yield f"data: {completed_event.model_dump_json()}\n\n"
            return

        timeout_seconds = 120.0
        start_time = asyncio.get_event_loop().time()

        while True:
            try:
                # Wait for next progress event with 1-second polling timeout
                event: InvestigationProgressEvent = await asyncio.wait_for(queue.get(), timeout=1.0)
                yield f"data: {event.model_dump_json()}\n\n"
                queue.task_done()

                if event.status in (InvestigationStatus.COMPLETED, InvestigationStatus.FAILED):
                    break

            except asyncio.TimeoutError:
                # Send SSE keep-alive comment
                yield ": keep-alive\n\n"
                if asyncio.get_event_loop().time() - start_time > timeout_seconds:
                    logger.warning("SSE stream timeout for %s", investigation_id)
                    break

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("", response_model=List[Dict[str, Any]])
async def list_investigations(limit: int = 20):
    """
    Lists recent investigations and their current status from the persistence store.
    """
    db = MongoDBManager.get_database()
    col = db["investigations"]
    cursor = col.find({}, {"report": 0}).sort("created_at_utc", -1).limit(limit)

    results = []
    async for d in cursor:
        if "_id" in d:
            del d["_id"]
        results.append(d)

    return results


@router.get("/{investigation_id}/graph", response_model=InvestigationGraphResponse)
async def get_investigation_graph(investigation_id: str):
    """
    Retrieves the authentic Knowledge Graph for an investigation.
    Extracts multi-entity nodes (Claims, Observations, Evidence, Locations, Providers, Authorities)
    and cryptographically grounded edges with provenance.
    """
    engine = KnowledgeGraphEngine()

    # 1. Check if graph is already persisted
    persisted = await engine.get_persisted_graph(investigation_id)
    if persisted:
        return persisted

    # 2. Load investigation document
    db = MongoDBManager.get_database()
    col = db["investigations"]
    doc = await col.find_one({"investigation_id": investigation_id})
    if not doc:
        raise HTTPException(status_code=404, detail=f"Investigation '{investigation_id}' not found")

    # 3. Build genuine graph representation
    graph_resp = engine.build_graph(doc)

    # 4. Persist in MongoDB
    await engine.persist_graph(graph_resp)

    return graph_resp


@router.get("/{investigation_id}/timeline", response_model=TemporalAnalysisResponse)
async def get_investigation_timeline(investigation_id: str):
    """
    Retrieves chronological temporal intelligence for an investigation.
    Distinguishes physical event timestamps from crawler retrieval timestamps,
    detects sequential vs overlapping events, and identifies cross-source date tensions.
    """
    db = MongoDBManager.get_database()
    col = db["investigations"]
    doc = await col.find_one({"investigation_id": investigation_id})
    if not doc:
        raise HTTPException(status_code=404, detail=f"Investigation '{investigation_id}' not found")

    engine = KnowledgeGraphEngine()
    timeline_resp = engine.build_temporal_analysis(doc)
    return timeline_resp
