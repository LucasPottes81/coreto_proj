from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from shapely.geometry import box
from sklearn.dummy import DummyClassifier

from previmorro.api import create_app
from previmorro.config import Settings
from previmorro.features import Features, observed_rain, prior_events
from previmorro.geography import audit, location, official_polygon
from previmorro.inference import PredictionRequest, Predictor
from previmorro.io import digest, read_csv, write_json
from previmorro.neighborhood import CATEGORICAL, NUMERIC, TARGET
from previmorro.openweather import OpenWeatherAdapter
from previmorro.risk import RiskLevel, RiskThresholds
from previmorro.training import POLICY, split, train
from previmorro.weather import HTTPWeatherAdapter, MockWeatherAdapter, WeatherCache, WeatherError

T = datetime(2024, 2, 1, tzinfo=timezone.utc)
REQUEST = {
    "sector_id": "setor-demo", "cd_municipio": "2611606",
    "analysis_at": T.isoformat(), "horizon_hours": 24,
    "features": {"rain_observed_24h_mm": 20},
}


def test_audit(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text(
        "municipio,cd_municipio,bairro\nRecife,2611606,A\nRecife,2611606,A\n"
        "Olinda,2609600,B\nOlinda,2611606,C\n,,D\n", encoding="utf-8",
    )
    report = audit(source, tmp_path / "output")
    assert report["mantidos"] == 1
    assert report["excluidos"] == 4
    assert report["duplicados_exatos_entrada"] == 1
    assert report["localizacao_indeterminada"] == 2
    assert report["sha256"] == digest(source.read_bytes())


def test_coordinates_only(tmp_path):
    import geopandas as gpd

    path = tmp_path / "limites-sinteticos.geojson"
    gpd.GeoDataFrame(
        {"CD_MUN": ["2611606", "2609600"]},
        geometry=[box(-35, -9, -34, -7), box(-34, -9, -33, -7)],
        crs="EPSG:4326",
    ).to_file(path, driver="GeoJSON")
    polygon = official_polygon(path, "CD_MUN")
    assert location({"lat_centroide": -8, "lon_centroide": -35}, polygon) == "recife"
    assert location({"lat_centroide": -8, "lon_centroide": -33}, polygon) == "fora_de_recife"
    assert location({"lat_centroide": "nan", "lon_centroide": -33}, polygon) == "coordenadas_ausentes_ou_invalidas"


def test_temporal_features():
    rain = pd.Series(1.0, index=pd.date_range(end=T, periods=168, freq="h"))
    rain.loc[T + timedelta(hours=1)] = 999
    assert observed_rain(rain, T) == dict(
        rain_observed_24h_mm=24, rain_observed_72h_mm=72, rain_observed_168h_mm=168,
    )
    rain.loc[T] = None
    assert all(value is None for value in observed_rain(rain, T).values())
    assert prior_events([(T - timedelta(days=1), T), (T - timedelta(days=1), T + timedelta(days=1))], T) == 1
    assert prior_events(None, T) is None


def test_split_removes_cross_period_episode():
    frame = pd.DataFrame({
        "analysis_at": pd.to_datetime([T, T, T + timedelta(days=10), T + timedelta(days=12)]),
        "episode_id": ["cross", "other", "cross", "gap"],
    })

    manifest = SimpleNamespace(validation_start=T + timedelta(days=9), test_start=T + timedelta(days=20))
    assert split(frame, 24, manifest).tolist() == ["purged", "train", "purged", "purged"]


def test_training_demonstration(tmp_path):
    source = tmp_path / "demo.csv"
    manifest = tmp_path / "manifest.json"
    rows = []
    for block in range(3):
        for i in range(8):
            instant = T + timedelta(days=30 * block + i)
            label = i % 2
            rows.append({
                **dict.fromkeys(Features.model_fields),
                "rain_observed_24h_mm": 30 * label,
                "soil": "solo sintético",
                "cd_municipio": "2611606", "sector_id": "demo", "analysis_at": instant.isoformat(),
                "horizon_hours": 24, "episode_id": f"demo-{block}-{i}",
                "confirmed_landslide": label,
                "target_evidence": "confirmed_event" if label else "verified_surveillance",
                "event_at": (instant + timedelta(hours=4)).isoformat() if label else None,
            })
    pd.DataFrame(rows).to_csv(source, index=False)
    write_json(manifest, dict(
        source="sintético, apenas teste", snapshot_sha256=digest(source.read_bytes()),
        demonstration=True, available_as_of_verified=True, target_policy=POLICY,
        validation_start=(T + timedelta(days=30)).isoformat(),
        test_start=(T + timedelta(days=60)).isoformat(),
    ))
    result = train(source, manifest, tmp_path, 24)
    assert result["split_counts"] == {"train": 8, "validation": 8, "test": 8}
    assert set(result["validation"]) == {"baseline", "logistic", "random_forest"}
    assert result["test"]["average_precision"] > result["validation"]["baseline"]["average_precision"]
    assert Predictor(tmp_path).info()["available_horizons"] == []
    assert (tmp_path / "metrics-24.json").exists()


def test_refuses_aggregate_snapshot(tmp_path):
    source = tmp_path / "aggregate.csv"
    source.write_text("cd_municipio,bairro,dc_oc_deslizamentos_barreiras\n2611606,A,12\n", encoding="utf-8")
    with pytest.raises(ValueError, match="sem contrato supervisionado"):
        train(source, tmp_path / "missing.json", tmp_path, 24)


def test_risk_boundaries():
    thresholds = RiskThresholds(version="teste", model_version="demo", attention=.2, alert=.5, critical=.8)
    assert [thresholds.classify(x) for x in [0, .2, .5, .8]] == list(RiskLevel)


@pytest.mark.parametrize("hours,missing", [(24, False), (48, False), (72, False), (24, True)])
def test_openweather_horizon(hours, missing):
    settings = Settings(weather_api_key="synthetic-key")

    def handler(request):
        assert request.url.path == "/data/2.5/forecast"
        assert request.url.params["appid"] == "synthetic-key"
        assert request.url.params["lat"] == "-8.04"
        rows = [{
            "dt": int((T + timedelta(hours=3 * i)).timestamp()),
            "weather": [{"id": 500}],
            "rain": {"3h": 2},
        } for i in range(1, 26)]
        rows[2] = {**rows[2], "weather": [{"id": 800}]}
        del rows[2]["rain"]
        if missing:
            del rows[4]["rain"]
        return httpx.Response(200, json={"cod": "200", "list": rows})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = OpenWeatherAdapter(client, settings, clock=lambda: T + timedelta(minutes=1))
        result = adapter.current_summary(-8.04, -34.896, hours)
    assert result["issued_at"] is None
    assert result["forecast_start"] == (T + timedelta(hours=3)).isoformat()
    assert result["rain_forecast_horizon_mm"] == (None if missing else 2 * (hours // 3 - 1))


def test_weather_retry_cache_and_coverage():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(503 if len(calls) == 1 else 200)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = HTTPWeatherAdapter(
            client, lambda *args: client.build_request("GET", "https://example.invalid"),
            lambda response: MockWeatherAdapter().fetch(-8, -35, 24, T), attempts=2,
        )
        cache = WeatherCache(adapter)
        weather = cache.get(-8, -35, 24, T)
        assert not weather.stale and weather.forecast.demonstration
        assert weather.forecast.total(T, 24) == 6
        assert weather.forecast.total(T, 48) is None
        assert cache.get(-8, -35, 24, T) == weather
        assert len(calls) == 2
        with pytest.raises(WeatherError):
            cache.get(-8, -35, 24, T - timedelta(days=1))


def test_api_unavailable_and_validation(tmp_path):
    with TestClient(create_app(Settings(artifact_dir=tmp_path))) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.get("/neighborhoods").json()["status"] == "unavailable"
        assert client.get("/model/info").json()["available_horizons"] == []
        result = client.post("/predict", json=REQUEST).json()
        assert result["risk_level"] is None
        assert result["score"] is None
        assert result["validation_status"] == "unavailable"
        assert client.post("/predict", json={**REQUEST, "cd_municipio": "2609600"}).status_code == 422
        assert client.post("/predict", json={**REQUEST, "analysis_at": "2024-02-01T00:00:00"}).status_code == 422
        assert client.post("/predict", json={
            **REQUEST, "features": {"rain_forecast_horizon_mm": 10},
        }).status_code == 422
        assert PredictionRequest.model_validate(REQUEST).features.rain_forecast_horizon_mm is None


def test_api_neighborhood_scores(tmp_path):
    csv = tmp_path / "bairros.csv"
    row = {
        **dict.fromkeys(NUMERIC, 1), CATEGORICAL[0]: "Argissolo",
        "municipio": "Recife", "cd_municipio": "2611606", "bairro": "Bairro de teste",
        "lat_centroide": -8, "lon_centroide": -35, "cobertura_defesa_civil": True, TARGET: 0,
    }
    pd.DataFrame([row]).to_csv(csv, index=False)
    joblib.dump({
        "model": DummyClassifier(strategy="prior").fit(pd.DataFrame([row, row])[NUMERIC + CATEGORICAL], [0, 1]),
        "metrics": {"source_sha256": digest(csv.read_bytes()), "version": "teste"},
    }, tmp_path / "neighborhood-model.joblib")
    settings = Settings(artifact_dir=tmp_path, neighborhood_csv=csv)
    with TestClient(create_app(settings)) as client:
        assert client.get("/neighborhoods").json() == {
            "status": "available", "version": "teste",
            "neighborhoods": [{"name": "Bairro de teste", "score": .5, "latitude": -8, "longitude": -35}],
        }
    pd.DataFrame([{**row, TARGET: 1}]).to_csv(csv, index=False)
    with TestClient(create_app(settings)) as client:
        assert client.get("/neighborhoods").json()["status"] == "snapshot_mismatch"


def test_inference_with_reviewed_thresholds(tmp_path):
    predictor = Predictor(tmp_path)
    request = PredictionRequest.model_validate(REQUEST)
    predictor.models[24] = {
        "model": SimpleNamespace(predict_proba=lambda frame: np.array([[.3, .7]])),
        "columns": ["rain_observed_24h_mm"], "metrics": {"version": "demo"},
    }
    result = predictor.predict(request)
    assert result.score == .7 and result.risk_level is None
    assert result.validation_status == "not_calibrated"
    predictor.thresholds[24] = RiskThresholds(
        version="teste", model_version="demo", attention=.2, alert=.5, critical=.8,
    )
    assert predictor.predict(request).risk_level is RiskLevel.ALERT
    assert predictor.predict(request.model_copy(update={"features": Features()})).score is None



