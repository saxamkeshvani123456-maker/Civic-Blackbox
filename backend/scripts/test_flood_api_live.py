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
from app.connectors.flood_api import FloodApiConnector, FloodApiQuery, SUPPORTED_FLOOD_MODELS

async def run_live_test(lat: float, lon: float, start_date: str, end_date: str, models: str, timezone_name: str, cell_selection: str):
    print("=" * 85)
    print("CIVIC BLACK BOX: OPEN-METEO FLOOD API LIVE INTEGRATION & DATA REGIME TEST")
    print("=" * 85)
    print(f"Timestamp (UTC): {datetime.now(timezone.utc).isoformat()}")
    print("Input Parameters:")
    print(f"  Latitude:        {lat}")
    print(f"  Longitude:       {lon}")
    print(f"  Start Date:      {start_date}")
    print(f"  End Date:        {end_date}")
    print(f"  Selected Model:  {models}")
    print(f"  Timezone:        {timezone_name}")
    print(f"  Cell Selection:  {cell_selection}")
    print("-" * 85)

    # 1. Connect to MongoDB
    await MongoDBManager.connect()
    db = MongoDBManager.get_database()

    # 2. Setup shared HTTP client
    async with httpx.AsyncClient(timeout=15.0) as http_client:
        connector = FloodApiConnector(http_client=http_client)

        query = FloodApiQuery(
            latitude=lat,
            longitude=lon,
            start_date=start_date,
            end_date=end_date,
            models=models,
            daily_variables=["river_discharge"],
            timezone=timezone_name,
            cell_selection=cell_selection
        )

        # -------------------------------------------------------------
        # TEST 1: Primary Request (Live API or Cache Lookup)
        # -------------------------------------------------------------
        print(f"\n>>> EXECUTION 1: Fetching via Flood API Connector (model={models})...")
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
        assert isinstance(norm, dict), "normalized_data must be a dict"
        model_meta = norm.get("model_metadata", {})
        print(f"  Requested Model:      {model_meta.get('requested_model')}")
        print(f"  Display Name:         {model_meta.get('display_name')}")
        print(f"  Spatial Resolution:   {model_meta.get('spatial_resolution')}")
        print(f"  Temporal Resolution:  {model_meta.get('temporal_resolution')}")
        print(f"  Historical Coverage:  {model_meta.get('documented_historical_coverage')}")
        print(f"  Reanalysis Cutoff:    {model_meta.get('consolidated_reanalysis_cutoff')}")
        print(f"  Primary Data Regime:  {model_meta.get('primary_data_regime')}")

        regime_summary = model_meta.get("regime_summary", {})
        print(f"  Unique Regimes:       {regime_summary.get('unique_regimes')}")
        print(f"  Regime Periods:       {regime_summary.get('periods')}")

        req_coords = norm.get("requested_coordinates", {})
        res_coords = norm.get("resolved_grid_coordinates", {})
        print(f"  Requested Coords:     Lat {req_coords.get('latitude')}, Lon {req_coords.get('longitude')}")
        print(f"  Resolved Grid Coords: Lat {res_coords.get('latitude')}, Lon {res_coords.get('longitude')}, Elev {res_coords.get('elevation_m')}m")
        print(f"  Cell Selection Used:  {norm.get('cell_selection_strategy')}")
        print(f"  Units:                {norm.get('units')}")
        print(f"  Daily Records Count:  {norm.get('daily_records_count')}")

        series = norm.get("series", {})
        times = series.get("time", [])
        discharges = series.get("river_discharge", [])
        daily_regimes = series.get("data_regimes", [])
        print(f"  Time Series Dates:    First = {times[0] if times else None}, Last = {times[-1] if times else None}")
        print(f"  Discharge Values:     {discharges}")
        print(f"  Daily Regimes:        {daily_regimes}")

        print("\n  Scientific & Epistemic Warnings:")
        for w in prov_1.warnings:
            print(f"    - {w}")

        assert prov_1.http_status == 200, f"Expected HTTP 200, got {prov_1.http_status}"
        assert norm.get("units", {}).get("river_discharge") == "m³/s", "Expected m³/s units for river_discharge"
        assert len(times) == len(discharges) == len(daily_regimes), "Time, discharge, and regime array lengths must match"

        # If July 2024 is tested, verify it is strictly DATA_REGIME_UNVERIFIED
        if "2024-07" in start_date:
            assert all(r == "DATA_REGIME_UNVERIFIED" for r in daily_regimes), (
                f"July 2024 dates must be classified as DATA_REGIME_UNVERIFIED, got: {daily_regimes}"
            )
            assert any("DATA REGIME UNVERIFIED NOTICE" in w for w in prov_1.warnings), (
                "DATA REGIME UNVERIFIED NOTICE must be attached for July 2024"
            )
            print("\n  [VERIFIED] July 2024 post-cutoff records correctly classified as DATA_REGIME_UNVERIFIED with numerical values preserved.")

        # -------------------------------------------------------------
        # TEST 2: Verify MongoDB Document Existence and Fingerprint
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
        # TEST 3: Cache HIT Test (Identical Parameters)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 2: Repeated Request (Cache HIT Test)...")
        prov_2 = await connector.fetch(query=query)
        print(f"  Cache Status:         {prov_2.cache_status} (Expected: HIT)")
        print(f"  Request Fingerprint:  {prov_2.request_fingerprint}")
        assert prov_2.cache_status == "HIT", f"Expected HIT on repeat call, got {prov_2.cache_status}"
        assert prov_2.request_fingerprint == prov_1.request_fingerprint, "Fingerprint mismatch between runs"

        # -------------------------------------------------------------
        # TEST 4: Pre-Cutoff Test (June 2022 -> CONSOLIDATED_REANALYSIS)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 3: Testing Pre-July-2022 Date Range (June 2022, model=consolidated_v4)...")
        q_pre = FloodApiQuery(
            latitude=lat,
            longitude=lon,
            start_date="2022-06-01",
            end_date="2022-06-03",
            models="consolidated_v4"
        )
        prov_pre = await connector.fetch(query=q_pre)
        norm_pre = prov_pre.normalized_data
        regimes_pre = norm_pre.get("series", {}).get("data_regimes", [])
        print(f"  Primary Regime:       {norm_pre.get('model_metadata', {}).get('primary_data_regime')}")
        print(f"  Daily Regimes:        {regimes_pre}")
        assert all(r == "CONSOLIDATED_REANALYSIS" for r in regimes_pre), (
            f"Pre-cutoff dates must be CONSOLIDATED_REANALYSIS, got {regimes_pre}"
        )
        print("  [VERIFIED] June 2022 correctly classified as CONSOLIDATED_REANALYSIS.")

        # -------------------------------------------------------------
        # TEST 5: Boundary Crossing Test (July 30, 2022 to August 02, 2022)
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 4: Testing Boundary-Crossing Date Range (2022-07-30 to 2022-08-02, model=seamless_v4)...")
        q_cross = FloodApiQuery(
            latitude=lat,
            longitude=lon,
            start_date="2022-07-30",
            end_date="2022-08-02",
            models="seamless_v4"
        )
        prov_cross = await connector.fetch(query=q_cross)
        norm_cross = prov_cross.normalized_data
        summary_cross = norm_cross.get("model_metadata", {}).get("regime_summary", {})
        print(f"  Primary Regime:       {norm_cross.get('model_metadata', {}).get('primary_data_regime')}")
        print(f"  Unique Regimes:       {summary_cross.get('unique_regimes')}")
        print(f"  Periods:              {summary_cross.get('periods')}")
        print(f"  Daily Regimes:        {norm_cross.get('series', {}).get('data_regimes')}")
        assert norm_cross.get("model_metadata", {}).get("primary_data_regime") == "MIXED_REGIMES"
        assert summary_cross.get("unique_regimes") == ["CONSOLIDATED_REANALYSIS", "DATA_REGIME_UNVERIFIED"]
        assert len(summary_cross.get("periods")) == 2
        print("  [VERIFIED] Boundary crossing correctly partitioned into CONSOLIDATED_REANALYSIS and DATA_REGIME_UNVERIFIED periods.")

        # -------------------------------------------------------------
        # TEST 6: Model Verification: forecast_v4
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 5: Testing forecast_v4 Model Query...")
        q_fc = FloodApiQuery(
            latitude=lat,
            longitude=lon,
            start_date=start_date,
            end_date=end_date,
            models="forecast_v4"
        )
        prov_fc = await connector.fetch(query=q_fc)
        print(f"  forecast_v4 Status:   {prov_fc.http_status}")
        print(f"  Discharge:            {prov_fc.normalized_data.get('series', {}).get('river_discharge')}")
        print(f"  Primary Regime:       {prov_fc.normalized_data.get('model_metadata', {}).get('primary_data_regime')}")
        assert prov_fc.http_status == 200
        print("  [VERIFIED] forecast_v4 query completed successfully.")

        # -------------------------------------------------------------
        # TEST 7: Unsupported Model Rejection
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 6: Testing Unsupported Model Rejection ('glofas_v3')...")
        try:
            FloodApiQuery(
                latitude=lat,
                longitude=lon,
                start_date=start_date,
                end_date=end_date,
                models="glofas_v3"
            )
            raise AssertionError("Unsupported model was not rejected by validation!")
        except ValidationError as ve:
            print("  Successfully caught unsupported model:")
            print(f"    {ve.errors()[0]['msg']}")

        # -------------------------------------------------------------
        # TEST 8: Invalid Coordinate Rejection
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 7: Testing Invalid Coordinate Rejection (lat=95.0)...")
        try:
            FloodApiQuery(
                latitude=95.0,
                longitude=lon,
                start_date=start_date,
                end_date=end_date
            )
            raise AssertionError("Invalid latitude was not rejected by validation!")
        except ValidationError as ve:
            print("  Successfully caught invalid coordinate:")
            print(f"    {ve.errors()[0]['msg']}")

        # -------------------------------------------------------------
        # TEST 9: Invalid Inverted Date Range Rejection
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 8: Testing Inverted Date Range Rejection (end_date < start_date)...")
        try:
            FloodApiQuery(
                latitude=lat,
                longitude=lon,
                start_date="2024-07-10",
                end_date="2024-07-01"
            )
            raise AssertionError("Inverted date range was not rejected by validation!")
        except ValidationError as ve:
            print("  Successfully caught inverted date range:")
            print(f"    {ve.errors()[0]['msg']}")

        # -------------------------------------------------------------
        # TEST 10: Pre-1984 Boundary Date Rejection
        # -------------------------------------------------------------
        print("\n>>> EXECUTION 9: Testing Pre-1984 Boundary Date Rejection (start_date='1970-01-01')...")
        try:
            FloodApiQuery(
                latitude=lat,
                longitude=lon,
                start_date="1970-01-01",
                end_date="1970-01-05"
            )
            raise AssertionError("Pre-1984 boundary date was not rejected by validation!")
        except ValidationError as ve:
            print("  Successfully caught pre-1984 date:")
            print(f"    {ve.errors()[0]['msg']}")

    # Close MongoDB connection
    await MongoDBManager.close()
    print("\n" + "=" * 85)
    print("ALL TESTS PASSED: MODEL SELECTION, DATA REGIMES, CACHING & VALIDATION VERIFIED.")
    print("=" * 85)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Live Open-Meteo Flood API Integration & Data Regime Smoke Test")
    parser.add_argument("--latitude", type=float, required=True, help="Latitude (-90 to 90)")
    parser.add_argument("--longitude", type=float, required=True, help="Longitude (-180 to 180)")
    parser.add_argument("--start-date", type=str, required=True, help="Start date (YYYY-MM-DD, >= 1984-01-01)")
    parser.add_argument("--end-date", type=str, required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--models", type=str, default="seamless_v4", choices=list(SUPPORTED_FLOOD_MODELS.keys()), help="GloFAS model selection")
    parser.add_argument("--cell-selection", type=str, default="land", choices=["land", "sea", "nearest"], help="Grid cell selection strategy")
    parser.add_argument("--timezone", type=str, default="GMT", help="Timezone (default: GMT)")

    args = parser.parse_args()
    asyncio.run(run_live_test(
        lat=args.latitude,
        lon=args.longitude,
        start_date=args.start_date,
        end_date=args.end_date,
        models=args.models,
        timezone_name=args.timezone,
        cell_selection=args.cell_selection
    ))
