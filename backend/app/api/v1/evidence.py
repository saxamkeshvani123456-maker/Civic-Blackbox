import logging
from fastapi import APIRouter, HTTPException, Depends
from app.schemas.rag import IngestEvidenceRequest, IngestEvidenceResponse
from app.services.ingestion import EvidenceIngestionService
from app.services.embedding import GeminiConfigurationError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/evidence", tags=["Evidence Ingestion"])

@router.post("/ingest", response_model=IngestEvidenceResponse)
async def ingest_evidence(request: IngestEvidenceRequest):
    """
    Ingests genuine EvidenceProvenance records into persistent vector storage (Qdrant)
    and document storage (MongoDB).
    Generates 768-dimensional Gemini embeddings, preserves geographic and provenance metadata,
    and prevents duplicate vector records without fabricating text.
    """
    if not request.evidence_records:
        raise HTTPException(status_code=400, detail="No evidence records provided for ingestion")

    try:
        items = await EvidenceIngestionService.ingest_batch(request.evidence_records)
        indexed_count = sum(1 for it in items if it.status in ("INDEXED", "UPDATED"))
        return IngestEvidenceResponse(
            status="success",
            total_submitted=len(request.evidence_records),
            indexed_count=indexed_count,
            items=items,
            warnings=[]
        )
    except GeminiConfigurationError as gce:
        logger.error("Evidence ingestion failed due to missing Gemini API key: %s", gce)
        raise HTTPException(status_code=503, detail=str(gce))
    except Exception as e:
        logger.exception("Unexpected error during evidence ingestion: %s", e)
        raise HTTPException(status_code=500, detail=f"Evidence ingestion failed: {str(e)}")
