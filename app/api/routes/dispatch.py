
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.station import Station, ChargingPort
from app.models.ev import QueueEntry
from app.models.session import ChargingSession

from app.schemas.dispatch import DispatchRequest

from app.services.scheduler import (
    EVRequest,
    SchedulingAlgorithm,
    select_next_vehicle,
    calculate_energyshare_priority,
)

router = APIRouter(prefix="/dispatch", tags=["Dynamic Scheduling"])


@router.post("/next")
def dispatch_next_ev(
    data: DispatchRequest,
    db: Session = Depends(get_db),
):
    # 1. Verify station.
    station = db.query(Station).filter(
        Station.id == data.station_id
    ).first()

    if station is None:
        raise HTTPException(404, "Station not found")

    # 2. Find the first available port.
    port = (
        db.query(ChargingPort)
        .filter(
            ChargingPort.station_id == data.station_id,
            ChargingPort.status == "available",
        )
        .order_by(ChargingPort.port_number.asc())
        .first()
    )

    if port is None:
        raise HTTPException(
            409,
            "No charging port is currently available",
        )

    # 3. Retrieve eligible waiting EVs.
    queue_entries = (
        db.query(QueueEntry)
        .filter(
            QueueEntry.station_id == data.station_id,
            QueueEntry.status == "waiting",
            QueueEntry.arrival_time <= data.current_time + 1e-9,
        )
        .all()
    )

    if not queue_entries:
        raise HTTPException(
            404,
            "No arrived EVs are currently waiting",
        )

    # 4. Convert database entries into research scheduler inputs.
    ev_requests = []

    queue_lookup = {}

    for entry in queue_entries:
        internal_id = f"EV{entry.id}"

        ev_request = EVRequest(
            id=internal_id,
            model=entry.vehicle.model,
            arrival_time=entry.arrival_time,
            charging_duration=entry.charging_duration,
            deadline=entry.deadline,
            requested_energy_kwh=entry.requested_energy_kwh,
        )

        ev_requests.append(ev_request)
        queue_lookup[internal_id] = entry

    # 5. Select the algorithm.
    algorithm = SchedulingAlgorithm(data.algorithm)

    selected, safeguard_used = select_next_vehicle(
        waiting_vehicles=ev_requests,
        current_time=data.current_time,
        algorithm=algorithm,
    )

    selected_entry = queue_lookup[selected.id]

    # 6. Calculate explainability values using the same formula.
    priority_data = calculate_energyshare_priority(
        selected,
        data.current_time,
    )

    # 7. Create the charging session.
    session = ChargingSession(
        queue_entry_id=selected_entry.id,
        station_id=data.station_id,
        port_id=port.id,
        start_time=data.current_time,
        expected_end_time=(
            data.current_time + selected_entry.charging_duration
        ),
        status="charging",
    )

    selected_entry.status = "charging"
    port.status = "charging"

    try:
        db.add(session)
        db.commit()
        db.refresh(session)
    except Exception:
        db.rollback()
        raise

    # 8. Return dispatch information.
    return {
        "message": "EV successfully assigned to charging port",
        "algorithm": data.algorithm,
        "selected_ev": {
            "queue_entry_id": selected_entry.id,
            "vehicle_identifier": selected_entry.vehicle.vehicle_identifier,
            "model": selected_entry.vehicle.model,
            "battery_percent": selected_entry.vehicle.battery_percent,
        },
        "port": {
            "port_id": port.id,
            "port_number": port.port_number,
            "status": port.status,
        },
        "session": {
            "session_id": session.id,
            "start_time": session.start_time,
            "expected_end_time": session.expected_end_time,
        },
        "decision": {
            "urgency_score": round(priority_data["urgency"], 4),
            "aging_score": round(priority_data["aging"], 4),
            "priority_score": round(priority_data["priority"], 4),
            "safeguard_activated": bool(safeguard_used),
        },
    }
