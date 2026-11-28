import logging
from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator
from app.connectors.base import BaseConnector, ConnectorError
from app.schemas.evidence import EvidenceProvenance
from app.schemas.incident import SourceType

logger = logging.getLogger(__name__)

OPEN_METEO_FLOOD_URL = "https://flood-api.open-meteo.com/v1/flood"

# Documented official GloFAS v4 Consolidated Reanalysis boundary
CONSOLIDATED_REANALYSIS_CUTOFF = date(2022, 7, 31)

SUPPORTED_FLOOD_MODELS: Dict[str, Dict[str, Any]] = {
    "seamless_v4": {
        "display_name": "GloFAS v4 Seamless",
        "description": "Seamlessly combines GloFAS v4 consolidated reanalysis, interim runs, and operational forecasts.",
        "spatial_resolution": "0.05° (~5 km)",
        "temporal_resolution": "daily",
        "historical_coverage": "1984-01-01 to present + forecast horizon",
        "reanalysis_cutoff": CONSOLIDATED_REANALYSIS_CUTOFF
    },
    "consolidated_v4": {
        "display_name": "GloFAS v4 Consolidated",
        "description": "GloFAS v4 consolidated reanalysis. Documented officially from 1984-01-01 through 2022-07-31.",
        "spatial_resolution": "0.05° (~5 km)",
        "temporal_resolution": "daily",
        "historical_coverage": "1984-01-01 to 2022-07-31 (officially documented)",
        "reanalysis_cutoff": CONSOLIDATED_REANALYSIS_CUTOFF
    },
    "forecast_v4": {
        "display_name": "GloFAS v4 Forecast",
        "description": "GloFAS v4 operational forecasts and historical archived forecast records.",
        "spatial_resolution": "0.05° (~5 km)",
        "temporal_resolution": "daily",
        "historical_coverage": "Operational forecast horizon and archived forecast records",
        "reanalysis_cutoff": None
    }
}

VALID_DAILY_VARIABLES = {
    "river_discharge",
    "river_discharge_mean",
    "river_discharge_median",
    "river_discharge_max",
    "river_discharge_min",
    "river_discharge_p25",
    "river_discharge_p75"
}

VALID_CELL_SELECTIONS = {"land", "sea", "nearest"}


def classify_date_regime(
    target_date: date,
    model: str,
    today_utc: date
) -> str:
    """
    Classifies hydrological data regime for a specific date and model.
    Strictly adheres to documented GloFAS v4 boundaries:
    - CONSOLIDATED_REANALYSIS: Supported by documented consolidated reanalysis (1984-01-01 to 2022-07-31).
    - FORECAST: Real-time operational forecast (target_date > today_utc).
    - ARCHIVED_FORECAST: Only when historical forecast provenance is established.
    - DATA_REGIME_UNVERIFIED: Post-cutoff past dates where exact source regime cannot be verified from API.
    """
    if target_date > today_utc:
        return "FORECAST"

    if model in ("seamless_v4", "consolidated_v4"):
        if target_date <= CONSOLIDATED_REANALYSIS_CUTOFF:
            return "CONSOLIDATED_REANALYSIS"
        else:
            return "DATA_REGIME_UNVERIFIED"

    if model == "forecast_v4":
        # Forecast queried for past dates without run initialization/cycle metadata in API payload
        return "DATA_REGIME_UNVERIFIED"

    return "DATA_REGIME_UNVERIFIED"


def summarize_regimes(daily_times: List[str], daily_regimes: List[str]) -> Dict[str, Any]:
    """
    Breaks down per-record regimes into contiguous periods and a primary classification.
    """
    if not daily_times or not daily_regimes or len(daily_times) != len(daily_regimes):
        return {
            "primary_regime": "DATA_REGIME_UNVERIFIED",
            "unique_regimes": [],
            "periods": []
        }

    periods: List[Dict[str, Any]] = []
    current_regime = daily_regimes[0]
    period_start = daily_times[0]
    count = 1

    for t, r in zip(daily_times[1:], daily_regimes[1:]):
        if r == current_regime:
            count += 1
        else:
            periods.append({
                "regime": current_regime,
                "start_date": period_start,
                "end_date": daily_times[daily_times.index(t) - 1],
                "record_count": count
            })
            current_regime = r
            period_start = t
            count = 1

    periods.append({
        "regime": current_regime,
        "start_date": period_start,
        "end_date": daily_times[-1],
        "record_count": count
    })

    unique_regimes = list(dict.fromkeys(daily_regimes))
    primary = unique_regimes[0] if len(unique_regimes) == 1 else "MIXED_REGIMES"

    return {
        "primary_regime": primary,
        "unique_regimes": unique_regimes,
        "periods": periods
    }


class FloodApiQuery(BaseModel):
    """
    Validated query parameters for Open-Meteo Global Flood API.
    Supports explicit model selection: seamless_v4, consolidated_v4, forecast_v4.
    """
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in decimal degrees (-90.0 to 90.0)")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Longitude in decimal degrees (-180.0 to 180.0)")
    start_date: str = Field(..., description="Start date in YYYY-MM-DD format (earliest supported: 1984-01-01)")
    end_date: str = Field(..., description="End date in YYYY-MM-DD format")
    models: str = Field(
        default="seamless_v4",
        description="GloFAS model selection ('seamless_v4', 'consolidated_v4', 'forecast_v4')"
    )
    daily_variables: List[str] = Field(
        default=["river_discharge"],
        description="Daily hydrological variables to query (e.g. river_discharge, river_discharge_mean, river_discharge_max)"
    )
    timezone: str = Field(default="GMT", description="Timezone (default: GMT; original date labels are preserved)")
    cell_selection: str = Field(default="land", description="Grid cell selection strategy ('land', 'sea', 'nearest')")

    @field_validator("models")
    @classmethod
    def validate_model_selection(cls, v: str) -> str:
        clean_v = v.strip().lower()
        if clean_v not in SUPPORTED_FLOOD_MODELS:
            raise ValueError(
                f"Model '{v}' is unsupported. Documented supported models: {sorted(list(SUPPORTED_FLOOD_MODELS.keys()))}"
            )
        return clean_v

    @field_validator("cell_selection")
    @classmethod
    def validate_cell_selection(cls, v: str) -> str:
        clean_v = v.strip().lower()
        if clean_v not in VALID_CELL_SELECTIONS:
            raise ValueError(f"cell_selection '{v}' is invalid. Allowed: {sorted(list(VALID_CELL_SELECTIONS))}")
        return clean_v

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_iso_date(cls, v: str) -> str:
        try:
            parsed = datetime.strptime(v, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError(f"Date '{v}' must be in strict YYYY-MM-DD format")
        if parsed < date(1984, 1, 1):
            raise ValueError("Start date cannot precede GloFAS records limit (1984-01-01)")
        return v

    @field_validator("daily_variables")
    @classmethod
    def validate_daily_variables(cls, vars_list: List[str]) -> List[str]:
        if not vars_list:
            raise ValueError("At least one daily hydrological variable must be requested")
        for var in vars_list:
            if var not in VALID_DAILY_VARIABLES:
                raise ValueError(
                    f"Variable '{var}' is unsupported. Allowed: {sorted(list(VALID_DAILY_VARIABLES))}"
                )
        return vars_list

    @model_validator(mode="after")
    def validate_date_ordering(self):
        d_start = datetime.strptime(self.start_date, "%Y-%m-%d").date()
        d_end = datetime.strptime(self.end_date, "%Y-%m-%d").date()
        if d_end < d_start:
            raise ValueError(f"end_date ({self.end_date}) must be greater than or equal to start_date ({self.start_date})")
        return self


class FloodApiConnector(BaseConnector):
    """
    Open-Meteo Flood API Connector.
    Queries Copernicus Emergency Management Service (CEMS) GloFAS models with explicit model selection,
    per-record data regime provenance, MongoDB caching, and scientific hydrological caveats.
    """
    provider_id: str = "open-meteo-flood"
    endpoint_url: str = OPEN_METEO_FLOOD_URL
    default_timeout_seconds: float = 15.0
    cache_ttl_seconds: int = 86400 * 30  # 30 days default for historical records
    max_retries: int = 3

    async def fetch(
        self,
        query: FloodApiQuery,
        incident_id: Optional[str] = None
    ) -> EvidenceProvenance:
        """
        Fetches daily river discharge from the selected GloFAS model.
        Performs per-record data regime classification, checks cache,
        and enforces strict scientific caveats on localized flooding.
        """
        today_utc = datetime.now(timezone.utc).date()
        model_meta = SUPPORTED_FLOOD_MODELS[query.models]

        # Prepare parameters for live API and request fingerprinting
        params: Dict[str, Any] = {
            "latitude": round(query.latitude, 4),
            "longitude": round(query.longitude, 4),
            "start_date": query.start_date,
            "end_date": query.end_date,
            "models": query.models,
            "daily": ",".join(query.daily_variables),
            "timezone": query.timezone,
            "cell_selection": query.cell_selection
        }

        request_fingerprint = self.compute_request_fingerprint(self.endpoint_url, params)

        # 1. Check MongoDB Cache first
        cached_doc = await self.get_cached_response(request_fingerprint)
        if cached_doc:
            provenance_dict = cached_doc.get("provenance", {})
            provenance_dict["cache_status"] = "HIT"
            if incident_id and not provenance_dict.get("incident_id"):
                provenance_dict["incident_id"] = incident_id
            
            cached_prov = EvidenceProvenance(**provenance_dict)
            norm = cached_prov.normalized_data or {}
            regime_summary = norm.get("model_metadata", {}).get("regime_summary", {})
            cached_regimes = regime_summary.get("unique_regimes", [])

            # If cached data contains forecast dates, attach explicit warning
            if "FORECAST" in cached_regimes:
                forecast_warning = (
                    "CACHED FORECAST NOTICE: This record was served from cache. "
                    "A cached forecast must never be described or treated as a newly generated real-time forecast."
                )
                if forecast_warning not in cached_prov.warnings:
                    cached_prov.warnings.append(forecast_warning)
            return cached_prov

        # 2. Cache MISS: Execute live bounded HTTP request
        logger.info(
            "Executing live Open-Meteo Flood API query for lat=%s, lon=%s [%s to %s] model=%s",
            query.latitude, query.longitude, query.start_date, query.end_date, query.models
        )
        try:
            response = await self.execute_http_request(
                url=self.endpoint_url,
                params=params
            )
        except Exception as e:
            logger.error("Flood API live request failed: %s", e)
            raise ConnectorError(f"Flood API request failed: {e}") from e

        # Validate HTTP Status
        if response.status_code != 200:
            error_detail = response.text[:200]
            raise ConnectorError(
                f"Flood API returned error status {response.status_code}: {error_detail}",
                status_code=response.status_code
            )

        # Parse & Validate returned structure
        try:
            raw_data = response.json()
        except Exception as e:
            raise ConnectorError("Flood API returned invalid JSON") from e

        if not isinstance(raw_data, dict):
            raise ConnectorError("Flood API returned unexpected non-dictionary JSON structure")

        if "daily" not in raw_data or not isinstance(raw_data["daily"], dict):
            raise ConnectorError("Flood API payload missing 'daily' object")

        daily_block = raw_data["daily"]
        if "time" not in daily_block or not isinstance(daily_block["time"], list):
            raise ConnectorError("Flood API 'daily' object missing 'time' series array")

        # Validate matching array lengths
        time_series = daily_block.get("time", [])
        for var in query.daily_variables:
            if var in daily_block:
                var_series = daily_block[var]
                if not isinstance(var_series, list):
                    raise ConnectorError(f"Flood API variable '{var}' is not a list")
                if len(var_series) != len(time_series):
                    raise ConnectorError(
                        f"Array length mismatch: 'time' has {len(time_series)} items, but '{var}' has {len(var_series)}"
                    )

        # Compute content hash
        content_hash = self.compute_content_hash(response.content)

        # Extract timestamps and units
        daily_units = raw_data.get("daily_units", {})
        start_event_time = None
        if time_series:
            try:
                start_event_time = datetime.fromisoformat(time_series[0])
                if start_event_time.tzinfo is None:
                    start_event_time = start_event_time.replace(tzinfo=timezone.utc)
            except Exception:
                start_event_time = None

        # Per-record & Per-period Data Regime Classification
        daily_regimes: List[str] = []
        for t_str in time_series:
            try:
                t_date = datetime.strptime(t_str, "%Y-%m-%d").date()
                regime = classify_date_regime(t_date, query.models, today_utc)
            except ValueError:
                regime = "DATA_REGIME_UNVERIFIED"
            daily_regimes.append(regime)

        regime_summary = summarize_regimes(time_series, daily_regimes)
        primary_regime = regime_summary["primary_regime"]
        unique_regimes = regime_summary["unique_regimes"]

        # Build Normalized Data Block
        normalized_data = {
            "model_metadata": {
                "requested_model": query.models,
                "display_name": model_meta["display_name"],
                "description": model_meta["description"],
                "spatial_resolution": model_meta["spatial_resolution"],
                "temporal_resolution": model_meta["temporal_resolution"],
                "documented_historical_coverage": model_meta["historical_coverage"],
                "consolidated_reanalysis_cutoff": "2022-07-31",
                "primary_data_regime": primary_regime,
                "regime_summary": regime_summary,
                "underlying_source": "Copernicus Emergency Management Service (CEMS) / GloFAS v4",
                "generationtime_ms": raw_data.get("generationtime_ms")
            },
            "requested_coordinates": {
                "latitude": query.latitude,
                "longitude": query.longitude
            },
            "resolved_grid_coordinates": {
                "latitude": raw_data.get("latitude"),
                "longitude": raw_data.get("longitude"),
                "elevation_m": raw_data.get("elevation")
            },
            "cell_selection_strategy": query.cell_selection,
            "timezone_info": {
                "timezone": raw_data.get("timezone"),
                "timezone_abbreviation": raw_data.get("timezone_abbreviation"),
                "utc_offset_seconds": raw_data.get("utc_offset_seconds")
            },
            "units": daily_units,
            "daily_records_count": len(time_series),
            "series": {
                **daily_block,
                "data_regimes": daily_regimes
            }
        }

        # Epistemic & Scientific Warnings
        warnings = [
            f"HYDROLOGICAL ATTRIBUTION NOTICE: Open-Meteo Flood API queried with model '{query.models}' "
            f"({model_meta['display_name']}) at {model_meta['spatial_resolution']} spatial resolution. "
            f"GloFAS selects river discharge from a modeled river channel located within the ~5 km grid cell.",
            "GRID-CELL CHANNEL UNCERTAINTY: Do not infer specific river or stream names or assume the selected "
            "grid-cell channel matches a specific urban waterway without independent local hydrological mapping.",
            "RIVER DISCHARGE VS. URBAN FLOODING: Modeled river discharge (m³/s) measures volumetric streamflow "
            "in upstream drainage networks. High river discharge does not prove street-level waterlogging, localized pluvial flooding, "
            "or drainage overflow, which depend on municipal drainage, topography, and tidal conditions."
        ]

        if "DATA_REGIME_UNVERIFIED" in unique_regimes:
            unverified_periods = [
                f"{p['start_date']} to {p['end_date']}"
                for p in regime_summary["periods"]
                if p["regime"] == "DATA_REGIME_UNVERIFIED"
            ]
            warnings.append(
                f"DATA REGIME UNVERIFIED NOTICE: Requested dates include period(s) ({', '.join(unverified_periods)}) "
                "that fall after the officially documented GloFAS v4 Consolidated Reanalysis cutoff (2022-07-31) "
                "and prior to active operational forecasts. While Open-Meteo returns river discharge data, the API "
                "provides no run initialization timestamps, cycle IDs, or interim reanalysis flags. Numerical discharge "
                "values are retained for investigation, but their specific data regime cannot be verified from the API payload."
            )

        if "FORECAST" in unique_regimes:
            warnings.append(
                "DATA HORIZON NOTICE: Requested date range includes dates in the forecast horizon. "
                "Forecast streamflow represents probabilistic model projections, not historical observations."
            )

        # Assemble Evidence Provenance Object
        provenance = EvidenceProvenance(
            incident_id=incident_id,
            source_provider=self.provider_id,
            source_type=SourceType.MODELLED_HYDROLOGICAL_ESTIMATE,
            original_source_url=str(response.url),
            sanitized_request_parameters=params,
            publisher="Copernicus Emergency Management Service (GloFAS via Open-Meteo)",
            applicable_licence="CC BY 4.0",
            attribution_text="River discharge data provided by Open-Meteo.com under Creative Commons Attribution 4.0 International (CC BY 4.0) based on Copernicus Emergency Management Service (GloFAS).",
            retrieval_timestamp_utc=datetime.now(timezone.utc),
            event_timestamp_utc=start_event_time,
            http_status=response.status_code,
            request_fingerprint=request_fingerprint,
            response_sha256_hash=content_hash,
            cache_status="MISS",
            raw_payload_reference=None,
            normalized_data=normalized_data,
            validation_status="VALIDATED",
            warnings=warnings
        )

        # 3. Store in MongoDB Cache (reduce TTL if forecast data is included)
        effective_ttl = 86400 * 2 if "FORECAST" in unique_regimes else self.cache_ttl_seconds
        await self.save_cached_response(
            request_fingerprint=request_fingerprint,
            endpoint=self.endpoint_url,
            sanitized_params=params,
            http_status=response.status_code,
            response_hash=content_hash,
            raw_json_data=raw_data,
            provenance_dict=provenance.model_dump(mode="json")
        )

        return provenance
