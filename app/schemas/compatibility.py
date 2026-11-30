from typing import Literal

from pydantic import BaseModel


class ReasonOut(BaseModel):
    rule: str
    severity: Literal["ok", "penalty", "blocking", "note"]
    message: str


class WarningOut(BaseModel):
    rule: str
    message: str


class CompatibilityOut(BaseModel):
    level: Literal["high", "partial", "low"]
    points: int
    missing_data: bool
    reasons: list[ReasonOut]
    warnings: list[WarningOut]
    disclaimer: str