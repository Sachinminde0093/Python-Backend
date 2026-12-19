
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class StationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    location: str | None = None
    number_of_ports: int = Field(default=3, ge=1, le=20)
    charger_power_kw: float = Field(default=22.0, gt=0)


class PortResponse(BaseModel):
    id: int
    port_number: int
    status: Literal["available", "charging", "maintenance"]

    model_config = ConfigDict(from_attributes=True)


class StationResponse(BaseModel):
    id: int
    name: str
    location: str | None
    number_of_ports: int
    charger_power_kw: float
    ports: list[PortResponse]

    model_config = ConfigDict(from_attributes=True)
