import argparse
import json
from pathlib import Path

import httpx

from .config import Settings
from .geography import audit, official_polygon
from .inference import PredictionRequest, Predictor
from .neighborhood import train_neighborhood
from .openweather import OpenWeatherAdapter
from .training import HORIZONS, train
from .weather import WeatherError

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def project_path(value):
    return PROJECT_ROOT / Path(value)


def main():
    parser = argparse.ArgumentParser(prog="previmorro")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("audit")
    inspect.add_argument("source", type=project_path)
    inspect.add_argument("--output", type=Path, default=Path("data/auditoria"))
    inspect.add_argument("--ibge-boundary", type=project_path)
    inspect.add_argument("--boundary-code-column", default="CD_MUN")
    training = commands.add_parser("train")
    training.add_argument("source", type=project_path)
    training.add_argument("--manifest", type=project_path, required=True)
    training.add_argument("--horizon", type=int, choices=HORIZONS, required=True)
    neighborhood = commands.add_parser("train-neighborhood")
    neighborhood.add_argument("source", type=project_path)
    prediction = commands.add_parser("predict")
    prediction.add_argument("request", type=Path)
    weather = commands.add_parser("weather")
    weather.add_argument("--lat", type=float, required=True)
    weather.add_argument("--lon", type=float, required=True)
    weather.add_argument("--horizon", type=int, choices=HORIZONS, default=24)
    args = parser.parse_args()
    try:
        settings = Settings()
        if args.command == "audit":
            path = args.ibge_boundary
            polygon = official_polygon(path, args.boundary_code_column) if path else None
            result = audit(args.source, args.output, polygon, str(path) if path else None)
        elif args.command == "train":
            result = train(args.source, args.manifest, settings.artifact_dir, args.horizon)
        elif args.command == "train-neighborhood":
            result = train_neighborhood(args.source, settings.artifact_dir)
        elif args.command == "weather":
            if settings.weather_provider.strip().lower() not in {"", "openweather"}:
                raise WeatherError("Configure WEATHER_PROVIDER=openweather no arquivo .env.")
            with httpx.Client() as client:
                result = OpenWeatherAdapter(client, settings).current_summary(args.lat, args.lon, args.horizon)
        else:
            request = PredictionRequest.model_validate_json(args.request.read_text(encoding="utf-8-sig"))
            result = Predictor(settings.artifact_dir).predict(request).model_dump(mode="json")
    except (ValueError, OSError, WeatherError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()

