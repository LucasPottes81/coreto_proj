from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from .features import Features, model_frame, validate_forecast
from .risk import RiskLevel, RiskThresholds
from .training import HORIZONS


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    sector_id: str = Field(min_length=1, max_length=120)
    cd_municipio: Literal["2611606"]
    analysis_at: AwareDatetime
    horizon_hours: Literal[24, 48, 72]
    features: Features = Field(default_factory=Features)
    forecast_issued_at: AwareDatetime | None = None
    forecast_available_at: AwareDatetime | None = None
    forecast_valid_until: AwareDatetime | None = None

    @model_validator(mode="after")
    def forecast_provenance(self):
        validate_forecast(self.features, self.analysis_at, self.forecast_issued_at,
                          self.forecast_available_at, self.forecast_valid_until, self.horizon_hours)
        return self


class Prediction(BaseModel):
    sector_id: str
    analysis_at: AwareDatetime
    horizon_hours: int
    score: float | None = None
    risk_level: RiskLevel | None = None
    data_quality: Literal["complete", "partial", "missing"]
    model_version: str | None = None
    thresholds_version: str | None = None
    justification: str
    validation_status: Literal["unavailable", "not_calibrated", "experimentally_evaluated"]


class Predictor:
    def __init__(self, directory):
        self.models = {}
        self.thresholds = {}
        directory = Path(directory)
        for hours in HORIZONS:
            path = directory / f"model-{hours}.joblib"
            if not path.is_file():
                continue
            artifact = joblib.load(path)
            metrics = artifact["metrics"]
            if metrics["demonstration"]:
                continue
            if metrics["horizon_hours"] != hours or not metrics.get("test"):
                raise ValueError(f"Artefato incompatível com o horizonte de {hours} h.")
            self.models[hours] = artifact
            config = directory / f"thresholds-{hours}.json"
            if config.exists():
                thresholds = RiskThresholds.model_validate_json(config.read_text(encoding="utf-8-sig"))
                if thresholds.model_version == metrics["version"]:
                    self.thresholds[hours] = thresholds

    def info(self):
        return {
            "available_horizons": sorted(self.models),
            "models": {
                hours: {
                    **artifact["metrics"],
                    "thresholds_version": self.thresholds[hours].version if hours in self.thresholds else None,
                    "validation_status": "experimentally_evaluated" if hours in self.thresholds else "not_calibrated",
                }
                for hours, artifact in self.models.items()
            },
        }

    def predict(self, request):
        hours = request.horizon_hours
        artifact = self.models.get(hours)
        features = request.features.model_dump()
        columns = artifact["columns"] if artifact else list(features)
        present = sum(features[name] is not None for name in columns)
        quality = "complete" if present == len(columns) else "partial" if present else "missing"
        common = dict(sector_id=request.sector_id, analysis_at=request.analysis_at,
                      horizon_hours=hours, data_quality=quality)
        if artifact is None:
            return Prediction(**common, validation_status="unavailable",
                              justification="Sem modelo real treinado e avaliado para este horizonte.")
        version = artifact["metrics"]["version"]
        if not present:
            return Prediction(**common, model_version=version, validation_status="unavailable",
                              justification="Nenhuma variável utilizada pelo modelo foi informada.")
        score = float(artifact["model"].predict_proba(model_frame([features]))[0, 1])
        if not pd.notna(score) or not 0 <= score <= 1:
            raise ValueError("Score fora do intervalo esperado.")
        thresholds = self.thresholds.get(hours)
        if thresholds is None:
            return Prediction(**common, model_version=version, score=score, validation_status="not_calibrated",
                              justification="Sem limites de risco aprovados para esta versão.")
        return Prediction(
            **common, model_version=version, score=score, validation_status="experimentally_evaluated",
            risk_level=thresholds.classify(score), thresholds_version=thresholds.version,
            justification="Nível obtido com limites versionados sobre o score experimental.",
        )

