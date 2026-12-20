
from pydantic import BaseModel, Field, ConfigDict
from typing import Dict, List


# ============================================================
# 1. EV INPUT SCHEMA
# ============================================================

class EVRequestSchema(BaseModel):

    id: str = Field(
        ...,
        min_length=1,
        description="Unique EV identifier"
    )

    model: str = Field(
        ...,
        min_length=1,
        description="Vehicle model"
    )

    arrival_time: float = Field(
        ...,
        ge=0,
        description="Arrival time in simulation minutes"
    )

    charging_duration: float = Field(
        ...,
        gt=0,
        description="Required charging duration in minutes"
    )

    deadline: float = Field(
        ...,
        ge=0,
        description="Absolute completion deadline in simulation minutes"
    )

    requested_energy_kwh: float = Field(
        default=0.0,
        ge=0,
        description="Requested charging energy in kWh"
    )


# ============================================================
# 2. SCHEDULING REQUEST
# ============================================================

class SchedulingRequest(BaseModel):

    vehicles: List[EVRequestSchema] = Field(
        ...,
        min_length=1,
        description="List of EVs waiting for charging"
    )

    number_of_ports: int = Field(
        default=3,
        ge=1,
        description="Number of available charging ports"
    )


# ============================================================
# 3. SCHEDULED EV RESPONSE
# ============================================================

class ScheduledEVResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    ev_id: str
    model: str

    position: int
    port_number: int

    arrival_time: float
    start_time: float
    completion_time: float

    charging_duration: float
    waiting_time: float

    deadline: float
    tardiness: float

    urgency_score: float
    aging_score: float
    priority_score: float

    deadline_met: bool


# ============================================================
# 4. INDIVIDUAL ALGORITHM RESULT
# ============================================================

class AlgorithmResultResponse(BaseModel):

    algorithm: str

    scheduled_vehicles: List[ScheduledEVResponse]

    average_wait: float
    maximum_wait: float
    p95_wait: float

    deadline_satisfaction: float
    average_tardiness: float

    vehicles_waiting_90_plus: int
    safeguard_activations: int

    completed_vehicles: int
    execution_time_ms: float
    makespan: float = 0.0
    total_completion_time: float = 0.0


# ============================================================
# 5. COMPARISON RESPONSE
# ============================================================

class SchedulingComparisonResponse(BaseModel):

    results: Dict[str, AlgorithmResultResponse]
