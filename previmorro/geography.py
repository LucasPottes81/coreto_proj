from pathlib import Path

import pandas as pd

from .io import read_csv, write_json

RECIFE = "2611606"
IBGE = "https://www.ibge.gov.br/cidades-e-estados/pe/recife.html"


def official_polygon(path, code_column):
    import geopandas as gpd

    layer = gpd.read_file(path)
    recife = layer.loc[layer[code_column].astype(str) == RECIFE]
    if recife.empty or recife.crs is None:
        raise ValueError("A malha deve conter Recife e declarar o CRS.")
    polygon = recife.to_crs("EPSG:4326").geometry.union_all()
    if polygon.is_empty or not polygon.is_valid or polygon.geom_type not in {"Polygon", "MultiPolygon"}:
        raise ValueError("Geometria municipal inválida.")
    return polygon


def location(row, polygon=None):
    code = str(row.get("cd_municipio", "")).strip()
    city = str(row.get("municipio", "")).strip().casefold()
    state = str(row.get("uf", "")).strip().casefold()
    code = "" if code in {"<NA>", "None"} else code
    city = "" if city in {"<na>", "none"} else city
    state = "" if state in {"<na>", "none"} else state
    valid_code = len(code) == 7 and code.isascii() and code.isdigit()
    if code and not valid_code:
        return "codigo_invalido"
    if code == RECIFE and (city not in {"", "recife"} or state not in {"", "pe", "pernambuco", "26"}):
        return "identificadores_conflitantes"
    if code and code != RECIFE and city == "recife":
        return "identificadores_conflitantes"
    if code == RECIFE or (city == "recife" and state in {"pe", "pernambuco", "26"}):
        return "recife"
    if code or (city and city != "recife") or state not in {"", "pe", "pernambuco", "26"}:
        return "fora_de_recife"
    if polygon is None:
        return "sem_identificador_confirmado_ou_malha"
    from shapely.geometry import Point

    try:
        lat, lon = float(row["lat_centroide"]), float(row["lon_centroide"])
    except (KeyError, TypeError, ValueError):
        return "coordenadas_ausentes_ou_invalidas"
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return "coordenadas_ausentes_ou_invalidas"
    return "recife" if polygon.covers(Point(lon, lat)) else "fora_de_recife"


def audit(source, destination, polygon=None, boundary_source=None):
    frame, checksum = read_csv(source)
    reasons = pd.Series([location(row, polygon) for row in frame.to_dict("records")],
                        index=frame.index, dtype="string")
    duplicates = frame.duplicated() & reasons.eq("recife")
    reasons = reasons.mask(duplicates, "duplicado_exato")
    retained = frame.loc[reasons.eq("recife")]
    removed = frame.loc[~reasons.eq("recife")].assign(motivo=reasons)
    unknown = removed.loc[~removed["motivo"].isin(["fora_de_recife", "duplicado_exato"])]
    destination = Path(destination)
    output_names = ("recife.csv", "excluidos.csv", "localizacao_indeterminada.csv", "relatorio.json")
    if Path(source).resolve() in {(destination / name).resolve() for name in output_names}:
        raise ValueError("O diretório de saída sobrescreveria a entrada.")
    destination.mkdir(parents=True, exist_ok=True)
    retained.to_csv(destination / "recife.csv", index=False)
    removed.to_csv(destination / "excluidos.csv", index=False)
    unknown.to_csv(destination / "localizacao_indeterminada.csv", index=False)
    report = {
        "arquivo": str(source), "sha256": checksum, "fonte_codigo": IBGE,
        "malha_oficial": boundary_source, "linhas": len(frame),
        "colunas": list(frame.columns), "mantidos": len(retained), "excluidos": len(removed),
        "duplicados_exatos_entrada": int(frame.duplicated().sum()),
        "localizacao_indeterminada": len(unknown),
        "motivos": reasons.value_counts().to_dict(),
        "linhas_com_ausencias_entrada": int(frame.isna().any(axis=1).sum()),
        "linhas_com_ausencias_recife": int(retained.isna().any(axis=1).sum()),
        "ausentes_por_coluna_entrada": frame.isna().sum().to_dict(),
        "ausentes_por_coluna_recife": retained.isna().sum().to_dict(),
    }
    write_json(destination / "relatorio.json", report)
    return report

