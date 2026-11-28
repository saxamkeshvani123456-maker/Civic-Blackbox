import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Ensure UTF-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

import httpx
from app.db.mongodb import MongoDBManager
from app.connectors.overpass import (
    OverpassConnector,
    OverpassQuery,
    BoundingBox,
    InfrastructureCategory,
    DEFAULT_OVERPASS_MIRRORS,
    build_overpass_ql,
    OSM_CATEGORY_FILTERS
)
from app.connectors.open_meteo import OpenMeteoConnector, OpenMeteoQuery
from app.connectors.flood_api import FloodApiConnector, FloodApiQuery

BASE_URL = "http://127.0.0.1:8000/api/v1"

# Bounding box in Central Delhi (connaught place / rajpath corridor) with diverse infrastructure
TEST_BBOX = BoundingBox(south=28.6120, west=77.2070, north=28.6160, east=77.2110)

async def test_truncation(connector: OverpassConnector):
    print("\n" + "=" * 80)
    print("TEST 1: TRUNCATION METADATA & WARNING VERIFICATION")
    print("=" * 80)

    # Force truncation by requesting max_elements=3 in an area with many roads
    query = OverpassQuery(
        bbox=TEST_BBOX,
        categories=[InfrastructureCategory.ROADS],
        query_timeout_seconds=30,
        max_elements=3
    )

    prov = await connector.fetch(query=query)
    norm = prov.normalized_data
    assert isinstance(norm, dict)

    print(f"  Result Limit:            {norm.get('result_limit')}")
    print(f"  Returned Element Count:  {norm.get('returned_element_count')}")
    print(f"  Results Truncated:       {norm.get('results_truncated')}")

    assert norm.get("result_limit") == 3, "result_limit should match query.max_elements"
    assert norm.get("returned_element_count") == 3, "returned_element_count should be exactly 3"
    assert norm.get("results_truncated") is True, "results_truncated must be True when count >= limit"

    trunc_warnings = [w for w in prov.warnings if "TRUNCATION WARNING" in w]
    print(f"  Truncation Warning Attached: {len(trunc_warnings) > 0}")
    assert len(trunc_warnings) > 0, "Truncation warning must be attached"
    print(f"  Warning Text: '{trunc_warnings[0]}'")
    print(">>> PASS: Output truncation metadata and safety warning verified.")


async def test_all_categories(connector: OverpassConnector):
    print("\n" + "=" * 80)
    print("TEST 2: INDIVIDUAL CATEGORY QUERY & OSM TAG PROFILE VERIFICATION")
    print("=" * 80)

    category_results = {}

    for cat in InfrastructureCategory:
        print(f"\n--- Category: {cat.value} ---")
        q = OverpassQuery(
            bbox=TEST_BBOX,
            categories=[cat],
            query_timeout_seconds=30,
            max_elements=10
        )
        ql_generated = build_overpass_ql(q)
        print("  Generated Overpass QL:")
        for line in ql_generated.strip().splitlines():
            print(f"    {line}")

        # Verify QL filters match intended OSM profile
        expected_filters = OSM_CATEGORY_FILTERS[cat]
        for f in expected_filters:
            assert f in ql_generated, f"Expected filter '{f}' missing from generated QL for category '{cat.value}'"
        print(f"  [Verified] Tag filter profile matches documented OSM tagging.")

        # Execute query
        try:
            prov = await connector.fetch(query=q)
            norm = prov.normalized_data
            elem_count = norm.get("returned_element_count", 0)
            features = norm.get("feature_collection", {}).get("features", [])
            print(f"  HTTP Status:            {prov.http_status}")
            print(f"  Returned Elements:      {elem_count}")
            print(f"  Features Count:         {len(features)}")
            print(f"  Cache Status:           {prov.cache_status}")

            if features:
                sample_props = features[0].get("properties", {})
                print(f"  Sample Feature Tags:    {sample_props.get('tags')}")
            else:
                print(f"  No features found in bounding box (Reported as 0 results; no fabricated data).")

            category_results[cat.value] = {
                "elements_count": elem_count,
                "features_count": len(features),
                "status": "PASS"
            }
        except Exception as e:
            print(f"  ERROR executing category {cat.value}: {e}")
            category_results[cat.value] = {"status": "FAIL", "error": str(e)}

        # Small pause between category requests to respect Overpass rate-limiting slots
        await asyncio.sleep(3.0)

    print("\nCategory Testing Summary:")
    for k, v in category_results.items():
        print(f"  - {k:20s}: {v}")


async def test_mirrors_individually():
    print("\n" + "=" * 80)
    print("TEST 3: INDEPENDENT LIVE MIRROR POOL VALIDATION")
    print("=" * 80)

    minimal_query = """[out:json][timeout:15];
node(28.6139,77.2090,28.6141,77.2092);
out 1;"""

    headers = {"User-Agent": "CivicBlackBox/1.0 (+https://github.com/CivicBlackBox)"}
    mirror_statuses = {}

    for mirror in DEFAULT_OVERPASS_MIRRORS:
        print(f"\nTesting Mirror: {mirror} ...")
        t0 = time.time()
        try:
            async with httpx.AsyncClient(timeout=30.0, headers=headers) as client:
                resp = await client.post(mirror, data={"data": minimal_query})
                elapsed = time.time() - t0
                print(f"  HTTP Status:     {resp.status_code}")
                print(f"  Elapsed Time:    {elapsed:.2f}s")
                print(f"  Content Length:  {len(resp.content)} bytes")
                if resp.status_code == 200:
                    data = resp.json()
                    has_elements = "elements" in data
                    print(f"  Valid JSON:      {has_elements}")
                    mirror_statuses[mirror] = {
                        "status_code": resp.status_code,
                        "time_sec": round(elapsed, 2),
                        "valid_json": has_elements,
                        "state": "OPERATIONAL"
                    }
                else:
                    print(f"  Error Detail:    {resp.text[:100]}")
                    mirror_statuses[mirror] = {
                        "status_code": resp.status_code,
                        "time_sec": round(elapsed, 2),
                        "state": f"HTTP_{resp.status_code}"
                    }
        except Exception as e:
            elapsed = time.time() - t0
            print(f"  Connection Error: {type(e).__name__}: {e}")
            mirror_statuses[mirror] = {
                "error": type(e).__name__,
                "time_sec": round(elapsed, 2),
                "state": "UNREACHABLE_OR_TIMED_OUT"
            }

    print("\nMirror Status Summary:")
    for m, s in mirror_statuses.items():
        print(f"  - {m}: {s}")


async def test_data_integrity(connector: OverpassConnector):
    print("\n" + "=" * 80)
    print("TEST 4: GEOJSON PROPERTIES & METADATA INTEGRITY")
    print("=" * 80)

    # Use the cached ROADS query to check feature properties
    q = OverpassQuery(
        bbox=TEST_BBOX,
        categories=[InfrastructureCategory.ROADS],
        query_timeout_seconds=30,
        max_elements=10
    )
    prov = await connector.fetch(query=q)
    fc = prov.normalized_data.get("feature_collection", {})
    features = fc.get("features", [])
    assert len(features) > 0, "Must have at least 1 feature to verify properties"

    feat = features[0]
    props = feat.get("properties", {})
    print(f"  Feature ID:       {feat.get('id')}")
    print(f"  OSM ID:           {props.get('osm_id')}")
    print(f"  OSM Type:         {props.get('osm_type')}")
    print(f"  Tags:             {props.get('tags')}")
    print(f"  Version:          {props.get('version')}")
    print(f"  Timestamp:        {props.get('timestamp')}")
    print(f"  User:             {props.get('user')}")
    print(f"  Classification:   {props.get('feature_classification')}")

    assert props.get("osm_id") is not None, "osm_id must be present"
    assert props.get("osm_type") in ("node", "way", "relation"), "osm_type must be valid"
    assert isinstance(props.get("tags"), dict), "tags must be a dictionary"
    assert props.get("feature_classification") == "MAPPED_INFRASTRUCTURE"
    print(">>> PASS: All required GeoJSON properties retained with full integrity.")


async def test_full_regression():
    print("\n" + "=" * 80)
    print("TEST 5: FULL REGRESSION SUITE (HEALTH, OPEN-METEO, FLOOD API, OVERPASS)")
    print("=" * 80)

    async with httpx.AsyncClient(timeout=45.0) as client:
        # 1. Health Endpoint
        res_health = await client.get(f"{BASE_URL}/health")
        assert res_health.status_code == 200
        print("  PASS: GET /api/v1/health -> 200 OK")

        # 2. Open-Meteo Connector (Historical Weather)
        om_payload = {
            "latitude": 19.0760,
            "longitude": 72.8777,
            "start_date": "2024-07-01",
            "end_date": "2024-07-02",
            "hourly_variables": ["temperature_2m"],
            "model": "era5"
        }
        res_om = await client.post(f"{BASE_URL}/connectors/open-meteo", json=om_payload)
        assert res_om.status_code == 200
        data_om = res_om.json()
        assert data_om["source_provider"] == "open-meteo"
        print(f"  PASS: POST /api/v1/connectors/open-meteo -> 200 OK (Cache: {data_om['cache_status']})")

        # 3. Flood API Connector (GloFAS streamflow)
        flood_payload = {
            "latitude": 28.6139,
            "longitude": 77.2090,
            "start_date": "2024-07-01",
            "end_date": "2024-07-02",
            "models": "seamless_v4"
        }
        res_flood = await client.post(f"{BASE_URL}/connectors/flood-api", json=flood_payload)
        assert res_flood.status_code == 200
        data_flood = res_flood.json()
        assert data_flood["source_provider"] == "open-meteo-flood"
        assert data_flood["normalized_data"]["model_metadata"]["primary_data_regime"] == "DATA_REGIME_UNVERIFIED"
        print(f"  PASS: POST /api/v1/connectors/flood-api -> 200 OK (Regime: {data_flood['normalized_data']['model_metadata']['primary_data_regime']})")

        # 4. OpenStreetMap Connector (Overpass)
        osm_payload = {
            "bbox": {
                "south": 28.6130,
                "west": 77.2080,
                "north": 28.6150,
                "east": 77.2100
            },
            "categories": ["ROADS"],
            "query_timeout_seconds": 25,
            "max_elements": 50
        }
        res_osm = await client.post(f"{BASE_URL}/connectors/openstreetmap", json=osm_payload)
        assert res_osm.status_code == 200
        data_osm = res_osm.json()
        assert data_osm["source_provider"] == "openstreetmap-overpass"
        print(f"  PASS: POST /api/v1/connectors/openstreetmap -> 200 OK (Cache: {data_osm['cache_status']})")

    print(">>> PASS: All 4 core system subsystems operational without regression.")


async def main():
    await MongoDBManager.connect()
    async with httpx.AsyncClient(timeout=45.0) as http_client:
        connector = OverpassConnector(http_client=http_client)
        
        await test_truncation(connector)
        await test_all_categories(connector)
        await test_mirrors_individually()
        await test_data_integrity(connector)
        await test_full_regression()

    await MongoDBManager.close()
    print("\n" + "=" * 80)
    print("ALL VALIDATION & REGRESSION TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())
