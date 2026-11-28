"""
CIVIC BLACK BOX — CANONICAL TELEMETRY CALCULATOR
Deterministic calculation functions for physical and modelled environmental telemetry.
Guarantees mathematical consistency across:
1. Raw connector response normalization
2. MongoDB evidence persistence
3. Searchable text derivation for vector indexing (Qdrant)
4. Epistemic claim extraction and verbatim quotes
5. Investigation report synthesis
"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass


@dataclass(frozen=True)
class WeatherTelemetryStats:
    total_precipitation_mm: float
    temp_min_c: Optional[float]
    temp_max_c: Optional[float]
    time_start: Optional[str]
    time_end: Optional[str]
    hourly_count: int
    has_precipitation: bool
    has_temperature: bool

    @property
    def precipitation_text(self) -> str:
        if self.has_precipitation:
            return f"Total precipitation: {self.total_precipitation_mm:.2f} mm"
        return "Precipitation data unavailable"

    @property
    def temperature_text(self) -> str:
        if self.has_temperature and self.temp_min_c is not None and self.temp_max_c is not None:
            return f"Temperature range: {self.temp_min_c:.1f}°C to {self.temp_max_c:.1f}°C"
        return "Temperature data unavailable"


@dataclass(frozen=True)
class HydrologicalTelemetryStats:
    discharge_min_m3s: Optional[float]
    discharge_max_m3s: Optional[float]
    discharge_mean_m3s: Optional[float]
    sum_daily_discharge_m3s: Optional[float]
    cumulative_volume_m3: Optional[float]
    cumulative_volume_million_m3: Optional[float]
    time_start: Optional[str]
    time_end: Optional[str]
    daily_count: int
    has_discharge: bool

    @property
    def discharge_text(self) -> str:
        if self.has_discharge and self.discharge_min_m3s is not None and self.discharge_max_m3s is not None:
            mean_part = f" (Daily Mean: {self.discharge_mean_m3s:.2f} m³/s)" if self.discharge_mean_m3s is not None else ""
            vol_part = f" [Cumulative water volume integrated over daily intervals: {self.cumulative_volume_million_m3:.2f} million m³]" if self.cumulative_volume_million_m3 is not None else ""
            return f"River discharge range: {self.discharge_min_m3s:.2f} to {self.discharge_max_m3s:.2f} m³/s{mean_part}{vol_part}"
        return "River discharge data unavailable"


def compute_weather_telemetry(
    norm_data: Dict[str, Any],
    sparams: Optional[Dict[str, Any]] = None
) -> WeatherTelemetryStats:
    """
    Deterministically computes aggregate weather metrics from normalized Open-Meteo series.
    Never alters raw numbers; filters None values; calculates total precipitation and min/max temperature.
    """
    sparams = sparams or {}
    series = norm_data.get("series") or norm_data.get("hourly") or {}
    times = series.get("time", [])
    precip = series.get("precipitation", [])
    temp = series.get("temperature_2m", [])

    valid_p = [p for p in precip if p is not None and isinstance(p, (int, float))]
    total_p = round(float(sum(valid_p)), 2) if valid_p else 0.0

    valid_t = [t for t in temp if t is not None and isinstance(t, (int, float))]
    t_min = round(float(min(valid_t)), 1) if valid_t else None
    t_max = round(float(max(valid_t)), 1) if valid_t else None

    t_start = times[0] if times else sparams.get("start_date")
    t_end = times[-1] if times else sparams.get("end_date")

    return WeatherTelemetryStats(
        total_precipitation_mm=total_p,
        temp_min_c=t_min,
        temp_max_c=t_max,
        time_start=t_start,
        time_end=t_end,
        hourly_count=len(times),
        has_precipitation=len(valid_p) > 0,
        has_temperature=len(valid_t) > 0
    )


def compute_hydrological_telemetry(
    norm_data: Dict[str, Any],
    sparams: Optional[Dict[str, Any]] = None
) -> HydrologicalTelemetryStats:
    """
    Deterministically computes hydrological streamflow metrics from normalized GloFAS series.
    - Explicitly represents discharge in m³/s (volumetric rate of flow), NOT water level height in meters.
    - Each source reading represents daily mean discharge over 24 hours (86,400 seconds).
    - Cumulative water volume is calculated by integrating daily discharge over time:
      Volume (m³) = sum(q_daily) * 86,400 seconds.
    - The sum of daily discharge values (m³/s) is retained purely as a statistical intermediate.
    """
    sparams = sparams or {}
    series = norm_data.get("series") or norm_data.get("daily") or {}
    times = series.get("time", [])
    discharge = series.get("river_discharge", [])

    valid_q = [q for q in discharge if q is not None and isinstance(q, (int, float))]
    q_min = round(float(min(valid_q)), 2) if valid_q else None
    q_max = round(float(max(valid_q)), 2) if valid_q else None
    q_sum = round(float(sum(valid_q)), 2) if valid_q else None
    q_mean = round(float(q_sum / len(valid_q)), 2) if (q_sum is not None and valid_q) else None

    # Integrating daily mean discharge over 86,400 seconds per calendar day
    cum_vol_m3 = round(float(q_sum * 86400.0), 2) if q_sum is not None else None
    cum_vol_million_m3 = round(float(cum_vol_m3 / 1_000_000.0), 2) if cum_vol_m3 is not None else None

    t_start = times[0] if times else sparams.get("start_date")
    t_end = times[-1] if times else sparams.get("end_date")

    return HydrologicalTelemetryStats(
        discharge_min_m3s=q_min,
        discharge_max_m3s=q_max,
        discharge_mean_m3s=q_mean,
        sum_daily_discharge_m3s=q_sum,
        cumulative_volume_m3=cum_vol_m3,
        cumulative_volume_million_m3=cum_vol_million_m3,
        time_start=t_start,
        time_end=t_end,
        daily_count=len(times),
        has_discharge=len(valid_q) > 0
    )
