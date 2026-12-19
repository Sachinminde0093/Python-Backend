
from sqlalchemy import Column, Integer, String, ForeignKey, Float
from sqlalchemy.orm import relationship

from app.core.database import Base


class Station(Base):
    __tablename__ = "stations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    location = Column(String(200), nullable=True)
    number_of_ports = Column(Integer, nullable=False, default=3)
    charger_power_kw = Column(Float, nullable=False, default=22.0)

    ports = relationship(
        "ChargingPort",
        back_populates="station",
        cascade="all, delete-orphan",
    )


class ChargingPort(Base):
    __tablename__ = "charging_ports"

    id = Column(Integer, primary_key=True, index=True)
    port_number = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="available")

    station_id = Column(
        Integer,
        ForeignKey("stations.id"),
        nullable=False,
    )

    station = relationship("Station", back_populates="ports")
