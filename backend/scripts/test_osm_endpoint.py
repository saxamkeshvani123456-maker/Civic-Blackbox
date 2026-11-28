import asyncio
import httpx
import json

BASE_URL = "http://127.0.0.1:8000/api/v1"

async def test_all_endpoints():
    async with httpx.AsyncClient(timeout=90.0) as client:
        # 1. Health check
        res = await client.get(f"{BASE_URL}/health")
        assert res.status_code == 200
        print("PASS: GET /api/v1/health -> 200 OK")

        # 2. List connectors
        res_list = await client.get(f"{BASE_URL}/connectors")
        assert res_list.status_code == 200
        registered = res_list.json().get("registered_connectors", [])
        assert "open-meteo" in registered
        assert "open-meteo-flood" in registered
        assert "openstreetmap-overpass" in registered
        print(f"PASS: GET /api/v1/connectors -> 200 OK (Registered: {registered})")

        # 3. Existing Open-Meteo endpoint remains operational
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
        print("PASS: POST /api/v1/connectors/open-meteo -> 200 OK")

        # 4. Existing Flood API endpoint remains operational
        flood_payload = {
            "latitude": 28.6139,
            "longitude": 77.2090,
            "start_date": "2024-07-01",
            "end_date": "2024-07-02",
            "models": "seamless_v4"
        }
        res_flood = await client.post(f"{BASE_URL}/connectors/flood-api", json=flood_payload)
        assert res_flood.status_code == 200
        print("PASS: POST /api/v1/connectors/flood-api -> 200 OK")

        # 5. OpenStreetMap Overpass endpoint (valid request)
        # We use the bbox that was already fetched and cached during live test:
        osm_payload = {
            "bbox": {
                "south": 28.6130,
                "west": 77.2080,
                "north": 28.6150,
                "east": 77.2100
            },
            "categories": ["ROADS", "BRIDGES"],
            "query_timeout_seconds": 25,
            "max_elements": 100
        }
        res_osm = await client.post(f"{BASE_URL}/connectors/openstreetmap", json=osm_payload)
        assert res_osm.status_code == 200, f"Failed: {res_osm.text}"
        data_osm = res_osm.json()
        assert data_osm["source_provider"] == "openstreetmap-overpass"
        assert data_osm["applicable_licence"] == "Open Database License (ODbL)"
        assert "© OpenStreetMap contributors" in data_osm["attribution_text"]
        norm = data_osm["normalized_data"]
        fc = norm["feature_collection"]
        assert fc["type"] == "FeatureCollection"
        assert len(fc["features"]) > 0
        print(f"PASS: POST /api/v1/connectors/openstreetmap -> 200 OK (Cache: {data_osm['cache_status']}, Features: {len(fc['features'])})")
        print(f"      Attribution: {data_osm['attribution_text']}")
        print(f"      License: {data_osm['applicable_licence']}")
        print(f"      Responding Mirror: {norm['responding_mirror']}")

        # 6. Invalid Bounding Box (south >= north)
        res_bad_bbox = await client.post(f"{BASE_URL}/connectors/openstreetmap", json={
            "bbox": {
                "south": 28.62,
                "west": 77.20,
                "north": 28.61,
                "east": 77.21
            },
            "categories": ["ROADS"]
        })
        assert res_bad_bbox.status_code == 422
        print("PASS: POST /api/v1/connectors/openstreetmap (south >= north) -> 422 Unprocessable Entity")

        # 7. Oversized Bounding Box (> 0.25 sq deg)
        res_oversized = await client.post(f"{BASE_URL}/connectors/openstreetmap", json={
            "bbox": {
                "south": 20.0,
                "west": 70.0,
                "north": 21.0,
                "east": 71.0
            },
            "categories": ["ROADS"]
        })
        assert res_oversized.status_code == 422
        print("PASS: POST /api/v1/connectors/openstreetmap (oversized bbox) -> 422 Unprocessable Entity")

        # 8. Unsupported category
        res_bad_cat = await client.post(f"{BASE_URL}/connectors/openstreetmap", json={
            "bbox": {
                "south": 28.6130,
                "west": 77.2080,
                "north": 28.6150,
                "east": 77.2100
            },
            "categories": ["SUBWAYS"]
        })
        assert res_bad_cat.status_code == 422
        print("PASS: POST /api/v1/connectors/openstreetmap (invalid category) -> 422 Unprocessable Entity")

    print("\nALL REST ENDPOINT VERIFICATION TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(test_all_endpoints())
