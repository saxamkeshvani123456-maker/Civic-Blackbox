import logging
from fastapi import APIRouter, HTTPException
from app.schemas.rag import (
    RAGRetrieveRequest,
    RAGRetrieveResponse,
    RAGQueryRequest,
    RAGQueryResponse
)
from app.services.retrieval import RAGRetrievalService
from app.services.embedding import GeminiConfigurationError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rag", tags=["Retrieval-Augmented Generation"])

@router.post("/retrieve", response_model=RAGRetrieveResponse)
async def retrieve_evidence(request: RAGRetrieveRequest):
    """
    Semantically retrieves relevant civic evidence from persistent Qdrant storage.
    Preserves evidence IDs, source provenance, and similarity scores.
    Returns honest empty results when no evidence meets relevance threshold.
    """
    try:
        response = await RAGRetrievalService.retrieve_evidence(
            query=request.query,
            limit=request.limit,
            score_threshold=request.score_threshold,
            filter_provider=request.filter_provider,
            filter_source_type=request.filter_source_type,
            filter_incident_id=request.filter_incident_id,
            filter_start_date=request.filter_start_date,
            filter_end_date=request.filter_end_date,
            filter_bbox=request.filter_bbox
        )
        return response
    except GeminiConfigurationError as gce:
        logger.error("Evidence retrieval failed due to missing Gemini API key: %s", gce)
        raise HTTPException(status_code=503, detail=str(gce))
    except Exception as e:
        logger.exception("Unexpected error during semantic retrieval: %s", e)
        raise HTTPException(status_code=500, detail=f"Evidence retrieval failed: {str(e)}")

@router.post("/query", response_model=RAGQueryResponse)
async def query_rag(request: RAGQueryRequest):
    """
    Executes grounded question answering using verified evidence stored in Qdrant.
    Strictly grounds answers on source citations and reports honest no-evidence status.
    """
    try:
        response = await RAGRetrievalService.answer_question(
            question=request.question,
            limit=request.limit,
            score_threshold=request.score_threshold,
            filter_incident_id=request.filter_incident_id
        )
        return response
    except GeminiConfigurationError as gce:
        logger.error("RAG query failed due to missing Gemini API key: %s", gce)
        raise HTTPException(status_code=503, detail=str(gce))
    except Exception as e:
        logger.exception("Unexpected error during RAG query: %s", e)
        raise HTTPException(status_code=500, detail=f"RAG query failed: {str(e)}")
