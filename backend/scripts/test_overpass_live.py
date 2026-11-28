import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

import httpx
from pydantic import ValidationError
from app.db.mongodb import MongoDBManager
from app.connectors.overpass import (
    OverpassConnector,
    OverpassQuery,
    BoundingBox,
    InfrastructureCategory,
    DEFAULT_OVERPASS_MIRRORS,
    MAX_BBOX_AREA_SQ_DEGREES
)

async def run_live_test(
    south: float,
    west: float,
    north: float,
    east: float,
    categories: list,
    timeout_sec: int
):
    print("=" * 85)
    print("CIVIC BLACK BOX: OPENSTREETMAP OVERPASS API LIVE INTEGRATION & CACHE TEST")
    print("=" * 85)
    print(f"Timestamp (UTC): {datetime.now(timezone.utc).isoformat()}")
    print("Input Parameters:")
    print(f"  Bounding Box:    south={south}, west={west}, north={north}, east={east}")
    print(f"  Categories:      {categories}")
    print(f"  Query Timeout:   {timeout_sec}s")
    print("-" * 85)

    # 1. Connect to MongoDB
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()

    # 2. Setup shared HTTP client
    async with httpx.AsyncClient(timeout=float(timeout_sec) + 15.0) as http_client:
        connector = OverpassConnector(http_client=http_client)

        bbox = BoundingBox(south=south, west=west, north=north, east=east)
        parsed_cats = [InfrastructureCategory(c) for c in categories]
        query = OverpassQuery(
            bbox=bbox,
            categories=parsed_cats,
            query_timeout_seconds=timeout_sec,
            max_elements=100
        )

        # -------------------------------------------------------------
        # TEST 1: First Request (Live API Call -> Expect Cache MISS)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 1: Fetching via Overpass Connector (Live Call)...")
        prov_1 = await connector.fetch(query=query)

        print(f"  Evidence ID:          {prov_1.evidence_id}")
        print(f"  HTTP Status:          {prov_1.http_status}")
        print(f"  Cache Status:         {prov_1.cache_status} (Expected: MISS)")
        print(f"  Source Provider:      {prov_1.source_provider}")
        print(f"  Publisher:            {prov_1.publisher}")
        print(f"  License:              {prov_1.applicable_licence}")
        print(f"  Attribution:          {prov_1.attribution_text}")
        print(f"  Responding Mirror:    {prov_1.original_source_url}")
        print(f"  Request Fingerprint:  {prov_1.request_fingerprint}")
        print(f"  Response SHA-256:     {prov_1.response_sha256_hash}")

        norm = prov_1.normalized_data
        assert isinstance(norm, dict), "normalized_data must be a dict"
        print(f"  Elements Count:       {norm.get('elements_count')}")
        print(f"  Features Count:       {norm.get('features_count')}")
        print(f"  Categories:           {norm.get('requested_categories')}")
        print(f"  Responding Mirror:    {norm.get('responding_mirror')}")
        print(f"  OSM Base Timestamp:   {norm.get('osm_base_timestamp')}")

        fc = norm.get("feature_collection", {})
        assert fc.get("type") == "FeatureCollection", "Must be a GeoJSON FeatureCollection"
        features = fc.get("features", [])
        print(f"  GeoJSON Features:     {len(features)} feature(s)")

        if features:
            sample_feat = features[0]
            geom = sample_feat.get("geometry", {})
            props = sample_feat.get("properties", {})
            print(f"  Sample Feature ID:    {sample_feat.get('id')}")
            print(f"  Geometry Type:        {geom.get('type')}")
            print(f"  OSM ID / Type:        {props.get('osm_id')} ({props.get('osm_type')})")
            print(f"  Tags:                 {props.get('tags')}")

            # Verify Coordinate Order: [longitude, latitude]
            if geom.get("type") == "Point":
                coords = geom.get("coordinates")
                assert len(coords) == 2
                lon_val, lat_val = coords
                assert west - 0.01 <= lon_val <= east + 0.01, f"Longitude {lon_val} out of bounds"
                assert south - 0.01 <= lat_val <= north + 0.01, f"Latitude {lat_val} out of bounds"
                print(f"  [VERIFIED] Point coordinates correctly formatted as [lon={lon_val}, lat={lat_val}].")
            elif geom.get("type") == "LineString":
                coords = geom.get("coordinates")
                assert len(coords) >= 2
                first_lon, first_lat = coords[0]
                assert -180.0 <= first_lon <= 180.0
                assert -90.0 <= first_lat <= 90.0
                print(f"  [VERIFIED] LineString coordinates correctly formatted as [[lon, lat], ...]. First: [{first_lon}, {first_lat}].")

        print("\n  Scientific & Epistemic Warnings:")
        for w in prov_1.warnings:
            print(f"    - {w}")

        assert prov_1.http_status == 200, f"Expected HTTP 200, got {prov_1.http_status}"
        assert prov_1.cache_status == "MISS", f"Expected MISS on first call, got {prov_1.cache_status}"
        assert prov_1.applicable_licence == "Open Database License (ODbL)"
        assert "© OpenStreetMap contributors" in prov_1.attribution_text

        # -------------------------------------------------------------
        # TEST 2: Verify MongoDB Document Existence and Cache Payload
        # -------------------------------------------------------------
        print("\n>>> VERIFYING MONGODB PERSISTENCE...")
        cache_col = db["evidence_cache"]
        cached_record = await cache_col.find_one({"request_fingerprint": prov_1.request_fingerprint})
        assert cached_record is not None, "Record not found in MongoDB evidence_cache collection"
        print("  Found Cache Document in MongoDB!")
        print(f"  MongoDB _id:                 {cached_record.get('_id')}")
        print(f"  Cached At (UTC):             {cached_record.get('cached_at_utc')}")
        print(f"  Stored Response SHA-256:     {cached_record.get('response_sha256_hash')}")
        assert cached_record.get("response_sha256_hash") == prov_1.response_sha256_hash, "Hash mismatch in MongoDB"

        # -------------------------------------------------------------
        # TEST 3: Second Request (Expect Cache HIT)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 2: Repeated Request with Identical Parameters (Cache HIT Test)...")
        prov_2 = await connector.fetch(query=query)
        print(f"  Cache Status:         {prov_2.cache_status} (Expected: HIT)")
        print(f"  Request Fingerprint:  {prov_2.request_fingerprint}")
        print(f"  Response SHA-256:     {prov_2.response_sha256_hash}")
        assert prov_2.cache_status == "HIT", f"Expected HIT on repeat call, got {prov_2.cache_status}"
        assert prov_2.request_fingerprint == prov_1.request_fingerprint, "Fingerprint mismatch between runs"
        assert prov_2.response_sha256_hash == prov_1.response_sha256_hash, "Content hash mismatch between runs"
        print("  [VERIFIED] MongoDB Cache HIT succeeded with exact SHA-256 match.")

        # -------------------------------------------------------------
        # TEST 4: Mirror Failover (First Mirror Invalid -> Failover to Working Mirror)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 3: Testing Mirror Failover with Fallback...")
        failing_mirrors = [
            "https://invalid-mirror.openstreetmap.org/api/interpreter",
            "https://overpass-api.de/api/interpreter"
        ]
        failover_connector = OverpassConnector(http_client=http_client, mirrors=failing_mirrors)
        # Unique bbox to force fresh live fetch through failover logic
        failover_bbox = BoundingBox(south=south + 0.0001, west=west + 0.0001, north=north + 0.0001, east=east + 0.0001)
        failover_query = OverpassQuery(bbox=failover_bbox, categories=[InfrastructureCategory.ROADS], query_timeout_seconds=timeout_sec, max_elements=5)
        prov_failover = await failover_connector.fetch(query=failover_query)
        print(f"  Failover Status:      {prov_failover.http_status}")
        print(f"  Responding Mirror:    {prov_failover.original_source_url}")
        assert prov_failover.http_status == 200
        assert prov_failover.original_source_url == "https://overpass-api.de/api/interpreter"
        print("  [VERIFIED] Successfully skipped failing mirror and completed query via working fallback mirror.")

        # -------------------------------------------------------------
        # TEST 5: Invalid Bounding Box Rejection (south >= north)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 4: Testing Invalid Bounding Box (south >= north)...")
        try:
            BoundingBox(south=28.62, west=77.20, north=28.61, east=77.21)
            raise AssertionError("Inverted latitude was not rejected!")
        except ValueError as ve:
            print("  Successfully caught inverted latitude:")
            print(f"    {ve}")

        # -------------------------------------------------------------
        # TEST 6: Invalid Bounding Box Rejection (west >= east)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 5: Testing Invalid Bounding Box (west >= east)...")
        try:
            BoundingBox(south=28.61, west=77.25, north=28.62, east=77.20)
            raise AssertionError("Inverted longitude was not rejected!")
        except ValueError as ve:
            print("  Successfully caught inverted longitude:")
            print(f"    {ve}")

        # -------------------------------------------------------------
        # TEST 7: Oversized Bounding Box Rejection (area > MAX_BBOX_AREA_SQ_DEGREES)
        # -------------------------------------------------------------
        print(f"\n>>> EXECUTION 6: Testing Oversized Bounding Box (> {MAX_BBOX_AREA_SQ_DEGREES} sq deg)...")
        try:
            BoundingBox(south=20.0, west=70.0, north=21.0, east=71.0)  # 1.0 sq deg > 0.25 sq deg
            raise AssertionError("Oversized bounding box was not rejected!")
        except ValueError as ve:
            print("  Successfully caught oversized bounding box:")
            print(f"    {ve}")

        # -------------------------------------------------------------
        # TEST 8: Unsupported Category Rejection
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 7: Testing Unsupported Category Rejection ('AIRPORTS')...")
        try:
            OverpassQuery(
                bbox=bbox,
                categories=["AIRPORTS"]
            )
            raise AssertionError("Unsupported category was not rejected!")
        except ValidationError as ve:
            print("  Successfully caught unsupported category:")
            print(f"    {ve.errors()[0]['msg']}")

    # Close MongoDB connection
    await MongoDBManager.close()
    print("\n" + "=" * 85)
    print("ALL TESTS PASSED: OVERPASS CALL, GEOJSON, CACHING, FAILOVER & VALIDATION VERIFIED.")
    print("=" * 85)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Live OpenStreetMap Overpass API Integration Smoke Test")
    parser.add_argument("--south", type=float, required=True, help="Southern latitude")
    parser.add_argument("--west", type=float, required=True, help="Western longitude")
    parser.add_argument("--north", type=float, required=True, help="Northern latitude")
    parser.add_argument("--east", type=float, required=True, help="Eastern longitude")
    parser.add_argument(
        "--categories",
        nargs="+",
        default=["ROADS", "BRIDGES"],
        choices=[c.value for c in InfrastructureCategory],
        help="Infrastructure categories to query"
    )
    parser.add_argument("--timeout", type=int, default=25, help="Query execution timeout in seconds")

    args = parser.parse_args()
    asyncio.run(run_live_test(
        south=args.south,
        west=args.west,
        north=args.north,
        east=args.east,
        categories=args.categories,
        timeout_sec=args.timeout
    ))
