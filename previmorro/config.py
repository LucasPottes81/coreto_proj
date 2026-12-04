from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    artifact_dir: Path = Path("artifacts")
    weather_provider: str = ""
    weather_api_base_url: str = ""
    weather_api_key: SecretStr = SecretStr("")
    weather_timeout_seconds: float = Field(10, gt=0)

