from datetime import datetime, timedelta, timezone

import httpx

from .weather import Forecast, HTTPWeatherAdapter, Interval, WeatherError

DEFAULT_BASE_URL = "https://api.openweathermap.org"
STEP = timedelta(hours=3)


class OpenWeatherAdapter(HTTPWeatherAdapter):
    def __init__(self, client, settings, clock=None):
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.key = settings.weather_api_key.get_secret_value().strip()
        if not self.key:
            raise WeatherError("Preencha WEATHER_API_KEY no arquivo .env.")
        base = httpx.URL(settings.weather_api_base_url or DEFAULT_BASE_URL)
        if (base.scheme != "https" or base.host != "api.openweathermap.org"
                or base.userinfo or base.port not in (None, 443)
                or base.path not in ("/", "") or base.query or base.fragment):
            raise WeatherError("Configure WEATHER_API_BASE_URL como https://api.openweathermap.org.")
        self.url = base.copy_with(path="/data/2.5/forecast")
        super().__init__(client, self.request, self.parse, timeout=settings.weather_timeout_seconds)

    def request(self, latitude, longitude, hours, as_of):
        return self.client.build_request(
            "GET", self.url, params={"lat": latitude, "lon": longitude, "appid": self.key, "units": "metric"},
        )

    def parse(self, response):
        fetched_at = self.clock()
        payload = response.json()
        if str(payload["cod"]) != "200" or not payload["list"]:
            raise ValueError("Previsão vazia.")
        intervals = []
        for item in payload["list"]:
            end = datetime.fromtimestamp(item["dt"], timezone.utc)
            weather = item["weather"]
            if "rain" in item:
                volume = item["rain"]["3h"]
            elif weather and all(700 <= condition["id"] < 900 for condition in weather):
                volume = 0
            else:
                continue
            intervals.append(Interval(start=end - STEP, end=end, precipitation_mm=volume))
        return Forecast(available_at=fetched_at, intervals=intervals)

    def current_summary(self, latitude, longitude, hours):
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180 and hours in (24, 48, 72)):
            raise ValueError("Coordenadas ou horizonte inválidos.")
        forecast = self.fetch(latitude, longitude, hours, self.clock())
        start = next((p.start for p in forecast.intervals if p.start >= forecast.available_at), None)
        total = forecast.total(start, hours) if start is not None else None
        return {
            "provider": "openweather",
            "latitude": latitude,
            "longitude": longitude,
            "horizon_hours": hours,
            "issued_at": None,
            "available_at": forecast.available_at.isoformat(),
            "forecast_start": start.isoformat() if start is not None else None,
            "forecast_end": (start + timedelta(hours=hours)).isoformat() if start is not None else None,
            "rain_forecast_horizon_mm": total,
            "status": "available" if total is not None else "incomplete",
        }
