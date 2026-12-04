from enum import Enum

from pydantic import BaseModel, Field, model_validator


class RiskLevel(str, Enum):
    NORMAL = "Normal"
    ATTENTION = "Atenção"
    ALERT = "Alerta"
    CRITICAL = "Crítico"


class RiskThresholds(BaseModel):
    version: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    attention: float = Field(gt=0, lt=1)
    alert: float = Field(gt=0, lt=1)
    critical: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def ordered(self):
        if not self.attention < self.alert < self.critical:
            raise ValueError("Limiares devem ser estritamente crescentes.")
        return self

    def classify(self, score):
        index = sum(score >= value for value in (self.attention, self.alert, self.critical))
        return list(RiskLevel)[index]

