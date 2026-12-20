from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.station import Station
from app.schemas.dispatch import DispatchRequest
from app.services.queue_manager import refresh_reservations

router = APIRouter(prefix="/dispatch", tags=["Dynamic Scheduling / Reservations"])

@router.post("/next")
def reserve_next_evs(data: DispatchRequest, db: Session = Depends(get_db)):
    station = db.query(Station).filter(Station.id == data.station_id).first()
    if station is None:
        raise HTTPException(404, "Station not found")
    if data.algorithm != "EnergyShare-B":
        raise HTTPException(400, "The operator workflow uses EnergyShare-B only. Use /scheduling/compare for research algorithms.")
    assignments = refresh_reservations(db, data.station_id, data.current_time)
    db.commit()
    if not assignments:
        return {"message": "No eligible EVs available for reservation", "algorithm": "EnergyShare-B", "reservations": []}
    return {
        "message": "Next vehicles reserved successfully. Operator confirmation is required to start charging.",
        "algorithm": "EnergyShare-B",
        "reservations": [{
            "queue_entry_id": entry.id,
            "vehicle_identifier": entry.vehicle.vehicle_identifier,
            "model": entry.vehicle.model,
            "port_id": port.id, "port_number": port.port_number,
            "status": "reserved", "reserved_at": entry.reserved_at,
        } for port, entry in assignments]
    }
