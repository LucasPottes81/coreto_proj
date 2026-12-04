"""Cross-sectional experiment with the current neighborhood table."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .geography import location
from .io import read_csv, write_json

TARGET = "dc_oc_deslizamentos_barreiras"
NUMERIC = [
    "area_km2", "n_setores_censitarios", "n_setores_fcu", "pct_area_fcu",
    "pct_area_rural", "pct_area_argissolo", "pct_area_sem_classe_solo",
]
CATEGORICAL = ["solo_dominante"]


def _load_neighborhoods(source):
    raw, checksum = read_csv(source)
    required = {"municipio", "cd_municipio", "bairro", "lat_centroide", "lon_centroide",
                "cobertura_defesa_civil", TARGET, *NUMERIC, *CATEGORICAL}
    if missing := required.difference(raw.columns):
        raise ValueError("Colunas ausentes: " + ", ".join(sorted(missing)))
    recife = raw.loc[[location(row) == "recife" for row in raw.to_dict("records")]].drop_duplicates()
    covered = recife["cobertura_defesa_civil"].str.casefold().eq("true").fillna(False)
    rows = recife.loc[covered & recife[TARGET].notna()].reset_index(drop=True)
    if rows["bairro"].isna().any() or rows["bairro"].duplicated().any():
        raise ValueError("A base deve ter uma linha por bairro.")
    return rows, checksum, len(recife) - len(rows)


def _features(rows):
    x = rows[NUMERIC + CATEGORICAL].copy()
    x[NUMERIC] = x[NUMERIC].apply(pd.to_numeric, errors="raise").astype(float)
    x[CATEGORICAL] = x[CATEGORICAL].astype(object).where(x[CATEGORICAL].notna(), np.nan)
    return x


def train_neighborhood(source, output):
    rows, checksum, excluded = _load_neighborhoods(source)
    counts = pd.to_numeric(rows[TARGET], errors="raise").astype(float)
    if not np.isfinite(counts).all() or (counts < 0).any() or (counts % 1 != 0).any():
        raise ValueError("Contagem de registros inválida.")
    y = counts.gt(0).astype(int)
    coordinates = rows[["lat_centroide", "lon_centroide"]].apply(pd.to_numeric).astype(float)
    if (not np.isfinite(coordinates).all().all() or not coordinates["lat_centroide"].between(-90, 90).all()
            or not coordinates["lon_centroide"].between(-180, 180).all()):
        raise ValueError("Centroides ausentes ou inválidos para a validação espacial.")
    grid = np.floor(coordinates / 0.025).astype(int)
    groups = grid.astype(str).agg(",".join, axis=1)
    if groups.nunique() < 5 or y.nunique() != 2:
        raise ValueError("São necessários cinco blocos geográficos e as duas classes.")
    folds = list(GroupKFold(5).split(rows, y, groups))
    if any(y.iloc[train].nunique() != 2 for train, _ in folds):
        raise ValueError("Cada partição de treino precisa das duas classes.")
    x = _features(rows)
    candidates = {
        "baseline": DummyClassifier(strategy="prior"),
        "logistic": LogisticRegression(solver="liblinear", max_iter=1000, random_state=42),
        "random_forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=4, random_state=42),
    }
    models, validation = {}, {}
    for name, estimator in candidates.items():
        preparation = ColumnTransformer([
            ("numeric", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), NUMERIC),
            ("soil", make_pipeline(SimpleImputer(strategy="most_frequent"),
                                   OneHotEncoder(handle_unknown="ignore")), CATEGORICAL),
        ])
        model = make_pipeline(preparation, estimator)
        scores = cross_val_predict(model, x, y, cv=folds, method="predict_proba")[:, 1]
        validation[name] = {
            "average_precision": float(average_precision_score(y, scores)),
            "brier": float(brier_score_loss(y, scores)),
        }
        models[name] = model

    selected = max(candidates, key=lambda name: (
        validation[name]["average_precision"], -validation[name]["brier"],
    ))
    metrics = {
        "version": f"neighborhood-v1-{checksum[:12]}-{selected}",
        "target": f"{TARGET} > 0",
        "source_sha256": checksum,
        "neighborhoods": len(rows),
        "excluded_without_target_or_coverage": excluded,
        "positive": int(y.sum()),
        "zero_recorded": int(y.eq(0).sum()),
        "features": NUMERIC + CATEGORICAL,
        "validation": validation,
        "spatial_folds": len(folds),
        "spatial_grid_degrees": 0.025,
        "selected": selected,
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": models[selected].fit(x, y), "metrics": metrics}, output / "neighborhood-model.joblib")
    write_json(output / "neighborhood-metrics.json", metrics)
    return metrics


def neighborhood_scores(source, directory):
    artifact_path = Path(directory) / "neighborhood-model.joblib"
    if not artifact_path.is_file() or not Path(source).is_file():
        return {"status": "unavailable", "version": None, "neighborhoods": []}
    artifact = joblib.load(artifact_path)
    rows, checksum, _ = _load_neighborhoods(source)
    metrics = artifact["metrics"]
    if metrics["source_sha256"] != checksum:
        return {"status": "snapshot_mismatch", "version": None, "neighborhoods": []}
    scores = artifact["model"].predict_proba(_features(rows))[:, 1]
    neighborhoods = [
        {
            "name": name, "score": float(score),
            "latitude": float(latitude), "longitude": float(longitude),
        }
        for (name, latitude, longitude), score in zip(
            rows[["bairro", "lat_centroide", "lon_centroide"]].itertuples(index=False, name=None),
            scores, strict=True,
        )
    ]
    return {
        "status": "available", "version": metrics["version"],
        "neighborhoods": sorted(neighborhoods, key=lambda row: (-row["score"], row["name"])),
    }
