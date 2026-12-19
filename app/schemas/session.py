
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class SessionStartRequest(BaseModel):
    queue_entry_id: int = Field(gt=0)
    port_id: int = Field(gt=0)
    current_time: float = Field(ge=0)


class SessionCompleteRequest(BaseModel):
    completion_time: float = Field(ge=0)


class SessionResponse(BaseModel):
    id: int
    queue_entry_id: int
    station_id: int
    port_id: int
    start_time: float
    expected_end_time: float
    actual_end_time: float | None
    status: Literal["charging", "completed"]

    model_config = ConfigDict(from_attributes=True)
