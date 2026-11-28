import logging
import re
from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator
import httpx
from app.connectors.base import BaseConnector, ConnectorError
from app.schemas.evidence import EvidenceProvenance
from app.schemas.incident import SourceType, IncidentCategory

logger = logging.getLogger(__name__)

OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# Documented atmospheric & reanalysis models supported by Open-Meteo Historical Archive
SUPPORTED_MODELS: Dict[str, Dict[str, Any]] = {
    "best_match": {
        "name": "Best Match (Multi-Model Blend)",
        "provider": "Open-Meteo Dynamic Multi-Source Blend (combines ECMWF IFS, ERA5, and ERA5-Land)",
        "spatial_resolution": "Variable (~9 km to ~25 km depending on coordinates and temporal era)",
        "temporal_resolution": "hourly",
        "historical_coverage": "1940-01-01 to present",
        "update_frequency": "Every 6 hours to daily (dependent on constituent sub-model)",
        "availability_delay": "No delay for recent IFS data; ~5 days for historical ERA5",
        "description": "Automatically selects the highest resolution model available for the requested coordinates and date.",
        "earliest_date": date(1940, 1, 1),
        "supported_variables": {
            "precipitation", "rain", "temperature_2m", "relative_humidity_2m",
            "wind_speed_10m", "surface_pressure", "soil_moisture_0_to_7cm"
        }
    },
    "era5": {
        "name": "ECMWF ERA5 Reanalysis",
        "provider": "European Centre for Medium-Range Weather Forecasts (ECMWF)",
        "spatial_resolution": "0.25° (~25 km)",
        "temporal_resolution": "hourly",
        "historical_coverage": "1940-01-01 to present",
        "update_frequency": "Daily / monthly updates",
        "availability_delay": "~5 days",
        "description": "Fifth-generation ECMWF global atmospheric reanalysis combining model data with observations globally.",
        "earliest_date": date(1940, 1, 1),
        "supported_variables": {
            "precipitation", "rain", "temperature_2m", "relative_humidity_2m",
            "wind_speed_10m", "surface_pressure", "soil_moisture_0_to_7cm"
        }
    },
    "era5_land": {
        "name": "ECMWF ERA5-Land Reanalysis",
        "provider": "European Centre for Medium-Range Weather Forecasts (ECMWF)",
        "spatial_resolution": "0.1° (~11 km)",
        "temporal_resolution": "hourly",
        "historical_coverage": "1950-01-01 to present",
        "update_frequency": "Daily / monthly updates",
        "availability_delay": "~5 days",
        "description": "Enhanced resolution land surface component of ERA5 without precipitation/rain hourly series.",
        "earliest_date": date(1950, 1, 1),
        "supported_variables": {
            "temperature_2m", "relative_humidity_2m", "soil_moisture_0_to_7cm", "surface_pressure"
        }
    },
    "ecmwf_ifs": {
        "name": "ECMWF IFS (Operational Analysis)",
        "provider": "European Centre for Medium-Range Weather Forecasts (ECMWF)",
        "spatial_resolution": "9 km",
        "temporal_resolution": "hourly",
        "historical_coverage": "2017-01-01 to present",
        "update_frequency": "Every 6 hours",
        "availability_delay": "No delay",
        "description": "Operational atmospheric model analysis from ECMWF Integrated Forecasting System (IFS) with 9 km native resolution, updated every 6 hours with no delay (not to be confused with IFS Analysis Long-Window).",
        "earliest_date": date(2017, 1, 1),
        "supported_variables": {
            "precipitation", "rain", "temperature_2m", "relative_humidity_2m",
            "wind_speed_10m", "surface_pressure", "soil_moisture_0_to_7cm"
        }
    }
}

VALID_HOURLY_VARIABLES = {
    "precipitation",
    "rain",
    "temperature_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "surface_pressure",
    "soil_moisture_0_to_7cm"
}

class OpenMeteoQuery(BaseModel):
    """
    Validated query parameters for Open-Meteo Historical Weather Archive API.
    Supports explicit model selection with model-specific resolution, coverage,
    and variable compatibility checks.
    """
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in decimal degrees (-90.0 to 90.0)")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Longitude in decimal degrees (-180.0 to 180.0)")
    start_date: str = Field(..., description="Start date in YYYY-MM-DD format")
    end_date: str = Field(..., description="End date in YYYY-MM-DD format")
    hourly_variables: List[str] = Field(
        default=["precipitation", "rain", "temperature_2m"],
        description="Hourly meteorological variables to query"
    )
    model: str = Field(
        default="best_match",
        description="Atmospheric/reanalysis model choice: 'best_match', 'era5', 'era5_land', 'ecmwf_ifs'"
    )
    timezone: str = Field(default="UTC", description="Timezone (e.g. 'UTC', 'auto', or 'Asia/Kolkata')")

    @field_validator("model")
    @classmethod
    def validate_model_selection(cls, m: str) -> str:
        clean_m = m.strip().lower()
        if clean_m not in SUPPORTED_MODELS:
            raise ValueError(
                f"Model '{m}' is not supported. Supported choices: {sorted(list(SUPPORTED_MODELS.keys()))}"
            )
        return clean_m

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_iso_date(cls, v: str) -> str:
        try:
            parsed = datetime.strptime(v, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError(f"Date '{v}' must be in strict YYYY-MM-DD format")
        if parsed < date(1940, 1, 1):
            raise ValueError("Start date cannot precede Open-Meteo historical records limit (1940-01-01)")
        return v

    @field_validator("hourly_variables")
    @classmethod
    def validate_variables(cls, vars_list: List[str]) -> List[str]:
        if not vars_list:
            raise ValueError("At least one hourly variable must be requested")
        for var in vars_list:
            if var not in VALID_HOURLY_VARIABLES:
                raise ValueError(
                    f"Variable '{var}' is unsupported. Allowed: {sorted(list(VALID_HOURLY_VARIABLES))}"
                )
        return vars_list

    @model_validator(mode="after")
    def validate_model_compatibility_and_dates(self):
        d_start = datetime.strptime(self.start_date, "%Y-%m-%d").date()
        d_end = datetime.strptime(self.end_date, "%Y-%m-%d").date()
        if d_end < d_start:
            raise ValueError(f"end_date ({self.end_date}) must be greater than or equal to start_date ({self.start_date})")

        model_cfg = SUPPORTED_MODELS[self.model]
        earliest_date = model_cfg["earliest_date"]
        if d_start < earliest_date:
            raise ValueError(
                f"Selected model '{self.model}' coverage begins on {earliest_date.isoformat()}. "
                f"Requested start_date '{self.start_date}' is outside its supported historical window."
            )

        # Validate variable compatibility for the selected model
        supported_vars = model_cfg["supported_variables"]
        unsupported = [v for v in self.hourly_variables if v not in supported_vars]
        if unsupported:
            raise ValueError(
                f"Selected model '{self.model}' does not support requested variables: {unsupported}. "
                f"Supported variables for this model: {sorted(list(supported_vars))}"
            )

        return self

class OpenMeteoConnector(BaseConnector):
    """
    Genuine Open-Meteo Historical Weather API Connector.
    Supports explicit model selection (best_match, era5, era5_land, ecmwf_ifs)
    with model-specific spatial resolution and scientific provenance metadata.
    """
    provider_id: str = "open-meteo"
    endpoint_url: str = OPEN_METEO_ARCHIVE_URL
    default_timeout_seconds: float = 15.0
    cache_ttl_seconds: int = 86400 * 30  # Historical observations do not change; cache for 30 days
    max_retries: int = 3

    async def fetch(
        self,
        query: OpenMeteoQuery,
        incident_id: Optional[str] = None
    ) -> EvidenceProvenance:
        """
        Fetches historical meteorological data for given coordinates, timeframe, and model.
        Integrates MongoDB cache check (MISS/HIT) and stores verified payload.
        """
        model_cfg = SUPPORTED_MODELS[query.model]

        # Prepare parameters for live API and request fingerprinting
        params: Dict[str, Any] = {
            "latitude": round(query.latitude, 4),
            "longitude": round(query.longitude, 4),
            "start_date": query.start_date,
            "end_date": query.end_date,
            "hourly": ",".join(query.hourly_variables),
            "models": query.model,
            "timezone": query.timezone
        }

        # Include model in fingerprint parameters so different models never share cache
        fingerprint_params = dict(params)
        request_fingerprint = self.compute_request_fingerprint(self.endpoint_url, fingerprint_params)

        # 1. Check MongoDB Cache first
        cached_doc = await self.get_cached_response(request_fingerprint)
        if cached_doc:
            provenance_dict = cached_doc.get("provenance", {})
            provenance_dict["cache_status"] = "HIT"
            if incident_id and not provenance_dict.get("incident_id"):
                provenance_dict["incident_id"] = incident_id
            return EvidenceProvenance(**provenance_dict)

        # 2. Cache MISS: Execute live bounded HTTP request
        logger.info(
            "Executing live Open-Meteo query [model=%s] for lat=%s, lon=%s [%s to %s]",
            query.model, query.latitude, query.longitude, query.start_date, query.end_date
        )
        try:
            response = await self.execute_http_request(
                url=self.endpoint_url,
                params=params
            )
        except Exception as e:
            logger.error("Open-Meteo live request failed: %s", e)
            raise ConnectorError(f"Open-Meteo request failed: {e}") from e

        # Validate HTTP Status
        if response.status_code != 200:
            error_detail = response.text[:200]
            raise ConnectorError(
                f"Open-Meteo returned error status {response.status_code}: {error_detail}",
                status_code=response.status_code
            )

        # Parse & Validate returned structure
        try:
            raw_data = response.json()
        except Exception as e:
            raise ConnectorError("Open-Meteo returned invalid JSON") from e

        if not isinstance(raw_data, dict):
            raise ConnectorError("Open-Meteo returned unexpected non-dictionary JSON structure")

        if "hourly" not in raw_data or not isinstance(raw_data["hourly"], dict):
            raise ConnectorError("Open-Meteo payload missing 'hourly' object")

        hourly_block = raw_data["hourly"]
        if "time" not in hourly_block or not isinstance(hourly_block["time"], list):
            raise ConnectorError("Open-Meteo 'hourly' object missing 'time' series array")

        # Compute content hash
        content_hash = self.compute_content_hash(response.content)

        # Extract timestamps and units
        hourly_units = raw_data.get("hourly_units", {})
        time_series = hourly_block.get("time", [])
        start_event_time = None
        if time_series:
            try:
                start_event_time = datetime.fromisoformat(time_series[0])
                if start_event_time.tzinfo is None:
                    start_event_time = start_event_time.replace(tzinfo=timezone.utc)
            except Exception:
                start_event_time = None

        # Build Normalized Data Block with explicit model resolution metadata
        spatial_res = model_cfg.get("spatial_resolution") or "UNKNOWN_OR_UNAVAILABLE"
        temporal_res = model_cfg.get("temporal_resolution", "hourly")
        hist_cov = model_cfg.get("historical_coverage") or "UNKNOWN_OR_UNAVAILABLE"
        update_freq = model_cfg.get("update_frequency") or "UNKNOWN_OR_UNAVAILABLE"
        avail_delay = model_cfg.get("availability_delay") or "UNKNOWN_OR_UNAVAILABLE"

        normalized_data = {
            "requested_model": query.model,
            "selected_model": model_cfg["name"],
            "spatial_resolution": spatial_res,
            "temporal_resolution": temporal_res,
            "historical_coverage": hist_cov,
            "update_frequency": update_freq,
            "availability_delay": avail_delay,
            "underlying_source": model_cfg["provider"],
            "resolved_coordinates": {
                "latitude": raw_data.get("latitude"),
                "longitude": raw_data.get("longitude"),
                "elevation_m": raw_data.get("elevation")
            },
            "timezone_info": {
                "timezone": raw_data.get("timezone"),
                "utc_offset_seconds": raw_data.get("utc_offset_seconds")
            },
            "units": hourly_units,
            "hourly_records_count": len(time_series),
            "series": hourly_block,
            "model_metadata": {
                "generationtime_ms": raw_data.get("generationtime_ms"),
                "model_description": model_cfg.get("description", "")
            }
        }

        # Epistemic & Scientific Warnings tailored to the selected model and resolution
        if spatial_res != "UNKNOWN_OR_UNAVAILABLE":
            res_phrase = f"with {spatial_res} spatial resolution and {temporal_res} temporal resolution"
        else:
            res_phrase = f"with {temporal_res} temporal resolution and unspecified spatial resolution"

        warnings = [
            f"SCIENTIFIC REANALYSIS ATTRIBUTION: Historical weather data for model '{query.model}' uses "
            f"{model_cfg['name']} ({model_cfg['provider']}) {res_phrase}. "
            f"Values represent numerical grid-cell estimates rather than direct ground-level rain gauge measurements.",
            "METRIC CORRELATION CAVEAT: Precipitation and rainfall metrics alone do not prove localized street-level or structural flooding. "
            "Drainage capacity, topography, ground saturation, and infrastructure maintenance state must be independently verified."
        ]

        # Dynamic publisher title based on model choice
        publisher_title = f"Open-Meteo ({model_cfg['provider']})"

        # Assemble Evidence Provenance Object
        provenance = EvidenceProvenance(
            incident_id=incident_id,
            source_provider=self.provider_id,
            source_type=SourceType.MODELLED_REANALYSIS,
            original_source_url=str(response.url),
            sanitized_request_parameters=params,
            publisher=publisher_title,
            applicable_licence="CC BY 4.0",
            attribution_text="Weather data provided by Open-Meteo.com under Creative Commons Attribution 4.0 International (CC BY 4.0).",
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

        # 3. Store in MongoDB Cache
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
