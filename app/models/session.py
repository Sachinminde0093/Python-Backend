
from sqlalchemy import Column, Integer, Float, String, ForeignKey
from app.core.database import Base


class ChargingSession(Base):
    __tablename__ = "charging_sessions"

    id = Column(Integer, primary_key=True, index=True)

    queue_entry_id = Column(
        Integer,
        ForeignKey("queue_entries.id"),
        nullable=False,
        unique=True,
    )

    station_id = Column(
        Integer,
        ForeignKey("stations.id"),
        nullable=False,
    )

    port_id = Column(
        Integer,
        ForeignKey("charging_ports.id"),
        nullable=False,
    )

    start_time = Column(Float, nullable=False)
    expected_end_time = Column(Float, nullable=False)
    actual_end_time = Column(Float, nullable=True)

    status = Column(
        String(20),
        nullable=False,
        default="charging",
    )
