
from pydantic import BaseModel, Field
from typing import Literal


AlgorithmName = Literal[
    "FCFS",
    "SJF",
    "HRRN",
    "EDF",
    "EnergyShare-A",
    "EnergyShare-B",
]


class DispatchRequest(BaseModel):
    station_id: int = Field(gt=0)
    current_time: float = Field(ge=0)
    algorithm: AlgorithmName = "EnergyShare-B"
