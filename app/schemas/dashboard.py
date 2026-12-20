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
    next_queue_entry_id: int | None = None
    next_vehicle_identifier: str | None = None
    next_vehicle_model: str | None = None
    next_reserved_at: float | None = None

class DashboardQueueEV(BaseModel):
    priority_rank: int
    queue_entry_id: int
    vehicle_id: int
    vehicle_identifier: str
    model: str
    battery_percent: float
    requested_energy_kwh: float
    charging_duration: float
    arrival_time: float
    deadline: float
    waiting_time: float
    status: str
    assigned_port_id: int | None = None
    port_number: int | None = None
    urgency_score: float
    aging_score: float
    priority_score: float
    safeguard_activated: bool
    session_id: int | None = None
    start_time: float | None = None
    expected_end_time: float | None = None

class DashboardSummary(BaseModel):
    total_ports: int
    available_ports: int
    occupied_ports: int
    maintenance_ports: int
    total_active_queue: int
    reserved_evs: int
    waiting_evs: int
    active_sessions: int
    completed_sessions: int
    utilization_percentage: float

class StationDashboardResponse(BaseModel):
    station_id: int
    station_name: str
    location: str | None
    simulation_time: float
    scheduling_algorithm: str
    summary: DashboardSummary
    ports: list[DashboardPort]
    priority_queue: list[DashboardQueueEV]
    waiting_queue: list[DashboardQueueEV]
