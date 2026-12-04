from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite
from typing import Protocol

import httpx
from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator


class Interval(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    precipitation_mm: float = Field(ge=0, allow_inf_nan=False)

    @field_validator("start", "end")
    @classmethod
    def utc(cls, value):
        return value.astimezone(timezone.utc)


class Forecast(BaseModel):
    issued_at: AwareDatetime | None = None
    available_at: AwareDatetime
    intervals: tuple[Interval, ...]
    demonstration: bool = False

    @field_validator("issued_at", "available_at")
    @classmethod
    def utc(cls, value):
        return value.astimezone(timezone.utc) if value is not None else None

    @model_validator(mode="after")
    def validate_intervals(self):
        if self.issued_at is not None and self.issued_at > self.available_at:
            raise ValueError("Disponibilidade anterior à emissão.")
        previous_end = self.issued_at
        for interval in self.intervals:
            if interval.end <= interval.start or (previous_end is not None and interval.start < previous_end):
                raise ValueError("Intervalos inválidos, sobrepostos ou fora de ordem.")
            previous_end = interval.end
        return self

    def total(self, analysis_at, hours):
        if analysis_at.utcoffset() is None:
            raise ValueError("Instante sem fuso.")
        if self.available_at > analysis_at:
            return None
        end = analysis_at + timedelta(hours=hours)
        cursor = analysis_at
        total = 0.0
        for period in self.intervals:
            if period.end <= cursor:
                continue
            if period.start != cursor or period.end > end:
                return None
            total += period.precipitation_mm
            cursor = period.end
            if cursor == end:
                return total
        return None


def precipitation_mm(value, unit):
    factor = {"mm": 1, "cm": 10, "m": 1000, "in": 25.4, "kg/m²": 1}
    if unit not in factor or not isfinite(value) or value < 0:
        raise ValueError("Acumulado de precipitação ou unidade inválida.")
    return value * factor[unit]


class WeatherError(RuntimeError):
    pass


class WeatherAdapter(Protocol):
    def fetch(self, latitude: float, longitude: float, hours: int, as_of: datetime) -> Forecast: ...


class HTTPWeatherAdapter:
    """Inject a provider-specific builder and parser once the contract is known."""

    def __init__(self, client, build_request, parse, timeout=10, attempts=3):
        if not 1 <= attempts <= 5:
            raise ValueError("Configure entre uma e cinco tentativas.")
        self.client, self.build_request, self.parse = client, build_request, parse
        self.timeout, self.attempts = timeout, attempts

    def fetch(self, latitude, longitude, hours, as_of):
        for _ in range(self.attempts):
            try:
                request = self.build_request(latitude, longitude, hours, as_of)
                request.extensions["timeout"] = httpx.Timeout(self.timeout).as_dict()
                response = self.client.send(request)
                response.raise_for_status()
            except (httpx.TimeoutException, httpx.NetworkError):
                continue
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                if status == 429 or 500 <= status < 600:
                    continue
                raise WeatherError(f"Resposta HTTP {status} do provedor.") from None
            except httpx.HTTPError:
                raise WeatherError("Falha no transporte meteorológico.") from None
            try:
                return Forecast.model_validate(self.parse(response))
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError):
                raise WeatherError("Resposta meteorológica inválida.") from None
        raise WeatherError("Tentativas de consulta meteorológica esgotadas.")


class MockWeatherAdapter:
    def fetch(self, latitude, longitude, hours, as_of):
        intervals = tuple(
            Interval(start=as_of + timedelta(hours=i), end=as_of + timedelta(hours=i+1),
                     precipitation_mm=0.25)
            for i in range(hours)
        )
        return Forecast(issued_at=as_of, available_at=as_of, intervals=intervals, demonstration=True)


@dataclass(frozen=True)
class WeatherResult:
    forecast: Forecast
    stale: bool


class WeatherCache:
    def __init__(self, adapter, ttl=timedelta(minutes=10), max_age=timedelta(hours=6), capacity=128):
        if capacity < 1 or ttl <= timedelta(0) or max_age <= timedelta(0):
            raise ValueError("Configuração de cache inválida.")
        self.adapter, self.ttl, self.max_age, self.capacity = adapter, ttl, max_age, capacity
        self.entries = OrderedDict()

    def get(self, latitude, longitude, hours, as_of):
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180
                and hours in (24, 48, 72) and as_of.utcoffset() is not None):
            raise ValueError("Coordenadas, horizonte ou fuso inválidos.")
        key = (latitude, longitude, hours, as_of)
        now = datetime.now(timezone.utc)
        cached = self.entries.get(key)
        if cached and now - cached[0] < self.ttl:
            forecast = cached[1]
        else:
            try:
                forecast = self.adapter.fetch(*key)
            except WeatherError:
                if cached:
                    return WeatherResult(cached[1], stale=True)
                raise
            if forecast.available_at > as_of:
                raise WeatherError("Previsão ainda indisponível no instante solicitado.")
            self.entries[key] = (now, forecast)
        self.entries.move_to_end(key)
        if len(self.entries) > self.capacity:
            self.entries.popitem(last=False)
        reference = forecast.issued_at or forecast.available_at
        return WeatherResult(forecast, stale=as_of - reference > self.max_age)

