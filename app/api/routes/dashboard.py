from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.station import Station, ChargingPort
from app.models.ev import QueueEntry
from app.models.session import ChargingSession
from app.schemas.dashboard import StationDashboardResponse
from app.services.queue_manager import refresh_reservations, build_operator_queue

router = APIRouter(prefix="/dashboard", tags=["Station Dashboard"])

@router.get("/{station_id}", response_model=StationDashboardResponse)
def get_station_dashboard(station_id: int, current_time: float = Query(ge=0), db: Session = Depends(get_db)):
    station = db.query(Station).filter(Station.id == station_id).first()
    if station is None: raise HTTPException(404, "Station not found")

    # Request-driven background maintenance: new arrivals and state changes
    # trigger reservation reconciliation; no wall-clock simulation is assumed.
    refresh_reservations(db, station_id, current_time)
    db.commit()

    ports = db.query(ChargingPort).filter(ChargingPort.station_id == station_id).order_by(ChargingPort.port_number).all()
    active_sessions = db.query(ChargingSession).filter(ChargingSession.station_id == station_id, ChargingSession.status == "charging").all()
    active_by_port = {session.port_id: session for session in active_sessions}
    port_data = []
    for port in ports:
        session = active_by_port.get(port.id)
        active_entry = db.query(QueueEntry).filter(QueueEntry.id == session.queue_entry_id).first() if session else None
        next_entry = db.query(QueueEntry).filter(QueueEntry.station_id == station_id, QueueEntry.assigned_port_id == port.id, QueueEntry.status == "reserved").first()
        port_data.append({
            "port_id": port.id, "port_number": port.port_number, "status": port.status,
            "vehicle_identifier": active_entry.vehicle.vehicle_identifier if active_entry else None,
            "vehicle_model": active_entry.vehicle.model if active_entry else None,
            "battery_percent": active_entry.vehicle.battery_percent if active_entry else None,
            "session_id": session.id if session else None,
            "start_time": session.start_time if session else None,
            "expected_end_time": session.expected_end_time if session else None,
            "next_queue_entry_id": next_entry.id if next_entry else None,
            "next_vehicle_identifier": next_entry.vehicle.vehicle_identifier if next_entry else None,
            "next_vehicle_model": next_entry.vehicle.model if next_entry else None,
            "next_reserved_at": next_entry.reserved_at if next_entry else None,
        })

    priority_data = build_operator_queue(db, station_id, current_time)

    total_ports = len(ports)
    available_ports = sum(port.status == "available" for port in ports)
    occupied_ports = sum(port.status == "charging" for port in ports)
    maintenance_ports = sum(port.status == "maintenance" for port in ports)
    reserved_count = sum(item["status"] == "reserved" for item in priority_data)
    waiting_count = sum(item["status"] == "waiting" for item in priority_data)
    completed = db.query(ChargingSession).filter(ChargingSession.station_id == station_id, ChargingSession.status == "completed").count()
    utilization = occupied_ports / total_ports * 100 if total_ports else 0

    return {
        "station_id": station.id, "station_name": station.name, "location": station.location,
        "simulation_time": current_time, "scheduling_algorithm": "EnergyShare-B",
        "summary": {
            "total_ports": total_ports, "available_ports": available_ports,
            "occupied_ports": occupied_ports, "maintenance_ports": maintenance_ports,
            "total_active_queue": len(priority_data), "reserved_evs": reserved_count,
            "waiting_evs": waiting_count, "active_sessions": len(active_sessions),
            "completed_sessions": completed, "utilization_percentage": round(utilization, 2),
        },
        "ports": port_data, "priority_queue": priority_data,
        "waiting_queue": [item for item in priority_data if item["status"] in ("waiting", "reserved")],
    }
