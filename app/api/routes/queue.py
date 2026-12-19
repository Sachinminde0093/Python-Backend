
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.station import Station
from app.models.ev import EV, QueueEntry
from app.schemas.ev import EVQueueCreate, QueueEntryResponse

router = APIRouter(prefix="/queue", tags=["EV Queue"])


@router.post(
    "/",
    response_model=QueueEntryResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_ev_to_queue(
    data: EVQueueCreate,
    db: Session = Depends(get_db),
):
    # Check whether the station exists.
    station = db.query(Station).filter(
        Station.id == data.station_id
    ).first()

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Station not found",
        )

    # The deadline must not be earlier than arrival.
    if data.deadline < data.arrival_time:
        raise HTTPException(
            status_code=400,
            detail="Deadline cannot be earlier than arrival time",
        )

    # Register the vehicle.
    vehicle = EV(
        vehicle_identifier=data.vehicle_identifier,
        model=data.model,
        battery_percent=data.battery_percent,
    )

    db.add(vehicle)
    db.flush()

    # Create its waiting queue entry.
    queue_entry = QueueEntry(
        vehicle_id=vehicle.id,
        station_id=data.station_id,
        requested_energy_kwh=data.requested_energy_kwh,
        charging_duration=data.charging_duration,
        arrival_time=data.arrival_time,
        deadline=data.deadline,
        status="waiting",
    )

    db.add(queue_entry)
    db.commit()
    db.refresh(queue_entry)

    return queue_entry


@router.get(
    "/{station_id}",
    response_model=list[QueueEntryResponse],
)
def get_station_queue(
    station_id: int,
    db: Session = Depends(get_db),
):
    station = db.query(Station).filter(
        Station.id == station_id
    ).first()

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Station not found",
        )

    return (
        db.query(QueueEntry)
        .filter(
            QueueEntry.station_id == station_id,
            QueueEntry.status == "waiting",
        )
        .order_by(QueueEntry.arrival_time.asc(), QueueEntry.id.asc())
        .all()
    )
