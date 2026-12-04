import csv
import hashlib
import io
import json
from pathlib import Path

import pandas as pd


def digest(content):
    return hashlib.sha256(content).hexdigest()


def read_csv(path):
    content = Path(path).read_bytes()
    decoded = content.decode("utf-8-sig")
    rows = csv.reader(io.StringIO(decoded), strict=True)
    header = next(rows, [])
    if not header or len(header) != len(set(header)) or any(not c.strip() for c in header):
        raise ValueError("Cabeçalho CSV vazio, inválido ou com colunas duplicadas.")
    if any(len(row) != len(header) for row in rows):
        raise ValueError("CSV com registro de largura diferente do cabeçalho.")
    frame = pd.read_csv(io.StringIO(decoded), dtype="string", keep_default_na=False)
    return frame.replace(r"^\s*$", pd.NA, regex=True), digest(content)


def write_json(path, payload):
    Path(path).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

