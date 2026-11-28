import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends, Request
from app.connectors.registry import ConnectorRegistry
from app.connectors.open_meteo import OpenMeteoConnector, OpenMeteoQuery
from app.connectors.flood_api import FloodApiConnector, FloodApiQuery
from app.connectors.overpass import OverpassConnector, OverpassQuery
from app.connectors.gdelt import GDELTConnector, GdeltQuery
from app.connectors.wayback import WaybackConnector
from app.schemas.wayback import (
    WaybackCDXQuery,
    WaybackSearchResponse,
    WaybackSnapshotRequest,
    WaybackSnapshotResponse,
)
from app.schemas.evidence import EvidenceProvenance
from app.connectors.base import ConnectorError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/connectors", tags=["Data Connectors"])

@router.get("", response_model=Dict[str, Any])
async def list_connectors():
    """List all registered external civic data connectors."""
    return {
        "status": "success",
        "registered_connectors": ConnectorRegistry.list_registered()
    }

@router.post("/open-meteo", response_model=EvidenceProvenance)
async def query_open_meteo(
    query: OpenMeteoQuery,
    request: Request,
    incident_id: Optional[str] = None
):
    """
    Query Open-Meteo Historical Weather Archive.
    Reuses shared HTTP client, enforces rate limits, checks MongoDB cache,
    and returns standardized EvidenceProvenance record.
    """
    connector_cls = ConnectorRegistry.get("open-meteo")
    if not connector_cls:
        raise HTTPException(status_code=500, detail="Open-Meteo connector is not registered")
    
    # Retrieve shared HTTP client from application state
    http_client = getattr(request.app.state, "http_client", None)
    connector = connector_cls(http_client=http_client)

    try:
        provenance = await connector.fetch(query=query, incident_id=incident_id)
        return provenance
    except ConnectorError as ce:
        logger.error("Open-Meteo connector error: %s", ce)
        raise HTTPException(status_code=ce.status_code or 502, detail=str(ce))
    except Exception as e:
        logger.exception("Unexpected error in Open-Meteo connector: %s", e)
        raise HTTPException(status_code=500, detail=f"Internal connector error: {str(e)}")

@router.post("/flood-api", response_model=EvidenceProvenance)
async def query_flood_api(
    query: FloodApiQuery,
    request: Request,
    incident_id: Optional[str] = None
):
    """
    Query Open-Meteo Global Flood API (GloFAS v4 Seamless streamflow).
    Returns river discharge, cell selection info, units (m³/s), provenance,
    and scientific caveats regarding localized street-level flooding.
    """
    connector_cls = ConnectorRegistry.get("open-meteo-flood")
    if not connector_cls:
        raise HTTPException(status_code=500, detail="Flood API connector is not registered")
    
    http_client = getattr(request.app.state, "http_client", None)
    connector = connector_cls(http_client=http_client)

    try:
        provenance = await connector.fetch(query=query, incident_id=incident_id)
        return provenance
    except ConnectorError as ce:
        logger.error("Flood API connector error: %s", ce)
        raise HTTPException(status_code=ce.status_code or 502, detail=str(ce))
    except Exception as e:
        logger.exception("Unexpected error in Flood API connector: %s", e)
        raise HTTPException(status_code=500, detail=f"Internal connector error: {str(e)}")

@router.post("/openstreetmap", response_model=EvidenceProvenance)
async def query_openstreetmap(
    query: OverpassQuery,
    request: Request,
    incident_id: Optional[str] = None
):
    """
    Query OpenStreetMap Infrastructure via Overpass API.
    Retrieves genuine OSM nodes, ways, and relations for specified infrastructure
    categories within a validated bounding box.
    Normalizes elements into GeoJSON FeatureCollection with ODbL attribution,
    computes content hash, queries with mirror failover, and enforces epistemic
    separation between mapped infrastructure and damage claims.
    """
    connector_cls = ConnectorRegistry.get("openstreetmap-overpass")
    if not connector_cls:
        raise HTTPException(status_code=500, detail="OpenStreetMap Overpass connector is not registered")

    http_client = getattr(request.app.state, "http_client", None)
    connector = connector_cls(http_client=http_client)

    try:
        provenance = await connector.fetch(query=query, incident_id=incident_id)
        return provenance
    except ConnectorError as ce:
        logger.error("OpenStreetMap Overpass connector error: %s", ce)
        raise HTTPException(status_code=ce.status_code or 502, detail=str(ce))
    except Exception as e:
        logger.exception("Unexpected error in OpenStreetMap Overpass connector: %s", e)
        raise HTTPException(status_code=500, detail=f"Internal connector error: {str(e)}")

@router.post("/gdelt", response_model=EvidenceProvenance)
async def query_gdelt_news(
    query: GdeltQuery,
    request: Request,
    incident_id: Optional[str] = None
):
    """
    Query GDELT DOC 2.0 API for news media discovery.
    Supports rolling 3-month queries with rate limiting (min 5s interval),
    rejection of historical queries older than 90 days with HISTORICAL_SEARCH_UNSUPPORTED,
    MongoDB caching, SHA-256 fingerprinting, and epistemic warnings.
    """
    connector_cls = ConnectorRegistry.get("gdelt-news")
    if not connector_cls:
        raise HTTPException(status_code=500, detail="GDELT news connector is not registered")

    http_client = getattr(request.app.state, "http_client", None)
    connector = connector_cls(http_client=http_client)

    try:
        provenance = await connector.fetch(query=query, incident_id=incident_id)
        return provenance
    except ConnectorError as ce:
        logger.error("GDELT connector error: %s", ce)
        raise HTTPException(status_code=ce.status_code or 502, detail=str(ce))
    except Exception as e:
        logger.exception("Unexpected error in GDELT connector: %s", e)
        raise HTTPException(status_code=500, detail=f"Internal connector error: {str(e)}")

@router.post("/wayback", response_model=WaybackSearchResponse)
async def query_wayback(
    query: WaybackCDXQuery,
    request: Request,
    incident_id: Optional[str] = None
):
    """
    Query Internet Archive Wayback Machine CDX API for historical capture discovery.
    Enforces SSRF prevention, in-memory rate limiting (min 1.5s interval),
    CDX JSON dynamic parsing, calendar timestamp validation, and 24h MongoDB caching.
    """
    connector_cls = ConnectorRegistry.get("wayback-cdx")
    if not connector_cls:
        raise HTTPException(status_code=500, detail="Wayback CDX connector is not registered")

    http_client = getattr(request.app.state, "http_client", None)
    connector = connector_cls(http_client=http_client)

    try:
        search_response = await connector.search(query=query, incident_id=incident_id)
        return search_response
    except ConnectorError as ce:
        logger.error("Wayback connector error: %s", ce)
        raise HTTPException(status_code=ce.status_code or 502, detail=str(ce))
    except Exception as e:
        logger.exception("Unexpected error in Wayback connector: %s", e)
        raise HTTPException(status_code=500, detail=f"Internal connector error: {str(e)}")

@router.post("/wayback/snapshot", response_model=WaybackSnapshotResponse)
async def extract_wayback_snapshot(
    snapshot_request: WaybackSnapshotRequest,
    request: Request,
    incident_id: Optional[str] = None
):
    """
    Safely retrieves and extracts text from an archived snapshot on web.archive.org.
    Enforces SSRF prevention, strict web.archive.org domain isolation, manual redirect verification (max 3 hops),
    streaming chunk downloads (max 5MB HTML, 15MB PDF), magic bytes/null-byte checks,
    and 90-day MongoDB evidence caching.
    """
    connector_cls = ConnectorRegistry.get("wayback-cdx")
    if not connector_cls:
        raise HTTPException(status_code=500, detail="Wayback CDX connector is not registered")

    http_client = getattr(request.app.state, "http_client", None)
    connector = connector_cls(http_client=http_client)

    try:
        snapshot_response = await connector.extract_snapshot(request=snapshot_request, incident_id=incident_id)
        return snapshot_response
    except ConnectorError as ce:
        logger.error("Wayback snapshot extraction error: %s", ce)
        raise HTTPException(status_code=ce.status_code or 502, detail=str(ce))
    except Exception as e:
        logger.exception("Unexpected error in Wayback snapshot extraction: %s", e)
        raise HTTPException(status_code=500, detail=f"Internal snapshot extraction error: {str(e)}")


