import asyncio
import httpx
import json

BASE_URL = "http://127.0.0.1:8000/api/v1"

async def test_endpoints():
    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Health check
        res = await client.get(f"{BASE_URL}/health")
        assert res.status_code == 200, f"Health check failed: {res.text}"
        print("PASS: GET /api/v1/health -> 200 OK")

        # 2. Existing Open-Meteo endpoint remains operational
        om_payload = {
            "latitude": 19.0760,
            "longitude": 72.8777,
            "start_date": "2024-07-01",
            "end_date": "2024-07-02",
            "hourly_variables": ["temperature_2m"],
            "model": "era5"
        }
        res = await client.post(f"{BASE_URL}/connectors/open-meteo", json=om_payload)
        assert res.status_code == 200, f"Open-Meteo failed: {res.text}"
        print("PASS: POST /api/v1/connectors/open-meteo -> 200 OK")

        # 3. Flood API endpoint test (July 2024 with seamless_v4)
        flood_payload = {
            "latitude": 28.6139,
            "longitude": 77.2090,
            "start_date": "2024-07-01",
            "end_date": "2024-07-03",
            "models": "seamless_v4",
            "cell_selection": "land",
            "timezone": "GMT"
        }
        res = await client.post(f"{BASE_URL}/connectors/flood-api", json=flood_payload)
        assert res.status_code == 200, f"Flood API failed: {res.text}"
        data = res.json()
        assert "evidence_id" in data, "Missing evidence_id"
        assert "normalized_data" in data, "Missing normalized_data"
        norm = data["normalized_data"]
        meta = norm["model_metadata"]
        assert meta["requested_model"] == "seamless_v4"
        assert meta["display_name"] == "GloFAS v4 Seamless"
        assert meta["spatial_resolution"] == "0.05° (~5 km)"
        assert meta["primary_data_regime"] == "DATA_REGIME_UNVERIFIED"
        assert norm["units"]["river_discharge"] == "m³/s"
        assert len(norm["series"]["time"]) == 3
        assert len(norm["series"]["river_discharge"]) == 3
        assert norm["series"]["data_regimes"] == ["DATA_REGIME_UNVERIFIED", "DATA_REGIME_UNVERIFIED", "DATA_REGIME_UNVERIFIED"]
        print(f"PASS: POST /api/v1/connectors/flood-api (July 2024) -> 200 OK")
        print(f"      Requested model: {meta['requested_model']}")
        print(f"      Primary regime: {meta['primary_data_regime']}")
        print(f"      Discharge values: {norm['series']['river_discharge']}")

        # 4. Flood API Pre-Cutoff (June 2022 with consolidated_v4)
        flood_payload_pre = {
            "latitude": 28.6139,
            "longitude": 77.2090,
            "start_date": "2022-06-01",
            "end_date": "2022-06-02",
            "models": "consolidated_v4"
        }
        res_pre = await client.post(f"{BASE_URL}/connectors/flood-api", json=flood_payload_pre)
        assert res_pre.status_code == 200
        data_pre = res_pre.json()
        norm_pre = data_pre["normalized_data"]
        assert norm_pre["model_metadata"]["primary_data_regime"] == "CONSOLIDATED_REANALYSIS"
        print(f"PASS: POST /api/v1/connectors/flood-api (June 2022) -> 200 OK (Regime: CONSOLIDATED_REANALYSIS)")

        # 5. Unsupported Model Rejection
        res_bad_model = await client.post(f"{BASE_URL}/connectors/flood-api", json={
            "latitude": 28.6139,
            "longitude": 77.2090,
            "start_date": "2024-07-01",
            "end_date": "2024-07-03",
            "models": "unknown_v9"
        })
        assert res_bad_model.status_code == 422
        print("PASS: POST /api/v1/connectors/flood-api (models='unknown_v9') -> 422 Unprocessable Entity")

        # 6. Invalid latitude (out of bounds)
        res_bad_lat = await client.post(f"{BASE_URL}/connectors/flood-api", json={
            "latitude": 95.0,
            "longitude": 77.0,
            "start_date": "2024-07-01",
            "end_date": "2024-07-03"
        })
        assert res_bad_lat.status_code == 422
        print("PASS: POST /api/v1/connectors/flood-api (lat=95.0) -> 422 Unprocessable Entity")

        # 7. Invalid date range (end_date < start_date)
        res_bad_date = await client.post(f"{BASE_URL}/connectors/flood-api", json={
            "latitude": 28.0,
            "longitude": 77.0,
            "start_date": "2024-07-10",
            "end_date": "2024-07-01"
        })
        assert res_bad_date.status_code == 422
        print("PASS: POST /api/v1/connectors/flood-api (end_date < start_date) -> 422 Unprocessable Entity")

        # 8. Pre-1984 boundary rejection
        res_pre_1984 = await client.post(f"{BASE_URL}/connectors/flood-api", json={
            "latitude": 28.0,
            "longitude": 77.0,
            "start_date": "1975-01-01",
            "end_date": "1975-01-05"
        })
        assert res_pre_1984.status_code == 422
        print("PASS: POST /api/v1/connectors/flood-api (start_date < 1984-01-01) -> 422 Unprocessable Entity")

    print("\nALL REST ENDPOINT VERIFICATION TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(test_endpoints())
