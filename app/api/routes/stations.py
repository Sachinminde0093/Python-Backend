
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.station import Station, ChargingPort
from app.schemas.station import StationCreate, StationResponse

router = APIRouter(prefix="/stations", tags=["Stations"])


@router.post(
    "/",
    response_model=StationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_station(
    station_data: StationCreate,
    db: Session = Depends(get_db),
):
    station = Station(
        name=station_data.name,
        location=station_data.location,
        number_of_ports=station_data.number_of_ports,
        charger_power_kw=station_data.charger_power_kw,
    )

    db.add(station)
    db.flush()

    for port_number in range(1, station_data.number_of_ports + 1):
        port = ChargingPort(
            port_number=port_number,
            status="available",
            station_id=station.id,
        )
        db.add(port)

    db.commit()
    db.refresh(station)

    return station


@router.get("/", response_model=list[StationResponse])
def get_stations(db: Session = Depends(get_db)):
    return db.query(Station).all()


@router.get("/{station_id}", response_model=StationResponse)
def get_station(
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

    return station
