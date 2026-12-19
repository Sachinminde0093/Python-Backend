
from pydantic import BaseModel


class DashboardPort(BaseModel):
    port_id: int
    port_number: int
    status: str
    vehicle_identifier: str | None = None
    vehicle_model: str | None = None
    battery_percent: float | None = None
    session_id: int | None = None
    start_time: float | None = None
    expected_end_time: float | None = None


class DashboardQueueEV(BaseModel):
    queue_entry_id: int
    vehicle_identifier: str
    model: str
    battery_percent: float
    requested_energy_kwh: float
    charging_duration: float
    arrival_time: float
    deadline: float
    waiting_time: float


class DashboardSummary(BaseModel):
    total_ports: int
    available_ports: int
    occupied_ports: int
    maintenance_ports: int
    waiting_evs: int
    active_sessions: int
    completed_sessions: int
    utilization_percentage: float


class StationDashboardResponse(BaseModel):
    station_id: int
    station_name: str
    location: str | None
    simulation_time: float
    summary: DashboardSummary
    ports: list[DashboardPort]
    waiting_queue: list[DashboardQueueEV]
