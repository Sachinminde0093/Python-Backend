from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.station import ChargingPort
from app.models.ev import QueueEntry
from app.models.session import ChargingSession
from app.schemas.session import SessionStartRequest, SessionCompleteRequest, SessionResponse
from app.services.queue_manager import refresh_reservations

router = APIRouter(prefix="/sessions", tags=["Charging Sessions"])

@router.post("/start", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def start_charging_session(data: SessionStartRequest, db: Session = Depends(get_db)):
    entry = db.query(QueueEntry).filter(QueueEntry.id == data.queue_entry_id).first()
    if entry is None: raise HTTPException(404, "Queue entry not found")
    if entry.status != "reserved" or entry.assigned_port_id != data.port_id:
        raise HTTPException(409, "This EV is not reserved for the selected port. Refresh the queue and select its assigned port.")
    if data.current_time < entry.arrival_time:
        raise HTTPException(400, "EV has not arrived yet")
    port = db.query(ChargingPort).filter(ChargingPort.id == data.port_id, ChargingPort.station_id == entry.station_id).first()
    if port is None: raise HTTPException(404, "Port not found at this station")
    if port.status != "available": raise HTTPException(409, "Port is currently occupied. Complete its active session first.")
    session = ChargingSession(queue_entry_id=entry.id, station_id=entry.station_id, port_id=port.id,
        start_time=data.current_time, expected_end_time=data.current_time+entry.charging_duration, status="charging")
    entry.status = "charging"; entry.assigned_port_id = None; entry.reserved_at = None
    port.status = "charging"
    db.add(session); db.flush()
    # Fill the newly freed reservation slot for this port/queue.
    refresh_reservations(db, entry.station_id, data.current_time)
    db.commit(); db.refresh(session)
    return session

@router.post("/{session_id}/complete", response_model=SessionResponse)
def complete_charging_session(session_id: int, data: SessionCompleteRequest, db: Session = Depends(get_db)):
    session = db.query(ChargingSession).filter(ChargingSession.id == session_id).first()
    if session is None: raise HTTPException(404, "Charging session not found")
    if session.status != "charging": raise HTTPException(400, "Session is not currently charging")
    if data.completion_time < session.start_time: raise HTTPException(400, "Completion time cannot be before session start")
    port = db.query(ChargingPort).filter(ChargingPort.id == session.port_id).first()
    entry = db.query(QueueEntry).filter(QueueEntry.id == session.queue_entry_id).first()
    session.actual_end_time = data.completion_time; session.status = "completed"
    entry.status = "completed"; port.status = "available"
    # A waiting reservation may already exist for this port. It remains intact.
    refresh_reservations(db, session.station_id, data.completion_time)
    db.commit(); db.refresh(session)
    return session

@router.get("/station/{station_id}", response_model=list[SessionResponse])
def get_station_sessions(station_id: int, db: Session = Depends(get_db)):
    return db.query(ChargingSession).filter(ChargingSession.station_id == station_id).order_by(ChargingSession.id.desc()).all()
