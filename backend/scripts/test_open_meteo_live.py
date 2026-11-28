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
from app.db.mongodb import MongoDBManager
from app.connectors.open_meteo import OpenMeteoConnector, OpenMeteoQuery

async def run_live_test(lat: float, lon: float, start_date: str, end_date: str, timezone_name: str, model_name: str):
    print("=" * 85)
    print("CIVIC BLACK BOX: OPEN-METEO LIVE CONNECTOR MODEL SPECIFICATION & CACHE TEST")
    print("=" * 85)
    print(f"Timestamp (UTC): {datetime.now(timezone.utc).isoformat()}")
    print(f"Input Parameters:")
    print(f"  Latitude:        {lat}")
    print(f"  Longitude:       {lon}")
    print(f"  Start Date:      {start_date}")
    print(f"  End Date:        {end_date}")
    print(f"  Requested Model: {model_name}")
    print(f"  Timezone:        {timezone_name}")
    print("-" * 85)

    # 1. Connect to MongoDB
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()

    # 2. Setup shared HTTP client
    async with httpx.AsyncClient(timeout=15.0) as http_client:
        connector = OpenMeteoConnector(http_client=http_client)

        query = OpenMeteoQuery(
            latitude=lat,
            longitude=lon,
            start_date=start_date,
            end_date=end_date,
            hourly_variables=["precipitation", "rain", "temperature_2m"],
            model=model_name,
            timezone=timezone_name
        )

        # -------------------------------------------------------------
        # TEST 1: First Request (Live API Call or Cache Check)
        # -------------------------------------------------------------
        print(f"\n>>> EXECUTION 1: Fetching via Open-Meteo Connector (Model: {model_name})...")
        prov_1 = await connector.fetch(query=query)

        print(f"  Evidence ID:          {prov_1.evidence_id}")
        print(f"  HTTP Status:          {prov_1.http_status}")
        print(f"  Cache Status:         {prov_1.cache_status}")
        print(f"  Source Provider:      {prov_1.source_provider}")
        print(f"  Publisher:            {prov_1.publisher}")
        print(f"  License:              {prov_1.applicable_licence}")
        print(f"  Attribution:          {prov_1.attribution_text}")
        print(f"  Original Source URL:  {prov_1.original_source_url}")
        print(f"  Request Fingerprint:  {prov_1.request_fingerprint}")
        print(f"  Response SHA-256:     {prov_1.response_sha256_hash}")

        norm = prov_1.normalized_data
        if isinstance(norm, dict):
            print(f"  Requested Model:      {norm.get('requested_model')}")
            print(f"  Selected Model:       {norm.get('selected_model')}")
            print(f"  Spatial Resolution:   {norm.get('spatial_resolution')}")
            print(f"  Temporal Resolution:  {norm.get('temporal_resolution')}")
            print(f"  Historical Coverage:  {norm.get('historical_coverage')}")
            print(f"  Update Frequency:     {norm.get('update_frequency')}")
            print(f"  Availability Delay:   {norm.get('availability_delay')}")
            print(f"  Underlying Source:    {norm.get('underlying_source')}")
            coords = norm.get("resolved_coordinates", {})
            print(f"  Resolved Coords:      Lat {coords.get('latitude')}, Lon {coords.get('longitude')}, Elev {coords.get('elevation_m')}m")
            print(f"  Units:                {norm.get('units')}")
            print(f"  Hourly Records Count: {norm.get('hourly_records_count')}")
            series = norm.get("series", {})
            times = series.get("time", [])
            precips = series.get("precipitation", [])
            temps = series.get("temperature_2m", [])
            print(f"  Timestamps Range:     {times[0] if times else None} -> {times[-1] if times else None}")
            print(f"  Sample Metrics:       Precip = {precips[0] if precips else None} mm, Temp = {temps[0] if temps else None} °C")

        print("\n  Methodological Caveats & Warnings:")
        for w in prov_1.warnings:
            print(f"    - {w}")

        assert prov_1.http_status == 200, f"Expected HTTP 200, got {prov_1.http_status}"
        assert norm.get("requested_model") == model_name, f"Expected requested_model {model_name}"

        # -------------------------------------------------------------
        # TEST 2: Verify MongoDB Document Existence and Model Metadata
        # -------------------------------------------------------------
        print("\n>>> VERIFYING MONGODB PERSISTENCE...")
        cache_col = db["evidence_cache"]
        cached_record = await cache_col.find_one({"request_fingerprint": prov_1.request_fingerprint})
        assert cached_record is not None, "Record not found in MongoDB evidence_cache collection"
        print(f"  Found Cache Document in MongoDB!")
        print(f"  MongoDB _id:                 {cached_record.get('_id')}")
        print(f"  Cached At (UTC):             {cached_record.get('cached_at_utc')}")
        print(f"  Stored Response SHA-256:     {cached_record.get('response_sha256_hash')}")
        
        stored_prov = cached_record.get("provenance", {})
        stored_norm = stored_prov.get("normalized_data", {})
        print(f"  Stored Model Identifier:     {stored_norm.get('requested_model')}")
        print(f"  Stored Spatial Resolution:   {stored_norm.get('spatial_resolution')}")
        assert stored_norm.get("requested_model") == model_name, "Stored requested_model mismatch"
        assert stored_norm.get("spatial_resolution") == norm.get("spatial_resolution"), "Stored spatial resolution mismatch"

        # -------------------------------------------------------------
        # TEST 3: Second Request (Expect Cache HIT preserving model metadata)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 2: Repeated Request with Identical Parameters (Cache HIT Test)...")
        prov_2 = await connector.fetch(query=query)

        print(f"  Evidence ID:          {prov_2.evidence_id}")
        print(f"  HTTP Status:          {prov_2.http_status}")
        print(f"  Cache Status:         {prov_2.cache_status} (Expected: HIT)")
        print(f"  Request Fingerprint:  {prov_2.request_fingerprint}")
        print(f"  Response SHA-256:     {prov_2.response_sha256_hash}")
        
        norm_2 = prov_2.normalized_data
        if isinstance(norm_2, dict):
            print(f"  Preserved Model:      {norm_2.get('requested_model')} ({norm_2.get('selected_model')})")
            print(f"  Preserved Resolution: {norm_2.get('spatial_resolution')}")

        assert prov_2.cache_status == "HIT", f"Expected HIT on second call, got {prov_2.cache_status}"
        assert prov_2.request_fingerprint == prov_1.request_fingerprint, "Fingerprint mismatch between runs"
        assert prov_2.response_sha256_hash == prov_1.response_sha256_hash, "Content hash mismatch between runs"
        assert norm_2.get("requested_model") == model_name, "Model not preserved in cache HIT"

    # Close MongoDB connection
    await MongoDBManager.close()
    print("\n" + "=" * 85)
    print("ALL TESTS PASSED: MODEL SPECIFIED, RESOLUTION VERIFIED, MONGODB CACHED & HIT CONFIRMED.")
    print("=" * 85)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Live Open-Meteo Integration Smoke Test with Model Selection")
    parser.add_argument("--latitude", type=float, required=True, help="Latitude (-90 to 90)")
    parser.add_argument("--longitude", type=float, required=True, help="Longitude (-180 to 180)")
    parser.add_argument("--start-date", type=str, required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--model", type=str, default="ecmwf_ifs", choices=["best_match", "era5", "era5_land", "ecmwf_ifs"], help="Atmospheric/reanalysis model")
    parser.add_argument("--timezone", type=str, default="UTC", help="Timezone (default: UTC)")

    args = parser.parse_args()
    asyncio.run(run_live_test(
        lat=args.latitude,
        lon=args.longitude,
        start_date=args.start_date,
        end_date=args.end_date,
        timezone_name=args.timezone,
        model_name=args.model
    ))
