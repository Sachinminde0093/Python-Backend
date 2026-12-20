
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class EVQueueCreate(BaseModel):
    vehicle_identifier: str = Field(min_length=1, max_length=50)
    model: str = Field(min_length=1, max_length=100)
    battery_percent: float = Field(ge=0, le=100)

    station_id: int = Field(gt=0)

    requested_energy_kwh: float = Field(gt=0)
    charging_duration: float = Field(gt=0)
    arrival_time: float = Field(ge=0)
    deadline: float = Field(ge=0)


class EVResponse(BaseModel):
    id: int
    vehicle_identifier: str
    model: str
    battery_percent: float

    model_config = ConfigDict(from_attributes=True)


class QueueEntryResponse(BaseModel):
    id: int
    vehicle_id: int
    station_id: int
    requested_energy_kwh: float
    charging_duration: float
    arrival_time: float
    deadline: float
    status: Literal["waiting", "reserved", "charging", "completed", "cancelled"]
    vehicle: EVResponse

    model_config = ConfigDict(from_attributes=True)
