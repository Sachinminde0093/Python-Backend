
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.station import Station, ChargingPort
from app.models.ev import QueueEntry
from app.models.session import ChargingSession
from app.schemas.dashboard import StationDashboardResponse

router = APIRouter(prefix="/dashboard", tags=["Station Dashboard"])


@router.get(
    "/{station_id}",
    response_model=StationDashboardResponse,
)
def get_station_dashboard(
    station_id: int,
    current_time: float = Query(ge=0),
    db: Session = Depends(get_db),
):
    # 1. Find station.
    station = db.query(Station).filter(
        Station.id == station_id
    ).first()

    if station is None:
        raise HTTPException(404, "Station not found")

    # 2. Retrieve all ports.
    ports = (
        db.query(ChargingPort)
        .filter(ChargingPort.station_id == station_id)
        .order_by(ChargingPort.port_number)
        .all()
    )

    # 3. Retrieve active sessions.
    active_sessions = (
        db.query(ChargingSession)
        .filter(
            ChargingSession.station_id == station_id,
            ChargingSession.status == "charging",
        )
        .all()
    )

    active_by_port = {
        session.port_id: session
        for session in active_sessions
    }

    # 4. Build port information.
    port_data = []

    for port in ports:
        session = active_by_port.get(port.id)

        item = {
            "port_id": port.id,
            "port_number": port.port_number,
            "status": port.status,
            "vehicle_identifier": None,
            "vehicle_model": None,
            "battery_percent": None,
            "session_id": None,
            "start_time": None,
            "expected_end_time": None,
        }

        if session:
            queue_entry = db.query(QueueEntry).filter(
                QueueEntry.id == session.queue_entry_id
            ).first()

            if queue_entry:
                item.update({
                    "vehicle_identifier": (
                        queue_entry.vehicle.vehicle_identifier
                    ),
                    "vehicle_model": queue_entry.vehicle.model,
                    "battery_percent": (
                        queue_entry.vehicle.battery_percent
                    ),
                    "session_id": session.id,
                    "start_time": session.start_time,
                    "expected_end_time": session.expected_end_time,
                })

        port_data.append(item)

    # 5. Retrieve waiting queue.
    waiting_entries = (
        db.query(QueueEntry)
        .filter(
            QueueEntry.station_id == station_id,
            QueueEntry.status == "waiting",
            QueueEntry.arrival_time <= current_time + 1e-9,
        )
        .order_by(
            QueueEntry.arrival_time.asc(),
            QueueEntry.id.asc(),
        )
        .all()
    )

    waiting_data = []

    for entry in waiting_entries:
        waiting_data.append({
            "queue_entry_id": entry.id,
            "vehicle_identifier": (
                entry.vehicle.vehicle_identifier
            ),
            "model": entry.vehicle.model,
            "battery_percent": entry.vehicle.battery_percent,
            "requested_energy_kwh": entry.requested_energy_kwh,
            "charging_duration": entry.charging_duration,
            "arrival_time": entry.arrival_time,
            "deadline": entry.deadline,
            "waiting_time": max(
                0,
                current_time - entry.arrival_time,
            ),
        })

    # 6. Calculate summary.
    total_ports = len(ports)

    available_ports = sum(
        port.status == "available" for port in ports
    )

    occupied_ports = sum(
        port.status == "charging" for port in ports
    )

    maintenance_ports = sum(
        port.status == "maintenance" for port in ports
    )

    completed_sessions = db.query(ChargingSession).filter(
        ChargingSession.station_id == station_id,
        ChargingSession.status == "completed",
    ).count()

    utilization = (
        occupied_ports / total_ports * 100
        if total_ports else 0
    )

    return {
        "station_id": station.id,
        "station_name": station.name,
        "location": station.location,
        "simulation_time": current_time,
        "summary": {
            "total_ports": total_ports,
            "available_ports": available_ports,
            "occupied_ports": occupied_ports,
            "maintenance_ports": maintenance_ports,
            "waiting_evs": len(waiting_data),
            "active_sessions": len(active_sessions),
            "completed_sessions": completed_sessions,
            "utilization_percentage": round(utilization, 2),
        },
        "ports": port_data,
        "waiting_queue": waiting_data,
    }
