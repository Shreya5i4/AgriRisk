from typing import Literal
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class AuthUser(BaseModel):
    id: int
    full_name: str
    email: str
    role: Literal["user", "admin"] = "user"


class AuthResponse(BaseModel):
    user: AuthUser


class WeatherRequest(BaseModel):
    place_name: str = Field(min_length=1, max_length=120)
    state: str = Field(min_length=1, max_length=120)
    start_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class WeatherResponse(BaseModel):
    location: dict[str, str | float]
    period: dict[str, str]
    parameters: list[str]
    daily_data: list[dict[str, object]]
    summary: dict[str, float | None]
    coverage: dict[str, dict[str, int]]
    source: dict[str, str]


class CapabilityStatus(BaseModel):
    name: str
    status: str
    detail: str


class DashboardStatus(BaseModel):
    capabilities: list[CapabilityStatus]
