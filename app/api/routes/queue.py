from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.station import Station
from app.models.ev import EV, QueueEntry
from app.schemas.ev import EVQueueCreate, QueueEntryResponse
from app.services.queue_manager import refresh_reservations, build_operator_queue

router = APIRouter(prefix="/queue", tags=["EV Queue"])


@router.post("/", response_model=QueueEntryResponse, status_code=status.HTTP_201_CREATED)
def add_ev_to_queue(data: EVQueueCreate, db: Session = Depends(get_db)):
    station = db.query(Station).filter(Station.id == data.station_id).first()
    if station is None:
        raise HTTPException(404, "Station not found")
    if data.deadline < data.arrival_time:
        raise HTTPException(400, "Deadline cannot be earlier than arrival time")
    duplicate = (db.query(EV).join(QueueEntry)
        .filter(EV.vehicle_identifier == data.vehicle_identifier,
                QueueEntry.station_id == data.station_id,
                QueueEntry.status.in_(["waiting", "reserved", "charging"]))
        .first())
    if duplicate:
        raise HTTPException(409, "This vehicle already has an active queue entry at this station")

    vehicle = EV(vehicle_identifier=data.vehicle_identifier, model=data.model, battery_percent=data.battery_percent)
    db.add(vehicle); db.flush()
    entry = QueueEntry(vehicle_id=vehicle.id, station_id=data.station_id,
        requested_energy_kwh=data.requested_energy_kwh, charging_duration=data.charging_duration,
        arrival_time=data.arrival_time, deadline=data.deadline, status="waiting")
    db.add(entry); db.flush()
    # New arrivals immediately participate in the operational priority queue.
    refresh_reservations(db, data.station_id, data.arrival_time)
    db.commit(); db.refresh(entry)
    return entry


@router.get("/{station_id}")
def get_station_queue(
    station_id: int,
    current_time: float = Query(ge=0),
    db: Session = Depends(get_db)
):    
    station = db.query(Station).filter(Station.id == station_id).first()
    if station is None:
        raise HTTPException(404, "Station not found")
    refresh_reservations(db, station_id, current_time)
    db.commit()
    return build_operator_queue(db, station_id, current_time)
