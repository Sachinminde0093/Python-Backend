
from sqlalchemy import Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base


class EV(Base):
    __tablename__ = "electric_vehicles"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_identifier = Column(String(50), nullable=False, index=True)
    model = Column(String(100), nullable=False)
    battery_percent = Column(Float, nullable=False)

    queue_entries = relationship(
        "QueueEntry",
        back_populates="vehicle",
        cascade="all, delete-orphan",
    )


class QueueEntry(Base):
    __tablename__ = "queue_entries"

    id = Column(Integer, primary_key=True, index=True)

    vehicle_id = Column(
        Integer,
        ForeignKey("electric_vehicles.id"),
        nullable=False,
    )

    station_id = Column(
        Integer,
        ForeignKey("stations.id"),
        nullable=False,
    )

    requested_energy_kwh = Column(Float, nullable=False)
    charging_duration = Column(Float, nullable=False)
    arrival_time = Column(Float, nullable=False)
    deadline = Column(Float, nullable=False)

    status = Column(
        String(20),
        nullable=False,
        default="waiting",
        index=True,
    )

    # Port reservation is separate from an active charging session.
    assigned_port_id = Column(Integer, ForeignKey("charging_ports.id"), nullable=True, index=True)
    reserved_at = Column(Float, nullable=True)

    vehicle = relationship("EV", back_populates="queue_entries")
