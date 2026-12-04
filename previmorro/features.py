from datetime import timedelta

import numpy as np
import pandas as pd
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Features(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)
    rain_observed_24h_mm: float | None = Field(None, ge=0)
    rain_observed_72h_mm: float | None = Field(None, ge=0)
    rain_observed_168h_mm: float | None = Field(None, ge=0)
    rain_forecast_horizon_mm: float | None = Field(None, ge=0)
    slope_deg: float | None = Field(None, ge=0, le=90)
    soil: str | None = Field(None, min_length=1)
    previous_confirmed_events: int | None = Field(None, ge=0)


NUMERIC = [name for name in Features.model_fields if name != "soil"]


def observed_rain(hourly, as_of):
    """Hourly interval-end totals indexed by timezone-aware timestamps."""
    as_of = pd.Timestamp(as_of)
    if as_of.tzinfo is None or not isinstance(hourly.index, pd.DatetimeIndex) or hourly.index.tz is None:
        raise ValueError("Precipitação e instante devem ter fuso.")
    if as_of != as_of.floor("h") or not hourly.index.is_unique:
        raise ValueError("Exige hora cheia e uma medição por intervalo.")
    result = {}
    for hours in (24, 72, 168):
        expected = pd.date_range(end=as_of, periods=hours, freq="h")
        values = pd.to_numeric(hourly.reindex(expected), errors="raise")
        present = values.dropna()
        if not np.isfinite(present).all() or present.lt(0).any():
            raise ValueError("Precipitação observada inválida.")
        result[f"rain_observed_{hours}h_mm"] = float(values.sum()) if values.notna().all() else None
    return result


def prior_events(events, as_of):
    """Count confirmed events known by as_of, for one sector under surveillance."""
    if events is None:
        return None
    return sum(occurred < as_of and confirmed <= as_of for occurred, confirmed in events)


def model_frame(rows):
    frame = pd.DataFrame(rows, columns=list(Features.model_fields))
    frame[NUMERIC] = frame[NUMERIC].astype(float)
    frame["soil"] = frame["soil"].astype(object).where(frame["soil"].notna(), np.nan)
    return frame


def validate_forecast(features, analysis_at: AwareDatetime, issued_at, available_at, valid_until, hours):
    if features.rain_forecast_horizon_mm is None:
        if any(value is not None for value in (issued_at, available_at, valid_until)):
            raise ValueError("Metadados meteorológicos exigem precipitação prevista.")
        return
    if not all(value is not None for value in (issued_at, available_at, valid_until)):
        raise ValueError("Previsão exige emissão, disponibilidade e fim do horizonte.")
    if not issued_at <= available_at <= analysis_at or valid_until != analysis_at + timedelta(hours=hours):
        raise ValueError("Previsão indisponível no instante ou com horizonte incompatível.")

