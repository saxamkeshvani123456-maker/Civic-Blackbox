from fastapi import APIRouter
from app.api.v1.health import router as health_router
from app.api.v1.connectors import router as connectors_router
from app.api.v1.evidence import router as evidence_router
from app.api.v1.rag import router as rag_router
from app.api.v1.investigation import router as investigation_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(connectors_router)
api_v1_router.include_router(evidence_router)
api_v1_router.include_router(rag_router)
api_v1_router.include_router(investigation_router)
