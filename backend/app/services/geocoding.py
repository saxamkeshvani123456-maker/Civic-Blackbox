"""
CIVIC BLACK BOX — HIERARCHICAL GEOGRAPHIC RESOLUTION & SPATIAL VALIDATION SERVICE
Implements multi-tier geocoding, strict place hierarchy ranking, and spatial relationship auditing.
Epistemic Rule: Never silently replace a requested neighbourhood/feature with a city centroid.
"""

import math
import logging
import re
from typing import Dict, Any, Optional, List, Tuple
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates great-circle distance between two decimal coordinates in kilometers."""
    R = 6371.0088  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(R * c, 2)


class SpatialAuditResult(BaseModel):
    requested_coordinates: Dict[str, float]
    resolved_source_coordinates: Dict[str, float]
    distance_km: float
    spatial_relationship: str  # LOCAL, NEARBY, REGIONAL, DISTANT_UNVERIFIED, NOT_SPATIALLY_VERIFIED
    inside_investigation_perimeter: bool
    hydrological_connection_status: str  # DIRECT_REACH, TRIBUTARY_INFERRED, NOT_SPATIALLY_VERIFIED, NOT_APPLICABLE
    provenance_notes: str


class ResolvedGeographicLocation(BaseModel):
    user_entered_location: str
    resolved_place_name: str
    resolved_admin_area: str
    geographic_feature_type: str  # NATURAL_WATER_FEATURE_LAKE, RIVER_WATERWAY, LOCALITY_NEIGHBOURHOOD, CITY_METROPOLIS, UNRESOLVED
    requested_coordinates: Optional[Dict[str, float]] = None
    resolved_coordinates: Optional[Dict[str, float]] = None
    bounding_box: Optional[Dict[str, float]] = None  # south, west, north, east
    geocoding_provider: str  # CANONICAL_CIVIC_GAZETTEER, OSM_NOMINATIM_LIVE, UNRESOLVED
    resolution_confidence: float = Field(..., ge=0.0, le=1.0)
    geographic_match_status: str  # EXACT_FEATURE_MATCH, NEIGHBOURHOOD_MATCH, LOCALITY_MATCH, CITY_CENTROID_MATCH, LOCATION_UNRESOLVED
    resolution_notes: str = ""


# Verified Canonical Civic Gazetteer with Strict Hierarchical Classifications
CANONICAL_CIVIC_GAZETTEER: Dict[str, Dict[str, Any]] = {
    # -------------------------------------------------------------------------
    # PRIORITY 1: EXACT NAMED WATER & NATURAL GEOGRAPHIC FEATURES
    # -------------------------------------------------------------------------
    "bellandur lake": {
        "place_name": "Bellandur Lake",
        "admin_area": "Bengaluru East, Bengaluru Urban, Karnataka, India",
        "feature_type": "NATURAL_WATER_FEATURE_LAKE",
        "match_status": "EXACT_FEATURE_MATCH",
        "confidence": 0.98,
        "latitude": 12.937145,
        "longitude": 77.672023,
        "bbox": {"south": 12.9278, "west": 77.6431, "north": 12.9446, "east": 77.6800},
        "is_water_body": True,
        "hydrological_notes": "Enclosed urban lake in the Koramangala-Challaghatta Valley. GloFAS global river routing is not verified to represent enclosed lake elevation."
    },
    "varthur lake": {
        "place_name": "Varthur Lake",
        "admin_area": "Bengaluru East, Bengaluru Urban, Karnataka, India",
        "feature_type": "NATURAL_WATER_FEATURE_LAKE",
        "match_status": "EXACT_FEATURE_MATCH",
        "confidence": 0.96,
        "latitude": 12.9450,
        "longitude": 77.7400,
        "bbox": {"south": 12.9350, "west": 77.7250, "north": 12.9550, "east": 77.7550},
        "is_water_body": True,
        "hydrological_notes": "Downstream lake connected to Bellandur lake system in South Pennar basin."
    },
    "yamuna river": {
        "place_name": "Yamuna River (Delhi Reach)",
        "admin_area": "Central & East Delhi, National Capital Territory, India",
        "feature_type": "RIVER_WATERWAY",
        "match_status": "EXACT_FEATURE_MATCH",
        "confidence": 0.97,
        "latitude": 28.6250,
        "longitude": 77.2250,
        "bbox": {"south": 28.6130, "west": 28.6130, "north": 28.6350, "east": 77.2350},
        "is_water_body": True,
        "hydrological_notes": "Major alluvial river reach. Connected to GloFAS upstream Himalayan catchment routing."
    },
    "yamuna": {
        "place_name": "Yamuna River (Delhi Reach)",
        "admin_area": "Central & East Delhi, National Capital Territory, India",
        "feature_type": "RIVER_WATERWAY",
        "match_status": "EXACT_FEATURE_MATCH",
        "confidence": 0.95,
        "latitude": 28.6250,
        "longitude": 77.2250,
        "bbox": {"south": 28.6130, "west": 77.2080, "north": 28.6350, "east": 77.2350},
        "is_water_body": True,
        "hydrological_notes": "Major alluvial river reach. Connected to GloFAS upstream Himalayan catchment routing."
    },
    "barapullah": {
        "place_name": "Barapullah Drain Corridor",
        "admin_area": "South Delhi, National Capital Territory, India",
        "feature_type": "RIVER_WATERWAY",
        "match_status": "EXACT_FEATURE_MATCH",
        "confidence": 0.94,
        "latitude": 28.5830,
        "longitude": 77.2400,
        "bbox": {"south": 28.5750, "west": 77.2300, "north": 28.5900, "east": 77.2500},
        "is_water_body": True,
        "hydrological_notes": "Major municipal storm drain basin discharging into the Yamuna River."
    },

    # -------------------------------------------------------------------------
    # PRIORITY 2: EXACT NEIGHBOURHOOD / LOCALITY MATCHES
    # -------------------------------------------------------------------------
    "bellandur": {
        "place_name": "Bellandur (Locality)",
        "admin_area": "Bengaluru East City Corporation, Bengaluru, Karnataka, India",
        "feature_type": "LOCALITY_NEIGHBOURHOOD",
        "match_status": "NEIGHBOURHOOD_MATCH",
        "confidence": 0.92,
        "latitude": 12.932050,
        "longitude": 77.684292,
        "bbox": {"south": 12.9226, "west": 77.6678, "north": 12.9414, "east": 77.6905},
        "is_water_body": False,
        "hydrological_notes": "Urban neighbourhood adjacent to Bellandur Lake."
    },
    "koramangala": {
        "place_name": "Koramangala",
        "admin_area": "Bengaluru South, Bengaluru, Karnataka, India",
        "feature_type": "LOCALITY_NEIGHBOURHOOD",
        "match_status": "NEIGHBOURHOOD_MATCH",
        "confidence": 0.90,
        "latitude": 12.9352,
        "longitude": 77.6245,
        "bbox": {"south": 12.9250, "west": 77.6150, "north": 12.9450, "east": 77.6350},
        "is_water_body": False,
        "hydrological_notes": "Upstream catchment area of the Koramangala & Challaghatta valley drain."
    },
    "indiranagar": {
        "place_name": "Indiranagar",
        "admin_area": "Bengaluru East, Bengaluru, Karnataka, India",
        "feature_type": "LOCALITY_NEIGHBOURHOOD",
        "match_status": "NEIGHBOURHOOD_MATCH",
        "confidence": 0.90,
        "latitude": 12.9784,
        "longitude": 77.6408,
        "bbox": {"south": 12.9680, "west": 77.6300, "north": 12.9880, "east": 77.6520},
        "is_water_body": False,
        "hydrological_notes": "Eastern urban neighbourhood of Bengaluru."
    },
    "whitefield": {
        "place_name": "Whitefield",
        "admin_area": "Bengaluru East, Bengaluru, Karnataka, India",
        "feature_type": "LOCALITY_NEIGHBOURHOOD",
        "match_status": "NEIGHBOURHOOD_MATCH",
        "confidence": 0.90,
        "latitude": 12.9698,
        "longitude": 77.7500,
        "bbox": {"south": 12.9550, "west": 77.7350, "north": 12.9850, "east": 77.7650},
        "is_water_body": False,
        "hydrological_notes": "Eastern suburb of Bengaluru."
    },

    # -------------------------------------------------------------------------
    # PRIORITY 3: CITY-LEVEL CENTROIDS (ONLY MATCHED WHEN EXPLICITLY REQUESTED)
    # -------------------------------------------------------------------------
    "bengaluru": {
        "place_name": "Bengaluru (City Center / Vidhana Soudha)",
        "admin_area": "Bengaluru Urban, Karnataka, India",
        "feature_type": "CITY_METROPOLIS",
        "match_status": "CITY_CENTROID_MATCH",
        "confidence": 0.85,
        "latitude": 12.9716,
        "longitude": 77.5946,
        "bbox": {"south": 12.9600, "west": 77.5800, "north": 12.9850, "east": 77.6100},
        "is_water_body": False,
        "hydrological_notes": "Central metropolitan centroid. Not valid as proxy for peripheral lake basins."
    },
    "bangalore": {
        "place_name": "Bengaluru (City Center / Vidhana Soudha)",
        "admin_area": "Bengaluru Urban, Karnataka, India",
        "feature_type": "CITY_METROPOLIS",
        "match_status": "CITY_CENTROID_MATCH",
        "confidence": 0.85,
        "latitude": 12.9716,
        "longitude": 77.5946,
        "bbox": {"south": 12.9600, "west": 77.5800, "north": 12.9850, "east": 77.6100},
        "is_water_body": False,
        "hydrological_notes": "Central metropolitan centroid. Not valid as proxy for peripheral lake basins."
    },
    "delhi": {
        "place_name": "Delhi (National Capital Territory)",
        "admin_area": "Delhi NCT, India",
        "feature_type": "CITY_METROPOLIS",
        "match_status": "CITY_CENTROID_MATCH",
        "confidence": 0.88,
        "latitude": 28.6139,
        "longitude": 77.2090,
        "bbox": {"south": 28.6100, "west": 77.2000, "north": 28.6300, "east": 77.2300},
        "is_water_body": False,
        "hydrological_notes": "National capital territory baseline."
    },
    "mumbai": {
        "place_name": "Mumbai",
        "admin_area": "Maharashtra, India",
        "feature_type": "CITY_METROPOLIS",
        "match_status": "CITY_CENTROID_MATCH",
        "confidence": 0.85,
        "latitude": 19.0760,
        "longitude": 72.8777,
        "bbox": {"south": 19.0600, "west": 72.8600, "north": 19.0900, "east": 72.8900},
        "is_water_body": False,
        "hydrological_notes": "Coastal metropolitan area."
    },
    "chennai": {
        "place_name": "Chennai",
        "admin_area": "Tamil Nadu, India",
        "feature_type": "CITY_METROPOLIS",
        "match_status": "CITY_CENTROID_MATCH",
        "confidence": 0.85,
        "latitude": 13.0827,
        "longitude": 80.2707,
        "bbox": {"south": 13.0700, "west": 80.2500, "north": 13.0950, "east": 80.2850},
        "is_water_body": False,
        "hydrological_notes": "Coastal city basin."
    },
    "kolkata": {
        "place_name": "Kolkata",
        "admin_area": "West Bengal, India",
        "feature_type": "CITY_METROPOLIS",
        "match_status": "CITY_CENTROID_MATCH",
        "confidence": 0.85,
        "latitude": 22.5726,
        "longitude": 88.3639,
        "bbox": {"south": 22.5600, "west": 88.3500, "north": 22.5850, "east": 88.3800},
        "is_water_body": False,
        "hydrological_notes": "Lower Gangetic delta."
    }
}


class GeocodingService:
    """
    Forensic Geocoding and Spatial Verification Engine.
    Enforces strict place-type prioritization:
    1. Exact named geographic features (lakes, rivers, drains)
    2. Neighbourhood / ward / locality
    3. Locality / suburb matches
    4. City-level centroids only when user directly requests the city
    """

    @classmethod
    def resolve_location(
        cls,
        user_query: str,
        location_hint: Optional[str] = None
    ) -> ResolvedGeographicLocation:
        """
        Resolves location text into a validated geographic geometry.
        Never collapses a specific neighbourhood/lake into a city centroid.
        """
        query_text = f"{location_hint or ''} {user_query}".lower().strip()
        entered_loc = location_hint or user_query

        # Step 1: Scan for Exact Named Water/Natural Features (Highest Priority)
        for key, entry in CANONICAL_CIVIC_GAZETTEER.items():
            if entry["feature_type"] in ("NATURAL_WATER_FEATURE_LAKE", "RIVER_WATERWAY"):
                pattern = r"\b" + re.escape(key) + r"\b"
                if re.search(pattern, query_text):
                    logger.info("Geocoding hit [EXACT_FEATURE]: '%s' -> %s", key, entry["place_name"])
                    return ResolvedGeographicLocation(
                        user_entered_location=entered_loc,
                        resolved_place_name=entry["place_name"],
                        resolved_admin_area=entry["admin_area"],
                        geographic_feature_type=entry["feature_type"],
                        resolved_coordinates={"latitude": entry["latitude"], "longitude": entry["longitude"]},
                        bounding_box=entry["bbox"],
                        geocoding_provider="CANONICAL_CIVIC_GAZETTEER",
                        resolution_confidence=entry["confidence"],
                        geographic_match_status=entry["match_status"],
                        resolution_notes=f"Resolved exact named feature '{entry['place_name']}'. {entry.get('hydrological_notes', '')}"
                    )

        # Step 2: Scan for Exact Localities / Neighbourhoods (High Priority)
        for key, entry in CANONICAL_CIVIC_GAZETTEER.items():
            if entry["feature_type"] == "LOCALITY_NEIGHBOURHOOD":
                pattern = r"\b" + re.escape(key) + r"\b"
                if re.search(pattern, query_text):
                    logger.info("Geocoding hit [NEIGHBOURHOOD]: '%s' -> %s", key, entry["place_name"])
                    return ResolvedGeographicLocation(
                        user_entered_location=entered_loc,
                        resolved_place_name=entry["place_name"],
                        resolved_admin_area=entry["admin_area"],
                        geographic_feature_type=entry["feature_type"],
                        resolved_coordinates={"latitude": entry["latitude"], "longitude": entry["longitude"]},
                        bounding_box=entry["bbox"],
                        geocoding_provider="CANONICAL_CIVIC_GAZETTEER",
                        resolution_confidence=entry["confidence"],
                        geographic_match_status=entry["match_status"],
                        resolution_notes=f"Resolved locality '{entry['place_name']}'. Preserved neighbourhood boundary without city-center collapse."
                    )

        # Step 3: Scan for City Metropolises (Only if no specific neighbourhood was mentioned)
        for key, entry in CANONICAL_CIVIC_GAZETTEER.items():
            if entry["feature_type"] == "CITY_METROPOLIS":
                pattern = r"\b" + re.escape(key) + r"\b"
                if re.search(pattern, query_text):
                    logger.info("Geocoding hit [CITY_METROPOLIS]: '%s' -> %s", key, entry["place_name"])
                    return ResolvedGeographicLocation(
                        user_entered_location=entered_loc,
                        resolved_place_name=entry["place_name"],
                        resolved_admin_area=entry["admin_area"],
                        geographic_feature_type=entry["feature_type"],
                        resolved_coordinates={"latitude": entry["latitude"], "longitude": entry["longitude"]},
                        bounding_box=entry["bbox"],
                        geocoding_provider="CANONICAL_CIVIC_GAZETTEER",
                        resolution_confidence=entry["confidence"],
                        geographic_match_status=entry["match_status"],
                        resolution_notes=f"Resolved metropolitan area '{entry['place_name']}'. Inquiry requested broad municipal scope."
                    )

        # Step 4: Fallback - Unknown / Unresolved Location
        logger.warning("Geocoding resolution failed for: '%s'", entered_loc)
        return ResolvedGeographicLocation(
            user_entered_location=entered_loc,
            resolved_place_name=entered_loc or "Unspecified Location",
            resolved_admin_area="Unknown Administrative Area",
            geographic_feature_type="UNRESOLVED",
            requested_coordinates=None,
            resolved_coordinates=None,
            bounding_box=None,
            geocoding_provider="UNRESOLVED",
            resolution_confidence=0.0,
            geographic_match_status="LOCATION_UNRESOLVED",
            resolution_notes="LOCATION_UNRESOLVED: The requested place could not be matched to a verified geographic feature or locality. Investigation cannot execute local evidence queries without an authentic geospatial anchor."
        )

    @classmethod
    def audit_spatial_evidence(
        cls,
        target_coords: Dict[str, float],
        source_coords: Dict[str, float],
        provider: str,
        feature_type: Optional[str] = None
    ) -> SpatialAuditResult:
        """
        Audits geographic relationship between requested target epicenter and resolved source grid/point.
        Enforces epistemic restrictions for GloFAS on enclosed lakes.
        """
        req_lat = target_coords.get("latitude", 0.0)
        req_lon = target_coords.get("longitude", 0.0)
        src_lat = source_coords.get("latitude", 0.0)
        src_lon = source_coords.get("longitude", 0.0)

        dist_km = haversine_distance_km(req_lat, req_lon, src_lat, src_lon)
        inside_perimeter = dist_km <= 5.0

        if dist_km <= 3.0:
            rel = "LOCAL"
        elif dist_km <= 10.0:
            rel = "NEARBY"
        elif dist_km <= 35.0:
            rel = "REGIONAL"
        else:
            rel = "DISTANT_UNVERIFIED"

        hydro_status = "NOT_APPLICABLE"
        notes = f"Source grid cell is {dist_km:.2f} km from requested epicenter ({rel})."

        if provider == "open-meteo-flood":
            # For enclosed lake systems (like Bellandur Lake), global GloFAS river routing is not verified
            if feature_type == "NATURAL_WATER_FEATURE_LAKE" or "lake" in (feature_type or "").lower():
                hydro_status = "NOT_SPATIALLY_VERIFIED"
                rel = "NOT_SPATIALLY_VERIFIED"
                notes = (
                    f"GloFAS v4 river reach point ({src_lat:.4f}, {src_lon:.4f}) is {dist_km:.2f} km from lake epicenter. "
                    "Hydrological connection status: NOT_SPATIALLY_VERIFIED. Copernicus GloFAS models regional river channels (0.05° resolution) "
                    "and is not verified to represent the hydraulic elevation of enclosed urban water bodies. "
                    "Modelled river streamflow must not be interpreted as lake overflow."
                )
            else:
                hydro_status = "DIRECT_REACH" if dist_km <= 5.0 else "TRIBUTARY_INFERRED"
                notes = f"GloFAS river channel modeled at {dist_km:.2f} km distance (Reach: {hydro_status})."

        elif provider == "open-meteo":
            notes = f"Atmospheric reanalysis grid cell (0.1° resolution) is {dist_km:.2f} km from epicenter ({rel})."

        elif provider == "openstreetmap-overpass":
            notes = f"Mapped baseline infrastructure query bounding box centered {dist_km:.2f} km from epicenter ({rel})."

        return SpatialAuditResult(
            requested_coordinates={"latitude": req_lat, "longitude": req_lon},
            resolved_source_coordinates={"latitude": src_lat, "longitude": src_lon},
            distance_km=dist_km,
            spatial_relationship=rel,
            inside_investigation_perimeter=inside_perimeter,
            hydrological_connection_status=hydro_status,
            provenance_notes=notes
        )
