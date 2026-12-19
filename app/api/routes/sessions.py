
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.station import ChargingPort
from app.models.ev import QueueEntry
from app.models.session import ChargingSession
from app.schemas.session import (
    SessionStartRequest,
    SessionCompleteRequest,
    SessionResponse,
)

router = APIRouter(prefix="/sessions", tags=["Charging Sessions"])


@router.post(
    "/start",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_charging_session(
    data: SessionStartRequest,
    db: Session = Depends(get_db),
):
    queue_entry = db.query(QueueEntry).filter(
        QueueEntry.id == data.queue_entry_id
    ).first()

    if queue_entry is None:
        raise HTTPException(404, "Queue entry not found")

    if queue_entry.status != "waiting":
        raise HTTPException(
            400,
            "Only waiting EVs can start charging",
        )

    if data.current_time < queue_entry.arrival_time:
        raise HTTPException(
            400,
            "EV has not arrived yet",
        )

    port = db.query(ChargingPort).filter(
        ChargingPort.id == data.port_id,
        ChargingPort.station_id == queue_entry.station_id,
    ).first()

    if port is None:
        raise HTTPException(404, "Port not found at this station")

    if port.status != "available":
        raise HTTPException(400, "Selected port is not available")

    existing_session = db.query(ChargingSession).filter(
        ChargingSession.queue_entry_id == queue_entry.id
    ).first()

    if existing_session:
        raise HTTPException(
            400,
            "This queue entry already has a charging session",
        )

    session = ChargingSession(
        queue_entry_id=queue_entry.id,
        station_id=queue_entry.station_id,
        port_id=port.id,
        start_time=data.current_time,
        expected_end_time=(
            data.current_time + queue_entry.charging_duration
        ),
        status="charging",
    )

    queue_entry.status = "charging"
    port.status = "charging"

    db.add(session)
    db.commit()
    db.refresh(session)

    return session


@router.post(
    "/{session_id}/complete",
    response_model=SessionResponse,
)
def complete_charging_session(
    session_id: int,
    data: SessionCompleteRequest,
    db: Session = Depends(get_db),
):
    session = db.query(ChargingSession).filter(
        ChargingSession.id == session_id
    ).first()

    if session is None:
        raise HTTPException(404, "Charging session not found")

    if session.status != "charging":
        raise HTTPException(
            400,
            "Session is not currently charging",
        )

    if data.completion_time < session.start_time:
        raise HTTPException(
            400,
            "Completion time cannot be before session start",
        )

    port = db.query(ChargingPort).filter(
        ChargingPort.id == session.port_id
    ).first()

    queue_entry = db.query(QueueEntry).filter(
        QueueEntry.id == session.queue_entry_id
    ).first()

    session.actual_end_time = data.completion_time
    session.status = "completed"

    queue_entry.status = "completed"
    port.status = "available"

    db.commit()
    db.refresh(session)

    return session


@router.get(
    "/station/{station_id}",
    response_model=list[SessionResponse],
)
def get_station_sessions(
    station_id: int,
    db: Session = Depends(get_db),
):
    return (
        db.query(ChargingSession)
        .filter(ChargingSession.station_id == station_id)
        .order_by(ChargingSession.id.desc())
        .all()
    )
