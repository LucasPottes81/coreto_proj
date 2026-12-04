from datetime import timedelta
from pathlib import Path

import joblib
import pandas as pd
from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .evaluation import evaluate, validation_threshold
from .features import Features, NUMERIC, model_frame, validate_forecast
from .geography import RECIFE
from .io import digest, read_csv, write_json

HORIZONS = (24, 48, 72)
TARGET = "confirmed_landslide"
POLICY = "confirmed_event_or_verified_surveillance_v1"
TIME = TypeAdapter(AwareDatetime)


class TrainingManifest(BaseModel):
    snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: str = Field(min_length=1)
    target_policy: str
    available_as_of_verified: bool
    demonstration: bool
    validation_start: AwareDatetime
    test_start: AwareDatetime


def load_examples(frame, hours):
    required = {
        "cd_municipio", "sector_id", "analysis_at", "horizon_hours", "episode_id",
        TARGET, "target_evidence", "event_at", *Features.model_fields,
    }
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError("Snapshot sem contrato supervisionado. Faltam: " + ", ".join(sorted(missing)))
    frame = frame.loc[frame["cd_municipio"].eq(RECIFE).fillna(False)].copy()
    parsed_hours = pd.to_numeric(frame["horizon_hours"], errors="raise")
    if not parsed_hours.isin(HORIZONS).all():
        raise ValueError("Horizonte inválido em registro de Recife.")
    frame = frame.loc[parsed_hours.eq(hours)].reset_index(drop=True)
    if frame.empty or frame[["sector_id", "analysis_at", "episode_id"]].isna().any().any():
        raise ValueError("Exemplos exigem setor, instante e identificador de episódio/bloco seco.")
    records = frame.astype(object).where(frame.notna(), None).to_dict("records")
    features = []
    times = []
    labels = []
    for row in records:
        analysis_at = TIME.validate_python(row["analysis_at"])
        evidence = row["target_evidence"]
        label = row[TARGET]
        event = row["event_at"]
        if label == "1" and evidence == "confirmed_event" and event is not None:
            if not analysis_at < TIME.validate_python(event) <= analysis_at + timedelta(hours=hours):
                raise ValueError("Evento confirmado fora da janela do alvo.")
        elif not (label == "0" and evidence == "verified_surveillance" and event is None):
            raise ValueError("Alvo exige evento confirmado ou vigilância negativa verificada.")
        values = Features.model_validate({name: row[name] for name in Features.model_fields})
        timestamps = [row.get(name) for name in ("forecast_issued_at", "forecast_available_at", "forecast_valid_until")]
        validate_forecast(values, analysis_at, *[
            TIME.validate_python(value) if value is not None else None for value in timestamps
        ], hours)
        times.append(analysis_at)
        labels.append(int(label))
        features.append(values.model_dump())
    frame["analysis_at"] = pd.to_datetime(times, utc=True)
    if frame.duplicated(["sector_id", "analysis_at"]).any():
        raise ValueError("Chave setor/instante duplicada para o horizonte.")
    return frame, model_frame(features), pd.Series(labels)


def split(frame, hours, manifest):
    validation, test = manifest.validation_start, manifest.test_start
    if validation >= test:
        raise ValueError("A validação deve preceder o teste.")
    t = frame["analysis_at"]
    # Keep the target window and the next partition's longest rainfall history disjoint.
    gap = timedelta(hours=hours + 168)
    assignment = pd.Series("purged", index=frame.index)
    assignment.loc[t < validation - gap] = "train"
    assignment.loc[(t >= validation) & (t < test - gap)] = "validation"
    assignment.loc[t >= test] = "test"
    # Drop entire episodes if they touch more than one partition or the purge.
    episode_size = assignment.groupby(frame["episode_id"]).transform("nunique")
    return assignment.mask(episode_size.gt(1), "purged")


def train(source, manifest_path, output, hours):
    frame, checksum = read_csv(source)
    frame, x, y = load_examples(frame, hours)
    manifest_path = Path(manifest_path)
    manifest_text = manifest_path.read_text(encoding="utf-8-sig")
    manifest = TrainingManifest.model_validate_json(manifest_text)
    if (checksum != manifest.snapshot_sha256 or manifest.target_policy != POLICY
            or not manifest.available_as_of_verified):
        raise ValueError("Manifesto incompatível ou disponibilidade temporal sem verificação.")
    assignment = split(frame, hours, manifest)
    train_rows, val_rows, test_rows = [assignment.eq(name) for name in ("train", "validation", "test")]
    if any(y[rows].nunique() != 2 for rows in (train_rows, val_rows, test_rows)):
        raise ValueError("Cada período precisa conter as duas classes após o expurgo.")
    columns = [name for name in x.columns if x.loc[train_rows, name].notna().any()]
    if not columns:
        raise ValueError("Nenhuma variável disponível no treino.")
    numeric = [column for column in columns if column in NUMERIC]
    categorical = [column for column in columns if column not in NUMERIC]
    candidates = {
        "baseline": DummyClassifier(strategy="prior"),
        "logistic": LogisticRegression(solver="liblinear", max_iter=1000, random_state=42),
        "random_forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=2, random_state=42),
    }
    pipelines, validation_metrics, cutoffs = {}, {}, {}
    for name, estimator in candidates.items():
        preparation = ColumnTransformer([
            ("numeric", Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)),
                                  ("scale", StandardScaler())]), numeric),
            ("soil", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                               ("encode", OneHotEncoder(handle_unknown="ignore"))]), categorical),
        ])
        model = Pipeline([("prepare", preparation), ("model", estimator)])
        model.fit(x[train_rows], y[train_rows])
        scores = model.predict_proba(x[val_rows])[:, 1]
        cutoff = validation_threshold(y[val_rows], scores)
        pipelines[name], cutoffs[name] = model, cutoff
        validation_metrics[name] = evaluate(y[val_rows], scores, cutoff)

    selected = max(candidates, key=lambda name: validation_metrics[name]["average_precision"])
    version = (
        f"v1-h{hours}-{checksum[:12]}-{digest(manifest_text.encode('utf-8'))[:12]}-{selected}"
    )
    model = pipelines[selected]
    metrics = {
        "version": version, "horizon_hours": hours, "snapshot_sha256": checksum,
        "source": manifest.source, "demonstration": manifest.demonstration, "selected": selected,
        "split_counts": assignment.value_counts().to_dict(),
        "validation_start": manifest.validation_start.isoformat(),
        "test_start": manifest.test_start.isoformat(),
        "validation": validation_metrics, "validation_binary_cutoffs": cutoffs,
        "test": evaluate(y[test_rows], model.predict_proba(x[test_rows])[:, 1], cutoffs[selected]),
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "columns": columns, "metrics": metrics}, output / f"model-{hours}.joblib")
    write_json(output / f"metrics-{hours}.json", metrics)
    return metrics

