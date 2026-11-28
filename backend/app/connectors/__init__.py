from app.connectors.base import BaseConnector, ConnectorError, RateLimitError, UpstreamUnavailableError
from app.connectors.registry import ConnectorRegistry
from app.connectors.open_meteo import OpenMeteoConnector, OpenMeteoQuery
from app.connectors.flood_api import FloodApiConnector, FloodApiQuery
from app.connectors.overpass import OverpassConnector, OverpassQuery, BoundingBox, InfrastructureCategory
from app.connectors.gdelt import GDELTConnector, GdeltQuery, GdeltArticleRecord
from app.connectors.wayback import (
    WaybackConnector,
    WaybackRateLimiter,
    parse_cdx_response,
    validate_redirect_url,
    extract_text_from_html,
    extract_text_from_pdf,
)
from app.schemas.wayback import (
    WaybackCDXQuery,
    WaybackCaptureRecord,
    WaybackSearchResponse,
    WaybackMatchType,
    WaybackSnapshotRequest,
    WaybackSnapshotResponse,
    generate_capture_evidence_id,
)
from app.schemas.incident import IncidentCategory

# Register Open-Meteo Historical Weather connector
ConnectorRegistry.register(
    provider_id="open-meteo",
    connector_cls=OpenMeteoConnector,
    supported_categories=[
        IncidentCategory.NATURAL_DISASTER_FLOODING,
        IncidentCategory.WATER_DRAINAGE_FAILURE,
        IncidentCategory.ROAD_BRIDGE_DAMAGE,
        IncidentCategory.PUBLIC_INFRASTRUCTURE_FAILURE,
        IncidentCategory.ENVIRONMENTAL_POLLUTION
    ]
)

# Register Open-Meteo Flood API connector
ConnectorRegistry.register(
    provider_id="open-meteo-flood",
    connector_cls=FloodApiConnector,
    supported_categories=[
        IncidentCategory.NATURAL_DISASTER_FLOODING,
        IncidentCategory.WATER_DRAINAGE_FAILURE,
        IncidentCategory.PUBLIC_INFRASTRUCTURE_FAILURE,
        IncidentCategory.ROAD_BRIDGE_DAMAGE
    ]
)

# Register OpenStreetMap Overpass Infrastructure connector
ConnectorRegistry.register(
    provider_id="openstreetmap-overpass",
    connector_cls=OverpassConnector,
    supported_categories=[
        IncidentCategory.ROAD_BRIDGE_DAMAGE,
        IncidentCategory.WATER_DRAINAGE_FAILURE,
        IncidentCategory.PUBLIC_INFRASTRUCTURE_FAILURE,
        IncidentCategory.NATURAL_DISASTER_FLOODING,
        IncidentCategory.PUBLIC_SERVICE_ISSUE
    ]
)

# Register GDELT 2.0 News Discovery connector
ConnectorRegistry.register(
    provider_id="gdelt-news",
    connector_cls=GDELTConnector,
    supported_categories=list(IncidentCategory)
)

# Register Internet Archive Wayback Machine CDX connector
ConnectorRegistry.register(
    provider_id="wayback-cdx",
    connector_cls=WaybackConnector,
    supported_categories=list(IncidentCategory)
)

__all__ = [
    "BaseConnector",
    "ConnectorError",
    "RateLimitError",
    "UpstreamUnavailableError",
    "ConnectorRegistry",
    "OpenMeteoConnector",
    "OpenMeteoQuery",
    "FloodApiConnector",
    "FloodApiQuery",
    "OverpassConnector",
    "OverpassQuery",
    "BoundingBox",
    "InfrastructureCategory",
    "GDELTConnector",
    "GdeltQuery",
    "GdeltArticleRecord",
    "WaybackConnector",
    "WaybackRateLimiter",
    "WaybackCDXQuery",
    "WaybackCaptureRecord",
    "WaybackSearchResponse",
    "WaybackSnapshotRequest",
    "WaybackSnapshotResponse",
    "WaybackMatchType",
    "generate_capture_evidence_id",
    "parse_cdx_response",
    "validate_redirect_url",
    "extract_text_from_html",
    "extract_text_from_pdf"
]
