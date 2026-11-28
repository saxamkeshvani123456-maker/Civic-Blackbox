import json
import logging
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any, Union
import httpx
from pydantic import BaseModel, Field, field_validator, model_validator
from app.connectors.base import BaseConnector, ConnectorError, RateLimitError, UpstreamUnavailableError
from app.schemas.evidence import EvidenceProvenance
from app.schemas.incident import SourceType

logger = logging.getLogger(__name__)

# Configurable Overpass Public Mirror Pool
DEFAULT_OVERPASS_MIRRORS: List[str] = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter"
]

MAX_BBOX_AREA_SQ_DEGREES: float = 0.25  # ~55 km x 55 km max area to avoid server overload


class InfrastructureCategory(str, Enum):
    ROADS = "ROADS"
    BRIDGES = "BRIDGES"
    CULVERTS = "CULVERTS"
    DRAINAGE = "DRAINAGE"
    WATERWAYS = "WATERWAYS"
    EMERGENCY_SERVICES = "EMERGENCY_SERVICES"


# Documented OSM tag filters per infrastructure category
OSM_CATEGORY_FILTERS: Dict[InfrastructureCategory, List[str]] = {
    InfrastructureCategory.ROADS: [
        'way["highway"]'
    ],
    InfrastructureCategory.BRIDGES: [
        'way["bridge"]["bridge"!="no"]'
    ],
    InfrastructureCategory.CULVERTS: [
        'way["tunnel"="culvert"]',
        'way["culvert"]["culvert"!="no"]',
        'way["waterway"="culvert"]'
    ],
    InfrastructureCategory.DRAINAGE: [
        'way["waterway"~"^(drain|ditch)$"]',
        'node["waterway"~"^(drain|ditch)$"]',
        'node["man_made"="drainage_works"]'
    ],
    InfrastructureCategory.WATERWAYS: [
        'way["waterway"~"^(river|stream|canal)$"]'
    ],
    InfrastructureCategory.EMERGENCY_SERVICES: [
        'node["amenity"~"^(hospital|clinic|fire_station|police|ambulance_station)$"]',
        'way["amenity"~"^(hospital|clinic|fire_station|police|ambulance_station)$"]',
        'node["emergency"~"^(ambulance_station|fire_hydrant)$"]'
    ]
}


class BoundingBox(BaseModel):
    """
    Validated Geographic Bounding Box in standard Overpass order:
    south, west, north, east
    """
    south: float = Field(..., ge=-90.0, le=90.0, description="Southern latitude (-90.0 to 90.0)")
    west: float = Field(..., ge=-180.0, le=180.0, description="Western longitude (-180.0 to 180.0)")
    north: float = Field(..., ge=-90.0, le=90.0, description="Northern latitude (-90.0 to 90.0)")
    east: float = Field(..., ge=-180.0, le=180.0, description="Eastern longitude (-180.0 to 180.0)")

    @model_validator(mode="after")
    def validate_bounds(self):
        if self.south >= self.north:
            raise ValueError(f"Invalid bounding box: south ({self.south}) must be strictly less than north ({self.north})")
        if self.west >= self.east:
            raise ValueError(f"Invalid bounding box: west ({self.west}) must be strictly less than east ({self.east})")
        
        area = (self.north - self.south) * (self.east - self.west)
        if area > MAX_BBOX_AREA_SQ_DEGREES:
            raise ValueError(
                f"Bounding box area ({area:.4f} sq deg) exceeds maximum allowed ({MAX_BBOX_AREA_SQ_DEGREES} sq deg). "
                "Please specify a more focused investigation area to prevent server timeouts."
            )
        return self

    @property
    def area_sq_degrees(self) -> float:
        return (self.north - self.south) * (self.east - self.west)

    def to_overpass_bbox(self) -> str:
        """Returns Overpass bbox string: south,west,north,east"""
        return f"{self.south:.6f},{self.west:.6f},{self.north:.6f},{self.east:.6f}"


class OverpassQuery(BaseModel):
    """
    Structured query parameters for OpenStreetMap Overpass API.
    Raw Overpass QL injection is forbidden.
    """
    bbox: BoundingBox = Field(..., description="Geographic bounding box (south, west, north, east)")
    categories: List[InfrastructureCategory] = Field(
        default=[InfrastructureCategory.ROADS, InfrastructureCategory.BRIDGES],
        min_length=1,
        description="Infrastructure categories to query"
    )
    query_timeout_seconds: int = Field(
        default=25,
        ge=5,
        le=60,
        description="Overpass QL execution timeout in seconds (5 to 60)"
    )
    max_elements: Optional[int] = Field(
        default=2000,
        ge=1,
        le=10000,
        description="Maximum number of OSM elements to return"
    )

    @field_validator("categories")
    @classmethod
    def validate_unique_categories(cls, v: List[InfrastructureCategory]) -> List[InfrastructureCategory]:
        return list(dict.fromkeys(v))


def build_overpass_ql(query: OverpassQuery) -> str:
    """
    Builds safe, server-side generated Overpass QL string.
    Never accepts arbitrary raw QL from user input.
    """
    bbox_str = query.bbox.to_overpass_bbox()
    statements: List[str] = []

    for cat in query.categories:
        filters = OSM_CATEGORY_FILTERS.get(cat, [])
        for f in filters:
            statements.append(f"  {f}({bbox_str});")

    statements_block = "\n".join(statements)
    limit_clause = f" {query.max_elements}" if query.max_elements else ""

    ql = f"""[out:json][timeout:{query.query_timeout_seconds}][maxsize:16777216];
(
{statements_block}
);
out geom meta{limit_clause};"""
    return ql


def normalize_osm_to_geojson(raw_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Converts raw OSM JSON response into a valid GeoJSON FeatureCollection.
    Requirements:
    - Node geometries become Point features: [lon, lat]
    - Linear ways become LineString features: [[lon, lat], [lon, lat], ...]
    - Coordinates strictly in [longitude, latitude] order
    - Incomplete or missing geometries safely handled without invented coordinates
    - OSM metadata and tags preserved in properties
    """
    features: List[Dict[str, Any]] = []
    elements = raw_data.get("elements", [])

    for elem in elements:
        elem_type = elem.get("type")
        elem_id = elem.get("id")
        tags = elem.get("tags", {})
        
        properties = {
            "osm_id": elem_id,
            "osm_type": elem_type,
            "tags": tags,
            "version": elem.get("version"),
            "timestamp": elem.get("timestamp"),
            "changeset": elem.get("changeset"),
            "user": elem.get("user"),
            "uid": elem.get("uid"),
            "feature_classification": "MAPPED_INFRASTRUCTURE"
        }

        geometry: Optional[Dict[str, Any]] = None

        if elem_type == "node":
            lat = elem.get("lat")
            lon = elem.get("lon")
            if lat is not None and lon is not None:
                geometry = {
                    "type": "Point",
                    "coordinates": [round(lon, 7), round(lat, 7)]
                }
        elif elem_type == "way":
            way_geom = elem.get("geometry", [])
            valid_coords = [
                [round(pt["lon"], 7), round(pt["lat"], 7)]
                for pt in way_geom
                if isinstance(pt, dict) and "lon" in pt and "lat" in pt
            ]
            if len(valid_coords) >= 2:
                geometry = {
                    "type": "LineString",
                    "coordinates": valid_coords
                }
            elif len(valid_coords) == 1:
                geometry = {
                    "type": "Point",
                    "coordinates": valid_coords[0]
                }
            # If coordinates are missing or insufficient, geometry remains None (do not invent coordinates)

        feature = {
            "type": "Feature",
            "id": f"{elem_type}/{elem_id}",
            "geometry": geometry,
            "properties": properties
        }
        features.append(feature)

    return {
        "type": "FeatureCollection",
        "features": features
    }


class OverpassConnector(BaseConnector):
    """
    OpenStreetMap Overpass Infrastructure Connector.
    Queries genuine OSM nodes, ways, and relations via Overpass QL with:
    - Safe server-side query construction
    - Configurable mirror rotation and bounded failover
    - GeoJSON normalization
    - MongoDB caching
    - Epistemic separation between mapped physical infrastructure and damage claims
    """
    provider_id: str = "openstreetmap-overpass"
    endpoint_url: str = DEFAULT_OVERPASS_MIRRORS[0]
    default_timeout_seconds: float = 40.0
    cache_ttl_seconds: int = 86400 * 14  # 14 days cache for infrastructure features
    max_retries: int = 2

    def __init__(
        self,
        http_client: Optional[httpx.AsyncClient] = None,
        mirrors: Optional[List[str]] = None
    ):
        super().__init__(http_client=http_client)
        self.mirrors: List[str] = mirrors or list(DEFAULT_OVERPASS_MIRRORS)

    async def fetch(
        self,
        query: OverpassQuery,
        incident_id: Optional[str] = None
    ) -> EvidenceProvenance:
        """
        Executes an infrastructure inquiry against OpenStreetMap Overpass mirrors.
        Handles mirror failover, cache lookups, GeoJSON normalization, and provenance.
        """
        # Construct safe Overpass QL
        overpass_ql = build_overpass_ql(query)

        # Build canonical sanitized request parameters for fingerprinting
        canonical_params: Dict[str, Any] = {
            "bbox": {
                "south": round(query.bbox.south, 6),
                "west": round(query.bbox.west, 6),
                "north": round(query.bbox.north, 6),
                "east": round(query.bbox.east, 6)
            },
            "categories": sorted([c.value for c in query.categories]),
            "query_ql": overpass_ql.strip()
        }

        # Canonical endpoint string used for unified caching across mirror failovers
        canonical_endpoint = "https://overpass-api.de/api/interpreter"
        request_fingerprint = self.compute_request_fingerprint(canonical_endpoint, canonical_params)

        # 1. Check MongoDB Cache first
        cached_doc = await self.get_cached_response(request_fingerprint)
        if cached_doc:
            provenance_dict = cached_doc.get("provenance", {})
            provenance_dict["cache_status"] = "HIT"
            if incident_id and not provenance_dict.get("incident_id"):
                provenance_dict["incident_id"] = incident_id

            cached_prov = EvidenceProvenance(**provenance_dict)
            cache_notice = (
                "CACHED EVIDENCE NOTICE: This record was served from the civic evidence cache. "
                "Cached OpenStreetMap records reflect mapped state at retrieval time and must never "
                "be presented as real-time physical condition or current damage verification."
            )
            if cache_notice not in cached_prov.warnings:
                cached_prov.warnings.append(cache_notice)
            return cached_prov

        # 2. Live Fetch with Mirror Failover
        logger.info(
            "Executing Overpass query across mirrors. BoundingBox: [%s], Categories: %s",
            query.bbox.to_overpass_bbox(), [c.value for c in query.categories]
        )

        response: Optional[httpx.Response] = None
        successful_mirror: Optional[str] = None
        last_error: Optional[Exception] = None

        req_headers = {
            "User-Agent": "CivicBlackBox/1.0 (+https://github.com/CivicBlackBox)",
            "Accept": "application/json"
        }

        # Execute bounded failover across configured mirrors
        for mirror_url in self.mirrors:
            try:
                logger.info("Attempting Overpass mirror: %s", mirror_url)
                http_timeout = float(query.query_timeout_seconds) + 10.0
                
                resp = await self.client.post(
                    mirror_url,
                    data={"data": overpass_ql},
                    headers=req_headers,
                    timeout=http_timeout
                )

                if resp.status_code == 200:
                    response = resp
                    successful_mirror = mirror_url
                    logger.info("Overpass mirror [%s] succeeded with HTTP 200", mirror_url)
                    break
                elif resp.status_code == 429:
                    logger.warning("Overpass mirror [%s] returned HTTP 429 (Rate Limit). Trying next mirror...", mirror_url)
                    last_error = RateLimitError(f"Mirror {mirror_url} rate limited (HTTP 429)", status_code=429)
                    continue
                elif resp.status_code in (502, 503, 504):
                    logger.warning("Overpass mirror [%s] returned HTTP %s (Unavailable). Trying next mirror...", mirror_url, resp.status_code)
                    last_error = UpstreamUnavailableError(f"Mirror {mirror_url} returned HTTP {resp.status_code}", status_code=resp.status_code)
                    continue
                else:
                    logger.warning("Overpass mirror [%s] returned unexpected status %s", mirror_url, resp.status_code)
                    last_error = ConnectorError(f"Mirror {mirror_url} returned HTTP {resp.status_code}: {resp.text[:150]}")
                    continue
            except (httpx.TimeoutException, httpx.NetworkError) as net_err:
                logger.warning("Overpass mirror [%s] network/timeout failure (%s). Trying next mirror...", mirror_url, type(net_err).__name__)
                last_error = net_err
                continue

        if response is None or successful_mirror is None:
            # Fall back to most recent unexpired cached OSM record if live mirrors are down
            latest_cached = await self.get_latest_cached_response()
            if latest_cached:
                logger.info("Overpass mirrors unreachable; falling back to newest unexpired cached OSM record.")
                provenance_dict = latest_cached.get("provenance", {})
                provenance_dict["cache_status"] = "FALLBACK_CACHE"
                if incident_id and not provenance_dict.get("incident_id"):
                    provenance_dict["incident_id"] = incident_id
                cached_prov = EvidenceProvenance(**provenance_dict)
                fallback_warning = (
                    "OFFLINE FALLBACK NOTICE: All upstream OpenStreetMap mirrors were unreachable. "
                    "This evidence was served from a recent verified cache snapshot."
                )
                if fallback_warning not in cached_prov.warnings:
                    cached_prov.warnings.append(fallback_warning)
                return cached_prov

            error_msg = f"All Overpass mirrors failed. Last error: {last_error}"
            logger.error(error_msg)
            raise ConnectorError(error_msg) from last_error

        # Parse & Validate returned structure
        try:
            raw_data = response.json()
        except Exception as e:
            raise ConnectorError(f"Overpass mirror {successful_mirror} returned invalid JSON: {e}") from e

        if not isinstance(raw_data, dict) or "elements" not in raw_data:
            raise ConnectorError("Overpass returned unexpected JSON structure missing 'elements' array")

        elements = raw_data.get("elements", [])
        content_hash = self.compute_content_hash(response.content)

        # Convert to GeoJSON FeatureCollection
        geojson_collection = normalize_osm_to_geojson(raw_data)

        # Determine timestamps
        osm3s = raw_data.get("osm3s", {})
        osm_timestamp_str = osm3s.get("timestamp_osm_base")
        event_time = None
        if osm_timestamp_str:
            try:
                event_time = datetime.fromisoformat(osm_timestamp_str.replace("Z", "+00:00"))
            except Exception:
                event_time = None

        # Determine truncation status
        returned_element_count = len(elements)
        result_limit = query.max_elements
        results_truncated = bool(result_limit and returned_element_count >= result_limit)

        # Build Normalized Data Block
        normalized_data = {
            "feature_collection": geojson_collection,
            "elements_count": returned_element_count,
            "returned_element_count": returned_element_count,
            "result_limit": result_limit,
            "results_truncated": results_truncated,
            "features_count": len(geojson_collection.get("features", [])),
            "requested_categories": [c.value for c in query.categories],
            "bounding_box": {
                "south": query.bbox.south,
                "west": query.bbox.west,
                "north": query.bbox.north,
                "east": query.bbox.east,
                "area_sq_degrees": round(query.bbox.area_sq_degrees, 6)
            },
            "responding_mirror": successful_mirror,
            "generated_query_ql": overpass_ql,
            "osm_base_timestamp": osm_timestamp_str,
            "generator": raw_data.get("generator")
        }

        # Epistemic Warnings and Civic Attribution Disclaimers
        warnings = [
            "MAPPED INFRASTRUCTURE CLASSIFICATION: OpenStreetMap features indicate documented physical presence "
            "and geometry (MAPPED_INFRASTRUCTURE) at the time of mapping. A mapped feature does NOT verify operational "
            "status, physical integrity, or recent structural damage.",
            "EPISTEMIC SAFETY WARNING: Never infer bridge collapse, road blockage, or drainage choke merely from OSM tags. "
            "Physical damage requires corroboration with separate official civic damage reports or on-the-ground sensor data.",
            "COMMUNITY DATASET VARIABILITY: OpenStreetMap is a community-maintained geographic database. Tagging completeness, "
            "drainage detail, and mapping recency vary significantly across jurisdictions and rural vs. urban regions.",
            "ABSENCE NOTICE: The absence of an infrastructure element in OpenStreetMap does NOT prove that the asset does not "
            "exist in reality; it indicates only that the feature has not been mapped in the OpenStreetMap database."
        ]

        if results_truncated:
            warnings.append(
                f"TRUNCATION WARNING: Query output reached the configured result limit of {result_limit} elements. "
                "This result set has been truncated and must NEVER be presented as a comprehensive physical infrastructure inventory."
            )

        # Assemble Evidence Provenance Object
        provenance = EvidenceProvenance(
            incident_id=incident_id,
            source_provider=self.provider_id,
            source_type=SourceType.MAPPED_GEOSPATIAL_BASELINE,
            original_source_url=successful_mirror,
            sanitized_request_parameters=canonical_params,
            publisher="OpenStreetMap Contributors",
            applicable_licence="Open Database License (ODbL)",
            attribution_text="© OpenStreetMap contributors. OpenStreetMap data is licensed under the Open Data Commons Open Database License (ODbL).",
            retrieval_timestamp_utc=datetime.now(timezone.utc),
            event_timestamp_utc=event_time,
            http_status=response.status_code,
            request_fingerprint=request_fingerprint,
            response_sha256_hash=content_hash,
            cache_status="MISS",
            raw_payload_reference=None,
            normalized_data=normalized_data,
            validation_status="VALIDATED",
            warnings=warnings
        )

        # 3. Store in MongoDB Cache
        await self.save_cached_response(
            request_fingerprint=request_fingerprint,
            endpoint=canonical_endpoint,
            sanitized_params=canonical_params,
            http_status=response.status_code,
            response_hash=content_hash,
            raw_json_data=raw_data,
            provenance_dict=provenance.model_dump(mode="json")
        )

        return provenance
