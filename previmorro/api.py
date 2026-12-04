from contextlib import asynccontextmanager

from fastapi import FastAPI

from .config import PROJECT_ROOT, Settings
from .inference import Prediction, PredictionRequest, Predictor
from .neighborhood import neighborhood_scores


def create_app(settings=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        app.state.predictor = Predictor(settings.artifact_dir)
        app.state.neighborhood_scores = neighborhood_scores(
            PROJECT_ROOT / settings.neighborhood_csv, settings.artifact_dir,
        )
        yield

    app = FastAPI(title="PreviMorro", lifespan=lifespan)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/model/info")
    def model_info():
        return app.state.predictor.info()

    @app.get("/neighborhoods")
    def neighborhoods():
        return app.state.neighborhood_scores

    @app.post("/predict", response_model=Prediction)
    def predict(request: PredictionRequest):
        return app.state.predictor.predict(request)

    return app


app = create_app()

